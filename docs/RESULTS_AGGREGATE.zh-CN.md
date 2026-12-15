# 聚合结果 — v3 扩集评估（2026-12-15）

[English](RESULTS_AGGREGATE.md) | **中文**

> 单用户纵向个案；仅聚合指标。本仓库不包含真实探针、记忆、对话或单条回答。所有结论都**取决于所测试的检索器、模型、提示和探针集**，不是普适规律。

## 实验设置

- **探针**：50 条 clean 探针（profile 10、relationship 9、event 9、preference 7、negative 6、temporal 5、values 4），均对照记忆快照核对。
- **记忆快照**：625 条（16 天窗口）。
- **主网格**：50 探针 × 5 档记忆 token 目标（0 / 1024 / 2048 / 4096 / 8192，总 prompt 预算 12K）× 3 seed = **每条模型×检索器主线 750 条回答**（4 条线共 3000 条）。
- **作答模型**：DeepSeek-V4.1-Flash（1214，2026-12-15；1M 上下文）与 Qwen4-max；两者均为默认思考开模式、temperature 0.7。
- **检索器**：`lexical`（字符 bigram 重叠 ×2 + importance + emotion）与 `semantic`（Qwen `text-embedding-v4`，1024 维余弦）。
- **Judge**：DeepSeek judge v2（与 DeepSeek 作答同家族）与独立跨家族 Qwen4-max judge，使用同一六维 rubric（不设 overall 总分）；temperature 0.0、max_tokens 800。
- **对照 / baseline**：lexical 与 semantic top-k（k = 2/5/10/20，各 600）、全局摘要（150）、full-context = 全部 625 条（约 24.9K memory tokens，150）、random 记忆 2K/8K（100）。
- **数据质量**：所有生成与 judge 文件完整（网络错误补跑后 0 error / 0 缺失 / 0 截断）。

## 主 dose-response 曲线（规则分）

| 模型 × 检索器 | 指标 | 0 | 1K | 2K | 4K | 8K |
|---|---|---:|---:|---:|---:|---:|
| DeepSeek × lexical | recall | 0.191 | 0.721 | 0.703 | 0.677 | 0.728 |
| DeepSeek × lexical | hard_pass | 0.053 | 0.500 | 0.527 | 0.507 | 0.553 |
| DeepSeek × semantic | recall | 0.192 | 0.711 | 0.742 | 0.717 | 0.697 |
| DeepSeek × semantic | hard_pass | 0.060 | 0.493 | 0.553 | 0.520 | 0.527 |
| Qwen4-max × lexical | recall | 0.163 | 0.724 | 0.699 | 0.699 | 0.716 |
| Qwen4-max × lexical | hard_pass | 0.020 | 0.520 | 0.520 | 0.500 | 0.513 |
| Qwen4-max × semantic | recall | 0.182 | 0.714 | 0.731 | 0.720 | 0.752 |
| Qwen4-max × semantic | hard_pass | 0.013 | 0.500 | 0.540 | 0.520 | 0.560 |

- 四条线都是 **0→1K 大幅跳升，之后进入平台**；0–8K 没有倒 U。
- DeepSeek × semantic 在 2K 达峰（hard 0.553、recall 0.742），4K/8K 略回；与同版本 DeepSeek × lexical 配对：2K recall +0.039 / hard +0.027，4K +0.040 / +0.013，8K **−0.031 / −0.027**（semantic 2K hard 等于 lexical 8K hard）。
- Qwen × semantic 反而 8K 最高（hard 0.560）；最优剂量随模型/检索器变化。
- 规则 `uncertain_pass` 会低估负样本的口语化表达，`must_not` 也会被“引用禁用词作反例”触发；负样本的主要依据是 judge 的 calibration 分。

## Judge 分数（v3 主网格）

correctness（1–5），括号内为 persona 0 → 8K：

| 主线 | Judge | correctness 0 | 1K | 2K | 4K | 8K | persona 0 → 8K |
|---|---|---:|---:|---:|---:|---:|---|
| DS × lexical | DeepSeek | 3.27 | 4.43 | 4.47 | 4.39 | 4.55 | 4.47 → 4.75 |
| DS × lexical | Qwen | 3.15 | 4.39 | 4.42 | 4.29 | 4.50 | 4.06 → 4.45 |
| DS × semantic | DeepSeek | 3.27 | 4.51 | 4.58 | 4.48 | 4.55 | 4.49 → 4.71 |
| DS × semantic | Qwen | 3.16 | 4.43 | 4.51 | 4.42 | 4.45 | 4.09 → 4.49 |
| Qwen × lexical | DeepSeek | 3.30 | 4.46 | 4.47 | 4.52 | 4.67 | 4.75 → 4.90 |
| Qwen × lexical | Qwen | 3.19 | 4.43 | 4.47 | 4.52 | 4.59 | 4.44 → 4.79 |
| Qwen × semantic | DeepSeek | 3.27 | 4.62 | 4.62 | 4.68 | 4.67 | 4.80 → 4.87 |
| Qwen × semantic | Qwen | 3.14 | 4.59 | 4.54 | 4.68 | 4.63 | 4.40 → 4.79 |

- 两个 judge、四条线一致：**0→1K 跳升、1K–8K 平台**；8K 与 1K/2K 差异约 0.1 分。
- 记忆注入提升 persona 一致性；Qwen judge 的 persona 分数更严，但趋势一致。
- 负样本 judge uncertainty 在剂量间保持高位（DeepSeek judge 约 4.5–4.9；Qwen judge 约 4.5–4.7）。

### Judge 一致性（主网格，每条线 750 对齐行）

