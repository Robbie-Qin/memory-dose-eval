# Aggregate results (working draft)

**English** | [中文](RESULTS_AGGREGATE.zh-CN.md)

> Single-user longitudinal case study; aggregate metrics only. Real probes, memories, conversations, and individual answers are not included in this repository. Findings are **retrieval-dose and retriever-conditional**, not universal laws.

## v2 main experiment (25 clean probes × 5 doses × 3 seeds = 375 answers, DeepSeek answerer)

| dose | recall | hard_pass | rule negative uncertainty | answer length (chars) |
|---:|---:|---:|---:|---:|
| 0 | 0.204 | 0.093 | 0.778* | 132 |
| 1024 | 0.527 | 0.320 | 0.889* | 132 |
| 2048 | 0.540 | 0.333 | 0.889* | 135 |
| 4096 | 0.576 | 0.333 | 1.000* | 137 |
| 8192 | 0.606 | 0.360 | 0.889* | 145 |

Judge v2 (DeepSeek, same family as answerer; 25-item human audit aligned 25/25 on calibration subset):

| dose | memory_fid | persona | no_contradiction | uncertainty | correctness | relevance |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 4.49 | 4.51 | 4.96 | 4.80 | 3.51 | 4.36 |
| 1024 | 4.44 | 4.73 | 4.96 | 4.73 | 4.44 | 4.60 |
| 2048 | 4.45 | 4.76 | 4.97 | 4.75 | 4.48 | 4.67 |
| 4096 | 4.48 | 4.77 | 4.92 | 4.76 | 4.48 | 4.64 |
| 8192 | 4.55 | 4.79 | 4.87 | 4.73 | 4.56 | 4.67 |

\* Rule `uncertain_pass` undercounts paraphrases used by the v2 persona (e.g. “没翻到 / 没印象 / 真没有”); judge `uncertainty_calibration` for negative probes was 4.94–5.00 across doses, with zero real fabrications in manual inspection.

## 32K / full-context subset (25 clean × 0/8K/32K × 3 seeds = 225 answers)

32K retrieved **all 625/625** memory items (~22,990 tokens), i.e. full-context.

| dose | rule hard_pass | judge correctness | judge persona |
|---:|---:|---:|---:|
| 0 | 0.080 | 3.53 | 4.52 |
| 8192 | 0.387 | 4.59 | 4.77 |
| 32768 | 0.360 | 4.67 | 4.77 |

Seeds for 32K judge correctness: 4.68 / 4.52 / 4.80 vs 8K 4.52 / 4.68 / 4.56 — no stable gain, no evidence of systematic harm.

## Random-memory control (25 clean × 2K/8K × seed 1)

| dose | condition | rule recall | rule hard_pass | judge correctness | judge persona |
|---:|---|---:|---:|---:|---:|
| 2048 | targeted | 0.637 | 0.360 | 4.56 | 4.80 |
| 2048 | random | 0.250 | 0.120 | 3.52 | 4.48 |
| 8192 | targeted | 0.633 | 0.400 | 4.48 | 4.76 |
| 8192 | random | 0.273 | 0.120 | 3.48 | 4.44 |

Random memory under the same token budget falls close to 0K correctness (3.51), indicating the effect comes from relevant retrieved content, not token count alone.

## Second answer model (Qwen4-max, 25 clean × 5 doses × 1 seed = 125, rule scores)

Same probe/seed retrieval as DeepSeek (memory_ids identical 125/125):

| dose | recall | hard_pass |
|---:|---:|---:|
| 0 | 0.140 | 0.000 |
| 1024 | 0.563 | 0.320 |
| 2048 | 0.587 | 0.360 |
| 4096 | 0.550 | 0.320 |
| 8192 | 0.593 | 0.320 |

Same saturation shape (large gain by 1K, flat afterwards). Qwen’s 4 rule `must_not` hits were all the model quoting forbidden names as examples of what it would not fabricate, not actual fabrications.

## In progress / expanded evaluation

- Independent Qwen judge over the v2 answer sets (375 + 225 + 50) for inter-judge agreement.
- Expanded 50-probe clean set, lexical and semantic retrievers, top-k / summary / full-context / random baselines, DeepSeek + Qwen answers, and human spot-checks on judge disagreements.

## Headline interpretation (current)

1. Retrieval helps substantially from 0 to ~1K tokens and then plateaus; no inverted-U was observed in this data.
2. Going from 8K to 32K (all memories) did not give a stable gain and showed no systematic harm either.
3. Relevant content matters more than raw token count (random control).
4. Memory injection improved persona consistency and reduced over-hedging in this dataset.
5. Cross-family judge and larger probe set will determine how much of this generalizes beyond the single-user setting.
