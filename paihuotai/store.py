"""Local JSON task queue.

Tasks live in a single JSON file (default ``~/.paihuotai/tasks.json``,
override with the ``PAIHUOTAI_TASKS_FILE`` environment variable). Writes are
atomic (write to a temp file, then replace) so an interrupted run cannot
corrupt the queue.
"""

from __future__ import annotations

import json
import os
import stat
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

STATUSES = ("running", "completed", "failed")


def default_tasks_path() -> Path:
    override = os.environ.get("PAIHUOTAI_TASKS_FILE")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".paihuotai" / "tasks.json"


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


class TaskStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or default_tasks_path()

    def load(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return []
        return data if isinstance(data, list) else []

    def save(self, tasks: list[dict[str, Any]]) -> None:
        # The queue holds task text and results, so keep it owner-only
        # (0600) where the platform supports it. The temp file gets an
        # unpredictable name in the same directory (mkstemp creates it
        # 0600 and O_EXCL), then atomically replaces the queue file.
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            dir=self.path.parent, prefix=".tasks-", suffix=".tmp")
        tmp = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(json.dumps(tasks, ensure_ascii=False, indent=2))
            try:
                os.chmod(tmp, stat.S_IRUSR | stat.S_IWUSR)
            except OSError:
                pass  # e.g. Windows: permissions are best-effort
            tmp.replace(self.path)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
        try:
            os.chmod(self.path, stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            pass

    def add(self, task: dict[str, Any]) -> dict[str, Any]:
        tasks = self.load()
        task.setdefault("id", uuid.uuid4().hex[:8])
        task.setdefault("created_at", _now())
        task.setdefault("status", "running")
        tasks.append(task)
        self.save(tasks)
        return task

    def update(self, task_id: str, **fields: Any) -> dict[str, Any] | None:
        tasks = self.load()
        for task in tasks:
            if task.get("id") == task_id:
                task.update(fields)
                task["updated_at"] = _now()
                self.save(tasks)
                return task
        return None

    def get(self, task_id: str) -> dict[str, Any] | None:
        """Look up by full id or unique prefix."""
        tasks = self.load()
        exact = [t for t in tasks if t.get("id") == task_id]
        if exact:
            return exact[0]
        prefix = [t for t in tasks if str(t.get("id", "")).startswith(task_id)]
        return prefix[0] if len(prefix) == 1 else None

    def delete(self, task_id: str) -> bool:
        task = self.get(task_id)
        if task is None:
            return False
        tasks = [t for t in self.load() if t.get("id") != task["id"]]
        self.save(tasks)
        return True

    def list(self, status: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        tasks = self.load()
        if status:
            tasks = [t for t in tasks if t.get("status") == status]
        return list(reversed(tasks))[:limit]

    def stats(self) -> dict[str, Any]:
        tasks = self.load()
        today = datetime.now().astimezone().date().isoformat()
        todays = [t for t in tasks if str(t.get("created_at", "")).startswith(today)]
        by_status = {s: sum(1 for t in todays if t.get("status") == s) for s in STATUSES}
        by_provider: dict[str, int] = {}
        for task in todays:
            provider = str(task.get("provider", "unknown"))
            by_provider[provider] = by_provider.get(provider, 0) + 1
        return {
            "date": today,
            "today_total": len(todays),
            "today_by_status": by_status,
            "today_by_provider": by_provider,
            "all_time_total": len(tasks),
        }
