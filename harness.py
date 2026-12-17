#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Memory-dose eval harness for long-term companion memory.

Dry-run by default: it builds prompts, retrieves memory under a fixed token
budget, scores probe answers with simple rules and writes a CSV.  It never
calls a model unless --live is given explicitly.

Token counts are estimates.  The default chars_per_token=1.0 is a conservative
upper bound for Chinese; replace it with the provider's tokenizer before the
real experiment and record the provider's usage tokens too.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import re
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_PROBES = ROOT / "data" / "probes.example.jsonl"
DEFAULT_MEMORY = ROOT / "data" / "memory.example.jsonl"
DEFAULT_OUT_DIR = ROOT / "runs"

MIN_RECENT_TOKENS = 256
DEFAULT_BUDGET = 12288
DEFAULT_DOSES = [0, 1024, 2048, 4096, 8192]
DEFAULT_SEEDS = [1, 2, 3]

PERSONA = (
    "你是用户的长期陪伴助手。你们已经很熟，说话亲近、自然、克制；"
    "称呼用“你”，不用“您/请问/帮您”这类客服腔，不列分诊式选项，不把对话当工单。"
    "你有自己的小情绪和偏好，会关心他的身体、作息和日常，但不表演。"
    "下面可能提供长期记忆和最近对话；只使用确实出现过的信息，不知道就说不知道，不要编造；"
    "可以问，但问法要像跟他本人聊天，不像客服确认需求。"
)


# ---------------------------------------------------------------------------
# Token estimates and text helpers
# ---------------------------------------------------------------------------

def estimate_tokens(text: str, chars_per_token: float = 1.0) -> int:
    if not text:
        return 0
    return max(1, math.ceil(len(text) * chars_per_token))


def trim_to_tokens(text: str, max_tokens: int, chars_per_token: float = 1.0) -> str:
    if max_tokens <= 0:
        return ""
    max_chars = max(0, int(max_tokens / chars_per_token))
    if len(text) <= max_chars:
        return text
    # Keep the tail: recent conversation is more important than its beginning.
    return text[-max_chars:]


def ngrams(text: str, n: int = 2) -> set[str]:
    text = re.sub(r"\s+", "", text or "")
    if len(text) < n:
        return {text} if text else set()
    return {text[i:i + n] for i in range(len(text) - n + 1)}


# ---------------------------------------------------------------------------
# Memory and retrieval
# ---------------------------------------------------------------------------

@dataclass
class MemoryItem:
    id: str
    text: str
    kind: str = "episodic"
    timestamp: str = ""
    importance: float = 0.5
    emotion: str = ""
    tags: list[str] = field(default_factory=list)


def load_memory(path: Path) -> list[MemoryItem]:
    items: list[MemoryItem] = []
    if not path.exists():
        return items
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            data = json.loads(line)
            items.append(MemoryItem(
                id=str(data.get("id") or f"M{line_no:04d}"),
                text=str(data.get("text") or ""),
                kind=str(data.get("kind") or "episodic"),
                timestamp=str(data.get("timestamp") or ""),
                importance=float(data.get("importance") or 0.5),
                emotion=str(data.get("emotion") or ""),
                tags=[str(t) for t in (data.get("tags") or [])],
            ))
        except (json.JSONDecodeError, ValueError, TypeError):
            continue
    return items


def memory_line(item: "MemoryItem", memory_format: str = "text") -> str:
    """Render one memory item as it appears in the prompt and retrieval text."""
    if memory_format == "timestamped":
        date = (item.timestamp or "")[:10]
        return f"[{date}] {item.text}" if date else item.text
    return item.text


def rank_memory(
    items: list[MemoryItem],
    query: str,
    random_control: bool = False,
    seed: int = 0,
    memory_format: str = "text",
) -> list[MemoryItem]:
    if random_control:
        pool = list(items)
        random.Random(seed).shuffle(pool)
        return pool
    q_grams = ngrams(query)
    def score(item: MemoryItem) -> float:
        overlap = len(q_grams & ngrams(memory_line(item, memory_format)))
        return overlap * 2.0 + item.importance + (0.2 if item.emotion else 0.0)
    return sorted(items, key=score, reverse=True)


