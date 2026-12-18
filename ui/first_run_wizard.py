# -*- coding: utf-8 -*-
"""首次启动向导"""

import io
import os

from PyQt5.QtCore import QSettings, Qt
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QRadioButton,
    QSpinBox,
    QVBoxLayout,
    QWizard,
    QWizardPage,
)


class WelcomePage(QWizardPage):
    """欢迎页"""

    def __init__(self):
        super().__init__()
        self.setTitle("欢迎使用青草编辑器")
        self.setSubTitle("青草枯荣，野火重生。")

        layout = QVBoxLayout(self)

        # Logo
        # E2 修复：emoji 被 GBK 编辑器写坏成 ?，去掉 emoji 前缀
        logo = QLabel("(Q)")
        logo.setAlignment(Qt.AlignCenter)
        logo.setStyleSheet("font-size: 64px;")
        layout.addWidget(logo)

        # 说明
        desc = QLabel(
            "感谢您使用青草编辑器！\n\n"
            "本向导将帮助您完成初始配置，只需 1 分钟。\n"
            "所有设置都可以在之后随时修改。"
        )
        desc.setWordWrap(True)
        desc.setStyleSheet("font-size: 13px; color: #555; padding: 20px;")
        layout.addWidget(desc)

        layout.addStretch()


class LanguagePage(QWizardPage):
    """界面语言说明页（不再提供切换）

    决策（i18n）：原先是"选择界面语言"的单选页，但国际化实际**完全无效**
    （UI 无一条 `tr()`、`.qm` 路径拼错、翻译仅 49 条），切到 English 后界面
    依然是全中文 —— 属于会让用户当场失望的假开关。

    现在改为**如实告知**：当前仅提供简体中文，并在页面上说明原因；
    `get_language()` 保留以兼容既有调用方，恒返回 "zh_CN"。
    """

    def __init__(self):
        super().__init__()
        self.setTitle("界面语言")
        self.setSubTitle("当前版本仅提供简体中文界面。")

        layout = QVBoxLayout(self)

        note = QLabel(
            "青草编辑器的界面目前<b>仅支持简体中文</b>。<br><br>"
            "其它语言的翻译尚未完成，因此这里不提供语言切换 —— "
            "与其给一个「切了没反应」的选项，不如如实说明。<br><br>"
            "如果你希望参与翻译，欢迎提交 PR。"
        )
        note.setWordWrap(True)
        note.setObjectName("language_note")
        layout.addWidget(note)
        layout.addStretch()

    def get_language(self):
        """恒返回简体中文（保留方法以兼容既有调用方）"""
        return "zh_CN"


class ThemePage(QWizardPage):
    """主题选择页"""

    def __init__(self):
        super().__init__()
        self.setTitle("选择主题")
        self.setSubTitle("选择您喜欢的配色方案。")

        layout = QVBoxLayout(self)

        group = QGroupBox("主题")
        group_layout = QVBoxLayout(group)

        self.theme_group = QButtonGroup(self)

        themes = [
            ("dark_night", "暗夜", "深色主题，适合夜间使用"),
            ("light_clean", "晨曦", "浅色主题，适合白天使用"),
            ("eye_protect", "护眼", "绿色主题，减少眼睛疲劳"),
            ("high_contrast", "高对比度", "极高对比度，适合视力较弱用户"),
        ]

        for i, (code, name, desc) in enumerate(themes):
            radio = QRadioButton(f"{name} - {desc}")
            radio.setProperty("code", code)
            self.theme_group.addButton(radio, i)
            group_layout.addWidget(radio)
            if i == 0:
                radio.setChecked(True)

        layout.addWidget(group)
        layout.addStretch()

    def get_theme(self):
        btn = self.theme_group.checkedButton()
        return btn.property("code") if btn else "dark_night"


class FontPage(QWizardPage):
    """字体选择页"""

    def __init__(self):
        super().__init__()
        self.setTitle("选择字体")
        self.setSubTitle("选择编辑器字体和字号。")

        layout = QFormLayout(self)

        # 字体
        self.font_combo = QComboBox()
        fonts = [
            "Consolas",
            "Fira Code",
            "JetBrains Mono",
            "Cascadia Code",
            "Source Code Pro",
            "Microsoft YaHei Mono",
            "Courier New",
        ]
        self.font_combo.addItems(fonts)
        layout.addRow("字体:", self.font_combo)

        # 字号
        self.font_size = QSpinBox()
        self.font_size.setRange(8, 32)
        self.font_size.setValue(12)
        self.font_size.setSuffix(" pt")
        layout.addRow("字号:", self.font_size)

        # 预览
        preview_group = QGroupBox("预览")
        preview_layout = QVBoxLayout(preview_group)
        self.preview_label = QLabel('def hello():\n    print("Hello, 青草！")\n    return 42')
        self.preview_label.setFont(QFont("Consolas", 12))
        self.preview_label.setStyleSheet(
            "background-color: #1e1e1e; color: #d4d4d4; padding: 10px; border-radius: 4px;"
        )
        preview_layout.addWidget(self.preview_label)
        layout.addRow(preview_group)

        # 连接信号更新预览
        self.font_combo.currentTextChanged.connect(self._update_preview)
        self.font_size.valueChanged.connect(self._update_preview)

    def _update_preview(self):
        font = QFont(self.font_combo.currentText(), self.font_size.value())
        self.preview_label.setFont(font)

    def get_font_family(self):
        return self.font_combo.currentText()

    def get_font_size(self):
        return self.font_size.value()


