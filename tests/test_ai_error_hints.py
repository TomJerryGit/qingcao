# -*- coding: utf-8 -*-
"""AI 失败提示的可操作性（404 / Ollama 模型缺失）"""


def _fake_client(provider="ollama", model="qwen2.5:7b", base_url="http://localhost:11434/v1"):
    class _Client:
        pass

    c = _Client()
    c.provider = provider
    c.model = model
    c.base_url = base_url
    c._history = []
    return c


def test_ollama_model_not_found_hint():
    from plugins.ai_assistant.ai_worker import AIWorker

    raw = 'HTTP 404: {"error":"model \\"qwen2.5:7b-coder\\" not found, try pulling it first"}'
    msg = AIWorker._friendly_error(raw, _fake_client())
    assert "qwen2.5:7b-coder" in msg
    assert "ollama list" in msg
    assert "ollama pull qwen2.5:7b-coder" in msg


def test_ollama_404_without_body_uses_configured_model():
    from plugins.ai_assistant.ai_worker import AIWorker

    msg = AIWorker._friendly_error("HTTP 404: Not Found", _fake_client(model="llama3.2"))
    assert "llama3.2" in msg
    assert "ollama pull llama3.2" in msg


def test_non_ollama_404_includes_provider_and_model():
    from plugins.ai_assistant.ai_worker import AIWorker

    client = _fake_client(provider="openai", model="gpt-4o", base_url="https://api.openai.com/v1")
    msg = AIWorker._friendly_error("HTTP 404: {'error': 'model not found'}", client)
    assert "openai" in msg
    assert "gpt-4o" in msg
    assert "base_url" in msg
