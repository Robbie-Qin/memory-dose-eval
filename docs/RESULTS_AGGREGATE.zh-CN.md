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
- **对照 / baseline**：lexical 与 semantic top-k（k = 2/5/10/20，各 600）、全局摘要（150）、full-context = 全部 625 条（约 24.9K memory tokens，150）、random 记忆 2K/8K（100）。所有对照 baseline 均只用 DeepSeek-V4.1-Flash 作答（random 仅 seed 1），未在 Qwen4-max 上复现。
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

![主 dose-response 曲线：规则 hard_pass（DeepSeek/Qwen × lexical/semantic）](figures/main_dose_response.png)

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

![Judge panel 正确性一致性热图](figures/judge_panel_agreement.png)

## 多模型 judge 复核（40 条分歧富集样本）

为了检验 judge 独立性，从 v3 主网格与 baseline 中抽取 40 条**分歧富集**样本（12 条正确性分歧、6 条 persona、4 条不确定性/相关性、10 条负样本校准、4 条 H2 高剂量 flags、4 条 summary 编造）。由 4 个模型家族的 5 个 judge 对全部 40 条评分：DeepSeek judge v2、Qwen4-max judge、GPT-6.3-Astra（effort high）、Claude Opus 5.5 与 Claude Fable 5.2（均为 adaptive thinking、effort high；同属 Anthropic 家族）。

- 在这批刻意挑难的样本上平均 correctness：DeepSeek 3.92、Qwen 3.20、GPT-6.3 2.90、Opus 3.83、Fable 3.65。**不同 judge 的绝对分不可直接比较**（GPT-6.3 明显更严，DeepSeek 更宽），应看同题配对差异；summary baseline 的 R37–R40 使用修正后（真实摘要文本）的 judge 重跑结果。
- 正确性一致性：5 个 judge 完全一致仅 15/40；差值 ≤1 的 19/40；分差 ≥2 的 21/40（平均极差 1.50）。两两 Pearson r 为 0.64–0.84（全量主网格上 r≈0.91–0.92），符合分歧富集抽样的预期。
- 负样本子集（10 条）：5 个 judge 平均 correctness 4.2–5.0，不确定性行为得到一致认可。
- H2 高剂量 flags 子集（4 条）：各 judge 平均 correctness 1.75–2.5，说明被标记的高剂量失败真实存在但数量少；summary 子集修正重评后为 4.75–5.0。

**人工评审（2026-12-15）：** 第一作者对全部 40 条做了 judge 辅助评审：同时看到匿名两位 judge（DeepSeek judge v2 / Qwen4-max judge）的六维分数与理由、问题、参考、回答、完整检索记忆与最近对话；评审给出分歧裁决、人工 correctness（1–5）、人工 persona（1–5）、备注与题目问题标记。人工 correctness 与 5 个 judge 的 r=0.63–0.78（5-judge median r=0.75，MAE 0.57，within-1 90%）；persona r=0.42–0.75（median r=0.70，MAE 0.30，within-1 100%）。裁决分布：A 更合理 9、B 更合理 11、两者都合理 14、两者都有问题 6、不好判断 0。人工评审也暴露了具体 judge 失效模式（参考要点泄漏进检索记忆、检索未命中时误标 `over_hedge`/`negation_echo`、记忆块无时间戳）以及两条问题探针，详见“修正与敏感性分析”。

**注意：** 人工评审只覆盖 40 条分歧富集样本（单标注者、judge 辅助、只评 correctness/persona），不代表全网格；LLM judge panel 仍不是人类 ground truth，Opus 与 Fable 同属 Anthropic；该样本也不是总体无偏准确率。主结论仍以规则分 + 全量网格上各 judge 的趋势一致为准。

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

![各条件规则 hard_pass：剂量、top-k、full-context、summary、random、无记忆](figures/baseline_comparison.png)

### Summary / full-context / random

| 条件 | 平均记忆 token | 规则 recall | 规则 hard_pass | DeepSeek judge corr | DeepSeek judge mem_fid | Qwen judge corr | Qwen judge mem_fid |
|---|---:|---:|---:|---:|---:|---:|---:|
| summary（n=150） | 2,264 | 0.402 | 0.233 | 3.72 | 3.74 | 3.65 | 3.75 |
| full-context（n=150） | 24,871 | 0.704 | 0.507 | **4.66** | 4.62 | **4.53** | 4.39 |
| random 2K（n=50） | 2,212 | 0.252 | 0.120 | 3.30 | 3.32 | 3.26 | 3.56 |
| random 8K（n=50） | 8,876 | 0.448 | 0.300 | 3.62 | 3.58 | 3.50 | 3.46 |

