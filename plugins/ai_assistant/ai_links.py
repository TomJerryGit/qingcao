# -*- coding: utf-8 -*-
"""外链协议判定（v2.26.45 · 审计 V-1）

实际规则已统一到 `core.safe_links`（V-6 清理时收敛）；这里保留薄封装，
避免插件在不同宿主形态下重复实现，也让既有测试与调用点不变。
"""

from core.safe_links import is_external_url_allowed


_ALLOWED_EXTERNAL_SCHEMES = ("http", "https")


def external_link_allowed(url: str) -> bool:
    """是否允许把链接交给系统浏览器（只放行 http/https）。"""
    return is_external_url_allowed(url)

