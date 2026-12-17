#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline smoke tests for the public synthetic demo."""
from __future__ import annotations

import csv
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-X", "utf8", *args], cwd=ROOT,
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "dry.csv"
        r = run(["harness.py", "--probes", "data/probes.example.jsonl",
                 "--memory", "data/memory.example.jsonl",
                 "--recent-file", "data/recent_turns.example.jsonl",
                 "--tier", "core", "--doses", "0,1024,2048", "--seeds", "1",
                 "--out", str(out)])
        assert r.returncode == 0, r.stdout + r.stderr
        rows = list(csv.DictReader(out.open(encoding="utf-8-sig")))
        assert len(rows) == 4 * 3, len(rows)
        assert all(not row["error"] for row in rows)
        assert any(int(row["memory_tokens"]) > 0 for row in rows)
        assert all(row["memory_format"] == "text" for row in rows)

        out_ts = Path(td) / "dry_timestamped.csv"
        r_ts = run(["harness.py", "--probes", "data/probes.example.jsonl",
                    "--memory", "data/memory.example.jsonl",
                    "--recent-file", "data/recent_turns.example.jsonl",
                    "--tier", "core", "--doses", "0,1024,2048", "--seeds", "1",
                    "--memory-format", "timestamped", "--out", str(out_ts)])
        assert r_ts.returncode == 0, r_ts.stdout + r_ts.stderr
        rows_ts = list(csv.DictReader(out_ts.open(encoding="utf-8-sig")))
        assert len(rows_ts) == 4 * 3, len(rows_ts)
        assert all(row["memory_format"] == "timestamped" for row in rows_ts)
        assert all(row["error"] == "" for row in rows_ts)

        if (ROOT / "data" / "embeddings.example.json").exists():
            out2 = Path(td) / "semantic.csv"
            r2 = run(["harness.py", "--probes", "data/probes.example.jsonl",
                      "--memory", "data/memory.example.jsonl",
                      "--recent-file", "data/recent_turns.example.jsonl",
                      "--tier", "core", "--doses", "0,1024,2048", "--seeds", "1",
                      "--retriever", "semantic",
                      "--embedding-cache", "data/embeddings.example.json",
                      "--out", str(out2)])
            assert r2.returncode == 0, r2.stdout + r2.stderr
            rows2 = list(csv.DictReader(out2.open(encoding="utf-8-sig")))
            assert len(rows2) == 4 * 3, len(rows2)
            assert all(row["retriever"] == "semantic" for row in rows2)

    print("selftest_public OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
