# Aggregate results — v3 expanded evaluation (2026-12-15)

**English** | [中文](RESULTS_AGGREGATE.zh-CN.md)

> Single-user longitudinal case study; aggregate metrics only. Real probes, memories, conversations, and individual answers are not included in this repository. All findings are **conditional on the tested retrievers, models, prompts, and probe set** — not universal laws.

## Setup

- **Probes:** 50 clean probes (profile 10, relationship 9, event 9, preference 7, negative 6, temporal 5, values 4), verified against the memory snapshot.
- **Memory snapshot:** 625 items (16-day window).
- **Main grid:** 50 probes × 5 memory-token targets (0 / 1024 / 2048 / 4096 / 8192, total prompt budget 12K) × 3 seeds = **750 answers per model × retriever line** (4 lines = 3000 answers).
- **Answer models:** DeepSeek-V4.1-Flash (1214, 2026-12-15; 1M context) and Qwen4-max. Both run in their default thinking-on mode, temperature 0.7.
- **Retrievers:** `lexical` (character bigram overlap ×2 + importance + emotion) and `semantic` (Qwen `text-embedding-v4`, 1024-d cosine).
- **Judges:** DeepSeek judge v2 (same family as the DeepSeek answerer) and an independent cross-family Qwen4-max judge using the same six-dimension rubric (no overall score); temperature 0.0, max_tokens 800.
- **Controls / baselines:** lexical & semantic top-k (k = 2 / 5 / 10 / 20, 600 each), global summary (150), full-context = all 625 items (~24.9K memory tokens, 150), random memory at 2K/8K (100).
- **Data quality:** all generated and judged files complete (0 errors / 0 missing / 0 truncation after repairing network failures).

## Main dose-response curves (rule scores)

| Model × retriever | metric | 0 | 1K | 2K | 4K | 8K |
|---|---|---:|---:|---:|---:|---:|
| DeepSeek × lexical | recall | 0.191 | 0.721 | 0.703 | 0.677 | 0.728 |
| DeepSeek × lexical | hard_pass | 0.053 | 0.500 | 0.527 | 0.507 | 0.553 |
| DeepSeek × semantic | recall | 0.192 | 0.711 | 0.742 | 0.717 | 0.697 |
| DeepSeek × semantic | hard_pass | 0.060 | 0.493 | 0.553 | 0.520 | 0.527 |
| Qwen4-max × lexical | recall | 0.163 | 0.724 | 0.699 | 0.699 | 0.716 |
| Qwen4-max × lexical | hard_pass | 0.020 | 0.520 | 0.520 | 0.500 | 0.513 |
| Qwen4-max × semantic | recall | 0.182 | 0.714 | 0.731 | 0.720 | 0.752 |
| Qwen4-max × semantic | hard_pass | 0.013 | 0.500 | 0.540 | 0.520 | 0.560 |

- All four lines: **large jump from 0 to 1K tokens, then a plateau**; no inverted-U from 0 to 8K.
- DeepSeek × semantic peaks at 2K (hard 0.553, recall 0.742) and dips slightly at 4K/8K; paired against same-version DeepSeek × lexical: 2K recall +0.039 / hard +0.027, 4K +0.040 / +0.013, 8K **−0.031 / −0.027** (semantic 2K hard equals lexical 8K hard).
- Qwen × semantic instead peaks at 8K (hard 0.560); the optimal point is model/retriever-dependent.
- Rule `uncertain_pass` undercounts paraphrases on negative probes, and `must_not` is sometimes triggered by a model quoting a forbidden name as a counter-example; judge calibration is the primary negative-probe signal below.

![Main dose-response curves: rule hard_pass for DeepSeek and Qwen with lexical and semantic retrievers](figures/main_dose_response.png)

## Judge scores (v3 main grid)

Correctness (1–5) by judge; persona in parentheses at 0 → 8K:

