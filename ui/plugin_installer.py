# -*- coding: utf-8 -*-
"""插件包解压与安装落盘（从 ui/plugin_client.py 抽出）

抽出的原因：`plugin_client.py` 已顶到架构棘轮上限（1,410 行），
而这段逻辑是**安全关键**的独立单元（ZIP 成员校验、路径越界、顶层目录
不可信），单独成文件后既便于单测，也让调用方一眼看清边界。
"""

import os
import shutil
import tempfile
import zipfile
from typing import Tuple

from ui.plugin_input_validation import (
    is_safe_plugin_name,
    is_within,
    unsafe_zip_member,
)


PLUGIN_TYPE_THEME = "theme"


def extract_plugin(
    data: bytes, target_dir: str, plugin_name: str, plugin_type: str
) -> Tuple[bool, str]:
    """把插件包（ZIP 字节）解压到 target_dir，返回 (成功, 错误信息)

    安全约束（注册表内容不可信）：
      * 插件名必须通过白名单（会参与路径拼接）；
      * ZIP 成员名不得含绝对路径/盘符/`..`；
      * 顶层目录名同样校验后再用于 `shutil.move`；
      * 每个目标路径都要用 `is_within` 复核，防越界写。
    """
    if not is_safe_plugin_name(plugin_name):
        return (False, "插件名不合法：%r" % (plugin_name,))
    try:
        # 写入临时文件
        with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as tmp:
            tmp.write(data)
            tmp_path = tmp.name

        try:
            # 解压
            with zipfile.ZipFile(tmp_path, "r") as zf:
                # 检查压缩包结构
                names = zf.namelist()

                # 成员名先整体过滤：绝对路径/盘符/`..` 一律拒绝。
                # 不依赖解压实现内部的清洗行为（zipfile 的净化随版本变化）。
                for _n in names:
                    if unsafe_zip_member(_n):
                        return (False, "压缩包含非法路径：%s" % str(_n)[:80])

                # 判断是否包含顶层目录
                top_level = set()
                for name in names:
                    parts = name.split("/")
                    if parts:
                        top_level.add(parts[0])

                # 如果只有一个顶层目录且是插件名，则解压后移动
                if len(top_level) == 1:
                    top_dir = list(top_level)[0]
                    # 顶层目录名同样不可信：若取到 `..`，
                    # 下面的 shutil.move 会从临时目录的父目录搬东西
                    if not is_safe_plugin_name(top_dir):
                        return (False, "压缩包顶层目录名不合法：%r" % (top_dir,))
                    if top_dir == plugin_name or top_dir.endswith("/"):
                        # 直接解压到 target_dir
                        extract_dir = target_dir
                    else:
                        # 解压到临时目录，然后移动
                        extract_dir = tempfile.mkdtemp()
                        zf.extractall(extract_dir)
                        final_dir = os.path.join(target_dir, plugin_name)
                        if not is_within(target_dir, final_dir):
                            return (False, "目标路径越界")

                        if os.path.exists(final_dir):
                            shutil.rmtree(final_dir)

                        shutil.move(os.path.join(extract_dir, top_dir), final_dir)
                        shutil.rmtree(extract_dir, ignore_errors=True)

                        # 这里不能再 unlink 临时 zip：`with zipfile.ZipFile(...)`
                        # 仍持有句柄，Windows 上必然 WinError 32（另一个程序正在
                        # 使用此文件）→ 整个安装被 except 吞成"解压失败"。
                        # 清理统一由下面的 finally 负责。
                        return (True, "")

                # 解压到目标目录
                if plugin_type == PLUGIN_TYPE_THEME:
                    # 主题文件是单个 JSON，直接复制到 themes 目录
                    for name in names:
                        if name.endswith(".json"):
                            with zf.open(name) as src:
                                content = src.read()
                            theme_file = os.path.join(target_dir, os.path.basename(name))
                            with open(theme_file, "wb") as dst:
                                dst.write(content)
                else:
                    # 插件解压到子目录
                    extract_to = os.path.join(target_dir, plugin_name)
                    if not is_within(target_dir, extract_to):
                        return (False, "目标路径越界")
                    if os.path.exists(extract_to):
                        shutil.rmtree(extract_to)
                    os.makedirs(extract_to, exist_ok=True)

                    for name in names:
                        # 双保险：成员名已在上面整体校验过
                        if unsafe_zip_member(name):
                            continue
                        zf.extract(name, extract_to)

        finally:
            try:
                os.unlink(tmp_path)
            except Exception:
                pass

        return (True, "")

    except zipfile.BadZipFile:
        return (False, "压缩包格式错误")
    except Exception as e:
        return (False, f"解压失败: {e}")