| 主线 | memory_fid r / MAE | persona r / MAE | correctness r / MAE | relevance r / MAE | uncertainty r / MAE |
|---|---:|---:|---:|---:|---:|
| DS × lexical | 0.85 / 0.23 | 0.63 / 0.32 | **0.92 / 0.16** | 0.69 / 0.18 | 0.67 / 0.29 |
| DS × semantic | 0.83 / 0.27 | 0.61 / 0.31 | **0.92 / 0.16** | 0.69 / 0.18 | 0.73 / 0.28 |
| Qwen × lexical | 0.82 / 0.21 | 0.59 / 0.19 | **0.92 / 0.13** | 0.58 / 0.22 | 0.54 / 0.23 |
| Qwen × semantic | 0.79 / 0.21 | 0.51 / 0.21 | **0.91 / 0.16** | 0.58 / 0.23 | 0.58 / 0.21 |

两个 judge 在 correctness 上高度一致；persona / relevance / uncertainty 中等，是后续人工抽检重点。

## Baseline

### Top-k

| 检索器 | k | 平均记忆 token | 规则 recall | 规则 hard_pass | DeepSeek judge correctness | Qwen judge correctness |
|---|---:|---:|---:|---:|---:|---:|
| lexical | 2 | 195 | 0.607 | 0.407 | 4.21 | 4.13 |
| lexical | 5 | 426 | 0.629 | 0.433 | 4.27 | 4.20 |
| lexical | 10 | 856 | 0.681 | 0.467 | 4.37 | 4.28 |
| lexical | 20 | 1,621 | 0.699 | 0.500 | 4.42 | 4.36 |
| semantic | 2 | 122 | 0.609 | 0.407 | 4.25 | 4.17 |
| semantic | 5 | 243 | 0.678 | 0.500 | 4.32 | 4.22 |
| semantic | 10 | 463 | 0.707 | 0.493 | 4.49 | 4.46 |
| semantic | 20 | 879 | 0.743 | 0.527 | 4.51 | 4.38 |

semantic top-k 用少得多的 token 达到相近/更高分数（k=10 用 463 tokens，hard 0.493、DeepSeek judge 4.49；k=20 用 879 tokens，hard 0.527 / 4.51），lexical k=20 需 1,621 tokens（hard 0.500 / 4.42）。但在相同 token 下，按预算自适应的 dose 检索仍略优于固定 k（semantic dose 2K hard 0.553 vs top-k 20 hard 0.527）。

### Summary / full-context / random

| 条件 | 平均记忆 token | 规则 recall | 规则 hard_pass | DeepSeek judge corr | DeepSeek judge mem_fid | Qwen judge corr | Qwen judge mem_fid |
|---|---:|---:|---:|---:|---:|---:|---:|
| summary（n=150） | 2,264 | 0.402 | 0.233 | 3.59 | 4.06 | 3.18 | 3.20 |
| full-context（n=150） | 24,871 | 0.704 | 0.507 | **4.66** | 4.62 | **4.53** | 4.39 |
| random 2K（n=50） | 2,212 | 0.252 | 0.120 | 3.30 | 3.32 | 3.26 | 3.56 |
| random 8K（n=50） | 8,876 | 0.448 | 0.300 | 3.62 | 3.58 | 3.50 | 3.46 |

- **全局摘要很差**：两个 judge 都报大量细节丢失/编造（DeepSeek judge `hallucination` 19，Qwen judge `hallucination` 93；Qwen judge correctness 3.18）。
- **full-context** 与 8K 平台持平，没有系统副作用（hallucination 未升高；correctness 与 8K 相当或略高）；相比 4K–8K 没有实质收益，却多花约 3 倍记忆 token。
- **random memory** 在 2K 接近 0K；8K random 因偶然命中略升，但仍远低于 targeted —— 效果主要来自检索到的相关内容，而不是 token 数本身。

## H2（高剂量副作用）

综合两个 judge、四条主线 8K、full-context（约 25K memory tokens）以及早期 25 探针 8K→32K 子集：

- **没有系统性的高剂量伤害**：full-context 的 correctness 与 8K 相当或略高；hallucination/misapplied/overconfident 等 flags 低且不随剂量单调上升；没有倒 U。
- **局部例外**：Qwen judge 对 DeepSeek × semantic 在 1K–8K 报更多 `misapplied_memory`（每 150 条 8–14 次 vs lexical 1–4 次），个别条件下 4K/8K 的 `semantic_inversion` 略高；属于个别探针的局部失败（如关系方向题），不是剂量单调的稀释效应。

## 主要解读

1. 检索从 0 到约 1K tokens 有大幅提升，约 1K–2K 后进入平台；本数据中未发现倒 U。
2. 超过 8K 到 full-context（约 25K tokens）没有稳定收益，也没有系统性伤害。
3. 相关内容比原始 token 数更重要（随机对照）；全局摘要压缩明显差于检索原始记忆。
4. 语义检索更省 token，并会移动平台/峰值位置；最优剂量取决于模型与检索器。
5. 记忆注入提升人格一致性、减少过度回避；负样本不确定性校准保持稳定。

## 局限

单用户（`n=1`）、50 条 clean 探针、16 天记忆快照、固定最近对话窗口、仅两种检索器（lexical + Qwen embedding）、两个作答模型、两个 LLM judge（一个与 DeepSeek 作答同源，一个跨家族，均非人类 ground truth）、默认思考开模式、单一陪伴人格。v2 的 25 条校准集上 judge 与人工对齐 25/25；v3 的分歧样本人工抽检尚未纳入。请把结果当作方法学个案与可复用评估 harness，而非普适规律或新算法。