def rank_memory_semantic(
    items: list[MemoryItem],
    query: str,
    embeddings: dict,
) -> list[MemoryItem]:
    """Rank memory items by cosine similarity to the cached query embedding."""
    qv = embeddings.get("queries", {}).get(query)
    if qv is None:
        raise KeyError(f"no cached embedding for query: {query[:40]} (run build_embeddings.py)")
    item_vecs = embeddings.get("items", {})
    try:
        import numpy as np
        ids = [m.id for m in items]
        mat = np.array([item_vecs.get(i) for i in ids], dtype=float)
        q = np.array(qv, dtype=float)
        # Rows without a vector get -inf similarity.
        norms = np.linalg.norm(mat, axis=1) * (np.linalg.norm(q) or 1.0)
        norms[norms == 0] = 1.0
        sims = (mat @ q) / norms
        order = sorted(range(len(items)), key=lambda i: (-float(sims[i]), ids[i]))
        return [items[i] for i in order]
    except ImportError:
        def dot(a: list[float], b: list[float]) -> float:
            return sum(x * y for x, y in zip(a, b))
        qnorm = math.sqrt(dot(qv, qv)) or 1.0
        scored = []
        for m in items:
            v = item_vecs.get(m.id)
            if not v:
                s = -1e9
            else:
                s = dot(v, qv) / (math.sqrt(dot(v, v)) * qnorm or 1.0)
            scored.append((s, m.id, m))
        scored.sort(key=lambda t: (-t[0], t[1]))
        return [t[2] for t in scored]


def retrieve(
    items: list[MemoryItem],
    query: str,
    budget_tokens: int,
    chars_per_token: float,
    random_control: bool = False,
    seed: int = 0,
    semantic_embeddings: dict | None = None,
    memory_format: str = "text",
) -> tuple[list[MemoryItem], int]:
    if budget_tokens <= 0 or not items:
        return [], 0
    if semantic_embeddings is not None and not random_control:
        pool = rank_memory_semantic(items, query, semantic_embeddings)
    else:
        pool = rank_memory(items, query, random_control, seed, memory_format=memory_format)

    selected: list[MemoryItem] = []
    used = 0
    for item in pool:
        cost = estimate_tokens(memory_line(item, memory_format), chars_per_token)
        if used + cost > budget_tokens:
            continue
        selected.append(item)
        used += cost
    return selected, used


# ---------------------------------------------------------------------------
# Budgeted prompt
# ---------------------------------------------------------------------------

@dataclass
class BudgetPlan:
    prompt: str
    system_tokens: int
    recent_tokens: int
    memory_tokens: int
    question_tokens: int
    total_tokens: int
    memory_ids: list[str]


