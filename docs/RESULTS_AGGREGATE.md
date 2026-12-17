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
- **Controls / baselines:** lexical & semantic top-k (k = 2 / 5 / 10 / 20, 600 each), global summary (150), full-context = all 625 items (~24.9K memory tokens, 150), random memory at 2K/8K (100). All control baselines use DeepSeek-V4.1-Flash as the answerer only (random memory: seed 1) and were not replicated with Qwen4-max.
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

## LLM judge panel audit (40-item disagreement-enriched sample)

To probe judge independence, a 40-item audit sample was drawn from the v3 main grid and baselines, enriched for judge disagreements (12 correctness disagreements, 6 persona, 4 uncertainty/relevance, 10 negative calibration, 4 high-dose H2 flags, 4 summary-hallucination flags). Five judges from four model families scored all 40 items: DeepSeek judge v2, Qwen4-max judge, GPT-6.3-Astra (effort high), Claude Opus 5.5 and Claude Fable 5.2 (both adaptive thinking, effort high; same Anthropic family).

- Mean correctness on this deliberately hard sample: DeepSeek 3.92, Qwen 3.20, GPT-6.3 2.90, Opus 3.83, Fable 3.65. Absolute scores are not comparable across judges (GPT-6.3 is much stricter; DeepSeek more lenient); use paired comparisons within an item. Summary-baseline items (R37–R40) use corrected judge re-runs with the actual summary text supplied.
- Correctness agreement: all five judges gave the exact same score on only 15/40 items; 19/40 had a spread ≤1; 21/40 had a spread ≥2 (mean range 1.50). Pairwise Pearson r ranged 0.64–0.84 on this disagreement-enriched sample (vs r ≈ 0.91–0.92 on the full main grid), as expected from selection.
- Negative calibration subset (10 items): mean correctness 4.2–5.0 across all five judges — uncertainty behaviour is consistently recognised.
- High-dose H2 flag subset (4 items): mean correctness 1.75–2.5 across judges — the flagged failures are real but rare; summary-subset scores are 4.75–5.0 after the corrected summary-memory re-judge.

**Human review of the audit sample (2026-12-15):** the first author reviewed all 40 items in a judge-assisted protocol: both anonymized judges (DeepSeek judge v2 / Qwen4-max judge) and their rationales were shown alongside the question, reference, answer, full retrieved memory and recent window; the reviewer gave a verdict (which judge was more reasonable), human correctness (1–5) and human persona (1–5), plus free-text notes and a probe-issue flag. Verified human correctness correlates with the five judges at r = 0.63–0.78 (5-judge median r = 0.75, MAE 0.57, within-1 90%); persona r = 0.42–0.75 (median r = 0.70, MAE 0.30, within-1 100%). Verdicts: 9 A-better, 11 B-better, 14 both reasonable, 6 both problematic, 0 unsure. The review also exposed concrete judge failure modes (reference leakage into retrieved memory; `over_hedge`/`negation_echo` mislabels when retrieval missed; missing timestamps) and two flawed probes — see Corrections & sensitivity below.

**Caveat:** the human review covers the 40-item disagreement-enriched audit sample only (single annotator, judge-assisted, correctness and persona only), not the full grid; the judge panel (even across model families) is not human ground truth, and Opus/Fable share the Anthropic family. The 40-item sample is not an unbiased estimate of overall accuracy. Main conclusions continue to rest on rule scores plus the trend consensus across all judges on the full grid.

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
| summary (n=150) | 2,264 | 0.402 | 0.233 | 3.72 | 3.74 | 3.65 | 3.75 |
| full-context (n=150) | 24,871 | 0.704 | 0.507 | **4.66** | 4.62 | **4.53** | 4.39 |
| random 2K (n=50) | 2,212 | 0.252 | 0.120 | 3.30 | 3.32 | 3.26 | 3.56 |
| random 8K (n=50) | 8,876 | 0.448 | 0.300 | 3.62 | 3.58 | 3.50 | 3.46 |

- **Summary compression is poor:** rule recall/hard_pass are far below retrieved memory, and judge correctness drops to 3.72 (DeepSeek) / 3.65 (Qwen) versus ~4.4–4.5 at the retrieved-memory plateau, with more `over_hedge` flags (58 / 18) and some `hallucination` flags (1 / 4). (Summary-baseline judge scores were re-run with the actual summary text; see Corrections & sensitivity.)
- **Full-context** matches the 8K plateau and shows no systematic harm (no elevated hallucination; comparable or slightly higher correctness than 8K); it gives no meaningful gain over 4K–8K while costing ~3× the memory tokens.
- **Random memory** at 2K falls close to 0K; 8K random gets slightly higher from accidental hits but remains far below targeted retrieval — the effect is about relevant retrieved content, not raw token count.

