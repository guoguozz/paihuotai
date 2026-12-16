# 更新日志

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 的格式，
版本号遵循语义化版本。

## [0.1.0] - 2026-12-16

### 新增

- 首个公开版本：零依赖 Python CLI（`python -m paihuotai` / `paihuotai`）。
- `dispatch` 子命令：自动分派（透明关键词启发式并打印理由）或点名指派
  （`--to gemini|deepseek|doubao`），支持快速 / 深度档（`--tier fast|deep`）。
- 三家 provider 适配器：Gemini（generateContent）、DeepSeek 与豆包 / 火山方舟
  （OpenAI 兼容 chat/completions）；Key 只走环境变量，模型名可覆盖。
- 本地 JSON 任务队列：`list` / `show` / `retry` / `delete` / `stats`（今日统计）。
- `--dry-run` 模式：不调用 API 即可预览分派结果。
- unittest 测试套件（mock，不真调 API）。