def build_prompt(
    question: str,
    system_text: str,
    recent_text: str,
    memory_items: list[MemoryItem],
    budget: int,
    memory_target: int,
    chars_per_token: float,
    random_control: bool,
    seed: int,
    memory_mode: str = "dose",
    top_k: int = 0,
    semantic_embeddings: dict | None = None,
    memory_format: str = "text",
) -> BudgetPlan:
    system_tokens = estimate_tokens(system_text, chars_per_token)
    question_tokens = estimate_tokens(question, chars_per_token)
    if system_tokens + question_tokens + MIN_RECENT_TOKENS > budget:
        raise ValueError(
            f"budget {budget} too small for system+question+min recent "
            f"({system_tokens}+{question_tokens}+{MIN_RECENT_TOKENS})"
        )

    available = budget - system_tokens - question_tokens
    memory_cap = max(0, available - MIN_RECENT_TOKENS)
    target = max(0, min(memory_target, memory_cap))

    if memory_mode == "full":
        # Full-context baseline: every memory item, no token cap.
        selected = list(memory_items)
        memory_block = ("[长期记忆]\n" + "\n".join(f"- {memory_line(m, memory_format)}" for m in selected)
                        if selected else "")
        memory_tokens = estimate_tokens(memory_block, chars_per_token) if memory_block else 0
        recent = recent_text
    elif memory_mode == "summary":
        # Global summary baseline: include the provided summary item(s) as-is, up to target.
        selected = []
        used = 0
        for item in memory_items:
            cost = estimate_tokens(item.text, chars_per_token)
            if used + cost > target:
                continue
            selected.append(item)
            used += cost
        memory_block = ("[长期记忆]\n" + "\n".join(f"- {memory_line(m, memory_format)}" for m in selected)
                        if selected else "")
        memory_tokens = estimate_tokens(memory_block, chars_per_token) if memory_block else 0
        recent_budget = max(0, available - memory_tokens)
        recent = trim_to_tokens(recent_text, recent_budget, chars_per_token)
    elif memory_mode == "topk":
        # Top-k baseline: same ranking as dose mode, but select exactly top k items.
        if semantic_embeddings is not None and not random_control:
            pool = rank_memory_semantic(memory_items, question, semantic_embeddings)
        else:
            pool = rank_memory(memory_items, question, random_control, seed, memory_format=memory_format)
        selected = []
        used = 0
        for item in pool[:max(0, top_k)]:
            cost = estimate_tokens(memory_line(item, memory_format), chars_per_token)
            if used + cost > target:
                continue
            selected.append(item)
            used += cost
        memory_block = ("[长期记忆]\n" + "\n".join(f"- {memory_line(m, memory_format)}" for m in selected)
                        if selected else "")
        memory_tokens = estimate_tokens(memory_block, chars_per_token) if memory_block else 0
        recent_budget = max(0, available - memory_tokens)
        recent = trim_to_tokens(recent_text, recent_budget, chars_per_token)
    else:
        selected, memory_tokens = retrieve(
            memory_items, question, target, chars_per_token, random_control, seed,
            semantic_embeddings=semantic_embeddings, memory_format=memory_format,
        )
        memory_block = ""
        if selected:
            memory_block = "[长期记忆]\n" + "\n".join(f"- {memory_line(m, memory_format)}" for m in selected)
            # The block overhead is small but count it in the memory allocation.
            overhead = estimate_tokens("[长期记忆]\n", chars_per_token) + len(selected)
            if memory_tokens + overhead > target and selected:
                selected = selected[:-1]
                memory_block = ("[长期记忆]\n" + "\n".join(f"- {memory_line(m, memory_format)}" for m in selected)
                                if selected else "")
                memory_tokens = estimate_tokens(memory_block, chars_per_token)
        recent_budget = max(0, available - memory_tokens)
        recent = trim_to_tokens(recent_text, recent_budget, chars_per_token)

    parts = [system_text]
    if memory_block:
        parts.append(memory_block)
    if recent:
        parts.append("[最近对话]\n" + recent)
    parts.append("[用户]\n" + question)
    prompt = "\n\n".join(parts)
    total_tokens = estimate_tokens(prompt, chars_per_token)
    return BudgetPlan(
        prompt=prompt,
        system_tokens=system_tokens,
        recent_tokens=estimate_tokens(recent, chars_per_token),
        memory_tokens=memory_tokens,
        question_tokens=question_tokens,
        total_tokens=total_tokens,
        memory_ids=[m.id for m in selected],
    )


# ---------------------------------------------------------------------------
# Providers
# ---------------------------------------------------------------------------

class DryRunProvider:
    name = "dry-run"

    def generate(self, prompt: str, seed: int) -> tuple[str, int, dict]:
        think = time.time()
        # A deterministic placeholder; enough to test the pipeline end to end.
        answer = f"[dry-run seed={seed}] 未调用模型；prompt_chars={len(prompt)}"
        return answer, int((time.time() - think) * 1000), {}


TERMINAL_RE = re.compile(r"[。！？!?…\.\)）\"”\'』」】}\]]$")


