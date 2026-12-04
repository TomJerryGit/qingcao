# -*- coding: utf-8 -*-
"""外链协议过滤（审计 V-6）

统一入口：只有 http/https 允许交给系统浏览器。像 `file:`、`smb:`、`ms-msdt:`
或任意自定义协议，一次点击就可能打开本地文件、触发协议处理器或向网络位置
泄露凭据，而这些链接常常来自**第三方内容**（插件元数据、用户打开的 Markdown、
AI 输出），不能默认信任。
"""

from urllib.parse import urlparse


ALLOWED_SCHEMES = ("http", "https")


def is_external_url_allowed(url) -> bool:
    """仅 http/https 且带主机名才放行。"""
    text = str(url or "").strip()
    if not text:
        return False
    try:
        parsed = urlparse(text)
    except Exception:
        return False
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        return False
    return bool(parsed.netloc)


def open_external_url(url, parent=None, on_blocked=None) -> bool:
    """打开外链；被拦截时返回 False 并可回调提示。

    Args:
        url: 待打开的链接（str 或 QUrl）
        parent: 拦截提示对话框的父窗口
        on_blocked: 自定义拦截回调，接收原始链接字符串；默认弹一个信息框
    """
    text = url.toString() if hasattr(url, "toString") else str(url)
    if is_external_url_allowed(text):
        from PyQt5.QtCore import QUrl
        from PyQt5.QtGui import QDesktopServices

        QDesktopServices.openUrl(QUrl(text))
        return True
    if on_blocked is not None:
        on_blocked(text)
    else:
        from PyQt5.QtWidgets import QMessageBox

        QMessageBox.information(
            parent, "链接已拦截", "只允许打开 http/https 链接：\n%s" % text
        )
    return False
