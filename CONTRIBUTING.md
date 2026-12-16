# 参与贡献

感谢你对派活台感兴趣！这是一个源自个人多模型派活实践的小项目，欢迎 Issue 和 Pull Request。

## 开发环境

- Python 3.10+，零第三方依赖（只用标准库）。
- 克隆后直接运行：`python -m paihuotai dispatch "你好" --dry-run`
- 或可编辑安装：`pip install -e .`，之后可用 `paihuotai` 命令。

## 跑测试

```bash
python -m unittest discover -s tests -v
```

测试全部使用 mock，不会真调 API，也不需要任何 Key。提交 PR 前请确保测试全绿。

## 贡献约定

- 新功能请附带测试；分派关键词的增删请说明理由（保持启发式透明、可解释）。
- 不要在代码、测试、文档或提交历史中放入任何真实 API Key、账号或个人信息。
  测试里请使用明显的假值（如 `test-key-...`）。
- 保持零依赖：除非有充分理由，不引入第三方包。
- 提交信息简洁说明改了什么、为什么。

## 提 Issue

- Bug：请附复现命令、期望与实际输出（注意抹掉 Key）。
- 新想法：欢迎先开 Issue 讨论，尤其是新的 provider 适配、Web 界面等方向。
