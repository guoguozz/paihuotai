# 派活台 Paihuotai

[![tests](https://github.com/guoguozz/paihuotai/actions/workflows/tests.yml/badge.svg)](https://github.com/guoguozz/paihuotai/actions/workflows/tests.yml)

> 派对活，出好活。把对的任务交给对的 AI。
>
> An AI task dispatcher that assigns work to the right model based on its strengths, with a built-in queue to track progress.

派活台是一个多模型任务分派工具：你只管把活派出去，它按任务类型自动分给最合适的模型，也可以点名指派。它源自个人多模型派活的日常实践——不同模型各有所长，与其每次手动切换，不如组一个「团队」，由调度台统一派活、记录队列和统计。

零第三方依赖，Python 3.10+ 标准库即可运行。API Key 只通过环境变量读取，不落盘、不进队列。

它不是多智能体框架，也不替代 API 聚合网关：框架解决「构建复杂 Agent 网络」，网关解决「统一接口与 Key 管理」，派活台只解决一件事——**按任务属性把活分给最擅长的模型**，轻量、透明、开箱即用。定位是个人 / 小团队的高性价比模型组合管理工具。

## 团队成员

| 成员 | 分工 | 适合的活 |
| --- | --- | --- |
| 调度台（你 + 本工具） | 总调度 | 判断任务类型、派活、记录队列与统计 |
| Gemini | 深度分析 / 长文 | 调研、报告、长文档总结、竞品分析 |
| DeepSeek | 推理 / 代码 | 写代码、调试、算法、数学推理 |
| 豆包 | 陪聊 / 文案 / 画图创意（文字） | 标题文案、创意点子、日常聊天、画图提示词 |
| Antigravity | 编程智能体 / 真动手 | 直接改文件、跑命令、修仓库（本地 `agy` CLI，不用 API Key） |

## 功能

- **自动分派**：透明的关键词启发式打分，并打印分派理由（命中了哪些词、为什么派给它），不为路由额外花一次模型调用。
- **点名指派**：`--to gemini|deepseek|doubao|antigravity` 直接指定成员。
- **快速 / 深度档**：`--tier fast|deep` 在每家的快模型与强模型之间切换。
- **任务队列**：本地 JSON 存储，支持 `list` / `show`（查看并复制结果）/ `retry`（重试并关联原任务）/ `delete`。
- **今日统计**：`stats` 显示今日派活总数、进行中 / 完成 / 失败分布和各成员接活数。
- **Dry-run**：`--dry-run` 不调用 API、不写队列，先看会派给谁、用哪个模型——没 Key 也能体验分派逻辑。

## 快速开始

### 1. 获取 API Key（按需，只接一家也能用）

- **Gemini**：在 [Google AI Studio](https://aistudio.google.com/apikey) 创建 API Key。
- **DeepSeek**：在 [DeepSeek 开放平台](https://platform.deepseek.com) 创建 API Key（预付费余额计费）。
- **豆包**：在 [火山方舟控制台](https://console.volcengine.com/ark) 创建 API Key，并到「开通管理」激活要用的豆包模型服务。
- **Antigravity**：不用 API Key。安装官方 Antigravity CLI（`agy`，需支持 stream-json 输入的版本）并登录你的 Google 账号即可，走订阅额度；派活台通过子进程调用它，任务文本经 stdin 传入、不进命令行参数。

### 2. 设置环境变量

```bash
export GEMINI_API_KEY="你的 Gemini Key"
export DEEPSEEK_API_KEY="你的 DeepSeek Key"
export DOUBAO_API_KEY="你的火山方舟 Key"   # 或 ARK_API_KEY，二选一
```

也可以参考 `.env.example`。切勿把真实 Key 提交到 Git。

### 3. 派活

```bash
# 克隆后直接运行（零依赖）
python -m paihuotai dispatch "帮我写一条小红书标题，主题是冬日雪景" --dry-run
python -m paihuotai dispatch "帮我写一条小红书标题，主题是冬日雪景"

# 自动分派：代码问题会派给 DeepSeek，分析类派给 Gemini
python -m paihuotai dispatch "这段 Python 代码报错了，帮我看看"
python -m paihuotai dispatch "帮我做一份竞品分析报告" --tier deep

# 点名指派
python -m paihuotai dispatch "聊聊周末去哪玩" --to doubao

# 真动手的活派给 Antigravity（改文件 / 跑测试）；装了 agy 时自动分派也会选它
python -m paihuotai dispatch "帮我改这个项目的代码，改完跑测试" --to antigravity

# 队列与统计
python -m paihuotai list
python -m paihuotai show <任务ID>
python -m paihuotai retry <任务ID>
python -m paihuotai delete <任务ID>
python -m paihuotai stats
```

也可以安装为命令：`pip install -e .` 后直接用 `paihuotai dispatch "..."`。

### 模型与队列位置（可选覆盖）

默认模型：Gemini 快速档 `gemini-3.5-flash-lite`、深度档 `gemini-pro-latest`；DeepSeek 快速档 `deepseek-flash`、深度档 `deepseek-v4-pro`；豆包两档均为 `doubao-seed-2-2-turbo-261215`。可用环境变量覆盖，例如：

```bash
export PAIHUOTAI_GEMINI_MODEL_DEEP="你账号可用的模型名"
export PAIHUOTAI_DEEPSEEK_MODEL_FAST="deepseek-flash"
export PAIHUOTAI_ANTIGRAVITY_BIN="$HOME/.local/bin/agy"  # agy 不在 PATH 时指定
# export PAIHUOTAI_ANTIGRAVITY_WORKDIR="$HOME/my-project"  # Antigravity 的工作目录（默认当前目录）
export PAIHUOTAI_TASKS_FILE="$HOME/.paihuotai/tasks.json"  # 队列文件位置（此为默认值）
```

各平台的可用模型与计费以官方控制台为准；豆包模型需先在方舟「开通管理」激活，否则会返回未开通错误。Gemini 深度档默认的 Pro 模型在免费层可能没有配额（返回 429），免费账号可把 `PAIHUOTAI_GEMINI_MODEL_DEEP` 设为 `gemini-3.5-flash-lite`，或开通付费计费后使用 Pro。

## 架构说明

```text
paihuotai/
├── dispatch.py    # 自动分派：关键词启发式 + 理由生成（纯函数，易测试）
├── providers.py   # 四家适配器：三家 HTTP API + Antigravity 本地 CLI，Key 只读环境变量
├── store.py       # 本地 JSON 任务队列（原子写入）、统计
└── cli.py         # argparse CLI：dispatch / list / show / retry / delete / stats
tests/             # unittest + mock，不真调 API
```

设计取舍：

- **路由不用模型**：关键词打分足够透明、可预测、可离线测试；代价是语义理解有限，欢迎贡献更好的启发式（见路线图）。
- **队列用单 JSON 文件**：个人规模够用、易备份易查看；写入走临时文件 + 原子替换，避免中断损坏。
- **只用标准库**：`urllib` 发请求，克隆即跑，不用装一堆依赖。

## 路线图

- [ ] Web 界面：可视化派活台（成员卡片、任务队列、今日统计看板）
- [ ] 3D 办公室场景：成员在虚拟办公室里接活、干活的状态可视化
- [ ] 豆包出图：把「画图创意」从文字提示词升级为直接生成图片
- [ ] 更聪明的分派：可配置关键词表 / 可选的模型路由模式
- [ ] 流式输出与多轮对话任务
- [x] 更多 provider 适配（Antigravity 本地 CLI 已接入）

## 参与贡献

欢迎 Issue 和 PR，请先看 [CONTRIBUTING.md](CONTRIBUTING.md)。安全问题请按 [SECURITY.md](SECURITY.md) 私密报告。更新记录见 [CHANGELOG.md](CHANGELOG.md)。

## 许可证

[MIT](LICENSE)
