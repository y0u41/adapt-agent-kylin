from __future__ import annotations

from adapt_agent.llm import LLMConfig

LOCAL_CONFIG = "adapt" + ".env"


def _write_local(tmp_path):
    (tmp_path / LOCAL_CONFIG).write_text(
        "\n".join(
            [
                "# local test config",
                "export ADAPT_LLM=on",
                "ADAPT_LLM_PROVIDER=\"deepseek\"",
                "ADAPT_LLM_BASE_URL='https://api.example.invalid/v1/'",
                "ADAPT_LLM_MODEL=file-model",
                "ADAPT_LLM_TIMEOUT=12",
                "ADAPT_LLM_MAX_CALLS=3",
                "ADAPT_LLM_API_KEY=test-key-not-secret",
            ]
        ),
        encoding="utf-8",
    )


def test_from_env_loads_local_config_from_cwd(tmp_path, monkeypatch):
    _write_local(tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ADAPT_ENV_FILE", raising=False)
    config = LLMConfig.from_env()
    assert config.enabled is True
    assert config.available is True
    assert config.provider == "deepseek"
    assert config.base_url == "https://api.example.invalid/v1"
    assert config.model == "file-model"
    assert config.timeout == 12
    assert config.max_calls == 3
    assert config.api_key == "test-key-not-secret"
    # 公开诊断信息不能带出密钥本身
    assert "test-key-not-secret" not in str(config.public_dict())
    # 读取本地文件不应把变量写进进程环境
    import os

    assert "ADAPT_LLM_API_KEY" not in os.environ


def test_shell_env_takes_precedence_over_local_file(tmp_path, monkeypatch):
    _write_local(tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ADAPT_ENV_FILE", raising=False)
    monkeypatch.setenv("ADAPT_LLM_MODEL", "shell-model")
    monkeypatch.setenv("ADAPT_LLM_API_KEY", "shell-key")
    config = LLMConfig.from_env()
    assert config.model == "shell-model"
    assert config.api_key == "shell-key"
    # 未由 shell 覆盖的字段仍来自本地文件
    assert config.timeout == 12


def test_explicit_env_mapping_does_not_read_local_file(tmp_path, monkeypatch):
    _write_local(tmp_path)
    monkeypatch.chdir(tmp_path)
    config = LLMConfig.from_env({})
    assert config.enabled is False
    assert config.available is False
    assert config.api_key == ""
    assert config.model == "deepseek-flash"


def test_local_config_quotes_and_comments_are_parsed(tmp_path, monkeypatch):
    (tmp_path / LOCAL_CONFIG).write_text(
        "\n".join(
            [
                "   # 注释",
                "",
                "export ADAPT_LLM = on",
                "ADAPT_LLM_MODEL = \"quoted-model\"",
                "ADAPT_LLM_BASE_URL = 'https://quoted.example.invalid/v1'",
                "ADAPT_LLM_API_KEY = 'quoted-key'",
                "NO_EQUALS_LINE",
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ADAPT_ENV_FILE", raising=False)
    for key in ("ADAPT_LLM", "ADAPT_LLM_MODEL", "ADAPT_LLM_BASE_URL", "ADAPT_LLM_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    config = LLMConfig.from_env()
    assert config.enabled is True
    assert config.model == "quoted-model"
    assert config.base_url == "https://quoted.example.invalid/v1"
    assert config.api_key == "quoted-key"
