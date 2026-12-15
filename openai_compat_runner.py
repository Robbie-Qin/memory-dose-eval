#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OpenAI-compatible runner for a second answer model or another provider."""
from __future__ import annotations
import argparse, csv, json, os, time, urllib.request, urllib.error
from datetime import datetime, timezone
from pathlib import Path
import harness

ROOT = Path(__file__).resolve().parent

def call(key, model, prompt, max_tokens=2048, temperature=0.7, base_url=None):
    base = (base_url or os.environ.get("OPENAI_BASE_URL") or "").strip().rstrip("/")
    if not base:
        raise RuntimeError("Set OPENAI_BASE_URL to an OpenAI-compatible endpoint")
    body = {"model": model, "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens, "temperature": temperature}
    def post(b):
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = f"Bearer {key}"
        req = urllib.request.Request(base + "/chat/completions",
            data=json.dumps(b, ensure_ascii=False).encode("utf-8"),
            headers=headers,
            method="POST")
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=180) as r:
            p = json.loads(r.read().decode("utf-8", "replace"))
        ms = int((time.time() - t0) * 1000)
        msg = ((p.get("choices") or [{}])[0].get("message") or {})
        text = str(msg.get("content") or "").strip()
        stop = (p.get("choices") or [{}])[0].get("finish_reason") or ""
        return text, ms, p.get("usage") or {}, stop
    text, ms, usage, stop = post(body)
    retry = 0
    thinking_mode = "default_on"
    thinking_tokens = int(((usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0))
    if not text or stop == "length":
        retry = 1
        b2 = dict(body); b2["max_tokens"] = max(4096, max_tokens)
        try:
            text2, ms2, usage2, stop2 = post(b2)
            ms += ms2; usage = usage2 or usage; stop = stop2; text = text2
            thinking_mode = "retry_off"
            thinking_tokens = int((((usage2 or {}).get("completion_tokens_details") or {}).get("reasoning_tokens") or 0))
        except Exception:
            pass
    if isinstance(usage, dict):
        usage = dict(usage)
        usage["_thinking_tokens"] = thinking_tokens
        usage["_thinking_mode"] = thinking_mode
    return text, ms, usage, stop, retry

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--probes", default=str(ROOT/"data"/"probes.example.jsonl"))
    ap.add_argument("--memory", default=str(ROOT/"data"/"memory.example.jsonl"))
    ap.add_argument("--recent-file", default=str(ROOT/"data"/"recent_turns.example.jsonl"))
    ap.add_argument("--budget", type=int, default=12288)
    ap.add_argument("--doses", default="0,1024,2048,4096,8192")
    ap.add_argument("--seeds", default="1")
    ap.add_argument("--tier", default="core")
    ap.add_argument("--exclude-recent-contaminated", action="store_true")
    ap.add_argument("--random-memory", action="store_true")
    ap.add_argument("--retriever", choices=["lexical", "semantic"], default="lexical")
    ap.add_argument("--embedding-cache", default=str(ROOT/"data"/"embeddings.example.json"))
    ap.add_argument("--model", default=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"))
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    base_url = os.environ.get("OPENAI_BASE_URL", "").strip()
    if not base_url:
        raise SystemExit("Set OPENAI_BASE_URL (and OPENAI_API_KEY) for live calls")
    probes = [json.loads(l) for l in Path(args.probes).read_text(encoding="utf-8").splitlines() if l.strip()]
    if args.tier != "all":
        probes = [p for p in probes if p.get("tier", "extended") == args.tier]
    if args.exclude_recent_contaminated:
        probes = [p for p in probes if not p.get("recent_contaminated")]
    doses = [int(x) for x in args.doses.split(",") if x.strip()]
    seeds = [int(x) for x in args.seeds.split(",") if x.strip()]
    memory = harness.load_memory(Path(args.memory))
    semantic_embeddings = None
    if args.retriever == "semantic":
        semantic_embeddings = json.loads(Path(args.embedding_cache).read_text(encoding="utf-8"))
        print(f"semantic retriever: {args.embedding_cache} model={semantic_embeddings.get('model')}", flush=True)
    recent = harness.load_recent_text(args.recent_file)
    fields = ["run_id","probe_id","category","dose","seed","random_memory","model","latency_ms","retry","stop_reason","truncated","prompt_tokens_est","memory_tokens","memory_ids","answer","recall_hits","recall_required","recall_ratio","hard_pass","must_not_hits","uncertain_pass","error","memory_mode","top_k","retriever","thinking_tokens","thinking_mode"]
    rows = []
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for probe in probes:
        for dose in doses:
            for seed in seeds:
                error = ""; answer = ""; latency = 0; usage = {}; stop = ""; retry = 0; plan = None
                try:
                    plan = harness.build_prompt(str(probe.get("question") or ""), harness.PERSONA, recent, memory,
                                                args.budget, dose, 1.0, args.random_memory, seed,
                                                semantic_embeddings=semantic_embeddings)
                    answer, latency, usage, stop, retry = call(key, args.model, plan.prompt, base_url=base_url)
                except Exception as exc:
                    error = f"{type(exc).__name__}: {exc}"
                if plan is None:
                    rows.append({k: "" for k in fields}); continue
                scores = harness.evaluate(probe, answer)
                rows.append({
                    "run_id": run_id, "probe_id": probe.get("id"), "category": probe.get("category"),
                    "dose": dose, "seed": seed, "random_memory": int(args.random_memory), "model": args.model,
                    "latency_ms": latency, "retry": retry, "stop_reason": stop,
                    "truncated": int(stop == "length"), "prompt_tokens_est": plan.total_tokens,
                    "memory_tokens": plan.memory_tokens, "memory_ids": ";".join(plan.memory_ids),
                    "answer": answer, "recall_hits": scores["recall_hits"], "recall_required": scores["recall_required"],
                    "recall_ratio": scores["recall_ratio"], "hard_pass": scores["hard_pass"],
                    "must_not_hits": scores["must_not_hits"], "uncertain_pass": scores["uncertain_pass"], "error": error,
                    "memory_mode": "dose", "top_k": 0, "retriever": args.retriever,
                    "thinking_tokens": int(usage.get("_thinking_tokens", 0)), "thinking_mode": str(usage.get("_thinking_mode", "default_on")),
                })
                print(f"{probe.get('id')} d={dose} s={seed} len={len(answer)} retry={retry} stop={stop} err={error[:50]}", flush=True)
    out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)
    print("wrote", len(rows), "->", out, flush=True)

if __name__ == "__main__":
    main()
