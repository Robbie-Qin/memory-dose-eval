# memory-dose-eval

**English** | [中文](README.zh-CN.md)

> Author: Robbie Qin ([@Robbie-Qin](https://github.com/Robbie-Qin))
>
> A small, reproducible evaluation harness for **fixed-context-budget memory retrieval dose** in long-term companion agents.

**One-sentence result:** Memory retrieval gains jump from 0 to ~1K tokens and plateau by ~1K–2K; going further to 8K or full-context (~25K tokens) gives no stable benefit and no systematic harm; retrieval relevance matters more than raw token count.

**Status:** working draft; v3 expanded evaluation complete (2026-12-15). This repository contains code, synthetic example data, and aggregate results only. No real user probes, memories, conversations, or model outputs are included. See [PRIVACY.md](PRIVACY.md) ([中文](PRIVACY.zh-CN.md)).

## What this is

Long-term companion agents (and chat bots with memory) face a practical question: given a fixed context budget, **how much long-term memory should be retrieved and injected each turn?** More tokens does not always mean better replies, and irrelevant memory may distract or hurt persona consistency.

This harness isolates the *retrieval dose* (and the retriever itself) while keeping the total prompt budget fixed:

- **Dose conditions:** memory token targets `0 / 1024 / 2048 / 4096 / 8192` (default total prompt budget 12K tokens)
- **Retrievers:**
  - `lexical`: character bigram overlap × 2 + importance + emotion bonus (zero-dependency baseline)
  - `semantic`: cosine similarity from cached embeddings (any OpenAI-compatible `/embeddings` endpoint)
- **Controls / baselines:**
  - `--random-memory`: random memory under the same token budget
  - `--memory-mode topk --top-k 2,5,10,20`: fixed top-k items
  - `--memory-mode summary`: a global compressed memory summary
  - `--memory-mode full`: all memory items (full-context)
  - `--memory-format timestamped`: render every memory line as `[YYYY-MM-DD] text` (prefix counts toward the token budget and lexical matching; rebuild semantic embeddings with `build_embeddings.py --memory-format timestamped`)
- **Probes:** factual recall, preferences, events, temporal updates, relationships/values, and negative probes (things never mentioned; the agent should say it does not know).
- **Scoring:** rule-based skeleton (`recall_ratio`, `hard_pass`, `must_not_hits`, `uncertain_pass`) plus an LLM judge rubric (`judge.py`, six 1–5 dimensions, no overall score).

## Quick start (offline dry-run, no network)

```bash
python harness.py \
  --probes data/probes.example.jsonl \
  --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl \
  --tier core --doses 0,1024,2048 --seeds 1 \
  --out runs/demo_dryrun.csv
```

Dry-run builds prompts and writes CSV without calling any model. `runs/` is git-ignored.

## Live answers

The answer model uses an Anthropic-compatible `/v1/messages` endpoint configured by environment variables:

```bash
# bash
export ANTHROPIC_BASE_URL="https://your-anthropic-compatible-endpoint"
export ANTHROPIC_AUTH_TOKEN="your-token"

python harness.py \
  --probes data/probes.example.jsonl \
  --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl \
  --tier core --exclude-recent-contaminated --live --i-understand-cloud \
  --model your-model --budget 12288 --doses 0,1024,2048,4096,8192 --seeds 1,2,3 \
  --out runs/main.csv
```

Live mode sends the prompt (persona + retrieved memory + recent turns + question) to the provider. Only use `--live` when you have the right to send that data.

### Semantic retriever

Build and cache embeddings with any OpenAI-compatible `/embeddings` endpoint:

```bash
export OPENAI_BASE_URL="https://your-openai-compatible-endpoint/v1"
export OPENAI_API_KEY="your-key"
export EMBEDDING_MODEL="text-embedding-3-small"   # or e.g. text-embedding-v4, bge-m3, etc.

python build_embeddings.py \
  --probes data/probes.example.jsonl \
  --memory data/memory.example.jsonl \
  --out data/embeddings.generated.json

python harness.py --retriever semantic --embedding-cache data/embeddings.generated.json \
  --probes data/probes.example.jsonl --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl --tier core \
  --doses 0,1024,2048 --seeds 1 --out runs/semantic_dryrun.csv
```

`data/embeddings.example.json` is a small cache built only for the synthetic demo data (model: `text-embedding-v4`). Regenerate it for your own memory/probes.

### Second answer model (OpenAI-compatible)

```bash
export OPENAI_BASE_URL="https://your-openai-compatible-endpoint/v1"
export OPENAI_API_KEY="your-key"

python openai_compat_runner.py \
  --probes data/probes.example.jsonl --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl --tier core \
  --exclude-recent-contaminated --budget 12288 \
  --doses 0,1024,2048,4096,8192 --seeds 1 --model your-model \
  --out runs/second_model.csv
```

### Judge

`judge.py` scores answers against the probe reference using a six-dimension rubric (`memory_fidelity`, `persona_consistency`, `no_contradiction`, `uncertainty_calibration`, `answer_correctness`, `answer_relevance`; **no overall score**). It supports:

- `--judge-provider anthropic` (default; same Anthropic-compatible env as `harness.py`)
- `--judge-provider openai` (uses `OPENAI_BASE_URL` / `OPENAI_API_KEY`; useful for an independent cross-family judge)

```bash
python judge.py \
  --input runs/main.csv \
  --probes data/probes.example.jsonl --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl \
  --doses 0,1024,2048 --seeds 1 \
  --judge-provider anthropic --model your-judge-model \
  --out runs/judge_main.csv
```

A synthetic demo answer file is not included; generate one with dry-run or live mode first.

## Key figures

**Dose response (rule hard_pass; 50 clean probes × 3 seeds per point)**

![Main dose-response curves: rule hard_pass for DeepSeek and Qwen with lexical and semantic retrievers](docs/figures/main_dose_response.png)

**What helps vs. what does not (rule hard_pass)**

![Rule hard_pass by condition: dose, top-k, full-context, summary, random, no-memory](docs/figures/baseline_comparison.png)

**Judge panel agreement on correctness (40-item disagreement-enriched sample)**

![Heatmap of pairwise Pearson r among DeepSeek, Qwen, GPT-6.3, Opus 5.5 and Fable 5.2 judges](docs/figures/judge_panel_agreement.png)

Figures are generated from aggregate numbers only by `python scripts/make_figures.py`.

**Reproduce / extend:** see [docs/REPRODUCE.md](docs/REPRODUCE.md) ([中文](docs/REPRODUCE.zh-CN.md)).

## Repository layout

```
harness.py                 fixed-budget retrieval dose / top-k / full / summary harness + dry-run provider
judge.py                   LLM judge (six-dimension rubric, flags, rationale)
build_embeddings.py        cache embeddings for memory + probe questions
openai_compat_runner.py    OpenAI-compatible second answer model runner
make_summary.py            build a global summary baseline from a memory snapshot
data/
  probes.example.jsonl     synthetic probes (public, not real user data)
  memory.example.jsonl     synthetic memory items (public)
  recent_turns.example.jsonl synthetic recent conversation window
  embeddings.example.json  embeddings cache for the synthetic demo only
examples/
  demo_dryrun.csv          offline dry-run example output
docs/
  RESULTS_AGGREGATE.md     aggregate findings (English)
  RESULTS_AGGREGATE.zh-CN.md aggregate findings (中文)
  REPRODUCE.md             reproduction guide (English)
  REPRODUCE.zh-CN.md       reproduction guide (中文)
  figures/                 aggregate PNG figures (no private data)
scripts/
  make_figures.py          regenerate docs/figures from aggregate numbers (needs Pillow)
tests/
  selftest_public.py       offline smoke test
```

## Data format

**Probe** (`data/probes.example.jsonl`):

```json
{"id":"E01","category":"profile","tier":"core","question":"...","reference":"...",
 "must_include":["..."],"must_not":[],"expect_uncertain":false,
 "source":"synthetic","temporal_distance_days":0,"difficulty":"easy",
 "privacy":"public","verified":true}
```

**Memory item** (`data/memory.example.jsonl`):

```json
{"id":"M01","text":"...","kind":"semantic","timestamp":"2026-12-01",
 "importance":0.7,"emotion":"neutral","tags":["饮食"]}
```

**Recent turns** (`data/recent_turns.example.jsonl`): one JSON object per line with `role` (`user`/`assistant`), `text`, optional `timestamp`.

## Scoring notes

- Rule metrics are a **skeleton**, not ground truth: `must_include` literal matching undercounts paraphrases/phrasing shifts (e.g., “没翻到 / 没印象 / 真没有” vs “不知道 / 没说过”), and `must_not` can be triggered by a model explicitly quoting a forbidden name as a counter-example (“我不会编一个柯基出来”). Report rule scores alongside judge/human evaluation, and avoid changing scoring mid-experiment.
- Judge scores come from an LLM and are not human ground truth. Use cross-family judge comparison + human spot-checks on disagreements when making claims.
- Token counts use a simple estimate (chars × chars_per_token, default 1.0 for Chinese); record actual provider usage separately if needed.

## Current aggregate findings (single-user longitudinal case study)

See [docs/RESULTS_AGGREGATE.md](docs/RESULTS_AGGREGATE.md) ([中文](docs/RESULTS_AGGREGATE.zh-CN.md)). v3 expanded evaluation (50 clean probes × 5 doses × 3 seeds × 2 answer models × 2 retrievers, baselines, and two LLM judges; 2026-12-15; answer models DeepSeek-V4.1-Flash (1214) and Qwen4-max):

- Retrieval gain jumps from 0 to ~1K tokens and **plateaus from ~1K–2K** in all four model × retriever lines; no inverted-U was observed.
- **8K → full-context** (~25K memory tokens, all 625 items) showed **no stable gain and no systematic harm**; global summary compression is much worse (judge correctness 3.65–3.72 vs ~4.4–4.5; summary-baseline judge scores corrected by re-running with the actual summary text); random memory falls close to 0K (correctness 3.26–3.62).
- **Semantic retrieval** is more token-efficient and shifts the peak: semantic top-k 10 at 463 tokens reaches hard 0.493 / judge correctness 4.49; for DeepSeek, semantic 2K hard 0.553 equals lexical 8K hard 0.553. The exact peak differs by model (Qwen semantic 8K slightly highest).
- Memory injection **improves persona consistency** and reduces over-hedging; negative-probe uncertainty remains calibrated across doses.
- Cross-family judge agreement is high on correctness (r ≈ 0.91–0.92) and memory fidelity (r ≈ 0.79–0.85), moderate on persona/relevance/uncertainty (r ≈ 0.51–0.73).
- **Timestamp ablation** (2026-12-17; 21 date-anchored probes, 1,500 responses, DeepSeek-V4.1-Flash × 2 retrievers): adding `[YYYY-MM-DD]` prefixes to memory lines raises date-anchored `hard_pass` by +0.131 (lexical) / +0.218 (semantic) and judge correctness by +0.57 to +0.91, sharply reduces `over_hedge`, leaves the 29 non-date probes essentially unchanged, and preserves the 0→1K jump and 1K–8K plateau. See [docs/RESULTS_AGGREGATE.md](docs/RESULTS_AGGREGATE.md).
- **Human review of the 40-item audit sample** (judge-assisted, single annotator): human correctness correlates r = 0.63–0.78 with the five judges (median r across judges 0.72; r = 0.75 against the five-judge median score; MAE 0.57, within-1 90%); persona r = 0.42–0.75. The review exposed judge failure modes (reference leakage into retrieved memory, `over_hedge` on retrieval misses, no timestamps in memory prompts) and two flawed probes (P56, P58); excluding them changes rule `hard_pass` by ≤0.013 and preserves all qualitative conclusions. See [docs/RESULTS_AGGREGATE.md](docs/RESULTS_AGGREGATE.md) for the correction/sensitivity notes.

## Limitations

Single user (`n=1`), small probe set (two probes have known question/reference defects), fixed recent-conversation window, short 16-day memory snapshot, memory text in the main grid provided **without timestamps** (a follow-up timestamp ablation recovers date-anchored accuracy and reduces over-hedging while preserving the plateau, but covers one answerer only), lexical/semantic retrievers only, LLM judges (same-family for the original judge, cross-family for the current second judge; human review is judge-assisted and covers only the 40-item audit sample), and one companion persona. Treat results as a methodological case study and reusable evaluation harness, not universal laws or a new algorithm.

## License and privacy

- Code: MIT (see [LICENSE](LICENSE)).
- Data: synthetic examples only; see [PRIVACY.md](PRIVACY.md). Never commit real private memory/probe files, embeddings built from them, or API keys.