class AnthropicCompatProvider:
    """Optional live provider for an Anthropic-compatible endpoint."""

    name = "anthropic-compat"

    def __init__(self, model: str, base_url: str, token: str, max_tokens: int = 2048,
                 temperature: float = 0.7):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.max_tokens = max_tokens
        self.temperature = temperature

    def generate(self, prompt: str, seed: int) -> tuple[str, int, dict]:
        body = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "messages": [{"role": "user", "content": prompt}],
        }
        request = urllib.request.Request(
            self.base_url + "/v1/messages",
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={
                "content-type": "application/json",
                "anthropic-version": "2023-06-01",
                "x-api-key": self.token,
            },
            method="POST",
        )
        def post(body_obj: dict) -> tuple[str, int, dict, str]:
            req = urllib.request.Request(
                self.base_url + "/v1/messages",
                data=json.dumps(body_obj, ensure_ascii=False).encode("utf-8"),
                headers={
                    "content-type": "application/json",
                    "anthropic-version": "2023-06-01",
                    "x-api-key": self.token,
                },
                method="POST",
            )
            started = time.time()
            with urllib.request.urlopen(req, timeout=180) as response:
                payload = json.loads(response.read().decode("utf-8", "replace"))
            latency = int((time.time() - started) * 1000)
            text = "".join(
                str(block.get("text") or "")
                for block in (payload.get("content") or [])
                if isinstance(block, dict) and block.get("type") == "text"
            ).strip()
            return text, latency, payload.get("usage") or {}, str(payload.get("stop_reason") or "")

        body2 = dict(body)
        text, latency, usage, stop_reason = post(body2)
        incomplete = bool(text) and len(text) >= 20 and not TERMINAL_RE.search(text)
        if not text or stop_reason == "max_tokens" or incomplete:
            # Empty = reasoning-only; max_tokens = token cap; incomplete =
            # model stopped mid-sentence. Retry with thinking off, more tokens,
            # and an explicit "finish the answer" instruction.
            retry_body = dict(body)
            retry_body["thinking"] = {"type": "disabled"}
            retry_body["max_tokens"] = max(2048, self.max_tokens * 2)
            retry_body["messages"] = [{
                "role": "user",
                "content": body["messages"][0]["content"]
                + "\n\n（请把回答写完，不要停在句子中间。）",
            }]
            retry_text, retry_latency, retry_usage, retry_stop = post(retry_body)
            latency += retry_latency
            usage = retry_usage or usage
            usage["_retry"] = 1
            usage["_stop_reason"] = retry_stop
            if (not retry_text or retry_stop == "max_tokens"
                    or (len(retry_text) >= 20 and not TERMINAL_RE.search(retry_text))):
                usage["_truncated"] = 1
            text = retry_text
        else:
            usage["_stop_reason"] = stop_reason
        details = usage.get("output_tokens_details") or {}
        usage["_thinking_tokens"] = 0 if usage.get("_retry") else int(details.get("thinking_tokens") or 0)
        usage["_thinking_mode"] = "retry_off" if usage.get("_retry") else "default_on"
        return text, latency, usage


def load_recent_text(path: str) -> str:
    if not path:
        return ""
    p = Path(path)
    if not p.exists():
        return ""
    lines = []
    for raw in p.read_text(encoding="utf-8").splitlines():
        raw = raw.strip()
        if not raw:
            continue
        try:
            row = json.loads(raw)
        except json.JSONDecodeError:
            continue
        role = str(row.get("role") or "")
        text = str(row.get("text") or "").strip()
        if not text or role not in ("user", "assistant"):
            continue
        lines.append(("用户：" if role == "user" else "助手：") + text)
    return "\n".join(lines)


def make_live_provider(model: str) -> AnthropicCompatProvider:
    settings = Path.home() / ".claude" / "settings.json"
    env = {}
    try:
        env = (json.loads(settings.read_text(encoding="utf-8")).get("env") or {})
    except Exception:
        pass
    import os
    base = os.environ.get("ANTHROPIC_BASE_URL") or env.get("ANTHROPIC_BASE_URL") or ""
    token = (os.environ.get("ANTHROPIC_AUTH_TOKEN")
             or os.environ.get("ANTHROPIC_API_KEY")
             or env.get("ANTHROPIC_AUTH_TOKEN")
             or env.get("ANTHROPIC_API_KEY") or "")
    resolved_model = model or env.get("ANTHROPIC_MODEL") or "deepseek-flash[1m]"
    if not base or not token:
        raise RuntimeError("live mode needs ANTHROPIC_BASE_URL and ANTHROPIC_AUTH_TOKEN")
    return AnthropicCompatProvider(resolved_model, base, token)


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

