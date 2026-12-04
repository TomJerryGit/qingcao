# -*- coding: utf-8 -*-
"""AI 宿主代理的边界（v2.26.45 · 审计 V-2）"""

import pytest

import core.ai_http as ai_http


class _FakeResp:
    def __init__(self, chunks):
        self._chunks = list(chunks)
        self.status = 200

    def read(self, n=None):
        joined = b"".join(self._chunks)
        return joined[:n] if n else joined

    def __iter__(self):
        return iter(self._chunks)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _patch(monkeypatch, resp):
    monkeypatch.setattr(ai_http.urllib.request, "urlopen", lambda *a, **k: resp)


def test_non_http_scheme_rejected():
    with pytest.raises(ai_http.AIHTTPError):
        ai_http.request_json("file:///C:/Windows/win.ini", json_data={})
    with pytest.raises(ai_http.AIHTTPError):
        list(ai_http.stream_json("ftp://example.com/x"))


def test_request_json_oversize_rejected(monkeypatch):
    _patch(monkeypatch, _FakeResp([b"x" * ai_http.MAX_RESPONSE_BYTES]))
    with pytest.raises(ai_http.AIHTTPError):
        ai_http.request_json("https://example.com/v1", json_data={})


def test_stream_oversize_aborted(monkeypatch):
    big = b"x" * (ai_http.MAX_STREAM_BYTES + 10)
    _patch(monkeypatch, _FakeResp([big]))
    with pytest.raises(ai_http.AIHTTPError):
        list(ai_http.stream_json("https://example.com/v1", json_data={}))


def test_stream_partial_then_oversize(monkeypatch):
    small = b"data: ok\n"
    big = b"x" * (ai_http.MAX_STREAM_BYTES + 10)
    _patch(monkeypatch, _FakeResp([small, big]))
    got = []
    with pytest.raises(ai_http.AIHTTPError):
        for line in ai_http.stream_json("https://example.com/v1", json_data={}):
            got.append(line)
    assert got == ["data: ok\n"]
