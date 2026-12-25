"""OpenAI 兼容 LLM 客户端（M2）。

只依赖标准库：urllib + json。
- 默认关闭；`ADAPT_LLM=on` 才启用；
- 默认 DeepSeek OpenAI 兼容接口，API 模型 `deepseek-flash`（DeepSeek V4.1 Flash）；
- 超时/重试/调用上限/JSON 解析/审计；
- 任何失败都返回 `fallback=True`，由调用方回退规则版；
- 支持本地 env 文件（不进 bundle/提交包）：`$ADAPT_ENV_FILE` → `./adapt.env` →
  工具目录/仓库根 `adapt.env` → `~/.config/adapt-agent/env`；已 export 的变量优先；
  文件不存在时行为与只读环境变量完全一致。
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Tuple, Union

from .audit import LLMCallAudit, sha256_text
from .context import redact

DEFAULT_PROVIDER = "deepseek"
DEFAULT_BASE_URL = "https://api.deepseek.com/v1"
DEFAULT_MODEL = "deepseek-flash"

Transport = Callable[[str, dict, dict, int], Tuple[int, Union[dict, str]]]


def _parse_env_file(path: Path) -> dict[str, str]:
    """解析简单的 KEY=VALUE / export KEY=VALUE 本地配置文件。"""
    values: dict[str, str] = {}
    try:
        lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except OSError:
        return values
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not key:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key] = value
    return values


def _local_env_candidates() -> list[Path]:
    """本地模型配置文件候选路径；均不随 adapt-bundle / 提交包分发。"""
    candidates: list[Path] = []
    explicit = os.environ.get("ADAPT_ENV_FILE", "").strip()
    if explicit:
        candidates.append(Path(explicit).expanduser())
    candidates.append(Path.cwd() / "adapt.env")
    here = Path(__file__).resolve()
    # 仓库布局 src/adapt_agent/llm.py：parents[2] 是仓库根；
    # bundle 布局 adapt_agent/llm.py：parents[1] 是工具根。
    if len(here.parents) > 1:
        candidates.append(here.parents[1] / "adapt.env")
    if len(here.parents) > 2:
        candidates.append(here.parents[2] / "adapt.env")
    candidates.append(Path.home() / ".config" / "adapt-agent" / "env")
    unique: list[Path] = []
    for path in candidates:
        if path not in unique:
            unique.append(path)
    return unique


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
        if env is None:
            env = dict(os.environ)
            for candidate in _local_env_candidates():
                if candidate.is_file():
                    for key, value in _parse_env_file(candidate).items():
                        env.setdefault(key, value)
                    break
        else:
            env = dict(env)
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


def _error_text(body: dict | str | None) -> str:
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


def _parse_json_content_from(body: dict | str | None):
    """从响应体里取 JSON；失败时返回异常对象，由调用方决定重试还是退出。"""
    try:
        assert isinstance(body, dict)
        return _parse_json_content(body["choices"][0]["message"]["content"])
    except (KeyError, IndexError, TypeError, ValueError, AssertionError) as exc:
        return exc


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

    def _request(
        self,
        url: str,
        payload: dict,
        headers: dict,
        timeout: int,
        transport: Transport,
    ) -> tuple[int, dict | str | None, str]:
        """一次模型调用；异常统一转成错误文本，不让网络问题冒出去。"""
        try:
            status, body = transport(url, payload, headers, timeout)
            return status, body, ""
        except Exception as exc:  # noqa: BLE001 - 网络异常统一回退
            return 0, None, "%s: %s" % (type(exc).__name__, exc)

    def _record_call(
        self,
        call_id: str,
        phase: str,
        request_fields: list[str],
        request_preview: str,
        request_sha256: str,
        status: str,
        latency_ms: int,
        attempts: int,
        *,
        response_summary: str = "",
        tokens: dict | None = None,
        fallback: bool = True,
        error: str = "",
    ) -> None:
        if not self.audit:
            return
        self.audit.record(
            call_id=call_id,
            phase=phase,
            request_fields=request_fields,
            request_preview=request_preview,
            request_sha256=request_sha256,
            status=status,
            latency_ms=latency_ms,
            response_summary=response_summary[:300],
            tokens=tokens or {"prompt": 0, "completion": 0},
            fallback=fallback,
            attempts=attempts,
            error=error[:300],
        )

    def _success(self, call_id, phase, request_fields, preview, request_sha256,
                 data: dict, usage: dict, attempts: int, latency: int) -> LLMResult:
        self.calls += 1
        tokens = {
            "prompt": int(usage.get("prompt_tokens", 0) or 0),
            "completion": int(usage.get("completion_tokens", 0) or 0),
        }
        self._record_call(
            call_id, phase, request_fields, preview, request_sha256,
            "ok", latency, attempts,
            response_summary=json.dumps(data, ensure_ascii=False), tokens=tokens, fallback=False,
        )
        return LLMResult(
            ok=True, data=data, status="ok", fallback=False,
            call_id=call_id, latency_ms=latency, attempts=attempts, tokens=tokens,
        )

    def _failure(self, call_id, phase, request_fields, preview, request_sha256,
                 last_error: str, last_status: str, attempts: int, latency: int) -> LLMResult:
        self.calls += 1
        clean_error, _ = redact(last_error, max_chars=300)
        if self.config.api_key:
            clean_error = clean_error.replace(self.config.api_key, "<redacted-key>")
        self._record_call(
            call_id, phase, request_fields, preview, request_sha256,
            last_status, latency, attempts, error=clean_error,
        )
        return LLMResult(
            ok=False, error=clean_error, status=last_status, fallback=True,
            call_id=call_id, latency_ms=latency, attempts=attempts,
        )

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
        request_sha256 = sha256_text(json.dumps(payload, sort_keys=True))

        last_error = ""
        last_status = "error"
        started = time.monotonic()
        attempts = 0
        for attempt in range(1, self.config.retries + 2):
            attempts = attempt
            status_code, body, transport_error = self._request(
                url, payload, headers, self.config.timeout, self.transport
            )
            if transport_error:
                last_error = transport_error
                last_status = "timeout" if "timeout" in transport_error.lower() else "transport_error"
                if attempt <= self.config.retries:
                    time.sleep(self.config.backoff * attempt)
                    continue
                break

            if 200 <= status_code < 300:
                parsed = _parse_json_content_from(body)
                if isinstance(parsed, Exception):
                    last_error = "响应不是合法 JSON: %s" % parsed
                    last_status = "invalid_json"
                    if attempt <= self.config.retries:
                        time.sleep(self.config.backoff * attempt)
                        continue
                    break
                return self._success(
                    call_id, phase, request_fields, preview_clean, request_sha256,
                    parsed,
                    body.get("usage", {}) if isinstance(body, dict) else {},
                    attempts,
                    int((time.monotonic() - started) * 1000),
                )

            last_error = "HTTP %s: %s" % (status_code, _error_text(body))
            last_status = "http_error"
            if status_code in {408, 429, 500, 502, 503, 504} and attempt <= self.config.retries:
                time.sleep(self.config.backoff * attempt)
                continue
            break

        return self._failure(
            call_id, phase, request_fields, preview_clean, request_sha256,
            last_error, last_status, attempts, int((time.monotonic() - started) * 1000),
        )
