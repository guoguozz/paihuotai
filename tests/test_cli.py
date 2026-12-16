import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from paihuotai import cli


class TestCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tasks_file = str(Path(self.tmp.name) / "tasks.json")
        patcher = mock.patch.dict(os.environ, {"PAIHUOTAI_TASKS_FILE": self.tasks_file})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.tmp.cleanup)

    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_dry_run_does_not_write_queue(self):
        code, out, _ = self.run_cli(["dispatch", "写一条小红书标题", "--dry-run"])
        self.assertEqual(code, 0)
        self.assertIn("豆包", out)
        self.assertIn("理由", out)
        self.assertFalse(Path(self.tasks_file).exists())

    def test_dispatch_list_show_retry_delete_stats(self):
        with mock.patch.object(cli, "call_provider", return_value=("结果文本", "m")):
            code, out, _ = self.run_cli(["dispatch", "分析竞品", "--tier", "deep"])
        self.assertEqual(code, 0)
        self.assertIn("结果文本", out)

        code, out, _ = self.run_cli(["list"])
        self.assertEqual(code, 0)
        self.assertIn("分析竞品", out)

        from paihuotai.store import TaskStore
        task_id = TaskStore(Path(self.tasks_file)).list()[0]["id"]

        code, out, _ = self.run_cli(["show", task_id])
        self.assertIn("结果文本", out)

        code, out, _ = self.run_cli(["retry", task_id, "--dry-run"])
        self.assertEqual(code, 0)
        self.assertIn("Gemini", out)

        code, out, _ = self.run_cli(["stats"])
        self.assertIn("共派活 1 件", out)

        code, _, _ = self.run_cli(["delete", task_id])
        self.assertEqual(code, 0)
        code, _, err = self.run_cli(["show", task_id])
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
