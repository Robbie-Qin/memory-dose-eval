# memory-dose-eval

[English](README.md) | **中文**

> 作者：Robbie Qin（[@Robbie-Qin](https://github.com/Robbie-Qin)）
>
> 一个用于评测长期陪伴体“**固定上下文预算下的记忆检索剂量与人格一致性**”的小型、可复现评估工具。

**一句话结论：** 记忆检索收益从 0 到约 1K tokens 大幅跳升，约 1K–2K 后进入平台；继续加到 8K 或 full-context（约 25K tokens）没有稳定收益，也没有系统性伤害；检索相关性比 token 数量更重要。

**状态：** 工作草稿；v3 扩集评估已完成（2026-12-15）。本仓库只包含代码、合成示例数据和聚合结果，不包含任何真实用户探针、记忆、对话或模型回答。见 [PRIVACY.zh-CN.md](PRIVACY.zh-CN.md)（[English](PRIVACY.md)）。

## 这是什么

长期陪伴体（以及带记忆的聊天机器人）都会遇到一个实际问题：给定固定的上下文预算，**每一轮应该检索并注入多少长期记忆？** token 更多不一定回复更好，无关记忆还可能分散注意力或损害人格一致性。

本 harness 在保持总 prompt 预算固定的前提下，隔离**检索剂量**（以及检索器本身）的影响：

- **剂量条件：** 记忆 token 目标 `0 / 1024 / 2048 / 4096 / 8192`（默认总 prompt 预算 12K tokens）
- **检索器：**
  - `lexical`：字符 bigram 重叠 × 2 + importance + emotion 加成（零依赖基线）
  - `semantic`：用缓存的 embedding 计算余弦相似度（任意 OpenAI 兼容 `/embeddings` 端点）
- **对照 / baseline：**
  - `--random-memory`：相同 token 预算下的随机记忆
  - `--memory-mode topk --top-k 2,5,10,20`：固定 top-k 条记忆
  - `--memory-mode summary`：全局压缩摘要记忆
  - `--memory-mode full`：全部记忆（full-context）
  - `--memory-format timestamped`：每条记忆渲染为 `[YYYY-MM-DD] 正文`（前缀计入 token 预算与词法匹配；语义检索需用 `build_embeddings.py --memory-format timestamped` 重算 embedding）
- **探针：** 事实回忆、偏好、事件、时间更新、关系/价值观，以及负样本（从未提过的事；助手应表示不知道）。
- **评分：** 规则骨架（`recall_ratio`、`hard_pass`、`must_not_hits`、`uncertain_pass`）+ LLM judge rubric（`judge.py`，六个 1–5 维度，不设 overall 总分）。

## 快速开始（离线 dry-run，不联网）

```bash
python harness.py \
  --probes data/probes.example.jsonl \
  --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl \
  --tier core --doses 0,1024,2048 --seeds 1 \
  --out runs/demo_dryrun.csv
```

Dry-run 只构建 prompt 并写出 CSV，不调用任何模型。`runs/` 已被 git 忽略。

## 实时作答（Live）

作答模型使用 Anthropic 兼容 `/v1/messages` 端点，通过环境变量配置：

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

Live 模式会把 prompt（人设 + 检索到的记忆 + 最近对话 + 问题）发给 provider。只有在你确认有权发送这些数据时才使用 `--live`。

### 语义检索

用任意 OpenAI 兼容 `/embeddings` 端点构建并缓存 embedding：

```bash
export OPENAI_BASE_URL="https://your-openai-compatible-endpoint/v1"
export OPENAI_API_KEY="your-key"
export EMBEDDING_MODEL="text-embedding-3-small"   # 或 text-embedding-v4、bge-m3 等

python build_embeddings.py \
  --probes data/probes.example.jsonl \
  --memory data/memory.example.jsonl \
  --out data/embeddings.generated.json

python harness.py --retriever semantic --embedding-cache data/embeddings.generated.json \
  --probes data/probes.example.jsonl --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl --tier core \
  --doses 0,1024,2048 --seeds 1 --out runs/semantic_dryrun.csv
```

`data/embeddings.example.json` 是只对合成 demo 数据构建的小缓存（模型：`text-embedding-v4`）。用于自己的记忆/探针时请重新生成。

### 第二作答模型（OpenAI 兼容）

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

`judge.py` 根据探针参考答案用六维 rubric 给回答打分（`memory_fidelity`、`persona_consistency`、`no_contradiction`、`uncertainty_calibration`、`answer_correctness`、`answer_relevance`；**不设 overall 总分**）。支持：

- `--judge-provider anthropic`（默认；环境变量同 `harness.py`）
- `--judge-provider openai`（读取 `OPENAI_BASE_URL` / `OPENAI_API_KEY`；适合独立跨家族 judge）

```bash
python judge.py \
  --input runs/main.csv \
  --probes data/probes.example.jsonl --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl \
  --doses 0,1024,2048 --seeds 1 \
  --judge-provider anthropic --model your-judge-model \
  --out runs/judge_main.csv
```

仓库不附带合成 demo 的回答文件；请先用 dry-run 或 live 生成。

## 核心图表

**剂量响应曲线（规则 hard_pass；每个点 50 条 clean 探针 × 3 seed）**

![主 dose-response 曲线：DeepSeek 与 Qwen 的 lexical/semantic 检索](docs/figures/main_dose_response.png)

**什么有用、什么没用（规则 hard_pass）**

![各条件规则 hard_pass：剂量、top-k、full-context、summary、random、无记忆](docs/figures/baseline_comparison.png)

**Judge panel 正确性一致性（40 条分歧富集样本）**

![DeepSeek、Qwen、GPT-6.3、Opus 5.5、Fable 5.2 五个 judge 两两 Pearson r 热图](docs/figures/judge_panel_agreement.png)

图表仅由聚合数字生成：`python scripts/make_figures.py`。

**复现 / 扩展：** 见 [docs/REPRODUCE.zh-CN.md](docs/REPRODUCE.zh-CN.md)（[English](docs/REPRODUCE.md)）。

## 仓库结构

```
harness.py                 固定预算检索剂量 / top-k / full / summary harness + dry-run provider
judge.py                   LLM judge（六维 rubric、flags、rationale）
build_embeddings.py        缓存记忆与探针问题的 embedding
openai_compat_runner.py    OpenAI 兼容第二作答模型 runner
make_summary.py            从记忆快照构建全局摘要 baseline
data/
  probes.example.jsonl     合成探针（公开，非真实用户数据）
  memory.example.jsonl     合成记忆条目（公开）
  recent_turns.example.jsonl 合成最近对话窗口
  embeddings.example.json  仅针对合成 demo 的 embedding 缓存
examples/
  demo_dryrun.csv          离线 dry-run 示例输出
docs/
  RESULTS_AGGREGATE.md     聚合结果（英文，无隐私文本）
  RESULTS_AGGREGATE.zh-CN.md 聚合结果（中文）
  REPRODUCE.md             复现说明（英文）
  REPRODUCE.zh-CN.md       复现说明（中文）
  figures/                 聚合 PNG 图表（无私有数据）
scripts/
  make_figures.py          由聚合数字重画 docs/figures（需要 Pillow）
tests/
  selftest_public.py       离线 smoke test
```

## 数据格式

**探针**（`data/probes.example.jsonl`）：

```json
{"id":"E01","category":"profile","tier":"core","question":"...","reference":"...",
 "must_include":["..."],"must_not":[],"expect_uncertain":false,
 "source":"synthetic","temporal_distance_days":0,"difficulty":"easy",
 "privacy":"public","verified":true}
```

**记忆条目**（`data/memory.example.jsonl`）：

```json
{"id":"M01","text":"...","kind":"semantic","timestamp":"2026-12-01",
 "importance":0.7,"emotion":"neutral","tags":["饮食"]}
```

**最近对话**（`data/recent_turns.example.jsonl`）：每行一个 JSON 对象，含 `role`（`user`/`assistant`）、`text`，可选 `timestamp`。

## 评分注意事项

- 规则指标只是**骨架**，不是 ground truth：`must_include` 字面匹配会低估同义改写/表达变化（如“没翻到 / 没印象 / 真没有” vs “不知道 / 没说过”）；`must_not` 也可能被“引用禁用词作反例”的回答误触发（如“我不会编一个柯基出来”）。规则分应与 judge/人工评估一起报告，实验中途不要改评分。
- Judge 分数来自 LLM，不是人类 ground truth；下结论前建议做跨家族 judge 对照 + 分歧样本人工抽检。
- Token 数是简单估计（字符数 × chars_per_token，中文默认 1.0）；如需精确请另记 provider usage。

## 当前聚合发现（单用户纵向个案）

见 [docs/RESULTS_AGGREGATE.zh-CN.md](docs/RESULTS_AGGREGATE.zh-CN.md)（[English](docs/RESULTS_AGGREGATE.md)）。v3 扩集评估（50 clean 探针 × 5 档 × 3 seed × 2 个作答模型 × 2 种检索器，含 baseline 与两个 LLM judge；2026-12-15；作答模型 DeepSeek-V4.1-Flash (1214) 与 Qwen4-max）：

- 四条模型 × 检索器主线都是 0→1K 大幅跳升、**约 1K–2K 后平台**；未观察到倒 U。
- **8K → full-context**（约 25K 记忆 token，全部 625 条）**没有稳定收益，也没有系统性伤害**；全局摘要压缩明显更差（judge correctness 3.65–3.72 vs ~4.4–4.5；summary baseline 的 judge 已用真实摘要文本重跑修正）；随机记忆接近 0K（correctness 3.26–3.62）。
- **语义检索更省 token 且会移动峰值**：semantic top-k=10 用 463 tokens 达到 hard 0.493 / judge correctness 4.49；DeepSeek 上 semantic 2K hard 0.553 等于 lexical 8K 的 0.553；峰位随模型变化（Qwen semantic 8K 略最高）。
- 记忆注入**提升人格一致性**并减少过度回避；负样本不确定性校准在剂量间保持稳定。
- 跨家族 judge 一致性：correctness r ≈ 0.91–0.92、memory fidelity r ≈ 0.79–0.85；persona / relevance / uncertainty 中等（r ≈ 0.51–0.73）。
- **时间戳消融**（2026-12-17；21 条日期锚定探针，1,500 条回答，DeepSeek-V4.1-Flash × 2 检索器）：记忆行加 `[YYYY-MM-DD]` 前缀后，日期题 `hard_pass` 提升 +0.131（lexical）/ +0.218（semantic），judge correctness 提升 +0.57 至 +0.91，`over_hedge` 大幅下降，29 条非日期题基本不变，0→1K 跳升与 1K–8K 平台保持。详见 [docs/RESULTS_AGGREGATE.zh-CN.md](docs/RESULTS_AGGREGATE.zh-CN.md)。
- **40 条分歧富集样本的人工评审**（judge 辅助、单标注者）：人工 correctness 与 5 个 judge 的 r=0.63–0.78（五个 judge 间中位数 r=0.72；相对五-judge 中位数分数的 r=0.75，MAE 0.57，within-1 90%）；persona r=0.42–0.75。评审暴露了 judge 失效模式（参考要点泄漏、检索未命中误标 `over_hedge`、记忆块无时间戳）和两条问题探针（P56、P58）；剔除后规则 `hard_pass` 变化 ≤0.013，所有定性结论不变。修正与敏感性细节见 [docs/RESULTS_AGGREGATE.zh-CN.md](docs/RESULTS_AGGREGATE.zh-CN.md)。

## 局限

单用户（`n=1`）、小规模探针集（两条探针有已知题干/参考问题）、固定最近对话窗口、仅 16 天记忆快照、主网格记忆文本**不含时间戳**（后续时间戳消融显示加日期前缀可恢复日期题准确率、降低 over-hedge 并保持平台，但只覆盖一个作答模型）、只有 lexical/semantic 两种检索器、LLM judge（原始 judge 与作答同源，当前第二 judge 为跨家族；人工评审为 judge 辅助且仅覆盖 40 条样本）、单一陪伴人格。请把结果当作方法学个案与可复用评估 harness，而不是普适规律或新算法。

## 许可与隐私

- 代码：MIT（见 [LICENSE](LICENSE)）。
- 数据：仅合成样例；见 [PRIVACY.zh-CN.md](PRIVACY.zh-CN.md)（[English](PRIVACY.md)）。不要提交真实私有记忆/探针文件、由其生成的 embedding 或 API key。
