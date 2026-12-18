# 更新日志

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 的格式，
版本号遵循语义化版本。

## [未发布]

### 安全

- 安全加固五项：Gemini 模型名拼 URL 前做百分号编码；provider 错误信息
  截断并脱敏后再进任务队列；`tasks.json` 以 0600 权限、不可预测临时名
  原子写入；Antigravity 任务文本改走 stdin（stream-json），不再出现在
  进程列表；CI 的 GitHub Actions 锁到完整 commit SHA。

### 新增

- 第四位成员 Antigravity：通过本地 `agy` CLI 接活（不用 API Key，走登录账号的订阅额度），快速 / 深度档对应 `--effort low|high`；装了 `agy` 时，「改文件 / 跑测试」这类真动手的活会自动派给它，没装则自动跳过。不传任何跳过权限的开关，工作目录可用 `PAIHUOTAI_ANTIGRAVITY_WORKDIR` 限定。
- GitHub Actions CI：每次 push / PR 在 Python 3.10–3.13 上跑全部测试。
- Issue 模板（Bug 报告 / 功能建议）。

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
