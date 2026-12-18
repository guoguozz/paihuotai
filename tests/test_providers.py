import io
import json
import unittest
from unittest import mock

from paihuotai import providers
from paihuotai.providers import ProviderError, build_request, model_for, parse_response

FAKE_ENV = {
    "GEMINI_API_KEY": "test-key-gemini",
    "DEEPSEEK_API_KEY": "test-key-deepseek",
    "ARK_API_KEY": "test-key-ark",
}


class TestBuildRequest(unittest.TestCase):
    def test_gemini_request_shape(self):
        spec = build_request("gemini", "你好", "fast", env=FAKE_ENV)
        self.assertIn("generativelanguage.googleapis.com", spec.url)
        self.assertIn(":generateContent", spec.url)
        self.assertEqual(spec.headers["x-goog-api-key"], "test-key-gemini")
        self.assertEqual(spec.payload["contents"][0]["parts"][0]["text"], "你好")
        self.assertEqual(spec.model, "gemini-3.5-flash-lite")

    def test_deepseek_request_shape_and_deep_model(self):
        spec = build_request("deepseek", "证明一下", "deep", env=FAKE_ENV)
        self.assertEqual(spec.url, "https://api.deepseek.com/chat/completions")
        self.assertEqual(spec.headers["Authorization"], "Bearer test-key-deepseek")
        self.assertEqual(spec.payload["model"], "deepseek-v4-pro")
        self.assertEqual(spec.payload["messages"][-1]["content"], "证明一下")

    def test_doubao_ark_request_shape(self):
        spec = build_request("doubao", "写文案", "fast", env=FAKE_ENV)
        self.assertEqual(
            spec.url, "https://ark.cn-beijing.volces.com/api/v3/chat/completions")
        self.assertEqual(spec.headers["Authorization"], "Bearer test-key-ark")
        self.assertTrue(spec.payload["model"].startswith("doubao-"))

    def test_missing_key_raises_with_env_name(self):
        with self.assertRaises(ProviderError) as ctx:
            build_request("gemini", "你好", env={})
        self.assertIn("GEMINI_API_KEY", str(ctx.exception))

    def test_model_env_override(self):
        env = {**FAKE_ENV, "PAIHUOTAI_GEMINI_MODEL_DEEP": "my-model"}
        self.assertEqual(model_for("gemini", "deep", env), "my-model")
        env2 = {**FAKE_ENV, "PAIHUOTAI_GEMINI_MODEL": "any-tier"}
        self.assertEqual(model_for("gemini", "fast", env2), "any-tier")


class TestParseResponse(unittest.TestCase):
    def test_gemini_parse(self):
        data = {"candidates": [{"content": {"parts": [{"text": "你"}, {"text": "好"}]}}]}
        self.assertEqual(parse_response("gemini", data), "你好")

    def test_openai_shape_parse(self):
        data = {"choices": [{"message": {"content": "  结果  "}}]}
        self.assertEqual(parse_response("deepseek", data), "结果")
        self.assertEqual(parse_response("doubao", data), "结果")

    def test_bad_shape_raises(self):
        with self.assertRaises(ProviderError):
            parse_response("gemini", {"unexpected": True})


class TestCallProviderMocked(unittest.TestCase):
    def test_call_provider_with_mocked_urlopen(self):
        body = json.dumps(
            {"choices": [{"message": {"content": "mock 回复"}}]}).encode("utf-8")

        class FakeResponse(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *args):
                self.close()

        with mock.patch.object(
            providers.urllib.request, "urlopen",
            return_value=FakeResponse(body),
        ) as urlopen:
            reply, model = providers.call_provider(
                "deepseek", "你好", "fast", env=FAKE_ENV)
        self.assertEqual(reply, "mock 回复")
        self.assertEqual(model, "deepseek-flash")
        request = urlopen.call_args[0][0]
        self.assertEqual(request.full_url, "https://api.deepseek.com/chat/completions")


if __name__ == "__main__":
    unittest.main()