## Corrections and sensitivity checks (2026-12-15)

- **Summary-baseline judge bug (fixed):** the earlier summary judge run mapped `M-SUMMARY-V1` against the regular memory file (so the judge saw no retrieved memory) and the judge code truncated each memory item to 500 characters (the summary is 2,255 characters). Both judges were re-run on all 150 summary-baseline responses with the actual summary text and no per-item truncation; the panel items R37–R40 were re-judged for all five judges. Old values (kept in a private backup) were correctness 3.59/3.18 and hallucination flags 19/93; corrected values are 3.72/3.65 and 1/4. Rule metrics were unaffected. The corrected judge code is included in this repository.
- **Probe-level issues found in human review:** P56's reference records only the user's stated intention ("finish then sleep"), while subsequent memory shows the user went to sleep and deferred the task; P58's question has a pronoun error (should ask why *I* wrote the reading module that way, not *you*). Across the 40-item sample, 6 items were flagged by the reviewer (P56 ×3, P58 ×1, P31 ×2 timestamp-unavailable); notes also flagged P16/P05 retrieval-miss judge errors and P47 timestamp ambiguity. We keep the v3 grid frozen and report these transparently rather than silently editing probes. Sensitivity excluding P56 and P58 changes rule `hard_pass` by at most 0.013 and judge correctness by at most 0.064 in any dose cell. Excluding all 21 probes whose question contains an explicit/relative date-time anchor (heuristic regex) preserves the 0→1K jump and plateau in all four lines (rule `hard_pass` 0K 0.023–0.103 → 1K 0.483–0.552; 8K 0.471–0.558), with no inverted-U.
- **Statistical uncertainty and judge-dimension sensitivity:** cluster-bootstrap 95% CIs resampling the 50 probes (B=2,000) confirm the 0→1K jump (hard_pass +0.43 to +0.50 in all four lines, CI lower bounds 0.31–0.38). Within 1K–8K, 4K−2K and 8K−2K hard_pass CIs include zero in all four lines, and 8K−1K CIs include zero in three lines (only Qwen×semantic is slightly positive: +0.060 [0.020, 0.113]); "plateau" is therefore a descriptive summary, not a statistically sharp optimum. Excluding the 21 date-anchored probes, judge correctness still jumps from 3.40–3.43/3.29–3.34 (DeepSeek/Qwen judge) at 0K to 4.71–4.89/4.72–4.85 at 1K and stays in a narrow band through 8K; uncertainty calibration remains stable (DeepSeek judge 4.83–4.97; Qwen judge 4.79–4.93 over 1K–8K). The DeepSeek judge is 0.04–0.09 points more lenient overall, only 0.02–0.03 more on DeepSeek-answered than on Qwen-answered lines; dose trends are the same under either judge alone.
- **Retrieval-miss judge audit:** the answer prompt formats memory items as text only (no timestamps). Across 2,400 nonzero-dose main-grid rows, 132 rows (5.5%) had retrieved memories with no literal `must_include` keyword; 39.4% of those rows were flagged `over_hedge` by at least one judge, versus 11.9% of rows whose retrieved memory contained a literal required keyword. The miss rate falls with dose (1K 11.0%, 2K 7.0%, 4K 4.0%, 8K 0%). These are approximate rule-keyword diagnostics (paraphrases are undercounted) and indicate a judge calibration caveat rather than a failure of the rule-based dose trend.

## Timestamp ablation (2026-12-17)

Follow-up robustness check after the frozen v3 main grid (the main grid is unchanged). Only the memory presentation changes: every memory line is rendered as `- [YYYY-MM-DD] text` (time of day omitted). The date prefix counts toward the 12K total budget and memory dose, lexical bigram matching includes it, semantic item embeddings are recomputed on the prefixed text with the same embedding model, and judges see the same timestamped memory lines as the answerer.

- **Scope:** 50 clean probes × 5 doses × 2 retrievers × 3 seeds with DeepSeek-V4.1-Flash = **1,500 responses** (protocol fixed before generation; dose-0 responses were regenerated even though dose-0 prompts contain no memory).
- **Judges:** DeepSeek and Qwen on all 1,500; GPT-6.3-Astra on all 1,500 plus a text-only baseline on the 21 date-anchored probes (315 responses per retriever); Opus 5.5 / Fable 5.2 on a pre-specified 84-response subset (21 date probes × doses 1K/8K × seed 1 × both retrievers). Same rubric v2 at temperature 0.0.
- **Date-anchored probes (21, matched by the date-anchor heuristic; distinct from the five temporal-category probes), pooled over 1K–8K:**

