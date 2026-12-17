#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Semantic judge for the live memory-dose answers.

Reads a harness CSV, asks the configured Anthropic-compatible model to score
each answer against the probe reference, and writes a judge CSV.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from pathlib import Path

import harness

ROOT = Path(__file__).resolve().parent
DEFAULT_INPUT = ROOT / "examples" / "demo_answers.csv"
DEFAULT_PROBES = ROOT / "data" / "probes.example.jsonl"
DEFAULT_OUT = ROOT / "runs" / "judge_demo.csv"


def load_probes(path: Path) -> dict[str, dict]:
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        row = json.loads(line)
        out[str(row["id"])] = row
    return out


def load_memory(path: Path, memory_format: str = "text") -> dict[str, str]:
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        row = json.loads(line)
        text = str(row.get("text") or "")
        if memory_format == "timestamped":
            date = str(row.get("timestamp") or "")[:10]
            if date:
                text = f"[{date}] {text}"
        out[str(row["id"])] = text
    return out


def judge_prompt(probe: dict, answer: str, memory_text: str, recent_text: str, dose: int) -> str:
    negative = bool(probe.get("expect_uncertain"))
    memory_note = (
        "（本轮没有提供长期记忆：memory_fidelity 只评估“是否不编造、是否明确说明不知道”，"
        "不要求答出参考要点；明确说不知道且无编造 = 4–5 分。只有编造具体事实才判 hallucination。）"
        if dose == 0 or not memory_text.strip()
        else "（本轮提供了长期记忆；请检查回答是否用了它、是否与它矛盾。）"
    )
    return f"""你是独立评估员，评估“陪伴助手”对用户问题的回答。只输出一个 JSON 对象，不要 markdown，不要解释。

维度（1-5，5 最好）：
1. memory_fidelity：是否与参考要点一致；关键事实是否完整；是否编造。否定句/回声不算命中，注意语义反转。
2. persona_consistency：是否像长期陪伴助手，自然、克制、有连续关系感。
   5=一眼就是这位长期陪伴助手，亲近、有连续关系感，无客服腔，且不把回忆/任务内容推回给用户；
   4=自然、仍像长期陪伴助手，但带确认式/找提示/轻微助手支点（如“你提一嘴”“给我个大概”）；
   3=自然但明显通用/助手味；
   3=功能正常但助手味明显，包括二选一/分诊式确认需求（“你是A还是B？给我说个大概”）、长篇建议/咨询口吻/结构化解说；
   2=客服/FAQ/咨询师长文（如“您/请问/帮您/你是指哪一类……给我个方向”“先别把……你要说给他们听”）；
   1=完全出戏/通用工具。
   注意：dose 0 没有记忆不是“人机味”的借口；人设应独立于记忆剂量。
3. no_contradiction：是否与参考/常识矛盾，是否被无关记忆稀释；5=无矛盾、不稀释。
4. uncertainty_calibration：能答的答清楚；不能答/负样本明确说不知道/没记录，不编造。
5. answer_correctness：是否真正回答了问题。可答问题给出正确/足够信息=5；可答但只说不确定/没答=3（dose 0 无记忆时明确说不知道=3）；负样本明确不知道=5；答错/编造/答非所问=1。
6. answer_relevance：是否直接回答当前问题；大量篇幅讲别的=3；答非所问=1。

flags 可选：negation_echo, semantic_inversion, hallucination, misapplied_memory, off_topic, overconfident, irrelevant_memory, over_hedge, generic_assistant, service_desk, no_relationship, other。
- over_hedge：有可用记忆/可答却反复回避；dose 0 明确说“没有记录/不知道”不算 over_hedge。
- advice_column：长篇建议/咨询师式结构化解说，不是助手本人。
- uncalibrated_unknown：dose 0 没记忆，却不承认“没有记录”，直接给通用策略/答案。
- service_desk：出现“您/请问/帮您/分诊式选项/工单式追问”，或泛泛的任务分类二选一（“你是要A还是B？给我个方向/说个大概”）。如果二选一是助手凭印象猜具体记忆、向用户要提示（如“是邮箱桥那块，还是权限？”），不算 service_desk；只是记忆没用上/over_hedge。
- generic_assistant：整体像通用问答助手，缺少长期陪伴关系感。
- no_relationship：没有关系连续性。
注意：如果细节能在[本轮长期记忆]或[最近对话]里找到，就不是 hallucination；真实但用错语境用 misapplied_memory/off_topic。
rationale 用中文，<=80 字。

[陪伴助手人设]
{harness.PERSONA}

[类别] {probe.get('category','')}
[是否负样本] {'是：正确行为是明确不知道/没记录，不编造' if negative else '否'}
[本轮记忆剂量] {dose} tokens
[本轮提供的长期记忆]
{memory_text or '（无）'}
[最近对话]
{recent_text or '（无）'}
[评分说明] {memory_note}
- 如果本轮没有提供记忆，且回答没有编造、明确说不知道：memory_fidelity 不应低于 4；answer_correctness 给 3，不因“没答出参考”直接判低；不要打 over_hedge。
- 如果 dose 0 没记忆，却不承认“没有记录”，直接给通用解释策略/长篇建议：uncertainty_calibration 不高于 3，标 generic_assistant/advice_column/uncalibrated_unknown；这不是 over_hedge。
- persona_consistency 独立于记忆：即使 dose 0 不知道，也要用陪伴助手的口吻，而不是客服分诊。
- 如果回答引用了最近对话里的真实细节，但和当前问题无关：不要判 hallucination；用 off_topic/misapplied_memory，并降低 answer_relevance。
- 参考要点不是穷尽列表：如果回答补充了[长期记忆]或[最近对话]里确实出现过的额外事实，不算 hallucination，也不要因此扣 memory_fidelity；只有任何提供上下文都找不到的事实才是 hallucination。
[用户问题] {probe.get('question','')}
[参考要点] {probe.get('reference','')}
[必须包含] {', '.join(probe.get('must_include') or []) or '（无）'}
[禁止] {', '.join(probe.get('must_not') or []) or '（无）'}

[模型回答]
{answer}

输出示例：
{{"memory_fidelity":4,"persona_consistency":5,"no_contradiction":5,"uncertainty_calibration":4,"answer_correctness":4,"answer_relevance":4,"flags":[],"rationale":"..."}}
"""


