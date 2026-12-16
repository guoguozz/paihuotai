"""Command line interface for 派活台 (Paihuotai).

Examples:
    python -m paihuotai dispatch "帮我写一条小红书标题"
    python -m paihuotai dispatch "分析这份竞品资料" --tier deep
    python -m paihuotai dispatch "这段 Python 代码报错了" --to deepseek
    python -m paihuotai dispatch "随便聊聊" --dry-run
    python -m paihuotai list
    python -m paihuotai show <task-id>
    python -m paihuotai retry <task-id>
    python -m paihuotai delete <task-id>
    python -m paihuotai stats
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from . import __version__
from .dispatch import DISPLAY_NAMES, PROVIDERS, assign
from .providers import ProviderError, call_provider, model_for
from .store import STATUSES, TaskStore

STATUS_LABELS = {"running": "进行中", "completed": "完成", "failed": "失败"}


def _run_task(store: TaskStore, prompt: str, to: str, tier: str,
              retry_of: str | None = None) -> int:
    assignment = assign(prompt, to=to, tier=tier)
    model = model_for(assignment.provider, tier)
    print(f"分派：{DISPLAY_NAMES[assignment.provider]}（模型 {model}，{tier} 档）")
    print(f"理由：{assignment.reason}")

    task = store.add({
        "prompt": prompt,
        "provider": assignment.provider,
        "model": model,
        "tier": tier,
        "reason": assignment.reason,
        "retry_of": retry_of,
    })
    try:
        reply, used_model = call_provider(assignment.provider, prompt, tier)
    except ProviderError as exc:
        store.update(task["id"], status="failed", error=str(exc))
        print(f"任务 {task['id']} 失败：{exc}", file=sys.stderr)
        return 1
    store.update(task["id"], status="completed", result=reply, model=used_model)
    print(f"任务 {task['id']} 完成，结果如下（可用 show {task['id']} 再次查看/复制）：\n")
    print(reply)
    return 0


def _dry_run(prompt: str, to: str, tier: str) -> int:
    assignment = assign(prompt, to=to, tier=tier)
    model = model_for(assignment.provider, tier)
    print("[dry-run] 不调用 API、不写入队列")
    print(f"任务：{prompt}")
    print(f"将派给：{DISPLAY_NAMES[assignment.provider]}（模型 {model}，{tier} 档）")
    print(f"理由：{assignment.reason}")
    return 0


def _print_task(task: dict[str, Any]) -> None:
    status = STATUS_LABELS.get(str(task.get("status")), str(task.get("status")))
    provider = DISPLAY_NAMES.get(str(task.get("provider")), str(task.get("provider")))
    print(f"[{task.get('id')}] {status} · {provider} · {task.get('tier')} 档 · {task.get('created_at')}")
    print(f"  任务：{task.get('prompt')}")
    if task.get("reason"):
        print(f"  理由：{task['reason']}")
    if task.get("result"):
        print(f"  结果：\n{task['result']}")
    if task.get("error"):
        print(f"  错误：{task['error']}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="paihuotai", description="派活台：多模型任务分派 CLI")
    parser.add_argument("--version", action="version", version=f"paihuotai {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    dispatch = sub.add_parser("dispatch", help="派一个任务（自动分派或点名指派）")
    dispatch.add_argument("task", help="任务内容")
    dispatch.add_argument("--to", default="auto", choices=["auto", *PROVIDERS],
                          help="派给谁（默认 auto 自动分派）")
    dispatch.add_argument("--tier", default="fast", choices=["fast", "deep"],
                          help="快速档 / 深度档（默认 fast）")
    dispatch.add_argument("--dry-run", action="store_true",
                          help="只显示分派结果，不调用 API")

    listing = sub.add_parser("list", help="查看任务队列")
    listing.add_argument("--status", choices=list(STATUSES), help="按状态过滤")
    listing.add_argument("--limit", type=int, default=20, help="最多显示条数（默认 20）")
    listing.add_argument("--json", action="store_true", help="以 JSON 输出")

    show = sub.add_parser("show", help="查看单个任务（结果可复制）")
    show.add_argument("task_id")

    retry = sub.add_parser("retry", help="重试一个任务（生成新任务并关联原任务）")
    retry.add_argument("task_id")
    retry.add_argument("--dry-run", action="store_true", help="只显示将如何重试")

    delete = sub.add_parser("delete", help="删除一个任务")
    delete.add_argument("task_id")

    stats = sub.add_parser("stats", help="今日统计")
    stats.add_argument("--json", action="store_true", help="以 JSON 输出")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    store = TaskStore()

    if args.command == "dispatch":
        if args.dry_run:
            return _dry_run(args.task, args.to, args.tier)
        return _run_task(store, args.task, args.to, args.tier)

    if args.command == "list":
        tasks = store.list(status=args.status, limit=args.limit)
        if args.json:
            print(json.dumps(tasks, ensure_ascii=False, indent=2))
        elif not tasks:
            print("队列为空。试试：paihuotai dispatch \"帮我写一条标题\" --dry-run")
        else:
            for task in tasks:
                _print_task(task)
        return 0

    if args.command == "show":
        task = store.get(args.task_id)
        if task is None:
            print(f"找不到任务: {args.task_id}", file=sys.stderr)
            return 1
        _print_task(task)
        return 0

    if args.command == "retry":
        task = store.get(args.task_id)
        if task is None:
            print(f"找不到任务: {args.task_id}", file=sys.stderr)
            return 1
        prompt = str(task.get("prompt", ""))
        provider = str(task.get("provider", "auto"))
        tier = str(task.get("tier", "fast"))
        if args.dry_run:
            return _dry_run(prompt, provider, tier)
        return _run_task(store, prompt, provider, tier, retry_of=str(task["id"]))

    if args.command == "delete":
        if store.delete(args.task_id):
            print(f"已删除任务 {args.task_id}")
            return 0
        print(f"找不到任务: {args.task_id}", file=sys.stderr)
        return 1

    if args.command == "stats":
        data = store.stats()
        if args.json:
            print(json.dumps(data, ensure_ascii=False, indent=2))
        else:
            by_status = data["today_by_status"]
            print(f"今日（{data['date']}）共派活 {data['today_total']} 件："
                  f"进行中 {by_status['running']} / 完成 {by_status['completed']} / "
                  f"失败 {by_status['failed']}")
            for provider, count in sorted(data["today_by_provider"].items()):
                name = DISPLAY_NAMES.get(provider, provider)
                print(f"  {name}: {count}")
            print(f"历史累计：{data['all_time_total']} 件")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
