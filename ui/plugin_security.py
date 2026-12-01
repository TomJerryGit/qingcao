# -*- coding: utf-8 -*-
"""插件包完整性与签名校验、市场安全状态（从 ui/plugin_client.py 抽出）

抽出的原因：`ui/plugin_client.py` 触到架构棘轮上限（1,410 行），而这些
函数本身就是一组内聚的"安全展示/校验"逻辑，独立成模块更清晰。
`ui/plugin_client.py` 会把名字导入回来，既有导入路径保持不变。
"""

import hashlib
import os
from typing import Tuple


def plugin_bytes_sha256(data: bytes) -> str:
    """返回插件包 SHA256（小写十六进制）"""
    return hashlib.sha256(data).hexdigest()


def verify_plugin_signature(
    data: bytes,
    expected_hash: str = "",
    signature: str = "",
    signature_algo: str = "",
    key_env: str = "QINGCAO_PLUGIN_SIGNING_KEY",
) -> Tuple[bool, str]:
    """校验插件包完整性/签名（v2.16：SHA256 + HMAC/Ed25519，fail closed）"""
    actual = plugin_bytes_sha256(data)
    if expected_hash and actual.lower() != expected_hash.lower():
        return (False, "文件哈希校验失败")
    if signature:
        algo = (signature_algo or "").lower()
        if algo == "ed25519":
            from core.plugin_signature import verify_signature_envelope

            return verify_signature_envelope(data, signature)
        import hmac

        key = os.environ.get(key_env, "")
        if not key:
            return (False, "未配置签名密钥（%s），拒绝安装" % key_env)
        expected = hmac.new(
            key.encode("utf-8"), actual.encode("ascii"), hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(expected, signature.lower()):
            return (False, "签名校验失败")
    return (True, "ok")


def plugin_signature_status(info) -> str:
    """市场 UI 用：插件安全状态文本（v2.16）"""
    try:
        from core.plugin_signature import is_revoked

        if is_revoked(getattr(info, "name", "")):
            return "已吊销"
    except Exception:
        pass
    algo = (getattr(info, "signature_algo", "") or "").lower()
    if not getattr(info, "signature", ""):
        return "未签名（仅 SHA256 校验和）" if getattr(info, "file_hash", "") else "无签名"
    if algo == "ed25519":
        return "Ed25519 签名"
    return "HMAC 签名"


SECURITY_FILTERS = [
    ("all", "全部安全状态"),
    ("ed25519", "仅 Ed25519 签名"),
    ("hmac", "仅 HMAC 签名"),
    ("sha256", "仅 SHA256 校验和"),
    ("unsigned", "未签名"),
    ("revoked", "已吊销"),
]


def plugin_security_bucket(info) -> str:
    """安全状态分类（v2.17 市场筛选）"""
    try:
        from core.plugin_signature import is_revoked

        if is_revoked(getattr(info, "name", "")):
            return "revoked"
    except Exception:
        pass
    algo = (getattr(info, "signature_algo", "") or "").lower()
    if not getattr(info, "signature", ""):
        return "sha256" if getattr(info, "file_hash", "") else "unsigned"
    return "ed25519" if algo == "ed25519" else "hmac"


def plugin_source_badge(info) -> str:
    """来源徽章：官方 / 本地 / 第三方（v2.17）"""
    if getattr(info, "installed", False):
        return "本地"
    if getattr(info, "verified", False) or getattr(info, "featured", False):
        return "官方"
    return "第三方"


def filter_plugins_by_security(plugins, mode):
    """按安全状态筛选插件列表（v2.17）"""
    if not mode or mode == "all":
        return list(plugins)
    return [p for p in plugins if plugin_security_bucket(p) == mode]
