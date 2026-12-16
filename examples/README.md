# 使用示例

先用 `--dry-run` 看分派结果（不调用 API、不需要 Key）：

```bash
python -m paihuotai dispatch "帮我写一条小红书标题，主题是冬日雪景" --dry-run
# → 豆包：命中「标题、小红书」，属于文案创意

python -m paihuotai dispatch "这段 Python 代码报错了，帮我看看" --dry-run
# → DeepSeek：命中「代码、报错」，属于推理 / 代码

python -m paihuotai dispatch "帮我做一份竞品分析报告" --tier deep --dry-run
# → Gemini（深度档）：命中「竞品分析、报告」，属于深度分析 / 长文
```

配好环境变量后去掉 `--dry-run` 即真派活。组合用法示例：

```bash
# 让 DeepSeek 写代码，再让 Gemini 做审查
python -m paihuotai dispatch "写一个 Python 函数，把 CSV 转成 Markdown 表格" --to deepseek
python -m paihuotai dispatch "审查这段代码的安全性和边界情况：<粘贴代码>" --to gemini --tier deep

# 队列管理
python -m paihuotai list
python -m paihuotai show <任务ID>
python -m paihuotai retry <任务ID>
python -m paihuotai stats
```
