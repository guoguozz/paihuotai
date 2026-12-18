import os
import stat
import tempfile
import unittest
from pathlib import Path

from paihuotai.store import TaskStore


class TestTaskStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = TaskStore(Path(self.tmp.name) / "tasks.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_add_get_update_delete(self):
        task = self.store.add({"prompt": "写标题", "provider": "doubao", "tier": "fast"})
        self.assertEqual(task["status"], "running")
        self.assertEqual(self.store.get(task["id"])["prompt"], "写标题")
        # Unique prefix lookup.
        self.assertEqual(self.store.get(task["id"][:4])["id"], task["id"])

        updated = self.store.update(task["id"], status="completed", result="好标题")
        self.assertEqual(updated["status"], "completed")
        self.assertEqual(self.store.get(task["id"])["result"], "好标题")

        self.assertTrue(self.store.delete(task["id"]))
        self.assertIsNone(self.store.get(task["id"]))
        self.assertFalse(self.store.delete(task["id"]))

    def test_list_filter_and_stats(self):
        self.store.add({"prompt": "a", "provider": "gemini", "tier": "deep",
                        "status": "completed"})
        self.store.add({"prompt": "b", "provider": "deepseek", "tier": "fast",
                        "status": "failed"})
        self.assertEqual(len(self.store.list()), 2)
        self.assertEqual(len(self.store.list(status="failed")), 1)

        stats = self.store.stats()
        self.assertEqual(stats["today_total"], 2)
        self.assertEqual(stats["today_by_status"]["completed"], 1)
        self.assertEqual(stats["today_by_provider"]["gemini"], 1)
        self.assertEqual(stats["all_time_total"], 2)

    @unittest.skipIf(os.name == "nt", "POSIX permissions only")
    def test_save_is_owner_only_and_leaves_no_temp_file(self):
        self.store.add({"prompt": "敏感任务", "provider": "gemini"})
        mode = stat.S_IMODE(self.store.path.stat().st_mode)
        self.assertEqual(mode, 0o600)
        leftovers = [p.name for p in self.store.path.parent.iterdir()
                     if p.name != "tasks.json"]
        self.assertEqual(leftovers, [])
        # Re-saving over a loosened file tightens it again.
        os.chmod(self.store.path, 0o644)
        self.store.save(self.store.load())
        self.assertEqual(stat.S_IMODE(self.store.path.stat().st_mode), 0o600)

    def test_missing_file_is_empty_queue(self):
        self.assertEqual(self.store.load(), [])
        self.assertEqual(self.store.stats()["today_total"], 0)


if __name__ == "__main__":
    unittest.main()
