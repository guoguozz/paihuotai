# 安全策略

## 密钥处理

- 本项目**只通过环境变量**读取 API Key（`GEMINI_API_KEY` / `DEEPSEEK_API_KEY` /
  `DOUBAO_API_KEY` 或 `ARK_API_KEY`），不读取、不存储、不上传任何密钥文件。
- 任务队列（默认 `~/.paihuotai/tasks.json`）只保存任务文本、结果与分派信息，
  不保存 Key。请注意队列里可能包含你派活时输入的敏感内容，分享前请先检查。
- 请勿把填有真实 Key 的 `.env` 提交到 Git；仓库的 `.gitignore` 已默认忽略它。
- 如果你怀疑自己的 Key 已泄露，请立即到对应平台控制台吊销并重新创建。

## 报告漏洞

如果你发现安全问题（例如密钥可能被日志、队列文件或错误信息泄露）：

1. 优先使用 GitHub 仓库的 **Security → Report a vulnerability** 私密报告功能
   （如已开启），不要先公开披露细节；
2. 若私密报告不可用，可开一个不含敏感细节的 Issue 提醒维护者联系你，
   再私下沟通复现方式。

请不要在 Issue、PR 或讨论中粘贴任何真实 API Key。维护者会尽快确认并修复，
修复发布后会在 CHANGELOG 中说明。