| Line | Judge | correctness 0 | 1K | 2K | 4K | 8K | persona 0 → 8K |
|---|---|---:|---:|---:|---:|---:|---|
| DS × lexical | DeepSeek | 3.27 | 4.43 | 4.47 | 4.39 | 4.55 | 4.47 → 4.75 |
| DS × lexical | Qwen | 3.15 | 4.39 | 4.42 | 4.29 | 4.50 | 4.06 → 4.45 |
| DS × semantic | DeepSeek | 3.27 | 4.51 | 4.58 | 4.48 | 4.55 | 4.49 → 4.71 |
| DS × semantic | Qwen | 3.16 | 4.43 | 4.51 | 4.42 | 4.45 | 4.09 → 4.49 |
| Qwen × lexical | DeepSeek | 3.30 | 4.46 | 4.47 | 4.52 | 4.67 | 4.75 → 4.90 |
| Qwen × lexical | Qwen | 3.19 | 4.43 | 4.47 | 4.52 | 4.59 | 4.44 → 4.79 |
| Qwen × semantic | DeepSeek | 3.27 | 4.62 | 4.62 | 4.68 | 4.67 | 4.80 → 4.87 |
| Qwen × semantic | Qwen | 3.14 | 4.59 | 4.54 | 4.68 | 4.63 | 4.40 → 4.79 |

- Both judges on all four lines agree on the **0 → 1K jump and 1K–8K plateau**; 8K differences from 1K/2K are around 0.1 points.
- Memory injection improves persona consistency; Qwen judge is stricter on persona (lower absolute scores) but trends match.
- Negative probes: judge uncertainty stays high across doses (DeepSeek judge full-grid means ~4.5–4.9; Qwen judge ~4.5–4.7); no calibration collapse at high dose.

### Inter-judge agreement (main grid, 750 aligned rows per line)

| Line | memory_fid r / MAE | persona r / MAE | correctness r / MAE | relevance r / MAE | uncertainty r / MAE |
|---|---:|---:|---:|---:|---:|
| DS × lexical | 0.85 / 0.23 | 0.63 / 0.32 | **0.92 / 0.16** | 0.69 / 0.18 | 0.67 / 0.29 |
| DS × semantic | 0.83 / 0.27 | 0.61 / 0.31 | **0.92 / 0.16** | 0.69 / 0.18 | 0.73 / 0.28 |
| Qwen × lexical | 0.82 / 0.21 | 0.59 / 0.19 | **0.92 / 0.13** | 0.58 / 0.22 | 0.54 / 0.23 |
| Qwen × semantic | 0.79 / 0.21 | 0.51 / 0.21 | **0.91 / 0.16** | 0.58 / 0.23 | 0.58 / 0.21 |

Correctness agreement is high across families; persona/relevance/uncertainty are less settled and are the focus for human spot-checking.

![Judge panel agreement on correctness](figures/judge_panel_agreement.png)

## LLM judge panel audit (40-item disagreement-enriched sample, no human evaluation)

To probe judge independence, a 40-item audit sample was drawn from the v3 main grid and baselines, enriched for judge disagreements (12 correctness disagreements, 6 persona, 4 uncertainty/relevance, 10 negative calibration, 4 high-dose H2 flags, 4 summary-hallucination flags). Five judges from four model families scored all 40 items: DeepSeek judge v2, Qwen4-max judge, GPT-6.3-Astra (effort high), Claude Opus 5.5 and Claude Fable 5.2 (both adaptive thinking, effort high; same Anthropic family).

- Mean correctness on this deliberately hard sample: DeepSeek 3.95, Qwen 3.23, GPT-6.3 2.88, Opus 3.70, Fable 3.62. Absolute scores are not comparable across judges (GPT-6.3 is much stricter; DeepSeek more lenient); use paired comparisons within an item.
- Correctness agreement: all five judges gave the exact same score on only 14/40 items; 17/40 had a spread ≤1; 23/40 had a spread ≥2 (mean range 1.62). Pairwise Pearson r ranged 0.57–0.80 on this disagreement-enriched sample (vs r ≈ 0.91–0.92 on the full main grid), as expected from selection.
- Negative calibration subset (10 items): mean correctness 4.2–5.0 across all five judges — uncertainty behaviour is consistently recognised.
- High-dose H2 flag subset (4 items): mean correctness 1.8–2.5 across judges — the flagged failures are real but rare; summary-subset scores vary more across judges (3.8–5.0).

**Caveat:** v3 has **no human evaluation**; the judge panel (even across model families) is not human ground truth. Opus and Fable share the Anthropic family, so they are not fully independent. The 40-item sample is enriched for disagreements and is not an unbiased estimate of overall accuracy. Main conclusions continue to rest on rule scores plus the trend consensus across all judges on the full grid.

## Baselines

### Top-k

