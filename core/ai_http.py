# -*- coding: utf-8 -*-
"""AI HTTP 宿主代理（B3 试点）：网络请求从插件代码移到宿主受控函数。"""

import json
import urllib.parse
import urllib.request


class AIHTTPError(RuntimeError):
    pass


# 审计 V-2：宿主代理必须自己设上限，不能信任服务端返回的长度
MAX_RESPONSE_BYTES = 4 * 1024 * 1024
MAX_STREAM_BYTES = 8 * 1024 * 1024


def request_json(url, headers=None, json_data=None, timeout=60):
    """POST JSON，返回 {status, text, json}；仅允许 http/https。"""
    parsed = urllib.parse.urlparse(str(url))
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise AIHTTPError("invalid AI URL: %s" % url)
    data = None
    hdrs = dict(headers or {})
    if json_data is not None:
        data = json.dumps(json_data).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(str(url), data=data, method="POST", headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(MAX_RESPONSE_BYTES)
            if len(raw) >= MAX_RESPONSE_BYTES:
                raise AIHTTPError(
                    "AI 响应超过上限 %d 字节，已截断" % MAX_RESPONSE_BYTES
                )
            text = raw.decode("utf-8", "replace")
            return {"status": getattr(resp, "status", 200), "text": text}
    except AIHTTPError:
        raise
    except Exception as e:
        raise AIHTTPError("AI HTTP 请求失败: %s" % e)


def stream_json(url, headers=None, json_data=None, timeout=60):
    """流式 POST，逐行 yield 文本（SSE）。"""
    parsed = urllib.parse.urlparse(str(url))
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise AIHTTPError("invalid AI URL: %s" % url)
    data = None
    hdrs = dict(headers or {})
    if json_data is not None:
        data = json.dumps(json_data).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(str(url), data=data, method="POST", headers=hdrs)
    total = 0
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            for raw in resp:
                total += len(raw)
                if total > MAX_STREAM_BYTES:
                    raise AIHTTPError(
                        "AI 流式响应超过上限 %d 字节，已中止" % MAX_STREAM_BYTES
                    )
                yield raw.decode("utf-8", "replace")
    except AIHTTPError:
        raise
    except Exception as e:
        raise AIHTTPError("AI 流式请求失败: %s" % e)
