# 复现合成 demo 与聚合工作流

[English](REPRODUCE.md) | **中文**

本仓库只包含代码、合成示例与聚合结果，不包含真实探针、私有记忆、真实对话或逐条模型回答。下面的步骤用于从合成 demo 端到端跑通流程，并说明聚合结果/图表与代码的对应关系。

## 1. 环境

- Python 3.10+（用 3.11 测试）
- 核心 harness/judge/runner 只用标准库；`numpy` 可选（加速余弦相似度）；只有重画 `scripts/make_figures.py` 时需要 `Pillow`。

```bash
python tests/selftest_public.py
```

## 2. 离线 dry-run（lexical 与 semantic）

```bash
# lexical
python harness.py \
  --probes data/probes.example.jsonl \
  --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl \
  --tier core --doses 0,1024,2048 --seeds 1 \
  --out runs/demo_dryrun.csv

# semantic（使用仓库自带的合成 embedding 缓存）
python harness.py \
  --probes data/probes.example.jsonl \
  --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl \
  --tier core --doses 0,1024,2048 --seeds 1 \
  --retriever semantic --embedding-cache data/embeddings.example.json \
  --out runs/demo_semantic_dryrun.csv
```

Dry-run 不联网。CSV 包含 prompt 预算拆分、检索到的记忆 ID、回答与规则分；公开版代码新增的列有 `memory_mode`、`top_k`、`retriever`、`thinking_tokens`、`thinking_mode`。

## 3. 在合成数据上跑 baseline

```bash
# top-k
python harness.py --memory-mode topk --top-k 2,5,10 --seeds 1 \
  --probes data/probes.example.jsonl --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl --tier core --out runs/topk.csv

# full-context（全部记忆，不设 token 上限）
python harness.py --memory-mode full --seeds 1 \
  --probes data/probes.example.jsonl --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl --tier core --out runs/full.csv

# random 记忆对照
python harness.py --random-memory --doses 1024,2048 --seeds 1 \
  --probes data/probes.example.jsonl --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl --tier core --out runs/random.csv

# summary baseline：先生成全局摘要，再用 --memory-mode summary 跑
export ANTHROPIC_BASE_URL="https://your-anthropic-compatible-endpoint"
export ANTHROPIC_AUTH_TOKEN="your-token"
python make_summary.py --memory data/memory.example.jsonl --out-txt runs/summary.example.txt
python harness.py --memory-mode summary --memory runs/summary.example.jsonl \
  --doses 4096 --seeds 1 \
  --probes data/probes.example.jsonl --recent-file data/recent_turns.example.jsonl \
  --tier core --out runs/summary.csv
```

## 4. 构建自己的语义检索缓存

```bash
export EMBEDDING_BASE_URL="https://your-openai-compatible-endpoint/v1"
export EMBEDDING_API_KEY="your-key"
export EMBEDDING_MODEL="text-embedding-3-small"   # 或 text-embedding-v4、bge-m3 等

python build_embeddings.py \
  --probes data/probes.example.jsonl \
  --memory data/memory.example.jsonl \
  --out data/embeddings.generated.json
```

`data/embeddings.example.json` 只对合成示例文本生成（模型 `text-embedding-v4`）。

## 5. 实时作答与第二模型

```bash
export ANTHROPIC_BASE_URL="https://your-anthropic-compatible-endpoint"
export ANTHROPIC_AUTH_TOKEN="your-token"

python harness.py --live --i-understand-cloud --model your-model \
  --probes data/probes.example.jsonl --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl --tier core \
  --exclude-recent-contaminated --budget 12288 \
  --doses 0,1024,2048,4096,8192 --seeds 1,2,3 --out runs/main.csv

# OpenAI 兼容的第二作答模型
export OPENAI_BASE_URL="https://your-openai-compatible-endpoint/v1"
export OPENAI_API_KEY="your-key"
python openai_compat_runner.py --model your-model \
  --probes data/probes.example.jsonl --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl --tier core \
  --budget 12288 --doses 0,1024,2048,4096,8192 --seeds 1 --out runs/second_model.csv
```

## 6. Judge

```bash
# Anthropic 兼容 judge（环境变量同 harness.py）
python judge.py --input runs/main.csv \
  --probes data/probes.example.jsonl --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl \
  --doses 0,1024,2048,4096,8192 --seeds 1,2,3 \
  --judge-provider anthropic --model your-judge-model --out runs/judge_main.csv

# 跨家族 judge（OpenAI 兼容端点）
python judge.py --input runs/main.csv \
  --probes data/probes.example.jsonl --memory data/memory.example.jsonl \
  --recent-file data/recent_turns.example.jsonl \
  --doses 0,1024,2048,4096,8192 --seeds 1,2,3 \
  --judge-provider openai --model your-judge-model --out runs/judge_main_openai.csv
```

Judge 输出六个 1–5 维度（`memory_fidelity`、`persona_consistency`、`no_contradiction`、`uncertainty_calibration`、`answer_correctness`、`answer_relevance`）、flags、rationale、原始响应与 error 列。

## 7. 聚合结果与图表如何对应代码

- [RESULTS_AGGREGATE.zh-CN.md](RESULTS_AGGREGATE.zh-CN.md) 中的 v3 聚合表来自私有的单用户 50 探针数据，不能公开分发；公开合成样例规模很小，只用于跑通流程，不能复现具体数字。
- 私有实验使用 `harness.py` 生成：4 条主线（DeepSeek/Qwen 作答 × lexical/semantic 检索；50 探针 × 5 档 × 3 seed = 750/线），另加 top-k 每检索器 600、summary 150、full-context 150、random 100；再用 `judge.py` 跑 DeepSeek judge v2 与 Qwen judge。
- `scripts/make_figures.py` 使用脚本内嵌的聚合数字重画公开图表（不依赖私有数据）。安装 Pillow 后运行：

```bash
python scripts/make_figures.py
# 输出 docs/figures/main_dose_response.png、
#      docs/figures/baseline_comparison.png、
#      docs/figures/judge_panel_agreement.png
```

## 8. 评分与隐私注意事项

- 规则指标只是骨架，见 README：改写表达会导致关键词低估，`must_not` 在“引用禁用词作反例”时会误报。
- 真实私有记忆/探针/最近对话、由私有数据生成的 embedding、`runs/` 输出与 API key 都不要进版本控制；`--live` 会把 prompt 发给 provider，只在你确认有权发送的数据上使用。
