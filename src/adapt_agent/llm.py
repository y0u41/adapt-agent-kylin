"""OpenAI 兼容 LLM 客户端（M2）。

只依赖标准库：urllib + json。
- 默认关闭；`ADAPT_LLM=on` 才启用；
- 默认 DeepSeek OpenAI 兼容接口，API 模型 `deepseek-flash`（DeepSeek V4.1 Flash）；
- 超时/重试/调用上限/JSON 解析/审计；
- 任何失败都返回 `fallback=True`，由调用方回退规则版。
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Callable, Tuple, Union

from .audit import LLMCallAudit, sha256_text
from .context import redact

DEFAULT_PROVIDER = "deepseek"
DEFAULT_BASE_URL = "https://api.deepseek.com/v1"
DEFAULT_MODEL = "deepseek-flash"

Transport = Callable[[str, dict, dict, int], Tuple[int, Union[dict, str]]]


@dataclass
class LLMConfig:
    enabled: bool = False
    provider: str = DEFAULT_PROVIDER
    base_url: str = DEFAULT_BASE_URL
    model: str = DEFAULT_MODEL
    api_key: str = ""
    timeout: int = 40
    retries: int = 2
    max_calls: int = 6
    temperature: float = 0.0
    backoff: float = 0.5

    @classmethod
    def from_env(cls, env: dict | None = None) -> "LLMConfig":
        env = dict(os.environ if env is None else env)
        enabled = env.get("ADAPT_LLM", "off").strip().lower() in {"1", "on", "true", "yes"}
        try:
            timeout = int(env.get("ADAPT_LLM_TIMEOUT", "40"))
        except ValueError:
            timeout = 40
        try:
            retries = int(env.get("ADAPT_LLM_RETRIES", "2"))
        except ValueError:
            retries = 2
        try:
            max_calls = int(env.get("ADAPT_LLM_MAX_CALLS", "6"))
        except ValueError:
            max_calls = 6
        return cls(
            enabled=enabled,
            provider=env.get("ADAPT_LLM_PROVIDER", DEFAULT_PROVIDER),
            base_url=env.get("ADAPT_LLM_BASE_URL", DEFAULT_BASE_URL).rstrip("/"),
            model=env.get("ADAPT_LLM_MODEL", DEFAULT_MODEL),
            api_key=env.get("ADAPT_LLM_API_KEY", ""),
            timeout=max(1, timeout),
            retries=max(0, retries),
            max_calls=max(1, max_calls),
        )

    @property
    def available(self) -> bool:
        return bool(self.enabled and self.api_key and self.base_url and self.model)

    def public_dict(self) -> dict:
        """给报告/审计的公开配置，不含 key。"""
        return {
            "enabled": self.enabled,
            "provider": self.provider,
            "base_url": self.base_url,
            "model": self.model,
            "timeout": self.timeout,
            "retries": self.retries,
            "max_calls": self.max_calls,
            "api_key_set": bool(self.api_key),
        }


@dataclass
class LLMResult:
    ok: bool
    data: dict | None = None
    error: str = ""
    status: str = "ok"
    fallback: bool = False
    call_id: str = ""
    latency_ms: int = 0
    attempts: int = 0
    tokens: dict = field(default_factory=lambda: {"prompt": 0, "completion": 0})


def _parse_json_content(content: str) -> dict:
    text = (content or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start < 0 or end <= start:
            raise
        value = json.loads(text[start:end + 1])
    if not isinstance(value, dict):
        raise ValueError("模型输出不是 JSON 对象")
    return value


def _error_text(body: dict | str) -> str:
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, dict):
            return str(error.get("message") or error.get("type") or error)[:300]
        return str(error or body)[:300]
    return str(body)[:300]


def _default_transport(url: str, payload: dict, headers: dict, timeout: int) -> tuple[int, dict | str]:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8", errors="replace")
            try:
                return response.status, json.loads(raw)
            except json.JSONDecodeError:
                return response.status, raw
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            return exc.code, json.loads(raw)
        except json.JSONDecodeError:
            return exc.code, raw


class LLMClient:
    def __init__(
        self,
        config: LLMConfig,
        audit: LLMCallAudit | None = None,
        transport: Transport | None = None,
    ) -> None:
        self.config = config
        self.audit = audit
        self.transport = transport or _default_transport
        self.calls = 0

    def complete_json(
        self,
        system: str,
        user: str,
        phase: str,
        request_fields: list[str],
        request_preview: str,
    ) -> LLMResult:
        if not self.config.available:
            return LLMResult(
                ok=False,
                error="LLM 未启用或缺少 api key",
                status="skipped",
                fallback=True,
            )
        if self.calls >= self.config.max_calls:
            return LLMResult(
                ok=False,
                error="超过 ADAPT_LLM_MAX_CALLS=%s" % self.config.max_calls,
                status="budget_exceeded",
                fallback=True,
            )

        call_id = self.audit.next_call_id() if self.audit else "llm-local-%d" % (self.calls + 1)
        url = self.config.base_url.rstrip("/") + "/chat/completions"
        payload = {
            "model": self.config.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": self.config.temperature,
            "response_format": {"type": "json_object"},
        }
        headers = {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + self.config.api_key,
        }
        preview_clean, redaction_counts = redact(request_preview)
        if self.audit:
            self.audit.add_redaction(redaction_counts)

        last_error = ""
        last_status = "error"
        started = time.monotonic()
        attempts = 0
        for attempt in range(1, self.config.retries + 2):
            attempts = attempt
            try:
                status_code, body = self.transport(url, payload, headers, self.config.timeout)
            except Exception as exc:  # noqa: BLE001 - 网络异常统一回退
                last_error = "%s: %s" % (type(exc).__name__, exc)
                last_status = "timeout" if "timeout" in str(exc).lower() else "transport_error"
                if attempt <= self.config.retries:
                    time.sleep(self.config.backoff * attempt)
                    continue
                break

            if 200 <= status_code < 300:
                try:
                    content = body["choices"][0]["message"]["content"]  # type: ignore[index]
                    data = _parse_json_content(content)
                except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError) as exc:
                    last_error = "响应不是合法 JSON: %s" % exc
                    last_status = "invalid_json"
                    if attempt <= self.config.retries:
                        time.sleep(self.config.backoff * attempt)
                        continue
                    break
                latency = int((time.monotonic() - started) * 1000)
                self.calls += 1
                usage = body.get("usage", {}) if isinstance(body, dict) else {}
                tokens = {
                    "prompt": int(usage.get("prompt_tokens", 0) or 0),
                    "completion": int(usage.get("completion_tokens", 0) or 0),
                }
                if self.audit:
                    self.audit.record(
                        call_id=call_id,
                        phase=phase,
                        request_fields=request_fields,
                        request_preview=preview_clean,
                        request_sha256=sha256_text(json.dumps(payload, sort_keys=True)),
                        status="ok",
                        latency_ms=latency,
                        response_summary=json.dumps(data, ensure_ascii=False)[:300],
                        tokens=tokens,
                        fallback=False,
                        attempts=attempts,
                    )
                return LLMResult(
                    ok=True,
                    data=data,
                    status="ok",
                    fallback=False,
                    call_id=call_id,
                    latency_ms=latency,
                    attempts=attempts,
                    tokens=tokens,
                )

            last_error = "HTTP %s: %s" % (status_code, _error_text(body))
            last_status = "http_error"
            if status_code in {408, 429, 500, 502, 503, 504} and attempt <= self.config.retries:
                time.sleep(self.config.backoff * attempt)
                continue
            break

        latency = int((time.monotonic() - started) * 1000)
        self.calls += 1
        clean_error, _ = redact(last_error, max_chars=300)
        if self.config.api_key:
            clean_error = clean_error.replace(self.config.api_key, "<redacted-key>")
        if self.audit:
            self.audit.record(
                call_id=call_id,
                phase=phase,
                request_fields=request_fields,
                request_preview=preview_clean,
                request_sha256=sha256_text(json.dumps(payload, sort_keys=True)),
                status=last_status,
                latency_ms=latency,
                response_summary="",
                fallback=True,
                attempts=attempts,
                error=clean_error,
            )
        return LLMResult(
            ok=False,
            error=clean_error,
            status=last_status,
            fallback=True,
            call_id=call_id,
            latency_ms=latency,
            attempts=attempts,
        )
