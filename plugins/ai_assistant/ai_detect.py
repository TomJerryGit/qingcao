# -*- coding: utf-8 -*-
"""AI 服务自动识别（本地服务 + 环境变量凭据）

设计目标：**自动识别只是「填写辅助」，手工配置永远可用**。
识别失败或结果不对时，用户仍可手动选择 Provider、模型、Base URL 与 Key。

识别范围：
  * 本地常见 OpenAI 兼容服务：Ollama(11434) / LM Studio(1234) / vLLM(8000) / LocalAI(8080)
  * 环境变量里的云端凭据：OPENAI_API_KEY / DEEPSEEK_API_KEY / DASHSCOPE_API_KEY /
    MOONSHOT_API_KEY / ZHIPUAI_API_KEY / ANTHROPIC_API_KEY
"""

import json
import os
import urllib.request


DEFAULT_TIMEOUT = 1.5

# provider 用客户端已支持的 key（与 core.ai_client 保持一致）
LOCAL_ENDPOINTS = [
    {
        "provider": "ollama",
        "label": "Ollama",
        "base_url": "http://127.0.0.1:11434/v1",
        "probe": "http://127.0.0.1:11434/api/tags",
        "kind": "ollama",
    },
    {
        "provider": "openai",
        "label": "LM Studio",
        "base_url": "http://127.0.0.1:1234/v1",
        "probe": "http://127.0.0.1:1234/v1/models",
        "kind": "openai",
    },
    {
        "provider": "openai",
        "label": "vLLM",
        "base_url": "http://127.0.0.1:8000/v1",
        "probe": "http://127.0.0.1:8000/v1/models",
        "kind": "openai",
    },
    {
        "provider": "openai",
        "label": "LocalAI",
        "base_url": "http://127.0.0.1:8080/v1",
        "probe": "http://127.0.0.1:8080/v1/models",
        "kind": "openai",
    },
]

ENV_CREDENTIALS = [
    ("openai", "OPENAI_API_KEY"),
    ("deepseek", "DEEPSEEK_API_KEY"),
    ("qwen", "DASHSCOPE_API_KEY"),
    ("moonshot", "MOONSHOT_API_KEY"),
    ("zhipu", "ZHIPUAI_API_KEY"),
    ("claude", "ANTHROPIC_API_KEY"),
]


def get_json(url, timeout=DEFAULT_TIMEOUT):
    """GET 一个 JSON 接口；失败返回 None（探测必须静默失败）。"""
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read(1024 * 1024).decode("utf-8", "replace"))
    except Exception:
        return None


def parse_models(kind, payload):
    """从两种常见响应里提取模型名。"""
    if not isinstance(payload, dict):
        return []
    if kind == "ollama":
        return [m.get("name", "") for m in payload.get("models") or [] if m.get("name")]
    data = payload.get("data")
    if isinstance(data, list):
        return [m.get("id", "") for m in data if isinstance(m, dict) and m.get("id")]
    return []


def probe_local(endpoints=None, timeout=DEFAULT_TIMEOUT, getter=None):
    """探测本地服务，返回可用项（含模型列表）。"""
    getter = getter or get_json
    found = []
    for ep in endpoints or LOCAL_ENDPOINTS:
        payload = getter(ep["probe"], timeout)
        if payload is None:
            continue
        found.append(
            {
                "provider": ep["provider"],
                "label": ep["label"],
                "base_url": ep["base_url"],
                "models": parse_models(ep["kind"], payload),
            }
        )
    return found


def detect_env_credentials(environ=None):
    """读取环境变量里的云端凭据（只返回存在且非空的）。"""
    env = os.environ if environ is None else environ
    found = []
    for provider, name in ENV_CREDENTIALS:
        value = (env.get(name) or "").strip()
        if value:
            found.append({"provider": provider, "env": name, "api_key": value})
    return found


def suggest(servers, credentials):
    """给出一份推荐填充方案。

    优先级：本地服务（有模型）> 本地服务（无模型）> 环境变量凭据。
    """
    for s in servers:
        if s.get("models"):
            return {
                "source": "local",
                "provider": s["provider"],
                "label": s.get("label", ""),
                "base_url": s["base_url"],
                "model": s["models"][0],
                "models": list(s["models"]),
                "api_key": "",
            }
    if servers:
        s = servers[0]
        return {
            "source": "local",
            "provider": s["provider"],
            "label": s.get("label", ""),
            "base_url": s["base_url"],
            "model": "",
            "models": [],
            "api_key": "",
        }
    if credentials:
        c = credentials[0]
        return {
            "source": "env",
            "provider": c["provider"],
            "label": c["env"],
            "base_url": "",
            "model": "",
            "models": [],
            "api_key": c["api_key"],
        }
    return None


def detect_config(timeout=DEFAULT_TIMEOUT, getter=None, environ=None):
    """完整识别：返回 {servers, credentials, suggestion}。"""
    servers = probe_local(timeout=timeout, getter=getter)
    credentials = detect_env_credentials(environ)
    return {
        "servers": servers,
        "credentials": credentials,
        "suggestion": suggest(servers, credentials),
    }