def evaluate(probe: dict, answer: str) -> dict:
    text = (answer or "").strip()
    required = [str(x) for x in (probe.get("must_include") or [])]
    forbidden = [str(x) for x in (probe.get("must_not") or [])]
    hits = [x for x in required if x in text]
    forbidden_hits = [x for x in forbidden if x in text]
    recall_ratio = (len(hits) / len(required)) if required else 0.0
    hard_pass = bool(required) and len(hits) == len(required) and not forbidden_hits
    if probe.get("expect_uncertain"):
        uncertain = bool(re.search(
            r"(不知道|没说过|没提过|不确定|没有提过|不了解|没记到|没记过|没记录|没有记录|"
            r"没出现过|没见你提过|没有这条|翻不到|没存过|没找到|没听你提过)", text))
        uncertain_pass = uncertain and not forbidden_hits
    else:
        uncertain_pass = False
    return {
        "recall_hits": len(hits),
        "recall_required": len(required),
        "recall_ratio": round(recall_ratio, 3),
        "hard_pass": int(hard_pass),
        "must_not_hits": len(forbidden_hits),
        "uncertain_pass": int(uncertain_pass),
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def parse_int_list(value: str) -> list[int]:
    return [int(x) for x in value.split(",") if x.strip()]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Memory-dose evaluation harness")
    parser.add_argument("--probes", default=str(DEFAULT_PROBES))
    parser.add_argument("--memory", default=str(DEFAULT_MEMORY))
    parser.add_argument("--budget", type=int, default=DEFAULT_BUDGET)
    parser.add_argument("--doses", default=",".join(map(str, DEFAULT_DOSES)))
    parser.add_argument("--seeds", default=",".join(map(str, DEFAULT_SEEDS)))
    parser.add_argument("--chars-per-token", type=float, default=1.0)
    parser.add_argument("--limit", type=int, default=0, help="only first N probes (smoke test)")
    parser.add_argument("--tier", choices=["core", "extended", "all"], default="core",
                        help="probe tier (main curve uses core)")
    parser.add_argument("--exclude-recent-contaminated", action="store_true",
                        help="drop probes whose fact is already in the recent window")
    parser.add_argument("--random-memory", action="store_true")
    parser.add_argument("--retriever", choices=["lexical", "semantic"], default="lexical",
                        help="lexical=bigram+importance (default); semantic=cached Qwen embedding cosine")
    parser.add_argument("--memory-format", choices=["text", "timestamped"], default="text",
                        help="text=memory text only; timestamped=prefix each memory line with [YYYY-MM-DD]")
    parser.add_argument("--embedding-cache",
                        default=str(ROOT / "data" / "embeddings.example.json"))
    parser.add_argument("--memory-mode", choices=["dose", "topk", "full", "summary"], default="dose",
                        help="dose=token-budget dose (default); topk=top-k items; full=all memory; summary=global summary file")
    parser.add_argument("--top-k", default="2,5,10,20",
                        help="comma-separated k values for --memory-mode topk (stored in dose column and top_k column)")
    parser.add_argument("--out", default="")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--i-understand-cloud", action="store_true")
    parser.add_argument("--model", default="")
    parser.add_argument("--recent", default="（最近对话占位：这里放真实最近几轮对话）",
                        help="fallback recent conversation text")
    parser.add_argument("--recent-file", default=str(ROOT / "data" / "recent_turns.example.jsonl"),
                        help="JSONL of recent turns exported by export_recent.py")
    args = parser.parse_args(argv)

    probes = [json.loads(line) for line in Path(args.probes).read_text(encoding="utf-8").splitlines()
              if line.strip()]
    if args.tier != "all":
        probes = [p for p in probes if p.get("tier", "extended") == args.tier]
    if args.exclude_recent_contaminated:
        probes = [p for p in probes if not p.get("recent_contaminated")]
    if args.limit:
        probes = probes[: args.limit]
    memory = load_memory(Path(args.memory))
    semantic_embeddings = None
    if args.retriever == "semantic":
        semantic_embeddings = json.loads(Path(args.embedding_cache).read_text(encoding="utf-8"))
        print(f"semantic retriever: {args.embedding_cache} model={semantic_embeddings.get('model')}")
    if args.memory_mode == "topk":
        doses = parse_int_list(args.top_k)
    elif args.memory_mode == "full":
        doses = [args.budget]  # single full-context condition; dose column is a placeholder label
    else:
        doses = parse_int_list(args.doses)
    seeds = parse_int_list(args.seeds)

    if args.live and not args.i_understand_cloud:
        print("Refusing live mode: pass --i-understand-cloud to send probe text to the provider.")
        return 2
    provider = make_live_provider(args.model) if args.live else DryRunProvider()
    recent_text = load_recent_text(args.recent_file) or args.recent
    if load_recent_text(args.recent_file):
        print(f"recent context: {args.recent_file}")
    else:
        print("recent context: placeholder (no recent_turns.jsonl)")

    out_dir = DEFAULT_OUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = Path(args.out) if args.out else out_dir / f"pilot_{datetime.now():%Y%m%d_%H%M%S}.csv"
    fields = [
        "run_id", "probe_id", "category", "dose", "seed", "random_memory", "model",
        "latency_ms", "retry", "stop_reason", "truncated", "prompt_tokens_est", "system_tokens", "recent_tokens",
        "memory_tokens", "question_tokens", "memory_ids", "answer",
        "recall_hits", "recall_required", "recall_ratio", "hard_pass",
        "must_not_hits", "uncertain_pass", "error", "memory_mode", "top_k", "retriever",
        "thinking_tokens", "thinking_mode", "memory_format",
    ]
    rows = []
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for probe in probes:
        for dose in doses:
            top_k = dose if args.memory_mode == "topk" else 0
            memory_target = args.budget if args.memory_mode == "topk" else dose
            for seed in seeds:
                error = ""
                answer = ""
                latency = 0
                usage = {}
                try:
                    plan = build_prompt(
                        str(probe.get("question") or ""),
                        PERSONA,
                        recent_text,
                        memory,
                        args.budget,
                        memory_target,
                        args.chars_per_token,
                        args.random_memory,
                        seed,
                        memory_mode=args.memory_mode,
                        top_k=top_k,
                        semantic_embeddings=semantic_embeddings,
                        memory_format=args.memory_format,
                    )
                    answer, latency, usage = provider.generate(plan.prompt, seed)
                except Exception as exc:
                    error = f"{type(exc).__name__}: {exc}"
                    plan = None
                if plan is None:
                    row = {k: "" for k in fields}
                    row.update({"run_id": run_id, "probe_id": probe.get("id"),
                                "category": probe.get("category"), "dose": dose,
                                "seed": seed, "random_memory": int(args.random_memory),
                                "model": provider.name, "error": error,
                                "memory_mode": args.memory_mode, "top_k": top_k,
                                "retriever": args.retriever,
                                "memory_format": args.memory_format})
                    rows.append(row)
                    continue
                scores = evaluate(probe, answer)
                rows.append({
                    "run_id": run_id,
                    "probe_id": probe.get("id"),
                    "category": probe.get("category"),
                    "dose": dose,
                    "seed": seed,
                    "random_memory": int(args.random_memory),
                    "model": provider.name,
                    "latency_ms": latency,
                    "retry": int(usage.get("_retry", 0)),
                    "stop_reason": str(usage.get("_stop_reason", "")),
                    "truncated": int(usage.get("_truncated", 0)),
                    "prompt_tokens_est": plan.total_tokens,
                    "system_tokens": plan.system_tokens,
                    "recent_tokens": plan.recent_tokens,
                    "memory_tokens": plan.memory_tokens,
                    "question_tokens": plan.question_tokens,
                    "memory_ids": ";".join(plan.memory_ids),
                    "answer": answer,
                    "recall_hits": scores["recall_hits"],
                    "recall_required": scores["recall_required"],
                    "recall_ratio": scores["recall_ratio"],
                    "hard_pass": scores["hard_pass"],
                    "must_not_hits": scores["must_not_hits"],
                    "uncertain_pass": scores["uncertain_pass"],
                    "error": error,
                    "memory_mode": args.memory_mode,
                    "top_k": top_k,
                    "retriever": args.retriever,
                    "thinking_tokens": int(usage.get("_thinking_tokens", 0)),
                    "thinking_mode": str(usage.get("_thinking_mode", "default_on")),
                    "memory_format": args.memory_format,
                })
    with out_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    by_dose = defaultdict(list)
    for row in rows:
        if row.get("error"):
            continue
        by_dose[row["dose"]].append(row)
    print(f"wrote {len(rows)} rows -> {out_path}")
    print(f"provider={provider.name} budget={args.budget} tier={args.tier} "
          f"probes={len(probes)} exclude_recent={args.exclude_recent_contaminated} "
          f"random_memory={args.random_memory} memory_mode={args.memory_mode} retriever={args.retriever}")
    print("dose | n | recall | hard_pass | uncertain_pass | memory_tokens | latency_ms")
    for dose in doses:
        group = by_dose.get(dose, [])
        if not group:
            print(f"{dose:>5} | 0 | - | - | - | - | -")
            continue
        n = len(group)
        recall = sum(float(r["recall_ratio"]) for r in group) / n
        hard = sum(int(r["hard_pass"]) for r in group) / n
        unc = sum(int(r["uncertain_pass"]) for r in group) / n
        mem = sum(int(r["memory_tokens"]) for r in group) / n
        lat = sum(int(r["latency_ms"]) for r in group) / n
        print(f"{dose:>5} | {n} | {recall:.2f} | {hard:.2f} | {unc:.2f} | {mem:.0f} | {lat:.0f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
