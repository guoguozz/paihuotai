"""Provider adapters for Gemini, DeepSeek, Doubao (Volcengine Ark)
and Antigravity (the local ``agy`` CLI, no API key — it uses the
signed-in Google AI Pro / Antigravity account).

API keys are read from environment variables only — never from files,
arguments or the task queue:

- Gemini:   ``GEMINI_API_KEY``
- DeepSeek: ``DEEPSEEK_API_KEY``
- Doubao:   ``DOUBAO_API_KEY`` (or ``ARK_API_KEY``)

Model names can be overridden per provider and tier, e.g.
``PAIHUOTAI_GEMINI_MODEL_DEEP`` or the tier-agnostic ``PAIHUOTAI_GEMINI_MODEL``.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Mapping

# Default models. Fast tiers use each provider's quick/cheap model; deep
# tiers use the stronger reasoning model where one is distinct.
DEFAULT_MODELS: dict[str, dict[str, str]] = {
    "gemini": {"fast": "gemini-3.5-flash-lite", "deep": "gemini-pro-latest"},
    "deepseek": {"fast": "deepseek-flash", "deep": "deepseek-v4-pro"},
    # Doubao currently ships one verified text model for both tiers.
    "doubao": {"fast": "doubao-seed-2-2-turbo-261215", "deep": "doubao-seed-2-2-turbo-261215"},
    # Antigravity tiers map to `agy --effort`, not a model name.
    "antigravity": {"fast": "agy (effort=low)", "deep": "agy (effort=high)"},
}

KEY_ENV_VARS: dict[str, tuple[str, ...]] = {
    "gemini": ("GEMINI_API_KEY",),
    "deepseek": ("DEEPSEEK_API_KEY",),
    "doubao": ("DOUBAO_API_KEY", "ARK_API_KEY"),
    "antigravity": (),  # local CLI login, no API key
}

SYSTEM_PROMPT = "你是派活台团队的一员。请直接完成用户派给你的任务，回答简洁、可用。"


class ProviderError(RuntimeError):
    pass


# Error details end up in the local task queue, so keep them short and
# scrub anything that looks like a credential a provider might echo back.
_SECRET_PATTERNS = (
    (re.compile(r"(?i)\b(bearer\s+)[A-Za-z0-9._\-]+"), r"\1[redacted]"),
    (re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|authorization)"
                r"(\s*[:=]\s*)\S+"), r"\1\2[redacted]"),
    (re.compile(r"\bAIza[0-9A-Za-z\-_]{10,}\b"), "[redacted]"),
    (re.compile(r"\bsk-[0-9A-Za-z\-_]{10,}\b"), "[redacted]"),
    (re.compile(r"\b[A-Za-z0-9_\-]{40,}\b"), "[redacted]"),
)


def safe_error_detail(text: str, limit: int = 200) -> str:
    """Short, credential-scrubbed summary of a provider error body."""
    detail = " ".join(str(text).split())
    for pattern, replacement in _SECRET_PATTERNS:
        detail = pattern.sub(replacement, detail)
    if len(detail) > limit:
        detail = detail[:limit].rstrip() + "…"
    return detail


def _http_error_detail(body: str) -> str:
    """Prefer the structured error message over the raw response body."""
    try:
        data = json.loads(body)
    except (json.JSONDecodeError, TypeError):
        return safe_error_detail(body)
    message = None
    if isinstance(data, dict):
        error = data.get("error")
        if isinstance(error, dict):
            message = error.get("message") or error.get("status")
        message = message or data.get("message")
    return safe_error_detail(str(message)) if message else safe_error_detail(body)


@dataclass(frozen=True)
class RequestSpec:
    provider: str
    model: str
    url: str
    headers: dict[str, str]
    payload: dict[str, Any]


def model_for(provider: str, tier: str, env: Mapping[str, str] | None = None) -> str:
    env = os.environ if env is None else env
    upper = provider.upper()
    return (
        env.get(f"PAIHUOTAI_{upper}_MODEL_{tier.upper()}")
        or env.get(f"PAIHUOTAI_{upper}_MODEL")
        or DEFAULT_MODELS[provider][tier]
    )


def api_key_for(provider: str, env: Mapping[str, str] | None = None) -> str:
    env = os.environ if env is None else env
    for name in KEY_ENV_VARS[provider]:
        if env.get(name):
            return env[name]
    names = " 或 ".join(KEY_ENV_VARS[provider])
    raise ProviderError(f"缺少 API Key：请先设置环境变量 {names}（见 README 快速开始）")


def build_request(
    provider: str,
    prompt: str,
    tier: str = "fast",
    env: Mapping[str, str] | None = None,
    require_key: bool = True,
) -> RequestSpec:
    """Build the HTTP request for a provider without sending it."""
    if provider == "antigravity":
        raise ProviderError("Antigravity 走本地 agy CLI，没有 HTTP 请求；请用 call_provider")
    model = model_for(provider, tier, env)
    key = api_key_for(provider, env) if require_key else ""
    json_headers = {"Content-Type": "application/json"}

    if provider == "gemini":
        # The model name comes from an env var and lands in the URL path:
        # percent-encode everything outside the unreserved set (safe="")
        # so "/", "?", "#" etc. cannot reshape the request path. Normal
        # model names (letters, digits, "-", ".") pass through unchanged.
        url = (
            "https://generativelanguage.googleapis.com/v1beta/"
            f"models/{urllib.parse.quote(model, safe='')}:generateContent"
        )
        headers = {**json_headers, "x-goog-api-key": key}
        payload = {
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        }
    elif provider == "deepseek":
        url = "https://api.deepseek.com/chat/completions"
        headers = {**json_headers, "Authorization": f"Bearer {key}"}
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        }
    elif provider == "doubao":
        # Volcengine Ark exposes an OpenAI-compatible chat completions API.
        # The model service must be activated in Ark 开通管理 first.
        url = "https://ark.cn-beijing.volces.com/api/v3/chat/completions"
        headers = {**json_headers, "Authorization": f"Bearer {key}"}
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        }
    else:
        raise ValueError(f"未知 provider: {provider}")

    return RequestSpec(provider=provider, model=model, url=url, headers=headers, payload=payload)


def parse_response(provider: str, data: dict[str, Any]) -> str:
    """Extract reply text from a provider response body."""
    try:
        if provider == "gemini":
            parts = data["candidates"][0]["content"]["parts"]
            return "".join(part.get("text", "") for part in parts).strip()
        # DeepSeek and Doubao both use the OpenAI chat shape.
        return str(data["choices"][0]["message"]["content"]).strip()
    except (KeyError, IndexError, TypeError) as exc:
        # Don't dump the body (it lands in the task queue); top-level keys
        # are enough to diagnose a shape change.
        keys = ", ".join(sorted(data)) if isinstance(data, dict) else type(data).__name__
        raise ProviderError(
            f"{provider} 返回了无法解析的响应（顶层字段: {keys}）") from exc


def call_antigravity(
    prompt: str,
    tier: str = "fast",
    env: Mapping[str, str] | None = None,
    timeout: float = 660.0,
) -> tuple[str, str]:
    """Run one task through the local Antigravity CLI.

    The prompt is sent over stdin using agy's stream-json print mode
    (``--input-format stream-json --output-format stream-json``), never
    as a command-line argument, so task text does not show up in the
    local process list. This needs an agy build with stream-json input
    support (verified against ``agy --help`` on 1.5.x).

    The binary is ``PAIHUOTAI_ANTIGRAVITY_BIN`` or ``agy`` on PATH; the
    working directory is ``PAIHUOTAI_ANTIGRAVITY_WORKDIR`` or the current
    directory. No permission-skipping flags are passed: agy keeps its own
    approval behaviour, so scope the workdir to somewhere safe to edit.
    """
    env = os.environ if env is None else env
    binary = env.get("PAIHUOTAI_ANTIGRAVITY_BIN") or shutil.which("agy")
    if not binary:
        raise ProviderError(
            "找不到 Antigravity CLI（agy）：请先安装并登录，"
            "或设置 PAIHUOTAI_ANTIGRAVITY_BIN 指向 agy 可执行文件")
    effort = "high" if tier == "deep" else "low"
    stdin_payload = json.dumps(
        {"event": "user", "message": {"role": "user", "content": prompt}},
        ensure_ascii=False,
    ) + "\n"
    try:
        proc = subprocess.run(
            [binary, "--input-format", "stream-json",
             "--output-format", "stream-json", "--effort", effort],
            input=stdin_payload,
            capture_output=True, text=True, timeout=timeout,
            cwd=env.get("PAIHUOTAI_ANTIGRAVITY_WORKDIR") or None,
        )
    except subprocess.TimeoutExpired as exc:
        raise ProviderError(f"Antigravity 超时（{timeout:.0f} 秒）未完成") from exc
    except OSError as exc:
        raise ProviderError(f"无法运行 Antigravity CLI: {exc}") from exc
    reply, stream_error = _parse_agy_stream(proc.stdout or "")
    if proc.returncode != 0 or stream_error:
        detail = safe_error_detail(
            stream_error or proc.stderr or "（无错误输出）")
        raise ProviderError(
            f"Antigravity CLI 退出码 {proc.returncode}: {detail}")
    if not reply:
        raise ProviderError("Antigravity 没有返回内容")
    return reply, model_for("antigravity", tier, env)


def _parse_agy_stream(stdout: str) -> tuple[str, str]:
    """Extract (reply, error) from agy stream-json NDJSON output.

    The terminal ``result`` event carries ``response`` on success and
    ``error`` on failure; earlier ``init`` / ``step_update`` events are
    progress noise for a one-shot task.
    """
    reply = ""
    error = ""
    for line in stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(event, dict) or event.get("event") != "result":
            continue
        payload = event.get("result")
        if not isinstance(payload, dict):
            payload = event
        if payload.get("response"):
            reply = str(payload["response"]).strip()
        if payload.get("error"):
            error = str(payload["error"])
    return reply, error


def call_provider(
    provider: str,
    prompt: str,
    tier: str = "fast",
    env: Mapping[str, str] | None = None,
    timeout: float = 120.0,
) -> tuple[str, str]:
    """Send the task to a provider. Returns (reply_text, model_used)."""
    if provider == "antigravity":
        return call_antigravity(prompt, tier, env,
                                timeout=max(timeout, 660.0))
    spec = build_request(provider, prompt, tier, env)
    request = urllib.request.Request(
        spec.url,
        data=json.dumps(spec.payload).encode("utf-8"),
        headers=spec.headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise ProviderError(
            f"{provider} API 返回 HTTP {exc.code}: {_http_error_detail(body)}"
        ) from exc
    except urllib.error.URLError as exc:
        raise ProviderError(f"无法连接 {provider} API: {exc.reason}") from exc
    return parse_response(provider, data), spec.model