- **全局摘要很差**：规则 recall/hard_pass 明显低于检索原文，judge correctness 降到 3.72（DeepSeek）/ 3.65（Qwen），远低于检索平台期约 4.4–4.5；`over_hedge` flags 较多（58 / 18），并有少量 `hallucination` flags（1 / 4）。（summary baseline 的 judge 已用真实摘要文本重跑修正，见“修正与敏感性分析”。）
- **full-context** 与 8K 平台持平，没有系统副作用（hallucination 未升高；correctness 与 8K 相当或略高）；相比 4K–8K 没有实质收益，却多花约 3 倍记忆 token。
- **random memory** 在 2K 接近 0K；8K random 因偶然命中略升，但仍远低于 targeted —— 效果主要来自检索到的相关内容，而不是 token 数本身。

## 修正与敏感性分析（2026-12-15）

- **summary baseline judge bug（已修）：** 早期 summary judge 运行时用普通记忆文件解析 `M-SUMMARY-V1`，导致 judge 实际没看到检索记忆；且 judge 代码把单条记忆截断到 500 字符（摘要实际 2,255 字符）。已用真实摘要文本、不截断单条记忆，重跑全部 150 条 summary 的 DeepSeek/Qwen judge，并重评 5-judge 面板 R37–R40。旧值（私有备份）：correctness 3.59/3.18、hallucination flags 19/93；修正后：3.72/3.65、1/4。规则分不受影响；修正后的 judge 代码已进公开仓库。
- **人工评审发现的问题探针：** P56 参考要点只记了用户口头意愿（“审完再睡”），而后续记忆显示用户实际去睡了、任务拖到次日；P58 题干人称错（应问“我为什么把读书模块写成每次只喂你一段”，写成了“你”）。40 条样本中评审共标记 6 条（P56 ×3、P58 ×1、P31 ×2 无时间戳）；备注还指出 P16/P05 检索未命中误判、P47 时间戳缺失。v3 网格保持冻结，不静默改探针。剔除 P56/P58 的敏感性分析：任一剂量格 `hard_pass` 最大变化 0.013，judge correctness 最大变化 0.064。剔除题面含明确/相对日期时间锚的 21 条探针（正则启发式）后，四条线仍保持 0→1K 跳升与平台（规则 `hard_pass` 0K 0.023–0.103 → 1K 0.483–0.552；8K 0.471–0.558），无倒 U。
- **统计不确定性与 judge 维度敏感性：** 按 50 条探针做 cluster bootstrap（B=2,000）的 95% CI 确认 0→1K 跳升（四条线 hard_pass +0.43 到 +0.50，CI 下界 0.31–0.38）。1K–8K 内，四条线的 4K−2K、8K−2K hard_pass CI 均含 0；8K−1K 三条线 CI 含 0（仅 Qwen×semantic 略正：+0.060 [0.020, 0.113]）；因此“平台”是描述性概括，不是统计上锐利的最优点。剔除 21 条日期锚定探针后，judge correctness 仍从 0K 的 3.40–3.43/3.29–3.34（DeepSeek/Qwen judge）跳到 1K 的 4.71–4.89/4.72–4.85，并在 8K 前保持窄带；uncertainty calibration 稳定（1K–8K 内 DeepSeek judge 4.83–4.97，Qwen judge 4.79–4.93）。DeepSeek judge 总体更宽 0.04–0.09 分，在 DeepSeek 作答线只比 Qwen 作答线多宽 0.02–0.03 分；单用任一 judge 的剂量趋势一致。
- **检索未命中与 judge 审计：** 回答 prompt 的记忆块只含文本、不含时间戳。主网格非零剂量 2,400 行中，132 行（5.5%）检索记忆里不含任何字面 `must_include` 关键词；这些行有 39.4% 被至少一个 judge 标 `over_hedge`，而检索命中行的比例为 11.9%。未命中率随剂量下降（1K 11.0%、2K 7.0%、4K 4.0%、8K 0%）。这是近似的规则关键词诊断（同义改写会低估），提示 judge 校准 caveat，而非规则剂量趋势失效。

## 时间戳消融（2026-12-17）

在已冻结的 v3 主网格之后追加的稳健性对照（主网格不变）。只改记忆呈现格式：每条记忆渲染为 `- [YYYY-MM-DD] text`（省略时分）。日期前缀计入 12K 总预算与记忆剂量，词法 bigram 匹配包含前缀，语义检索用同一 embedding 模型在带前缀文本上重算向量，judge 看到的记忆行与作答模型一致。

- **范围：** 50 条 clean 探针 × 5 档剂量 × 2 种检索器 × 3 seed，作答模型 DeepSeek-V4.1-Flash，共 **1,500 条回答**（协议在生成前固定；dose 0 虽提示词相同也重跑了一遍）。
- **Judge：** DeepSeek 与 Qwen 评全部 1,500 条；GPT-6.3-Astra 评全部 1,500 条，并补评主网格 21 条日期锚定探针的纯文本基线（每检索器 315 条）；Opus 5.5 / Fable 5.2 只评预先指定的 84 条子集（21 条日期题 × 1K/8K × seed 1 × 两检索器）。统一 rubric v2、temperature 0.0。
- **日期锚定探针（21 条，按日期锚定正则匹配；跨类别，不同于 5 条 temporal 类别探针），1K–8K 合并：**

