# -*- coding: utf-8 -*-
"""Windows 子进程窗口控制：避免 GUI 程序弹出/闪烁 CMD 窗口。

审计 2-8：原先 `main_run.py` 调用 `install_no_window_default()`，把
`subprocess.Popen` **全局替换**成自动注入 `CREATE_NO_WINDOW` 的版本。
这种做法有三个问题：

  * 影响所有第三方代码与测试；
  * 语义不透明（调用点看不出自己带着窗口标志）；
  * 某些依赖控制台的子进程会被它破坏。

现在改为**按需**在调用点传 `**hidden_kwargs()`；`install_no_window_default`
保留为已废弃的空实现，避免旧的第三方脚本 import 后出错。
"""

import os
import subprocess


CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


def hidden_kwargs():
    """返回"不弹控制台窗口"所需的 Popen/subprocess.run 关键字参数"""
    if os.name != "nt":
        return {}
    return {"creationflags": CREATE_NO_WINDOW}


def install_no_window_default():
    """已废弃：不再全局替换 subprocess.Popen（审计 2-8）。

    仅为兼容旧调用方保留；永远返回 False，表示"没有安装任何全局补丁"。
    """
    print(
        "[subprocess_utils] install_no_window_default() 已废弃："
        "请在调用点使用 **hidden_kwargs()"
    )
    return False
