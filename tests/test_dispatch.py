import unittest

from paihuotai.dispatch import assign


class TestAssign(unittest.TestCase):
    def test_code_task_goes_to_deepseek(self):
        result = assign("这段 Python 代码报错了，帮我调试")
        self.assertEqual(result.provider, "deepseek")
        self.assertTrue(result.matched)
        self.assertIn("DeepSeek", result.reason)

    def test_analysis_task_goes_to_gemini(self):
        result = assign("帮我做一份竞品分析报告")
        self.assertEqual(result.provider, "gemini")

    def test_copywriting_goes_to_doubao(self):
        result = assign("写一条小红书标题，要有创意")
        self.assertEqual(result.provider, "doubao")

    def test_explicit_assignment_wins(self):
        result = assign("写一条小红书标题", to="gemini")
        self.assertEqual(result.provider, "gemini")
        self.assertIn("点名指派", result.reason)

    def test_no_keyword_fast_defaults_to_doubao(self):
        self.assertEqual(assign("你好", tier="fast").provider, "doubao")

    def test_no_keyword_deep_defaults_to_gemini(self):
        self.assertEqual(assign("你好", tier="deep").provider, "gemini")

    def test_unknown_provider_rejected(self):
        with self.assertRaises(ValueError):
            assign("你好", to="nobody")


if __name__ == "__main__":
    unittest.main()


class StructuralSignalTests(unittest.TestCase):
    def test_code_fence_goes_to_deepseek(self):
        result = assign("看看这段 ```\nprint(1)\n```")
        self.assertEqual(result.provider, "deepseek")

    def test_negated_keyword_is_ignored(self):
        result = assign("这不是代码问题，帮我写个标题")
        self.assertEqual(result.provider, "doubao")

    def test_long_text_bonus_gemini(self):
        result = assign("分析" + "内容" * 500)
        self.assertEqual(result.provider, "gemini")


class AntigravityRoutingTests(unittest.TestCase):
    def test_hands_on_task_goes_to_antigravity_when_agy_present(self):
        from unittest import mock
        from paihuotai import dispatch
        with mock.patch.object(dispatch, "_antigravity_available", return_value=True):
            result = assign("帮我改这个项目的代码，改完跑测试")
        self.assertEqual(result.provider, "antigravity")

    def test_hands_on_task_skips_antigravity_without_agy(self):
        from unittest import mock
        from paihuotai import dispatch
        with mock.patch.object(dispatch, "_antigravity_available", return_value=False):
            result = assign("帮我改这个项目的代码，改完跑测试")
        self.assertNotEqual(result.provider, "antigravity")

    def test_explicit_antigravity_assignment(self):
        result = assign("随便什么活", to="antigravity")
        self.assertEqual(result.provider, "antigravity")
        self.assertIn("Antigravity", result.reason)
