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
import shutil
import subprocess
import urllib.error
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
        url = (
            "https://generativelanguage.googleapis.com/v1beta/"
            f"models/{model}:generateContent"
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
        raise ProviderError(f"{provider} 返回了无法解析的响应: {str(data)[:300]}") from exc


def call_antigravity(
    prompt: str,
    tier: str = "fast",
    env: Mapping[str, str] | None = None,
    timeout: float = 660.0,
) -> tuple[str, str]:
    """Run one task through the local Antigravity CLI (`agy -p`).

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
    try:
        proc = subprocess.run(
            [binary, "-p", prompt, "--effort", effort],
            capture_output=True, text=True, timeout=timeout,
            cwd=env.get("PAIHUOTAI_ANTIGRAVITY_WORKDIR") or None,
        )
    except subprocess.TimeoutExpired as exc:
        raise ProviderError(f"Antigravity 超时（{timeout:.0f} 秒）未完成") from exc
    except OSError as exc:
        raise ProviderError(f"无法运行 Antigravity CLI: {exc}") from exc
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()[:500]
        raise ProviderError(f"Antigravity CLI 退出码 {proc.returncode}: {detail}")
    reply = proc.stdout.strip()
    if not reply:
        raise ProviderError("Antigravity 没有返回内容")
    return reply, model_for("antigravity", tier, env)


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
        body = exc.read().decode("utf-8", errors="replace")[:500]
        raise ProviderError(f"{provider} API 返回 HTTP {exc.code}: {body}") from exc
    except urllib.error.URLError as exc:
        raise ProviderError(f"无法连接 {provider} API: {exc.reason}") from exc
    return parse_response(provider, data), spec.model
