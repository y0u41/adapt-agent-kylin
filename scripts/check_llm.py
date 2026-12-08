#!/usr/bin/env python3
"""LLM 配置自检：确认 key / base_url / model 能返回合法 JSON。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT / "src", ROOT):
    if (candidate / "adapt_agent").is_dir():
        if str(candidate) not in sys.path:
            sys.path.insert(0, str(candidate))
        break

from adapt_agent.llm import LLMClient, LLMConfig  # noqa: E402


def main() -> int:
    config = LLMConfig.from_env()
    if not config.available:
        print(
            json.dumps(
                {
                    "ok": False,
                    "reason": "LLM 未启用或缺少 ADAPT_LLM_API_KEY",
                    "config": config.public_dict(),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 2
    client = LLMClient(config)
    result = client.complete_json(
        "你是连通性测试器。只输出 JSON。",
        '返回 {"ok": true}',
        "smoke",
        ["smoke"],
        '{"smoke": true}',
    )
    print(
        json.dumps(
            {
                "ok": result.ok,
                "status": result.status,
                "error": result.error,
                "model": config.model,
                "provider": config.provider,
                "base_url": config.base_url,
                "data": result.data,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
