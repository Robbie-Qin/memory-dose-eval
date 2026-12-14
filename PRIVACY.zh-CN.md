# 隐私与数据边界

[English](PRIVACY.md) | **中文**

本公开仓库只包含**代码、合成示例数据和聚合数字**，不包含真实探针、真实记忆、真实对话、私有 embedding、模型回答或 API key。

## 仓库包含什么

- `harness.py`、`judge.py`、`build_embeddings.py`、`openai_compat_runner.py`、`make_summary.py`、`tests/`
- `data/*.example.jsonl`：**合成**样例数据（虚构用户“小林”/“测试用户”），与任何真实个人无关
- `data/embeddings.example.json`：只针对合成示例数据计算的 embedding 缓存
- `examples/demo_dryrun.csv`：合成数据的离线 dry-run 输出
- `docs/RESULTS_AGGREGATE.md` / `RESULTS_AGGREGATE.zh-CN.md`：仅聚合指标与定性发现，无原始用户文本

## 什么会离开你的机器

- Dry-run 模式（`harness.py` 不带 `--live`）不会调用任何模型或网络端点。
- `--live` 会把完整 prompt（系统人设 + 检索到的记忆 + 最近对话 + 探针问题）发给配置的作答模型 provider。
- `build_embeddings.py` 会把记忆文本和探针问题发给配置的 embedding 端点。
- `judge.py` 会把探针问题/参考、回答、检索到的记忆文本和最近对话发给配置的 judge provider。

请只在确认有权发送数据给相应 provider 时使用 live 模式。

## 处理自己的私有数据时

- 不要把真实记忆/探针/最近对话文件、由它们生成的 embedding、`runs/` 提交进 git（见 `.gitignore`）。
- Key 放在环境变量或未追踪的密钥文件中，永远不要进仓库。
- 公开 demo/test 只用合成或脱敏数据。
- 报告/论文中的聚合数字不应能反推出私有事实；任何定性例子都应改写，并说明研究是单用户个案。
