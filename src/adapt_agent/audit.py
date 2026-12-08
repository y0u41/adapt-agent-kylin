"""LLM 调用审计：每次调用一行 JSONL，便于离线核查与合规扫描。

原则：
- 只记录字段名、脱敏预览、哈希、耗时、状态；
- 永远不写 API key、原始 prompt、源码、完整日志；
- 即使调用失败也写一行，`status` 说明原因。
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class LLMCallAudit:
    def __init__(self, root: str | Path, provider: str, model: str) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "llm-calls.jsonl"
        self.redaction_path = self.root / "redaction-report.json"
        self.provider = provider
        self.model = model
        self._seq = 0
        self._records: list[dict] = []
        self._redaction: dict[str, int] = {}

    def next_call_id(self) -> str:
        self._seq += 1
        return "llm-%04d" % self._seq

    def record(
        self,
        call_id: str,
        phase: str,
        request_fields: list[str],
        request_preview: str,
        request_sha256: str,
        status: str,
        latency_ms: int,
        response_summary: str = "",
        tokens: dict | None = None,
        fallback: bool = False,
        attempts: int = 1,
        error: str = "",
    ) -> dict:
        item = {
            "call_id": call_id,
            "ts": _now(),
            "phase": phase,
            "provider": self.provider,
            "model": self.model,
            "prompt_version": "m2-v1",
            "request_fields": list(request_fields),
            "request_preview": request_preview,
            "request_sha256": request_sha256,
            "latency_ms": latency_ms,
            "status": status,
            "response_summary": response_summary[:300],
            "tokens": tokens or {"prompt": 0, "completion": 0},
            "fallback": fallback,
            "attempts": attempts,
            "error": error[:300],
        }
        self._records.append(item)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")
        return item

    def add_redaction(self, counts: dict[str, int]) -> None:
        for key, value in counts.items():
            if value:
                self._redaction[key] = self._redaction.get(key, 0) + int(value)

    def write_redaction_report(self, extra: dict | None = None) -> Path:
        report = {
            "generated_at": _now(),
            "provider": self.provider,
            "model": self.model,
            "calls": len(self._records),
            "counts": dict(sorted(self._redaction.items())),
            "rules": {
                "absolute_path": "绝对路径 -> 文件名",
                "url": "URL -> <url>",
                "token": "≥24 位字母数字串 -> <redacted-token>",
                "email": "邮箱 -> <email>",
                "ipv4": "IPv4 -> <ip>",
            },
        }
        if extra:
            report.update(extra)
        self.redaction_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return self.redaction_path

    def summary(self) -> dict:
        ok = sum(1 for r in self._records if r.get("status") == "ok")
        failed = len(self._records) - ok
        fallback = sum(1 for r in self._records if r.get("fallback"))
        return {
            "calls": len(self._records),
            "ok": ok,
            "failed": failed,
            "fallback": fallback,
            "provider": self.provider,
            "model": self.model,
        }
