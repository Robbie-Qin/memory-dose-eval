#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Precompute and cache text embeddings for memory items and probe questions.

Uses any OpenAI-compatible /embeddings endpoint via env vars:
  EMBEDDING_BASE_URL (or OPENAI_BASE_URL), EMBEDDING_API_KEY (or OPENAI_API_KEY).
Cache is local; do not commit caches built from private data.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def embed_batch(key: str, base_url: str, model: str, texts: list[str]) -> tuple[list[list[float]], dict]:
    body = {"model": model, "input": texts}
    req = urllib.request.Request(
        base_url.rstrip("/") + "/embeddings",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    last = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                payload = json.loads(resp.read().decode("utf-8", "replace"))
            data = payload.get("data") or []
            data_sorted = sorted(data, key=lambda d: int(d.get("index", 0)))
            vecs = [d["embedding"] for d in data_sorted]
            if len(vecs) != len(texts):
                raise RuntimeError(f"embedding count mismatch {len(vecs)} != {len(texts)}")
            return vecs, payload.get("usage") or {}
        except Exception as exc:  # retry with backoff
            last = exc
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"embedding batch failed: {last}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--memory", default=str(ROOT / "data" / "memory.example.jsonl"))
    ap.add_argument("--probes", nargs="+", default=[
        str(ROOT / "data" / "probes.example.jsonl"),
    ])
    ap.add_argument("--out", default=str(ROOT / "data" / "embeddings.generated.json"))
    ap.add_argument("--model", default=os.environ.get("EMBEDDING_MODEL", "text-embedding-3-small"))
    ap.add_argument("--memory-format", choices=["text", "timestamped"], default="text",
                    help="timestamped embeds '[YYYY-MM-DD] text' to match harness --memory-format timestamped")
    ap.add_argument("--batch-size", type=int, default=10)
    args = ap.parse_args()

    key = (os.environ.get("EMBEDDING_API_KEY") or os.environ.get("OPENAI_API_KEY") or "").strip()
    base_url = (os.environ.get("EMBEDDING_BASE_URL") or os.environ.get("OPENAI_BASE_URL") or "").strip()
    if not base_url:
        raise SystemExit("Set EMBEDDING_BASE_URL (or OPENAI_BASE_URL) to an OpenAI-compatible /embeddings endpoint")
    mem_bytes = Path(args.memory).read_bytes()
    mem_sha = hashlib.sha256(mem_bytes).hexdigest()
    items = []
    for line in mem_bytes.decode("utf-8").splitlines():
        line = line.strip()
        if line:
            row = json.loads(line)
            text = str(row.get("text") or "")
            if args.memory_format == "timestamped":
                date = str(row.get("timestamp") or "")[:10]
                if date:
                    text = f"[{date}] {text}"
            items.append((str(row["id"]), text))
    questions = []
    seen_q = set()
    for pp in args.probes:
        for line in Path(pp).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            q = str(row.get("question") or "")
            if q and q not in seen_q:
                seen_q.add(q)
                questions.append(q)

    out_path = Path(args.out)
    cache = {"model": args.model, "created_at": "", "format": args.memory_format,
             "source_memory_sha256": mem_sha,
             "source_items": len(items), "dim": 0, "items": {}, "queries": {}, "usage_total": {}}
    if out_path.exists():
        try:
            old = json.loads(out_path.read_text(encoding="utf-8"))
            if (old.get("model") == args.model and old.get("source_memory_sha256") == mem_sha
                    and old.get("format", "text") == args.memory_format):
                cache = old
        except Exception:
            pass

    todo: list[str] = []
    for item_id, text in items:
        if item_id not in cache["items"]:
            todo.append(text)
    todo_q = [q for q in questions if q not in cache["queries"]]
    todo_texts = todo + todo_q
    print(f"items={len(items)} cached_items={len(cache['items'])} questions={len(questions)} "
          f"cached_queries={len(cache['queries'])} todo={len(todo_texts)}", flush=True)
    usage_total = cache.get("usage_total") or {}
    vectors: list[list[float]] = []
    for i in range(0, len(todo_texts), args.batch_size):
        batch = todo_texts[i:i + args.batch_size]
        vecs, usage = embed_batch(key, base_url, args.model, batch)
        vectors.extend(vecs)
        for k, v in (usage or {}).items():
            if isinstance(v, (int, float)):
                usage_total[k] = usage_total.get(k, 0) + v
        print(f"embedded {min(i + args.batch_size, len(todo_texts))}/{len(todo_texts)}", flush=True)

    offset = 0
    for item_id, _text in items:
        if item_id not in cache["items"]:
            cache["items"][item_id] = vectors[offset]
            offset += 1
    for q in todo_q:
        cache["queries"][q] = vectors[offset]
        offset += 1
    if vectors:
        cache["dim"] = len(vectors[0])
    cache["model"] = args.model
    cache["created_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cache["usage_total"] = usage_total
    out_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {out_path} dim={cache['dim']} items={len(cache['items'])} queries={len(cache['queries'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
