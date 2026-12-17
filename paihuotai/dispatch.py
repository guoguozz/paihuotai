"""Transparent keyword heuristics for automatic task assignment.

The dispatcher is deliberately simple and explainable: it scores a task
against small keyword lists for each team member and reports exactly which
keywords matched. No model call is spent on routing.
"""

from __future__ import annotations

from dataclasses import dataclass
import os
import shutil

PROVIDERS = ("gemini", "deepseek", "doubao", "antigravity")

DISPLAY_NAMES = {
    "gemini": "Gemini",
    "deepseek": "DeepSeek",
    "doubao": "豆包",
    "antigravity": "Antigravity",
}

ROLES = {
    "gemini": "深度分析 / 长文",
    "deepseek": "推理 / 代码",
    "doubao": "陪聊 / 文案 / 画图创意（文字）",
    "antigravity": "编程智能体 / 真动手改文件跑命令",
}

# Keyword lists are intentionally short and easy to audit or extend.
KEYWORDS: dict[str, tuple[str, ...]] = {
    # Hands-on work only: Antigravity actually edits files / runs commands,
    # unlike DeepSeek which returns code text. Auto-routing to it requires
    # the local `agy` CLI (see _antigravity_available).
    "antigravity": (
        "改文件", "修改文件", "改代码", "改这个项目", "跑测试", "运行测试",
        "建个文件", "创建文件", "部署", "修好这个仓库", "在工作区",
        "edit the file", "run the tests", "fix the repo",
    ),
    "deepseek": (
        "代码", "编程", "bug", "报错", "调试", "算法", "数学", "推理",
        "证明", "逻辑题", "函数", "脚本报错", "sql", "python", "javascript",
        "typescript", "重构", "单元测试", "正则", "复杂度",
    ),
    "gemini": (
        "分析", "研究", "调研", "报告", "长文", "总结", "综述", "论文",
        "对比", "文档", "资料", "解读", "复盘", "方案评估", "竞品",
        "research", "summarize", "analysis",
    ),
    "doubao": (
        "文案", "标题", "口号", "聊天", "陪聊", "画图", "图片", "海报",
        "创意", "朋友圈", "小红书", "抖音", "短视频脚本", "祝福", "起名",
        "slogan", "copywriting",
    ),
}


def _antigravity_available() -> bool:
    return bool(os.environ.get("PAIHUOTAI_ANTIGRAVITY_BIN") or shutil.which("agy"))


@dataclass(frozen=True)
class Assignment:
    provider: str
    reason: str
    matched: tuple[str, ...] = ()


def assign(task: str, to: str = "auto", tier: str = "fast") -> Assignment:
    """Decide who gets the task and explain why."""
    if to != "auto":
        if to not in PROVIDERS:
            raise ValueError(f"未知成员: {to}（可选: auto/{'/'.join(PROVIDERS)}）")
        return Assignment(to, f"点名指派给 {DISPLAY_NAMES[to]}（{ROLES[to]}）")

    text = task.lower()
    negations = ("不是", "不要", "无需", "不用", "别", "not ", "no ")
    scores: dict[str, list[str]] = {}
    weights: dict[str, float] = {}
    for provider, words in KEYWORDS.items():
        if provider == "antigravity" and not _antigravity_available():
            continue
        hits = []
        for word in words:
            idx = text.find(word.lower())
            if idx < 0:
                continue
            # Skip negated mentions like “这不是代码问题”.
            window = text[max(0, idx - 4):idx]
            if any(neg in window for neg in negations):
                continue
            hits.append(word)
        if hits:
            scores[provider] = hits
            weights[provider] = float(len(hits))

    # Strong structural signals (suggested by DeepSeek's design review).
    if "```" in task or "traceback" in text or "exception" in text:
        scores.setdefault("deepseek", []).append("代码块/报错堆栈")
        weights["deepseek"] = weights.get("deepseek", 0) + 3
    if len(task) >= 800:
        scores.setdefault("gemini", []).append("长文本")
        weights["gemini"] = weights.get("gemini", 0) + 1

    if scores:
        # Highest weighted score wins; ties break in roster order.
        best = max(PROVIDERS, key=lambda p: (weights.get(p, 0), -PROVIDERS.index(p)))
        hits = tuple(scores[best])
        reason = (
            f"命中关键词「{'、'.join(hits)}」，属于{ROLES[best]}，"
            f"派给 {DISPLAY_NAMES[best]}"
        )
        return Assignment(best, reason, hits)

    if tier == "deep":
        return Assignment("gemini", "未命中关键词且为深度档，默认派给 Gemini（深度分析 / 长文）")
    return Assignment("doubao", "未命中关键词且为快速档，默认派给豆包（日常陪聊 / 文案）")
