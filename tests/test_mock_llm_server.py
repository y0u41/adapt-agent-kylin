from __future__ import annotations

import json
import threading
import urllib.request

from scripts.mock_llm_server import serve


def _post(port: int, text: str) -> dict:
    body = json.dumps(
        {"model": "mock", "messages": [{"role": "user", "content": text}]}
    ).encode("utf-8")
    request = urllib.request.Request(
        "http://127.0.0.1:%d/v1/chat/completions" % port,
        data=body,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        return json.loads(response.read().decode("utf-8"))


def _start():
    server = serve(0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def _stop(server):
    server.shutdown()
    server.server_close()


def test_mock_returns_minizip_diagnosis():
    server = _start()
    try:
        port = server.server_address[1]
        result = _post(port, "Could NOT find Minizip (missing: MINIZIP_LIBRARIES)")
        content = json.loads(result["choices"][0]["message"]["content"])
        assert content["error_class"] == "E1"
        assert content["actions"][0]["packages"] == ["libminizip-dev"]
    finally:
        _stop(server)


def test_mock_returns_coverage_action():
    server = _start()
    try:
        port = server.server_address[1]
        result = _post(port, "WITH_COVERAGE requires gcovr")
        content = json.loads(result["choices"][0]["message"]["content"])
        assert content["actions"][0]["type"] == "disable_optional_feature"
    finally:
        _stop(server)


def test_mock_escalates_unknown():
    server = _start()
    try:
        port = server.server_address[1]
        result = _post(port, "something else entirely")
        content = json.loads(result["choices"][0]["message"]["content"])
        assert content["error_class"] == "E8"
        assert content["actions"][0]["type"] == "escalate"
    finally:
        _stop(server)