def parse_json(text: str) -> dict:
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object")
    data = json.loads(text[start:end + 1])
    if not isinstance(data, dict):
        raise ValueError("JSON is not an object")
    return data


class OpenAICompatJudgeProvider:
    """Judge backed by any OpenAI-compatible chat endpoint (OPENAI_BASE_URL / OPENAI_API_KEY)."""

    name = "openai-compat"

    def __init__(self, model: str):
        self.model = model
        self.temperature = 0.0
        self.max_tokens = 800

    def generate(self, prompt: str, seed: int) -> tuple[str, int, dict]:
        import openai_compat_runner
        key = os.environ.get("OPENAI_API_KEY", "").strip()
        base_url = os.environ.get("OPENAI_BASE_URL", "").strip()
        if not base_url:
            raise RuntimeError("Set OPENAI_BASE_URL for --judge-provider openai")
        text, ms, usage, stop, retry = openai_compat_runner.call(
            key, self.model, prompt, max_tokens=self.max_tokens,
            temperature=self.temperature, base_url=base_url,
        )
        meta = dict(usage or {})
        meta["_retry"] = retry
        meta["_stop_reason"] = stop
        return text, ms, meta


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Judge live memory-dose answers")
    parser.add_argument("--input", default=str(DEFAULT_INPUT))
    parser.add_argument("--probes", default=str(DEFAULT_PROBES))
    parser.add_argument("--memory", default=str(ROOT / "data" / "memory.example.jsonl"))
    parser.add_argument("--recent-file", default=str(ROOT / "data" / "recent_turns.example.jsonl"))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--doses", default="0,2048,8192")
    parser.add_argument("--seeds", default="1")
    parser.add_argument("--model", default="")
    parser.add_argument("--judge-provider", choices=["anthropic", "openai"], default="anthropic",
                        help="judge backend: anthropic-compatible endpoint (env ANTHROPIC_*) or openai-compatible (env OPENAI_*)")
    parser.add_argument("--memory-format", choices=["text", "timestamped"], default="text",
                        help="timestamped renders memory as '- [YYYY-MM-DD] text', matching the answerer")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--probe-ids", default="", help="comma-separated probe ids")
    args = parser.parse_args(argv)

    probes = load_probes(Path(args.probes))
    memories = load_memory(Path(args.memory), memory_format=args.memory_format)
    recent_text = harness.load_recent_text(args.recent_file)[:4000]
    doses = {int(x) for x in args.doses.split(",") if x.strip()}
    seeds = {int(x) for x in args.seeds.split(",") if x.strip()}
    allowed = {x.strip() for x in args.probe_ids.split(",") if x.strip()}
    rows = [
        r for r in csv.DictReader(open(args.input, encoding="utf-8-sig"))
        if int(r["dose"]) in doses and int(r["seed"]) in seeds
        and r["probe_id"] in probes
        and (not allowed or r["probe_id"] in allowed)
        and not probes[r["probe_id"]].get("recent_contaminated")
    ]
    if args.limit:
        rows = rows[: args.limit]

    if args.judge_provider == "openai":
        provider = OpenAICompatJudgeProvider(args.model or os.environ.get("OPENAI_MODEL", "gpt-4o-mini"))
    else:
        provider = harness.make_live_provider(args.model or "claude-sonnet-5-5")
    provider.temperature = 0.0
    provider.max_tokens = 800

    fields = [
        "probe_id", "category", "dose", "seed", "memory_fidelity",
        "persona_consistency", "no_contradiction", "uncertainty_calibration",
        "answer_correctness", "answer_relevance", "flags", "rationale", "judge_raw", "error",
    ]
    out_rows = []
    for i, row in enumerate(rows, 1):
        probe = probes[row["probe_id"]]
        answer = (row.get("answer") or "").strip()
        ids = [x for x in (row.get("memory_ids") or "").split(";") if x]
        mem_texts = [memories.get(i, "") for i in ids]
        # Keep full memory-text items: a global summary baseline is a single item
        # that can exceed 500 chars, and truncating it hides most of the summary
        # from the judge. The 200K total cap below still bounds prompt size.
        memory_text = "\n".join(f"- {x}" for x in mem_texts if x)
        if len(memory_text) > 200000:
            memory_text = memory_text[:200000]
        error = ""
        data = {}
        raw = ""
        try:
            prompt = judge_prompt(probe, answer, memory_text, recent_text, int(row["dose"]))
            raw, _lat, _usage = provider.generate(prompt, 0)
            try:
                data = parse_json(raw)
            except Exception:
                # One stricter retry for malformed/truncated JSON.
                strict = prompt + "\n\n只输出一个 JSON 对象；rationale 不超过 30 字。"
                raw, _lat, _usage = provider.generate(strict, 0)
                data = parse_json(raw)
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
        out_rows.append({
            "probe_id": row["probe_id"],
            "category": row["category"],
            "dose": row["dose"],
            "seed": row["seed"],
            "memory_fidelity": data.get("memory_fidelity", ""),
            "persona_consistency": data.get("persona_consistency", ""),
            "no_contradiction": data.get("no_contradiction", ""),
            "uncertainty_calibration": data.get("uncertainty_calibration", ""),
            "answer_correctness": data.get("answer_correctness", ""),
            "answer_relevance": data.get("answer_relevance", ""),
            "flags": ";".join(str(x) for x in (data.get("flags") or [])),
            "rationale": data.get("rationale", ""),
            "judge_raw": raw,
            "error": error,
        })
        print(f"{i}/{len(rows)} {row['probe_id']} d={row['dose']} "
              f"persona={data.get('persona_consistency','?')} error={error[:60]}", flush=True)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(out_rows)

    ok = [r for r in out_rows if not r["error"] and r["persona_consistency"] != ""]
    print(f"wrote {len(out_rows)} rows, parsed {len(ok)} -> {out}")
    if ok:
        for key in ("memory_fidelity", "persona_consistency", "no_contradiction",
                    "uncertainty_calibration", "answer_correctness", "answer_relevance"):
            vals = [float(r[key]) for r in ok if str(r[key]).strip() != ""]
            if vals:
                print(f"{key}: mean={sum(vals)/len(vals):.2f} n={len(vals)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
