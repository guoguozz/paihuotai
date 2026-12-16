"""Transparent keyword heuristics for automatic task assignment.

The dispatcher is deliberately simple and explainable: it scores a task
against small keyword lists for each team member and reports exactly which
keywords matched. No model call is spent on routing.
"""

from __future__ import annotations

from dataclasses import dataclass

PROVIDERS = ("gemini", "deepseek", "doubao")

DISPLAY_NAMES = {
    "gemini": "Gemini",
    "deepseek": "DeepSeek",
    "doubao": "豆包",
}

ROLES = {
    "gemini": "深度分析 / 长文",
    "deepseek": "推理 / 代码",
    "doubao": "陪聊 / 文案 / 画图创意（文字）",
}

# Keyword lists are intentionally short and easy to audit or extend.
KEYWORDS: dict[str, tuple[str, ...]] = {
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
    scores: dict[str, list[str]] = {}
    for provider, words in KEYWORDS.items():
        hits = [w for w in words if w.lower() in text]
        if hits:
            scores[provider] = hits

    if scores:
        # Highest hit count wins; ties break in roster order for stability.
        best = max(PROVIDERS, key=lambda p: (len(scores.get(p, [])), -PROVIDERS.index(p)))
        hits = tuple(scores[best])
        reason = (
            f"命中关键词「{'、'.join(hits)}」，属于{ROLES[best]}，"
            f"派给 {DISPLAY_NAMES[best]}"
        )
        return Assignment(best, reason, hits)

    if tier == "deep":
        return Assignment("gemini", "未命中关键词且为深度档，默认派给 Gemini（深度分析 / 长文）")
    return Assignment("doubao", "未命中关键词且为快速档，默认派给豆包（日常陪聊 / 文案）")
