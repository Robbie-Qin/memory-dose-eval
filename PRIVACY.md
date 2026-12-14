# Privacy and data boundaries

This public repository contains **only code, synthetic example data, and aggregate numbers**. It does not contain real probes, real memories, real conversations, private embeddings, model outputs, or API keys.

## Included in this repository

- `harness.py`, `judge.py`, `build_embeddings.py`, `openai_compat_runner.py`, `make_summary.py`, `tests/`
- `data/*.example.jsonl`: **synthetic** sample data (fictional user "小林"/"测试用户") unrelated to any real person
- `data/embeddings.example.json`: embedding cache computed **only** for the synthetic example data
- `examples/demo_dryrun.csv`: offline dry-run output on synthetic data
- `docs/RESULTS_AGGREGATE.md`: aggregate metrics and qualitative findings only; no raw user text

## What leaves your machine

- Dry-run mode (`harness.py` without `--live`) never calls a model or network endpoint.
- `--live` sends the full prompt (system persona + retrieved memory + recent turns + probe question) to the configured answer-model provider.
- `build_embeddings.py` sends memory texts and probe questions to the configured embeddings endpoint.
- `judge.py` sends the probe question/reference, the answer, the retrieved memory text, and the recent turns to the configured judge provider.

Only run live modes with data you are allowed to send to those providers.

## For your own private data

- Keep real memory/probe/recent files, embeddings built from them, and `runs/` out of git (see `.gitignore`).
- Keys belong in environment variables or an untracked secret file, never in the repo.
- For public demos/tests, use synthetic or de-identified data only.
- Aggregate numbers in a report/paper should not allow reconstructing private facts; paraphrase any qualitative example and state that the study is a single-user case study.