| Retriever | k | avg memory tokens | rule recall | rule hard_pass | DeepSeek judge correctness | Qwen judge correctness |
|---|---:|---:|---:|---:|---:|---:|
| lexical | 2 | 195 | 0.607 | 0.407 | 4.21 | 4.13 |
| lexical | 5 | 426 | 0.629 | 0.433 | 4.27 | 4.20 |
| lexical | 10 | 856 | 0.681 | 0.467 | 4.37 | 4.28 |
| lexical | 20 | 1,621 | 0.699 | 0.500 | 4.42 | 4.36 |
| semantic | 2 | 122 | 0.609 | 0.407 | 4.25 | 4.17 |
| semantic | 5 | 243 | 0.678 | 0.500 | 4.32 | 4.22 |
| semantic | 10 | 463 | 0.707 | 0.493 | 4.49 | 4.46 |
| semantic | 20 | 879 | 0.743 | 0.527 | 4.51 | 4.38 |

Semantic top-k reaches comparable or better scores with far fewer tokens (k=10 at 463 tokens → hard 0.493, DeepSeek judge correctness 4.49; k=20 at 879 tokens → hard 0.527 / 4.51) than lexical (k=20 requires 1,621 tokens → hard 0.500 / 4.42). Budget-adaptive dose retrieval still edges fixed-k at matched tokens (semantic dose 2K hard 0.553 vs top-k 20 hard 0.527).

![Rule hard_pass by condition: dose, top-k, full-context, summary, random, no-memory](figures/baseline_comparison.png)

### Summary / full-context / random

| Condition | avg memory tokens | rule recall | rule hard_pass | DeepSeek judge corr | DeepSeek judge mem_fid | Qwen judge corr | Qwen judge mem_fid |
|---|---:|---:|---:|---:|---:|---:|---:|
| summary (n=150) | 2,264 | 0.402 | 0.233 | 3.59 | 4.06 | 3.18 | 3.20 |
| full-context (n=150) | 24,871 | 0.704 | 0.507 | **4.66** | 4.62 | **4.53** | 4.39 |
| random 2K (n=50) | 2,212 | 0.252 | 0.120 | 3.30 | 3.32 | 3.26 | 3.56 |
| random 8K (n=50) | 8,876 | 0.448 | 0.300 | 3.62 | 3.58 | 3.50 | 3.46 |

- **Summary compression is poor:** both judges flag heavy detail loss / fabrication (DeepSeek judge `hallucination` 19, Qwen judge `hallucination` 93; Qwen judge correctness 3.18).
- **Full-context** matches the 8K plateau and shows no systematic harm (no elevated hallucination; comparable or slightly higher correctness than 8K); it gives no meaningful gain over 4K–8K while costing ~3× the memory tokens.
- **Random memory** at 2K falls close to 0K; 8K random gets slightly higher from accidental hits but remains far below targeted retrieval — the effect is about relevant retrieved content, not raw token count.

## H2 (high-dose side effects)

Across two judges, four main lines, 8K dose, full-context (~25K memory tokens), and the earlier 25-probe 8K→32K subset:

- **No systematic high-dose harm:** correctness at full-context is comparable to or slightly above 8K; hallucination/misapplied/overconfident flags are low and not monotonically increasing with dose; no inverted-U.
- **Local caveat:** Qwen judge reports more `misapplied_memory` for DeepSeek × semantic across 1K–8K (8–14 per 150 vs 1–4 for lexical), and `semantic_inversion` is somewhat higher at 4K/8K in a few conditions; these are isolated failure modes (e.g., relationship-direction probes), not a dose-monotonic dilution effect.

## Headline interpretation

1. Retrieval helps substantially from 0 to ~1K tokens and plateaus from ~1K–2K; no inverted-U in this dataset.
2. Going beyond 8K to full-context (~25K tokens) gives no stable gain and no systematic harm.
3. Relevant content matters more than raw token count (random control); global summary compression is clearly worse than retrieved raw memory.
4. Semantic retrieval is more token-efficient and shifts the plateau/peak downward; the exact optimal dose depends on model and retriever.
5. Memory injection improves persona consistency and reduces over-hedging; negative-probe uncertainty stays calibrated.

## Limitations

Single user (`n=1`), 50 clean probes, 16-day memory snapshot, fixed recent-conversation window, two retrievers only (lexical + Qwen embedding), two answer models, two LLM judges (one same-family as the DeepSeek answerer, one cross-family; not human ground truth), default thinking-on mode, single companion persona. A v2 25-probe calibration had 25/25 human alignment on the judge; v3 human spot-checking of judge disagreements is not yet included. Treat results as a methodological case study and reusable evaluation harness, not universal laws or a new algorithm.
