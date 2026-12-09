"""OpenAI-compatible Chat Completions client (BenchRouter per-task routes or direct OpenRouter).

* Activated (default; ``OPENROUTER_BASE_URL=https://api.benchrouter.com/v1``): auth is
  ``BENCHROUTER_API_KEY`` (Bearer) and each task sends its unprefixed BenchRouter route
  id (``benchrouter-task-complexity-benchmark/<task-slug>``) as the outbound ``model``,
  per .benchrouter/SETUP_README.md section 6.  The served model comes back in
  ``response.model``.
* Direct OpenRouter (``OPENROUTER_BASE_URL=https://openrouter.ai/api/v1``):
  ``OPENROUTER_API_KEY`` and the incumbent model id ``x-ai/grok-4.6`` in ``model``.

Requests are non-streaming OpenAI Chat Completions.

Secrets are read from the environment only (optionally a local ``.env`` or the file
named by ``BENCHROUTER_ENV_FILE``); nothing is logged or written to results.
"""

from __future__ import annotations

import json
import os
import socket
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
BENCHROUTER_BASE_URL = "https://api.benchrouter.com/v1"
DEFAULT_MODEL = "x-ai/grok-4.6"  # incumbent / direct-OpenRouter fallback
USER_AGENT = "http-client/1.0"  # generic UA (raw urllib UA is edge-blocked: Cloudflare 1010)

# Fallback estimate (x-ai/grok-4.6 list price, USD per million tokens) used only when
# neither the response nor a served-model price table gives a cost.
PROMPT_USD_PER_MTOK = 2.0
COMPLETION_USD_PER_MTOK = 6.0


class TransportError(RuntimeError):
    """Network/5xx/429 failure: safe to retry (no model output was produced)."""


class LLMHTTPError(RuntimeError):
    def __init__(self, code: int, body: str) -> None:
        super().__init__(f"LLM HTTP {code}: {body[:400]}")
        self.code = code
        self.body = body


def _load_dotenv_file(path: Path) -> None:
    if not path.is_file():
        return
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def load_env() -> None:
    """Process env wins; then repo-local .env; then $BENCHROUTER_ENV_FILE if set."""
    _load_dotenv_file(Path(__file__).resolve().parents[1] / ".env")
    extra = os.environ.get("BENCHROUTER_ENV_FILE")
    if extra:
        _load_dotenv_file(Path(extra))


def estimate_cost_usd(prompt_tokens: int | None, completion_tokens: int | None,
                      prompt_per_mtok: float = PROMPT_USD_PER_MTOK, completion_per_mtok: float = COMPLETION_USD_PER_MTOK) -> float | None:
    if prompt_tokens is None and completion_tokens is None:
        return None
    return (float(prompt_tokens or 0) * prompt_per_mtok + float(completion_tokens or 0) * completion_per_mtok) / 1_000_000.0


def is_benchrouter_base(base_url: str) -> bool:
    return "api.benchrouter.com" in (base_url or "")


class OpenRouterClient:
    def __init__(self, api_key: str | None = None, base_url: str | None = None, model: str | None = None,
                 http_referer: str | None = None, x_title: str | None = None, timeout_s: float = 120.0) -> None:
        load_env()
        self.base_url = (base_url or os.environ.get("OPENROUTER_BASE_URL") or BENCHROUTER_BASE_URL).rstrip("/")
        if api_key:
            self.api_key = api_key
        elif is_benchrouter_base(self.base_url):
            self.api_key = os.environ.get("BENCHROUTER_API_KEY", "").strip()
        else:
            self.api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
        self.model = model or os.environ.get("OPENROUTER_MODEL") or DEFAULT_MODEL
        self.http_referer = http_referer or os.environ.get("OPENROUTER_HTTP_REFERER", "https://github.com/BenchRouter/evals")
        self.x_title = x_title or os.environ.get("OPENROUTER_X_TITLE", "benchrouter-task-complexity-benchmark")
        self.timeout_s = timeout_s

    @property
    def activated(self) -> bool:
        return is_benchrouter_base(self.base_url)

    def chat_completions(self, messages: list[dict[str, Any]], *, model: str | None = None, route: str | None = None,
                         max_tokens: int = 512, temperature: float = 0.0, tools: list[dict[str, Any]] | None = None,
                         extra: dict[str, Any] | None = None) -> dict[str, Any]:
        if not self.api_key:
            raise RuntimeError("BENCHROUTER_API_KEY is not set" if self.activated else "OPENROUTER_API_KEY is not set")
        payload: dict[str, Any] = {"messages": messages, "max_tokens": max_tokens, "temperature": temperature, "stream": False}
        if self.activated:
            if not route:
                raise RuntimeError("activated BenchRouter call requires a route id")
            payload["model"] = route  # unprefixed route id as the outbound model
        else:
            payload["model"] = model or self.model
            payload["usage"] = {"include": True}  # OpenRouter returns usage.cost
        if tools:
            payload["tools"] = tools
        if extra:
            payload.update(extra)
        req = urllib.request.Request(f"{self.base_url}/chat/completions", data=json.dumps(payload).encode("utf-8"), method="POST")
        req.add_header("Authorization", f"Bearer {self.api_key}")
        req.add_header("Content-Type", "application/json")
        req.add_header("User-Agent", USER_AGENT)
        req.add_header("HTTP-Referer", self.http_referer)
        req.add_header("X-Title", self.x_title)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                body = resp.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            if e.code == 429 or e.code >= 500:
                raise TransportError(f"LLM HTTP {e.code}: {err_body[:300]}") from e
            raise LLMHTTPError(e.code, err_body) from e
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError) as e:
            raise TransportError(f"transport: {type(e).__name__}: {e}") from e
        try:
            data = json.loads(body)
        except json.JSONDecodeError as e:
            raise TransportError(f"non-JSON response body ({len(body)} bytes)") from e
        if isinstance(data, dict) and data.get("error") and not data.get("choices"):
            err = data["error"]
            code = err.get("code") if isinstance(err, dict) else None
            if isinstance(code, int) and (code == 429 or code >= 500):
                raise TransportError(f"upstream error {code}: {str(err)[:300]}")
            raise LLMHTTPError(int(code) if isinstance(code, int) else 400, json.dumps(err)[:400])
        return data

    @staticmethod
    def extract_text(response: dict[str, Any]) -> str:
        choices = response.get("choices") or []
        if not choices:
            return ""
        msg = choices[0].get("message") or {}
        content = msg.get("content")
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts = []
            for block in content:
                if isinstance(block, dict) and block.get("type") == "text":
                    parts.append(str(block.get("text") or ""))
                elif isinstance(block, str):
                    parts.append(block)
            return "".join(parts)
        return "" if content is None else str(content)

    @staticmethod
    def extract_usage(response: dict[str, Any], price: dict[str, float] | None = None) -> dict[str, Any]:
        usage = response.get("usage") or {}
        prompt = usage.get("prompt_tokens")
        completion = usage.get("completion_tokens")
        reported = usage.get("cost")
        if isinstance(reported, (int, float)):
            cost, source = float(reported), "reported"
        elif price:
            cost, source = estimate_cost_usd(prompt, completion, price["prompt"], price["completion"]), "served_model_price"
        else:
            cost, source = estimate_cost_usd(prompt, completion), "incumbent_price_estimate"
        return {"prompt_tokens": prompt, "completion_tokens": completion, "total_tokens": usage.get("total_tokens"),
                "cost_usd": cost, "cost_source": source if cost is not None else None}
