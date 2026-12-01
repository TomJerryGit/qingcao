# -*- coding: utf-8 -*-
"""插件市场的远端输入校验（从 ui/plugin_client.py 抽出）

注册表 JSON 属于**不可信数据**：它决定安装路径、pip 命令与 TLS 行为。
这些校验原先混在 1500 行的 `plugin_client.py` 里，抽出来既便于单测，
也让 `plugin_client.py` 回到架构棘轮的白名单上限之内。
"""

import os
import re


# 插件名会参与安装路径拼接（os.path.join + rmtree + extract），
# 必须以白名单约束，否则 `..\..\Startup\x` 这类名字可写出 plugins/ 之外。
_PLUGIN_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")

# pip 依赖只允许 "包名[extras]版本约束"。否则注册表能塞
# `--index-url http://evil` 或直接 URL（pip 会下载并执行构建后端）。
_VERSION_SPEC = r"(==|>=|<=|~=|!=|>|<)[A-Za-z0-9.*+!_-]+"
_DEPENDENCY_RE = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._-]*"                               # 包名
    r"(\[[A-Za-z0-9._,-]+\])?"                                   # 可选 extras
    r"((" + _VERSION_SPEC + r")(,(" + _VERSION_SPEC + r"))*)?$"   # 可选版本约束
)


def resolve_registry_tls() -> bool:
    """注册表 HTTPS 校验设置：**始终开启**（审计 2-7）

    注册表下发的是可执行代码（插件包），因此不允许关闭证书校验。
    历史上存在 `QINGCAO_REGISTRY_VERIFY_TLS=0` 与 QSettings
    `registry_verify_tls` 两个开关；现在即使显式要求关闭也会被忽略，
    只打印一条告警 —— 否则一次 MITM 就能把"安装插件"变成"装木马"。
    """
    wants_insecure = os.environ.get("QINGCAO_REGISTRY_VERIFY_TLS") == "0"
    if not wants_insecure:
        try:
            from PyQt5.QtCore import QSettings

            wants_insecure = not bool(
                QSettings("QingCao", "Editor").value(
                    "registry_verify_tls", True, type=bool
                )
            )
        except Exception:
            wants_insecure = False
    if wants_insecure:
        print(
            "[PluginStore] 已忽略「关闭 TLS 校验」的配置："
            "注册表下发的是可执行代码，必须校验证书"
        )
    return True


def is_safe_plugin_name(name: str) -> bool:
    """插件名白名单（与加载期 plugin_loader_common 的规则一致）"""
    return bool(_PLUGIN_NAME_RE.match(str(name or "").strip()))


def is_safe_dependency(spec: str) -> bool:
    """依赖声明白名单：拒绝 pip 选项、直接 URL、本地路径等"""
    return bool(_DEPENDENCY_RE.match(str(spec or "").strip()))


def is_within(base_dir: str, target: str) -> bool:
    """target 规范化后必须位于 base_dir 内（防 `..` 与绝对路径逃逸）"""
    try:
        base = os.path.normcase(os.path.realpath(base_dir))
        path = os.path.normcase(os.path.realpath(target))
        return path == base or path.startswith(base + os.sep)
    except Exception:
        return False


def unsafe_zip_member(name: str) -> bool:
    """ZIP 成员名是否含绝对路径/`..`/盘符等逃逸写法"""
    raw = str(name or "")
    if raw.startswith(("/", "\\")) or ":" in raw:
        return True
    parts = raw.replace("\\", "/").split("/")
    return ".." in parts
