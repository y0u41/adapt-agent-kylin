#!/usr/bin/env python3
"""本地 OpenAI 兼容 mock 服务，用于离线演练与测试。

不联网、不消耗额度，只返回固定的诊断 JSON，便于：
- 视频前彩排走完整链路；
- 无网络环境下验证 Planner/Diagnoser 的装配与审计。

用法：
    python scripts/mock_llm_server.py --port 8019
    export ADAPT_LLM=on ADAPT_LLM_API_KEY=mock \
           ADAPT_LLM_BASE_URL=http://127.0.0.1:8019/v1 \
           ADAPT_LLM_MODEL=mock-diagnose
"""

from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

MINIZIP = {
    "error_class": "E1",
    "error_class_name": "missing_system_package",
    "evidence": [
        {
            "file": "FindPackageHandleStandardArgs.cmake",
            "line": 71,
            "text": "Could NOT find Minizip (missing: MINIZIP_LIBRARIES MINIZIP_INCLUDE_DIR)",
        }
    ],
    "root_cause": "系统缺少 Minizip 开发包",
    "actions": [{"type": "install_package", "packages": ["libminizip-dev"]}],
    "confidence": 0.9,
}

COVERAGE = {
    "error_class": "E7",
    "error_class_name": "unsupported_feature",
    "evidence": [{"file": "CMakeLists.txt", "line": 1, "text": "WITH_COVERAGE requires gcovr"}],
    "root_cause": "覆盖率工具未安装",
    "actions": [{"type": "disable_optional_feature", "target": "WITH_COVERAGE"}],
    "confidence": 0.85,
}

ESCALATE = {
    "error_class": "E8",
    "error_class_name": "unknown",
    "evidence": [{"file": "unknown", "line": 0, "text": "mock server: no matching scenario"}],
    "root_cause": "mock 服务无法识别该请求",
    "actions": [{"type": "escalate", "reason": "mock"}],
    "confidence": 0.2,
}


def payload_for(text: str) -> dict[str, Any]:
    lowered = text.lower()
    if "coverage" in lowered or "gcovr" in lowered:
        return COVERAGE
    if "minizip" in lowered or "keeshare" in lowered:
        return MINIZIP
    return ESCALATE


class Handler(BaseHTTPRequestHandler):
    server_version = "adapt-mock/1.0"

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            body = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            body = {}
        messages = body.get("messages") or []
        text = "\n".join(str(item.get("content", "")) for item in messages if isinstance(item, dict))
        result = payload_for(text)
        response = {
            "id": "mock-0001",
            "object": "chat.completion",
            "model": body.get("model", "mock-diagnose"),
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": json.dumps(result, ensure_ascii=False)},
                    "finish_reason": "stop",
                }
            ],
            "usage": {"prompt_tokens": len(text) // 4, "completion_tokens": 64, "total_tokens": len(text) // 4 + 64},
        }
        data = json.dumps(response, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt: str, *args: Any) -> None:
        return


def serve(port: int = 8019, host: str = "127.0.0.1") -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), Handler)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="OpenAI 兼容 mock 服务")
    parser.add_argument("--port", type=int, default=8019)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args(argv)

    server = serve(args.port, args.host)
    host, port = server.server_address[:2]
    print("mock LLM: http://%s:%s/v1  (Ctrl+C 退出)" % (host, port))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