class TestSecurityHardening(unittest.TestCase):
    def test_gemini_model_name_url_encoded(self):
        env = {**FAKE_ENV, "PAIHUOTAI_GEMINI_MODEL": "evil/../x?key=1#frag ment"}
        spec = build_request("gemini", "你好", "fast", env=env)
        self.assertIn("models/evil%2F..%2Fx%3Fkey%3D1%23frag%20ment:generateContent",
                      spec.url)
        self.assertNotIn("?key=", spec.url)

    def test_safe_error_detail_redacts_secrets_and_truncates(self):
        detail = providers.safe_error_detail(
            "Authorization: Bearer abc.def-123 api_key=sk-1234567890abcdef "
            "AIzaSyA1234567890bcdefghij " + "x" * 500)
        self.assertNotIn("abc.def-123", detail)
        self.assertNotIn("sk-1234567890abcdef", detail)
        self.assertNotIn("AIzaSyA1234567890bcdefghij", detail)
        self.assertLessEqual(len(detail), 201)

    def test_http_error_uses_scrubbed_message(self):
        import urllib.error
        body = json.dumps({"error": {"message":
            "bad key sk-1234567890abcdef rejected"}}).encode("utf-8")
        http_error = urllib.error.HTTPError(
            "https://api.deepseek.com", 401, "Unauthorized", {}, io.BytesIO(body))
        with mock.patch.object(providers.urllib.request, "urlopen",
                               side_effect=http_error):
            with self.assertRaises(ProviderError) as ctx:
                providers.call_provider("deepseek", "你好", "fast", env=FAKE_ENV)
        self.assertIn("HTTP 401", str(ctx.exception))
        self.assertNotIn("sk-1234567890abcdef", str(ctx.exception))

    def test_parse_error_does_not_dump_body(self):
        with self.assertRaises(ProviderError) as ctx:
            parse_response("gemini", {"error": "sk-1234567890abcdef"})
        self.assertNotIn("sk-1234567890abcdef", str(ctx.exception))


class TestAntigravityProvider(unittest.TestCase):
    def test_no_api_key_needed_and_effort_tiers(self):
        self.assertEqual(model_for("antigravity", "fast", {}), "agy (effort=low)")
        self.assertEqual(model_for("antigravity", "deep", {}), "agy (effort=high)")

    def test_build_request_rejected_for_cli_provider(self):
        with self.assertRaises(ProviderError):
            build_request("antigravity", "你好", env={})

    def test_call_antigravity_mocked_subprocess(self):
        stdout = "\n".join([
            json.dumps({"event": "init", "init": {"cwd": "/tmp"}}),
            json.dumps({"event": "result",
                        "result": {"status": "success", "response": "  完成  "}}),
        ])
        completed = mock.Mock(returncode=0, stdout=stdout, stderr="")
        with mock.patch.object(providers.subprocess, "run", return_value=completed) as run:
            reply, model = providers.call_antigravity(
                "改文件", "deep", env={"PAIHUOTAI_ANTIGRAVITY_BIN": "/fake/agy"})
        self.assertEqual(reply, "完成")
        self.assertEqual(model, "agy (effort=high)")
        argv = run.call_args[0][0]
        # The prompt must travel over stdin, never in argv (process list).
        self.assertNotIn("改文件", argv)
        self.assertIn("stream-json", argv)
        self.assertIn("high", argv)
        self.assertNotIn("--dangerously-skip-permissions", argv)
        stdin_payload = json.loads(run.call_args.kwargs["input"])
        self.assertEqual(stdin_payload["event"], "user")
        self.assertEqual(stdin_payload["message"]["content"], "改文件")

    def test_call_antigravity_missing_binary(self):
        with mock.patch.object(providers.shutil, "which", return_value=None):
            with self.assertRaises(ProviderError) as ctx:
                providers.call_antigravity("改文件", env={})
        self.assertIn("agy", str(ctx.exception))

    def test_call_antigravity_nonzero_exit(self):
        completed = mock.Mock(returncode=1, stdout="", stderr="not signed in")
        with mock.patch.object(providers.subprocess, "run", return_value=completed):
            with self.assertRaises(ProviderError) as ctx:
                providers.call_antigravity(
                    "改文件", env={"PAIHUOTAI_ANTIGRAVITY_BIN": "/fake/agy"})
        self.assertIn("not signed in", str(ctx.exception))
