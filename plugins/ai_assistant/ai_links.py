# -*- coding: utf-8 -*-
"""外链协议判定（v2.26.45 · 审计 V-1 的纯函数部分）

单独成文件的两个原因：
1. `ai_result_dialog.py` 有 900 行架构上限，判定逻辑不该挤在 UI 文件里；
2. 纯函数便于单测，不依赖 Qt 窗口。
"""

_ALLOWED_EXTERNAL_SCHEMES = ("http", "https")


def external_link_allowed(url: str) -> bool:
    """是否允许把链接交给系统浏览器。

    AI 输出属于不可信内容：`file:`、`smb:` 或自定义协议只需一次点击，
    就可能打开本地文件、触发协议处理器或向网络位置泄露凭据。
    因此只放行 http/https。
    """
    try:
        from PyQt5.QtCore import QUrl

        parsed = QUrl(str(url or "").strip())
    except Exception:
        return False
    return parsed.isValid() and parsed.scheme().lower() in _ALLOWED_EXTERNAL_SCHEMES
