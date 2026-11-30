# -*- coding: utf-8 -*-
"""统一的可操作错误提示：原因 + 下一步 + 详情 + 复制。"""
import os
import traceback


def suggestions_for(exc=None) -> list:
    """按异常类型给出可执行的下一步。"""
    if isinstance(exc, FileNotFoundError):
        return ["确认文件/目录存在且未被移动", "检查路径是否含 OneDrive/网络盘", "重新打开项目"]
    if isinstance(exc, PermissionError):
        return ["关闭占用该文件的程序", "检查文件是否只读", "尝试另存到用户目录"]
    if isinstance(exc, ModuleNotFoundError):
        return ["安装缺失依赖：pip install -r requirements.txt", "重启编辑器"]
    if isinstance(exc, UnicodeDecodeError):
        return ["用其他编码打开文件（UTF-8 / GBK）", "检查文件是否损坏"]
    if isinstance(exc, TimeoutError):
        return ["检查网络/命令是否卡住", "增大超时后重试"]
    if isinstance(exc, OSError):
        return ["确认路径存在且可写", "查看日志获取详细系统错误"]
    return ["查看详情/日志定位具体行", "重试；若复现请导出崩溃日志"]


def format_detail(exc) -> str:
    try:
        return "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    except Exception:
        return str(exc)


def show_actionable_error(parent, title, message, detail="", suggestions=None, log_path=""):
    """显示错误框：原因 + 下一步 + 可复制详情 + 可选日志。"""
    try:
        from PyQt5.QtCore import QUrl
        from PyQt5.QtGui import QDesktopServices
        from PyQt5.QtWidgets import QApplication, QMessageBox, QPushButton

        box = QMessageBox(parent)
        box.setWindowTitle(title)
        box.setIcon(QMessageBox.Critical)
        box.setText(message)
        tips = suggestions or suggestions_for(None)
        box.setInformativeText("下一步：\n" + "\n".join("• " + s for s in tips))
        if detail:
            box.setDetailedText(detail)
        copy_btn = QPushButton("复制详情")
        box.addButton(copy_btn, QMessageBox.ActionRole)
        close_btn = box.addButton("关闭", QMessageBox.AcceptRole)
        box.setDefaultButton(close_btn)
        if log_path and os.path.isfile(log_path):
            log_btn = QPushButton("打开日志")
            box.addButton(log_btn, QMessageBox.ActionRole)
            def _open_log():
                QDesktopServices.openUrl(QUrl.fromLocalFile(log_path))
            log_btn.clicked.connect(_open_log)
        def _copy():
            QApplication.clipboard().setText(
                message + "\n\n" + (detail or "") + "\n\n" + "\n".join(tips))
            copy_btn.setText("已复制")
        copy_btn.clicked.connect(_copy)
        box.exec_()
        return box
    except Exception:
        return None