| Retriever | Format | rule recall | rule hard_pass | DeepSeek judge corr. | Qwen judge corr. | GPT-6.3 judge corr. | over_hedge (DS / Qwen) |
|---|---|---:|---:|---:|---:|---:|---|
| lexical | text-only | 0.702 | 0.512 | 3.99 | 3.85 | 3.79 | 0.306 / 0.179 |
| lexical | timestamped | 0.807 | 0.643 | 4.66 | 4.56 | 4.36 | 0.079 / 0.004 |
| semantic | text-only | 0.702 | 0.508 | 4.04 | 3.89 | 3.82 | 0.290 / 0.226 |
| semantic | timestamped | 0.865 | 0.726 | 4.86 | 4.81 | 4.65 | 0.004 / 0.004 |

- **Date-anchored gains:** pooled 1K–8K `hard_pass` Δ = +0.131 lexical (95% cluster-bootstrap CI [0.032, 0.238]) and +0.218 semantic ([0.075, 0.377]); recall Δ = +0.105 / +0.163; judge-rated correctness Δ = +0.67 to +0.91 (DeepSeek/Qwen; GPT-6.3: +0.57 lexical, +0.83 semantic); `over_hedge` drops sharply for both judges.
- **Non-date control (29 probes, pooled 1K–8K):** essentially unchanged (rule `hard_pass` Δ = −0.006 lexical, +0.011 semantic; judge correctness Δ = −0.023 to +0.034).
- **Dose shape preserved (all 50 probes):** 0→1K jump remains (hard_pass +0.467 lexical [0.327, 0.600]; +0.567 semantic [0.440, 0.693]); 8K−1K hard_pass +0.067 lexical [−0.020, 0.160], +0.007 semantic [−0.053, 0.073]; judge-correctness 8K−1K changes +0.093 to +0.193 (CIs touching/overlapping zero in three of four judge–retriever contrasts); no inverted-U. Dose-0 differences are regeneration noise from identical no-memory prompts (|Δ| ≤ 0.016 on hard_pass; judge-correctness CIs touching zero).
- **Fewer items fit per dose** because the date prefix counts toward the budget (semantic 8K: 163.0 vs 213.2 items; lexical 8K: 116.3 vs 137.7), so the gains are not explained by more retrieved items.
- **Retrieval-miss diagnostic:** miss rates are nearly unchanged (lexical 7.0%→5.5%, semantic 4.0%→4.0%), while `over_hedge` on literal-hit rows drops (lexical 12.4%→2.5%, semantic 12.8%→0.2% under the DeepSeek judge), consistent with the answerer and judges seeing dates rather than with a reranking effect. Excluding P56/P58 leaves 19 date-anchored probes and the gains remain positive with CIs excluding zero (hard_pass Δ = +0.136 lexical [0.044, 0.232], +0.215 semantic [0.070, 0.386]; judge correctness +0.65 to +0.85).
- **Date-probe panel (84 responses per model):** Opus 5.5 / Fable 5.2 mean correctness ranges from 4.33 to 4.81, with `over_hedge` = 0 in seven of eight cells (Opus at lexical 8K: 0.095).
- **Scope caveats:** one answerer (DeepSeek-V4.1-Flash) and the two main-grid retrievers only; control baselines and the Qwen4-max answerer were not re-run with timestamps; single-user snapshot.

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
6. Memory serialization is part of the measurement: adding `[YYYY-MM-DD]` prefixes to memory lines (timestamp ablation) restores date-anchored accuracy and sharply reduces judge `over_hedge` while preserving the 0→1K jump and 1K–8K plateau.

## Limitations

Single user (`n=1`), 50 clean probes (two probes have known question/reference defects; P56/P58), 16-day memory snapshot, fixed recent-conversation window, **memory text in the main grid is provided without timestamps** (which limits date-anchored probes; the follow-up timestamp ablation recovers date-anchored accuracy and reduces over-hedging while preserving the plateau, but covers one answerer and two retrievers only), two retrievers only (lexical + Qwen embedding), two answer models, two LLM judges (one same-family as the DeepSeek answerer, one cross-family; not human ground truth), default thinking-on mode, single companion persona. The v3 human review is judge-assisted (not blind), has a single annotator, covers only the 40-item disagreement-enriched audit sample, and scored correctness/persona only; it nonetheless documents systematic judge failure modes (reference leakage, `over_hedge` on retrieval misses) and probe defects. Control baselines use DeepSeek-V4.1-Flash as the answerer only; bootstrap CIs with 50 probes are wide, so adjacent-dose differences within the plateau should not be over-interpreted. Treat results as a methodological case study and reusable evaluation harness, not universal laws or a new algorithm.
