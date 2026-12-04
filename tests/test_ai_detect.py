# -*- coding: utf-8 -*-
"""AI 配置自动识别（本地服务 + 环境变量凭据）"""

from plugins.ai_assistant.ai_detect import (
    detect_config,
    detect_env_credentials,
    parse_models,
    probe_local,
    suggest,
)


def test_parse_models_shapes():
    assert parse_models(
        "ollama", {"models": [{"name": "llama3.2:1b"}, {"name": "qwen2.5:1.5b"}]}
    ) == [
        "llama3.2:1b",
        "qwen2.5:1.5b",
    ]
    assert parse_models("openai", {"data": [{"id": "gpt-4o"}, {"id": "gpt-4o-mini"}]}) == [
        "gpt-4o",
        "gpt-4o-mini",
    ]
    assert parse_models("openai", {"models": []}) == []
    assert parse_models("ollama", None) == []


def test_probe_local_skips_unreachable():
    def fake_get(url, timeout):
        if "11434" in url:
            return {"models": [{"name": "llama3.2:1b"}]}
        return None

    found = probe_local(getter=fake_get)
    assert len(found) == 1
    assert found[0]["provider"] == "ollama"
    assert found[0]["base_url"].endswith(":11434/v1")
    assert found[0]["models"] == ["llama3.2:1b"]


def test_detect_env_credentials():
    env = {
        "OPENAI_API_KEY": "sk-test",
        "DEEPSEEK_API_KEY": "  ",
        "DASHSCOPE_API_KEY": "dash",
    }
    creds = detect_env_credentials(env)
    assert [c["provider"] for c in creds] == ["openai", "qwen"]
    assert creds[0]["api_key"] == "sk-test"


def test_suggest_prefers_local_with_models():
    servers = [
        {"provider": "ollama", "label": "Ollama", "base_url": "http://x/v1", "models": ["m1"]}
    ]
    creds = [{"provider": "openai", "env": "OPENAI_API_KEY", "api_key": "sk"}]
    pick = suggest(servers, creds)
    assert pick["source"] == "local"
    assert pick["provider"] == "ollama"
    assert pick["model"] == "m1"


def test_suggest_falls_back_to_env():
    pick = suggest([], [{"provider": "deepseek", "env": "DEEPSEEK_API_KEY", "api_key": "k"}])
    assert pick["source"] == "env"
    assert pick["provider"] == "deepseek"
    assert pick["api_key"] == "k"


def test_detect_config_returns_all_parts():
    def fake_get(url, timeout):
        return {"data": [{"id": "local-model"}]} if "1234" in url else None

    out = detect_config(getter=fake_get, environ={"OPENAI_API_KEY": "sk"})
    assert out["servers"] and out["servers"][0]["label"] == "LM Studio"
    assert out["credentials"] and out["credentials"][0]["provider"] == "openai"
    assert out["suggestion"]["provider"] == "openai"
    assert out["suggestion"]["model"] == "local-model"
