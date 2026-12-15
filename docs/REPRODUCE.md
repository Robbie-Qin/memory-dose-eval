# Reproducing the synthetic demo and aggregate workflow

**English** | [中文](REPRODUCE.zh-CN.md)

This repository contains code, synthetic examples, and aggregate results only. Real probes, private memories, conversations and per-run model outputs are not included. The steps below reproduce the synthetic demo end to end and show how the aggregate tables/figures were produced conceptually.

## 1. Environment

- Python 3.10+ (tested with 3.11)
- Standard library only for the core harness/judge/runner; `numpy` is optional (speeds up cosine similarity), `Pillow` is needed only to regenerate figures in `scripts/make_figures.py`.

```bash
python tests/selftest_public.py
```

## 2. Offline dry-run (lexical and semantic)

```bash
# lexical
python harness.py \
  --probes data/probes.example.jsonl \
  --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl \
  --tier core --doses 0,1024,2048 --seeds 1 \
  --out runs/demo_dryrun.csv

# semantic (uses the synthetic embeddings cache shipped in data/)
python harness.py \
  --probes data/probes.example.jsonl \
  --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl \
  --tier core --doses 0,1024,2048 --seeds 1 \
  --retriever semantic --embedding-cache data/embeddings.example.json \
  --out runs/demo_semantic_dryrun.csv
```

Dry-run never calls the network. The CSV includes prompt-budget components, retrieved memory IDs, answers and rule scores. Recent columns added in the public code: `memory_mode`, `top_k`, `retriever`, `thinking_tokens`, `thinking_mode`.

## 3. Baselines on synthetic data

```bash
# top-k
python harness.py --memory-mode topk --top-k 2,5,10 --seeds 1 \
  --probes data/probes.example.jsonl --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl --tier core --out runs/topk.csv

# full-context (all items, no token cap)
python harness.py --memory-mode full --seeds 1 \
  --probes data/probes.example.jsonl --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl --tier core --out runs/full.csv

# random memory control
python harness.py --random-memory --doses 1024,2048 --seeds 1 \
  --probes data/probes.example.jsonl --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl --tier core --out runs/random.csv

# summary baseline: generate a global summary, then run with --memory-mode summary
export ANTHROPIC_BASE_URL="https://your-anthropic-compatible-endpoint"
export ANTHROPIC_AUTH_TOKEN="your-token"
python make_summary.py --memory data/memory.example.jsonl --out-txt runs/summary.example.txt
python harness.py --memory-mode summary --memory runs/summary.example.jsonl \
  --doses 4096 --seeds 1 \
  --probes data/probes.example.jsonl --recent-file data/recent_turns.example.jsonl \
  --tier core --out runs/summary.csv
```

## 4. Building your own semantic cache

```bash
export EMBEDDING_BASE_URL="https://your-openai-compatible-endpoint/v1"
export EMBEDDING_API_KEY="your-key"
export EMBEDDING_MODEL="text-embedding-3-small"   # or e.g. text-embedding-v4, bge-m3

python build_embeddings.py \
  --probes data/probes.example.jsonl \
  --memory data/memory.example.jsonl \
  --out data/embeddings.generated.json
```

`data/embeddings.example.json` was produced only from the synthetic example texts (model `text-embedding-v4`).

## 5. Live answers and second model

```bash
export ANTHROPIC_BASE_URL="https://your-anthropic-compatible-endpoint"
export ANTHROPIC_AUTH_TOKEN="your-token"

python harness.py --live --i-understand-cloud --model your-model \
  --probes data/probes.example.jsonl --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl --tier core \
  --exclude-recent-contaminated --budget 12288 \
  --doses 0,1024,2048,4096,8192 --seeds 1,2,3 --out runs/main.csv

# OpenAI-compatible second answer model
export OPENAI_BASE_URL="https://your-openai-compatible-endpoint/v1"
export OPENAI_API_KEY="your-key"
python openai_compat_runner.py --model your-model \
  --probes data/probes.example.jsonl --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl --tier core \
  --budget 12288 --doses 0,1024,2048,4096,8192 --seeds 1 --out runs/second_model.csv
```

## 6. Judge

```bash
# Anthropic-compatible judge (same env vars as harness.py)
python judge.py --input runs/main.csv \
  --probes data/probes.example.jsonl --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl \
  --doses 0,1024,2048,4096,8192 --seeds 1,2,3 \
  --judge-provider anthropic --model your-judge-model --out runs/judge_main.csv

# Cross-family judge via an OpenAI-compatible endpoint
python judge.py --input runs/main.csv \
  --probes data/probes.example.jsonl --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl \
  --doses 0,1024,2048,4096,8192 --seeds 1,2,3 \
  --judge-provider openai --model your-judge-model --out runs/judge_main_openai.csv
```

The judge writes six 1–5 dimensions (`memory_fidelity`, `persona_consistency`, `no_contradiction`, `uncertainty_calibration`, `answer_correctness`, `answer_relevance`), flags, rationale, raw response and error columns.

## 7. How the aggregate results and figures map to the code

- The v3 aggregate tables in [RESULTS_AGGREGATE.md](RESULTS_AGGREGATE.md) are summaries over a private 50-probe single-user dataset that cannot be redistributed. The public synthetic examples are much smaller and are for exercising the pipeline, not for reproducing the exact numbers.
- For the private run, data were generated with `harness.py` (4 main lines: DeepSeek/Qwen answerers × lexical/semantic retrievers; 50 probes × 5 doses × 3 seeds = 750 per line; plus top-k 600 per retriever, summary 150, full-context 150, random 100), then judged with `judge.py` using DeepSeek judge v2 and Qwen judge.
- `scripts/make_figures.py` renders the public aggregate figures from the aggregate numbers embedded in the script (no private data needed). Run it after installing Pillow:

```bash
python scripts/make_figures.py
# writes docs/figures/main_dose_response.png,
#        docs/figures/baseline_comparison.png,
#        docs/figures/judge_panel_agreement.png
```

## 8. Notes on scoring and privacy

- Rule metrics are a skeleton; see the README scoring notes (keyword undercount on paraphrases and `must_not` counter-example false positives).
- Keep real private memory/probe/recent files, private embeddings, `runs/` outputs, and API keys out of version control. `--live` sends prompts to the configured provider; only run it on data you are allowed to send.
