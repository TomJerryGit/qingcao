#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
青草编辑器 (QingCao Editor)
============================
开发者：TomJerry
邮箱：1265338136@qq.com
青草枯荣，野火重生。

本文件为青草编辑器的启动入口，包含：
- 国际化设置（core.i18n）
- 全局异常处理与崩溃上报（core.crash_reporter）
- 便携模式检测
- 启动画面
- 主窗口延迟加载
- 崩溃恢复检测（旧版 backup/autosave_*）
- 自动备份恢复（backup/autosave 目录）
- 首次启动向导（ui.first_run_wizard）
- 自动更新检查（core.updater）
- 遥测（core.telemetry）
- 主题加载（infrastructure.theme_loader）
- 日志轮转
- 命令行参数解析
- 会话恢复

修复记录:
- setup_locale: 拆分为 _detect_language + 加载逻辑，独立处理
  "PyQt5 缺失"与"core.i18n 导入失败"两类异常（P3-5）。
  之前两类异常混在同一个 try 中，PyQt5 缺失时回退路径会二次
  import PyQt5 而再次失败。
- setQuitOnLastWindowClosed: 从 False 改为 True（P0）。
  原值与 closeEvent 中未显式 quit() 的组合导致应用"关不掉"。
- deferred_init: 新增草稿恢复调用（P0-2）。生产者
  `core/document.py::_save_draft` 每 60 秒写 backup/drafts/*.draft，
  但读取端 `SessionManager.check_and_recover_drafts()` 原先**零调用点**
  —— 只写不读，崩溃后未保存正文 100% 丢失。现已接线（见
  `_render_recovered_drafts` / `_notify_draft_recovery`）。

导出（HTML / Markdown / PDF）已接在 `ui/mixins/capability_panels_mixin.py`，
调用 `core.exporter`；此段旧「待接线契约」已删除，避免误导。
"""

import atexit
import datetime
import os
import shutil
import sys
import time
import traceback


__all__ = [n for n in dir() if not n.startswith("__")]