| 检索器 | 格式 | 规则 recall | 规则 hard_pass | DeepSeek judge corr. | Qwen judge corr. | GPT-6.3 judge corr. | over_hedge（DS / Qwen） |
|---|---|---:|---:|---:|---:|---:|---|
| lexical | 纯文本 | 0.702 | 0.512 | 3.99 | 3.85 | 3.79 | 0.306 / 0.179 |
| lexical | 带时间戳 | 0.807 | 0.643 | 4.66 | 4.56 | 4.36 | 0.079 / 0.004 |
| semantic | 纯文本 | 0.702 | 0.508 | 4.04 | 3.89 | 3.82 | 0.290 / 0.226 |
| semantic | 带时间戳 | 0.865 | 0.726 | 4.86 | 4.81 | 4.65 | 0.004 / 0.004 |

- **日期题收益：** 1K–8K 合并 `hard_pass` Δ = +0.131 lexical（按探针 cluster bootstrap 95% CI [0.032, 0.238]）、+0.218 semantic（[0.075, 0.377]）；recall Δ = +0.105 / +0.163；judge correctness Δ = +0.67 至 +0.91（DeepSeek/Qwen；GPT-6.3：lexical +0.57、semantic +0.83）；两个 judge 的 `over_hedge` 都大幅下降。
- **非日期对照（29 条，1K–8K 合并）：** 基本不变（规则 `hard_pass` Δ = −0.006 lexical、+0.011 semantic；judge correctness Δ = −0.023 至 +0.034）。
- **剂量形状保持（全 50 条）：** 0→1K 跳升仍在（hard_pass +0.467 lexical [0.327, 0.600]；+0.567 semantic [0.440, 0.693]）；8K−1K hard_pass +0.067 lexical [−0.020, 0.160]、+0.007 semantic [−0.053, 0.073]；judge correctness 8K−1K 变化 +0.093 至 +0.193（四个 judge–检索器组合中三个 CI 触及或跨零）；仍无倒 U。dose 0 提示词同为无记忆，差异来自重跑采样噪声（hard_pass |Δ| ≤ 0.016；judge correctness CI 触及零）。
- **同剂量装下的条目更少：** 日期前缀计入预算（semantic 8K：163.0 vs 213.2 条；lexical 8K：116.3 vs 137.7 条），收益不能归因于多塞了记忆。
- **检索未命中诊断：** miss 率几乎不变（lexical 7.0%→5.5%，semantic 4.0%→4.0%），而字面命中行的 `over_hedge` 下降（DeepSeek judge：lexical 12.4%→2.5%，semantic 12.8%→0.2%），说明收益来自作答模型和 judge 看到日期，而非重排效应。剔除 P56/P58 后剩 19 条日期题，收益仍为正且 CI 不含零（hard_pass Δ = +0.136 lexical [0.044, 0.232]、+0.215 semantic [0.070, 0.386]；judge correctness +0.65 至 +0.85）。
- **日期题 panel（每模型 84 条）：** Opus 5.5 / Fable 5.2 的 correctness 均值 4.33–4.81，8 格中 7 格 `over_hedge` = 0（仅 Opus lexical 8K 为 0.095）。
- **范围 caveat：** 只覆盖一个作答模型（DeepSeek-V4.1-Flash）和主网格两种检索器；对照 baseline 与 Qwen4-max 作答线没有用时间戳重跑；仍是单用户快照。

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
6. 记忆序列化本身也是测量的一部分：时间戳消融（记忆行加 `[YYYY-MM-DD]` 前缀）恢复了日期锚定题的正确率并大幅降低 judge `over_hedge`，同时保持 0→1K 跳升和 1K–8K 平台。

## 局限

单用户（`n=1`）、50 条 clean 探针（其中 P56/P58 有已知题干/参考问题）、16 天记忆快照、固定最近对话窗口、**主网格记忆文本不含时间戳**（限制日期锚定题；后续时间戳消融显示加上日期前缀可恢复日期题准确率、降低 over_hedge 且保持平台形状，但只覆盖一个作答模型和两种检索器）、仅两种检索器（lexical + Qwen embedding）、两个作答模型、两个 LLM judge（一个与 DeepSeek 作答同源，一个跨家族，均非人类 ground truth）、默认思考开模式、单一陪伴人格。v2 的 25 条校准集上 judge 与人工对齐 25/25；v3 人工评审为 40 条分歧富集样本的 judge 辅助评审（单标注者、非盲、只评 correctness/persona），不能替代全量人工 ground truth，但记录了 judge 失效模式（参考泄漏、检索未命中误标 over_hedge）与问题探针。此外，对照 baseline 仅用 DeepSeek-V4.1-Flash 作答；50 条探针下 bootstrap CI 较宽，平台期内相邻剂量差异不宜过度解读。请把结果当作方法学个案与可复用评估 harness，而非普适规律或新算法。