class KeymapPage(QWizardPage):
    """快捷键方案选择页"""

    def __init__(self):
        super().__init__()
        self.setTitle("快捷键方案")
        self.setSubTitle("选择快捷键布局。")

        layout = QVBoxLayout(self)

        group = QGroupBox("方案")
        group_layout = QVBoxLayout(group)

        self.keymap_group = QButtonGroup(self)

        schemes = [
            ("default", "青草默认", "默认的快捷键布局"),
            ("vscode", "VSCode 兼容", "使用 VSCode 风格的快捷键"),
            ("sublime", "Sublime Text 兼容", "使用 Sublime 风格的快捷键"),
            ("vim", "Vim 模式", "使用 Vim 风格的操作"),
        ]

        for i, (code, name, desc) in enumerate(schemes):
            radio = QRadioButton(f"{name} - {desc}")
            radio.setProperty("code", code)
            self.keymap_group.addButton(radio, i)
            group_layout.addWidget(radio)
            if i == 0:
                radio.setChecked(True)

        layout.addWidget(group)
        layout.addStretch()

    def get_scheme(self):
        btn = self.keymap_group.checkedButton()
        return btn.property("code") if btn else "default"


class PluginsPage(QWizardPage):
    """常用插件选择页"""

    def __init__(self):
        super().__init__()
        self.setTitle("常用插件")
        self.setSubTitle("选择需要的内置插件（之后可在插件管理中调整）。")
        layout = QVBoxLayout(self)
        self._checks = {}
        for name, label in (
            ("line_sort", "行排序"),
            ("json_formatter", "JSON 格式化"),
            ("wordcount", "字数统计"),
            ("markdown_preview", "Markdown 预览"),
            ("logtail", "日志监视"),
            ("todo_panel", "TODO 面板"),
        ):
            cb = QCheckBox(label)
            cb.setChecked(True)
            self._checks[name] = cb
            layout.addWidget(cb)
        layout.addStretch()

    def get_plugins(self):
        return [k for k, cb in self._checks.items() if cb.isChecked()]


class SamplePage(QWizardPage):
    """示例文件页"""

    def __init__(self):
        super().__init__()
        self.setTitle("示例文件")
        self.setSubTitle("可选：打开一个示例快速开始。")
        layout = QVBoxLayout(self)
        self.open_check = QCheckBox("启动后打开示例文件")
        self.open_check.setChecked(True)
        layout.addWidget(self.open_check)
        self.kind = QComboBox()
        self.kind.addItem("Python 示例", "python")
        self.kind.addItem("Markdown 示例", "markdown")
        self.kind.addItem("纯文本示例", "text")
        layout.addWidget(self.kind)
        layout.addStretch()

    def get_sample(self):
        if not self.open_check.isChecked():
            return ""
        return self.kind.currentData()


class FinishPage(QWizardPage):
    """完成页"""

    def __init__(self):
        super().__init__()
        self.setTitle("设置完成")
        self.setSubTitle('点击"完成"开始使用。')

        layout = QVBoxLayout(self)

        info = QLabel(
            "接下来 5 分钟：\n"
            "  1. 按 F5 运行示例文件\n"
            "  2. 修改示例后按 Ctrl+S 保存\n"
            "  3. Ctrl+Shift+P 打开命令面板\n"
            "  4. Ctrl+Shift+F 全局搜索\n"
            "  5. 视图 → 主题，切换外观\n\n"
            '所有设置都可以在"工具 → 首选项"中修改。\n\n'
            "青草枯荣，野火重生。"
        )
        info.setWordWrap(True)
        info.setStyleSheet("font-size: 13px; line-height: 1.8;")
        layout.addWidget(info)

        self.auto_update_cb = QCheckBox("启用自动检查更新")
        self.auto_update_cb.setChecked(True)
        layout.addWidget(self.auto_update_cb)

        layout.addStretch()

    def is_auto_update(self):
        return self.auto_update_cb.isChecked()

    def is_telemetry(self):
        # Lite/免费版默认不采集遥测
        return False


