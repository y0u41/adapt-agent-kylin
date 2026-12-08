import json

from adapt_agent.audit import LLMCallAudit
from adapt_agent.llm import LLMClient, LLMConfig


def _audit(tmp_path):
    return LLMCallAudit(tmp_path / "audit", "deepseek", "DeepSeek V4.1 Flash 1017")


def test_config_from_env_defaults():
    config = LLMConfig.from_env({})
    assert config.enabled is False
    assert config.provider == "deepseek"
    assert config.base_url == "https://api.deepseek.com/v1"
    assert config.model == "DeepSeek V4.1 Flash 1017"


def test_config_from_env_enabled():
    config = LLMConfig.from_env(
        {
            "ADAPT_LLM": "on",
            "ADAPT_LLM_API_KEY": "secret-key",
            "ADAPT_LLM_TIMEOUT": "10",
            "ADAPT_LLM_MAX_CALLS": "3",
        }
    )
    assert config.available is True
    assert config.timeout == 10
    assert config.max_calls == 3


def test_client_success_writes_audit_without_key(tmp_path):
    audit = _audit(tmp_path)

    def transport(url, payload, headers, timeout):
        assert url.endswith("/chat/completions")
        assert payload["model"] == "DeepSeek V4.1 Flash 1017"
        return 200, {
            "choices": [{"message": {"content": json.dumps({"ok": True})}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5},
        }

    config = LLMConfig(enabled=True, api_key="secret-key", max_calls=2)
    client = LLMClient(config, audit=audit, transport=transport)
    result = client.complete_json(
        system="s", user='{"missing": ["libusb"]}', phase="plan", request_fields=["missing"], request_preview='{"missing": ["libusb"]}'
    )
    assert result.ok is True
    assert result.data == {"ok": True}
    assert result.tokens == {"prompt": 10, "completion": 5}

    text = audit.path.read_text(encoding="utf-8")
    assert "secret-key" not in text
    row = json.loads(text.splitlines()[0])
    assert row["model"] == "DeepSeek V4.1 Flash 1017"
    assert row["status"] == "ok"
    assert row["request_fields"] == ["missing"]


def test_client_retries_invalid_json_then_falls_back(tmp_path):
    audit = _audit(tmp_path)
    calls = {"n": 0}

    def transport(url, payload, headers, timeout):
        calls["n"] += 1
        return 200, {"choices": [{"message": {"content": "not json"}}]}

    config = LLMConfig(enabled=True, api_key="k", retries=1, backoff=0, max_calls=2)
    client = LLMClient(config, audit=audit, transport=transport)
    result = client.complete_json("s", "u", "diagnose", ["error"], "{}")
    assert result.ok is False
    assert result.fallback is True
    assert result.status == "invalid_json"
    assert calls["n"] == 2
    row = json.loads(audit.path.read_text(encoding="utf-8").splitlines()[0])
    assert row["status"] == "invalid_json"
    assert row["fallback"] is True


def test_client_http_error_does_not_leak_key(tmp_path):
    audit = _audit(tmp_path)

    def transport(url, payload, headers, timeout):
        return 401, {"error": {"message": "bad key secret-key"}}

    config = LLMConfig(enabled=True, api_key="secret-key", retries=0, backoff=0)
    client = LLMClient(config, audit=audit, transport=transport)
    result = client.complete_json("s", "u", "plan", ["missing"], "{}")
    assert result.ok is False
    assert result.status == "http_error"
    text = audit.path.read_text(encoding="utf-8")
    assert "secret-key" not in text


def test_client_budget_limit(tmp_path):
    audit = _audit(tmp_path)
    config = LLMConfig(enabled=True, api_key="k", max_calls=1, backoff=0)
    client = LLMClient(
        config,
        audit=audit,
        transport=lambda *args: (200, {"choices": [{"message": {"content": "{}"}}]}),
    )
    assert client.complete_json("s", "u", "plan", [], "{}").ok is True
    second = client.complete_json("s", "u", "plan", [], "{}")
    assert second.ok is False
    assert second.status == "budget_exceeded"
