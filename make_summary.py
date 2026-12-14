#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build a global summary baseline from a memory snapshot (synthetic demo by default).

Sends all memory texts to the configured live DeepSeek-compatible endpoint
once, saves the summary as a single MemoryItem JSONL and metadata.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
import harness


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--memory", default=str(ROOT / "data" / "memory.example.jsonl"))
    ap.add_argument("--out-txt", default=str(ROOT / "runs" / "summary.example.txt"))
    ap.add_argument("--model", default="deepseek-flash[1m]")
    ap.add_argument("--max-chars", type=int, default=1800)
    args = ap.parse_args()

    items = harness.load_memory(Path(args.memory))
    lines = [f"[{i + 1}] {m.text}" for i, m in enumerate(items)]
    prompt = (
        "你是记忆压缩器。下面是用户与长期陪伴助手之间的全部长期记忆条目（共 "
        f"{len(items)} 条）。请把它们压缩成一份**全局摘要**，用于在回答用户问题时作为唯一记忆参考。\n"
        "要求：\n"
        "1. 尽量保留可回答事实问题的关键信息：姓名、学校/专业/年级、读研方向及更新、项目、个人偏好、"
        "饮食、作息、健康、关系定位、价值观、重要事件及日期、约定与边界。\n"
        "2. 只根据下面出现过的内容写，不编造，不添加常识猜测；不确定的细节可以省略。\n"
        "3. 用中文分点列出，简洁紧凑，总长度控制在约 "
        f"{args.max_chars} 字以内（硬上限 {args.max_chars + 200} 字）。\n"
        "4. 直接输出摘要正文，不要输出解释、标题以外的寒暄或代码块。\n\n"
        "[长期记忆条目]\n" + "\n".join(lines)
    )
    provider = harness.make_live_provider(args.model)
    provider.temperature = 0.0
    provider.max_tokens = 2048
    text, latency, usage = provider.generate(prompt, 0)
    text = (text or "").strip()
    if not text:
        raise SystemExit("empty summary")
    out_txt = Path(args.out_txt)
    out_txt.write_text(text, encoding="utf-8")
    item = {
        "id": "M-SUMMARY-V1",
        "text": text,
        "kind": "semantic",
        "timestamp": datetime.now().strftime("%Y-%m-%d"),
        "importance": 1.0,
        "emotion": "",
        "tags": ["summary_baseline"],
    }
    out_jsonl = out_txt.with_suffix(".jsonl")
    out_jsonl.write_text(json.dumps(item, ensure_ascii=False) + "\n", encoding="utf-8")
    meta = {
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "model": args.model,
        "provider": provider.name,
        "source_memory": args.memory,
        "source_items": len(items),
        "latency_ms": latency,
        "usage": usage,
        "chars": len(text),
        "estimated_tokens": harness.estimate_tokens(text, 1.0),
        "max_chars": args.max_chars,
        "prompt_head": prompt[:500],
    }
    out_txt.with_suffix(".meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"wrote summary {len(text)} chars -> {out_txt}")
    print(f"wrote item -> {out_jsonl}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