class FirstRunWizard(QWizard):
    """首次启动向导"""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("青草编辑器 - 首次启动向导")
        self.resize(600, 500)
        self.setWizardStyle(QWizard.ModernStyle)

        # 添加页面
        self.welcome_page = WelcomePage()
        self.language_page = LanguagePage()
        self.theme_page = ThemePage()
        self.font_page = FontPage()
        self.keymap_page = KeymapPage()
        self.plugins_page = PluginsPage()
        self.sample_page = SamplePage()
        self.finish_page = FinishPage()

        self.addPage(self.welcome_page)
        self.addPage(self.language_page)
        self.addPage(self.theme_page)
        self.addPage(self.font_page)
        self.addPage(self.keymap_page)
        self.addPage(self.plugins_page)
        self.addPage(self.sample_page)
        self.addPage(self.finish_page)

        # 样式
        self.setStyleSheet("""
            QWizard { background-color: #1e1e1e; color: #d4d4d4; }
            QWizardPage { background-color: #1e1e1e; color: #d4d4d4; }
            QLabel { color: #d4d4d4; }
            QGroupBox { color: #d4d4d4; border: 1px solid #3c3c3c;
                        border-radius: 4px; margin-top: 8px; padding-top: 8px; }
            QGroupBox::title { color: #7ec850; }
            QRadioButton { color: #d4d4d4; padding: 4px; }
            QCheckBox { color: #d4d4d4; padding: 4px; }
            QComboBox, QSpinBox {
                background-color: #3c3c3c; color: #d4d4d4;
                border: 1px solid #555; border-radius: 3px; padding: 4px;
            }
            QPushButton {
                background-color: #0e639c; color: white;
                border: none; border-radius: 3px; padding: 6px 16px;
                min-width: 80px;
            }
            QPushButton:hover { background-color: #1177bb; }
            QPushButton:disabled { background-color: #3c3c3c; color: #666; }
        """)


def should_show_wizard():
    """检查是否需要显示向导"""
    settings = QSettings("QingCao", "Editor")
    return not settings.value("first_run_completed", False, type=bool)


def mark_wizard_completed():
    """标记向导已完成"""
    settings = QSettings("QingCao", "Editor")
    settings.setValue("first_run_completed", True)
    settings.sync()


def apply_wizard_settings(wizard):
    """应用向导设置"""
    from app.preferences import Preferences

    prefs = Preferences()

    # 语言
    prefs.set("language", wizard.language_page.get_language())

    # 主题
    prefs.set("theme_name", wizard.theme_page.get_theme())

    # 字体
    prefs.set("font_family", wizard.font_page.get_font_family())
    prefs.set("font_size", wizard.font_page.get_font_size())

    # 快捷键方案
    prefs.set("keymap_scheme", wizard.keymap_page.get_scheme())

    # 高级选项
    prefs.set("check_update", wizard.finish_page.is_auto_update())
    prefs.set("telemetry", wizard.finish_page.is_telemetry())

    prefs.sync()


def _samples_dir():
    """向导示例目录；QINGCAO_SAMPLES_DIR 可覆盖（测试隔离用，不写仓库 data/）。"""
    override = os.environ.get("QINGCAO_SAMPLES_DIR")
    if override:
        return override
    return os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "samples"
    )


def apply_wizard_selections(window, wizard):
    """应用插件选择（下次启动生效）并打开示例文件。"""

    from PyQt5.QtCore import QSettings

    plugins = []
    try:
        plugins = wizard.plugins_page.get_plugins()
    except Exception:
        pass
    if plugins:
        s = QSettings("QingCao", "Plugins")
        disabled = s.value("disabled", [], type=list)
        if isinstance(disabled, str):
            disabled = [disabled] if disabled else []
        disabled = [x for x in disabled if x not in plugins]
        s.setValue("disabled", disabled)

    sample = ""
    try:
        sample = wizard.sample_page.get_sample()
    except Exception:
        pass
    if not sample:
        return None
    samples = {
        "python": (
            "sample.py",
            "def main():\n    print('Hello, QingCao!')\n\n\nif __name__ == '__main__':\n    main()\n",
        ),
        "markdown": ("sample.md", "# 青草编辑器\n\n这是 Markdown 示例。\n"),
        "text": ("sample.txt", "这是青草编辑器的示例文本。\n"),
    }
    name, content = samples.get(sample, samples["text"])
    base = _samples_dir()
    os.makedirs(base, exist_ok=True)
    path = os.path.join(base, name)
    io.open(path, "w", encoding="utf-8", newline="\n").write(content)
    try:
        window.tabs.open_file(path)
        window.status_bar.showMessage(
            "5 分钟上手：按 F5 运行示例，Ctrl+S 保存，Ctrl+Shift+P 命令面板", 8000)
    except Exception:
        pass
    return path
