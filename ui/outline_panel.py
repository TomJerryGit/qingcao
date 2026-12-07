# -*- coding: utf-8 -*-
# ruff: noqa: F401, F403, F405,F811
"""大纲面板（v2.24 拆分：common/symbols/tree/panel）。"""

from ui.outline_common import *  # noqa: F401,F403,F405
from ui.outline_symbols import *  # noqa: F401,F403,F405
from ui.outline_tree import OutlineTree  # noqa: F401


class OutlinePanel(QDockWidget):
    """
    符号大纲面板（合并版，P3-8）。

    展示当前文件的函数、类、变量等符号。

    参数:
        main_window: 主窗口（用于访问 tabs）
        parent: 父控件
        enhanced: True 启用增强功能:
                  - 面包屑导航（显示当前光标所在符号路径）
                  - 类型筛选（只看类/函数/方法/...）
                  - 排序切换（按行号/名称/类型）
                  - 跟随光标高亮当前符号
                  - 3 列树（符号 / 行 / 类型）
                  False 时仅显示基础功能（2 列树）。

    信号:
        symbol_clicked(int): 符号点击（行号）
        symbol_selected(str, int): 符号选中（名称, 行号）
    """

    symbol_clicked = pyqtSignal(int)
    symbol_selected = pyqtSignal(str, int)

    def __init__(self, main_window=None, parent=None, enhanced: bool = False):
        super().__init__("大纲", parent or main_window)

        self.main_window = main_window
        self._enhanced = bool(enhanced)

        # 标题（增强模式下加后缀，便于用户识别）
        if self._enhanced:
            self.setWindowTitle("大纲 (增强)")

        # 解析器
        self.parser = SymbolParser()

        # 当前文件
        self._current_filepath: Optional[str] = None
        self._current_language: str = ""

        # 当前解析出的符号（顶层）
        self._current_symbols: List[SymbolNode] = []

        # 筛选与排序（仅增强模式使用）
        self._current_filter: str = "all"
        self._current_sort: str = "line"

        # 更新定时器（防抖）
        self._update_timer = QTimer(self)
        self._update_timer.setSingleShot(True)
        self._update_timer.setInterval(UPDATE_DELAY_MS)
        self._update_timer.timeout.connect(self._do_update)

        # 设置属性
        self.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)
        self.setObjectName("OutlinePanel")

        # 构建 UI
        self._build_ui()

        # 连接信号
        self._connect_signals()

    # ========================================================
    # UI 构建
    # ========================================================
    def _build_ui(self):
        """构建 UI"""
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 顶部工具栏
        toolbar = QWidget()
        toolbar.setStyleSheet("background-color: #2d2d2d; border-bottom: 1px solid #3c3c3c;")
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(4, 4, 4, 4)
        toolbar_layout.setSpacing(4)

        # 刷新按钮
        self.refresh_btn = QToolButton()
        self.refresh_btn.setText("🔄")
        self.refresh_btn.setToolTip("刷新 (F5)")
        self.refresh_btn.setFixedSize(22, 22)
        self.refresh_btn.clicked.connect(self._do_update)
        toolbar_layout.addWidget(self.refresh_btn)

        # 折叠全部按钮
        self.collapse_btn = QToolButton()
        self.collapse_btn.setText("⊟")
        self.collapse_btn.setToolTip("折叠全部")
        self.collapse_btn.setFixedSize(22, 22)
        self.collapse_btn.clicked.connect(self._collapse_all)
        toolbar_layout.addWidget(self.collapse_btn)

        # 展开全部按钮
        self.expand_btn = QToolButton()
        self.expand_btn.setText("⊞")
        self.expand_btn.setToolTip("展开全部")
        self.expand_btn.setFixedSize(22, 22)
        self.expand_btn.clicked.connect(self._expand_all)
        toolbar_layout.addWidget(self.expand_btn)

        toolbar_layout.addStretch()

        # 筛选下拉（仅增强模式）
        self.filter_combo: Optional[QComboBox] = None
        if self._enhanced:
            self.filter_combo = QComboBox()
            self.filter_combo.setToolTip("按符号类型筛选")
            self.filter_combo.setFixedWidth(90)
            for key, name in FILTER_CATEGORIES.items():
                self.filter_combo.addItem(name, key)
            self.filter_combo.currentIndexChanged.connect(self._on_filter_changed)
            toolbar_layout.addWidget(self.filter_combo)

        # 排序下拉（仅增强模式）
        self.sort_combo: Optional[QComboBox] = None
        if self._enhanced:
            self.sort_combo = QComboBox()
            self.sort_combo.setToolTip("排序方式")
            self.sort_combo.setFixedWidth(90)
            for key, name in SORT_OPTIONS.items():
                self.sort_combo.addItem(name, key)
            self.sort_combo.currentIndexChanged.connect(self._on_sort_changed)
            toolbar_layout.addWidget(self.sort_combo)

        layout.addWidget(toolbar)

        # 搜索栏
        search_bar = QWidget()
        search_bar.setStyleSheet("background-color: #2d2d2d; border-bottom: 1px solid #3c3c3c;")
        sb_layout = QHBoxLayout(search_bar)
        sb_layout.setContentsMargins(4, 2, 4, 2)
        sb_layout.setSpacing(4)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("过滤符号...")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self._on_search_changed)
        sb_layout.addWidget(self.search_edit, 1)

        layout.addWidget(search_bar)

        # 面包屑（仅增强模式）
        self.breadcrumb_label: Optional[QLabel] = None
        if self._enhanced:
            self.breadcrumb_label = QLabel("")
            self.breadcrumb_label.setStyleSheet(
                "background-color: #2d2d2d; "
                "color: #7ec850; font-size: 11px; "
                "padding: 4px 8px; "
                "border-bottom: 1px solid #3c3c3c;"
            )
            self.breadcrumb_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
            layout.addWidget(self.breadcrumb_label)

        # 符号树
        self.tree = OutlineTree(enhanced=self._enhanced)
        self.tree.symbol_activated.connect(self._on_symbol_activated)
        if self._enhanced:
            self.tree.itemClicked.connect(self._on_item_clicked)
        layout.addWidget(self.tree, 1)

        # 状态栏
        self.status_label = QLabel("")
        self.status_label.setStyleSheet(
            "background-color: #2d2d2d; color: #888; "
            "font-size: 11px; padding: 2px 8px; "
            "border-top: 1px solid #3c3c3c;"
        )
        self.status_label.setFixedHeight(20)
        layout.addWidget(self.status_label)

        self.setWidget(container)

        # 应用样式
        self._apply_style()

    def refresh_theme(self, theme):
        """主题变更时刷新样式（v3.0）"""
        try:
            from infrastructure.theme_loader import adapt_qss_colors

            if not hasattr(self, "_original_qss") or not self._original_qss:
                self._original_qss = self.styleSheet()
            if self._original_qss:
                qss = adapt_qss_colors(self._original_qss, theme)
                self.setStyleSheet(qss)
        except Exception as e:
            print(f"[{self.__class__.__name__}] refresh_theme 失败: {e}")

    def _apply_style(self):
        """应用样式"""
        self.setStyleSheet("""
            QDockWidget {
                background-color: #252526;
                color: #d4d4d4;
            }
            QDockWidget::title {
                background-color: #2d2d2d;
                padding: 4px 8px;
                border-bottom: 1px solid #3c3c3c;
                font-size: 12px;
            }
            QToolButton {
                background-color: transparent;
                color: #888;
                border: none;
                font-size: 12px;
            }
            QToolButton:hover {
                background-color: #3c3c3c;
                color: #fff;
                border-radius: 3px;
            }
            QLineEdit, QComboBox {
                background-color: #3c3c3c;
                color: #d4d4d4;
                border: 1px solid #555;
                border-radius: 3px;
                padding: 2px 6px;
                font-size: 11px;
            }
            QLineEdit:focus, QComboBox:focus {
                border-color: #007acc;
            }
            QComboBox::drop-down { border: none; width: 16px; }
            QComboBox QAbstractItemView {
                background-color: #2d2d2d;
                color: #d4d4d4;
                selection-background-color: #094771;
            }
        """)

    def _connect_signals(self):
        """连接事件总线信号"""
        try:
            bus.cursor_moved.connect(self._on_cursor_moved)
            bus.file_opened.connect(self._on_file_opened)
            # P1-B3: 监听文本变化，强制刷新大纲
            # 原实现只监听 file_opened，同一文件编辑后不刷新。
            try:
                bus.file_modified.connect(self._on_file_modified)
                bus.file_saved.connect(self._on_file_modified)
            except Exception:
                pass
        except Exception:
            pass

    def _on_file_modified(self, event):
        """文件内容变化 → 强制重新解析。

        P1-B3 修复：
            直接把 _current_filepath 置空，让 _do_update 中的
            "filepath != _current_filepath" 分支触发重新解析。
        """
        try:
            self._current_filepath = None
            self.schedule_update()
        except Exception:
            pass

    # ========================================================
    # 更新
    # ========================================================
    def schedule_update(self):
        """调度更新（防抖）"""
        self._update_timer.start()

    def _do_update(self):
        """执行更新"""
        try:
            if not self.main_window:
                return

            # 获取当前编辑器
            proxy = self.main_window.tabs.current_proxy()
            if not proxy:
                self.tree.clear()
                self._current_symbols = []
                self.status_label.setText("")
                self._current_filepath = None
                if self.breadcrumb_label:
                    self.breadcrumb_label.setText("")
                return

            # 获取文件路径和语言
            filepath = proxy.document.filepath if proxy.document else None
            language = ""

            if filepath:
                language = self._detect_language(filepath)

            # 文件/语言变化，或插件 symbol provider 数量变化 → 重新解析
            # （后者修复两个真实场景：插件晚于文件加载才激活；插件卸载后
            #   符号必须从大纲移除）。
            provider_count = len(getattr(self.main_window, "_plugin_symbol_providers", []) or [])
            if (
                filepath != self._current_filepath
                or language != self._current_language
                or provider_count != getattr(self, "_provider_count", -1)
            ):
                self._current_filepath = filepath
                self._current_language = language

                # 超大文件（>50 万行）直接跳过解析：读取 50 MB 文本 + splitlines
                # 本身就要 0.6~0.9s，而大纲对这类文件价值有限（性能专项）
                sc0 = getattr(proxy, "sc", None)
                total0 = sc0.SendScintilla(sc0.SCI_GETLINECOUNT) if sc0 is not None else 0
                if total0 > 500_000:
                    self._current_symbols = []
                    self._outline_note = "（文件过大，已跳过大纲解析）"
                    self._provider_count = provider_count
                    self._render()
                    return


                # P2-C6 + P2-1: 限制读取行数
                # P2-1: 从偏好读取 large_file_threshold，
                # 允许用户在首选项里调整（默认 10MB，按 50
                # 字节/行估算最大行数）。
                try:
                    threshold_mb = self.main_window.prefs.get("large_file_threshold", 10)
                    max_lines = int(threshold_mb * 1024 * 1024 / 50)
                    # 性能专项：上限从 200k 降到 100k；大文件只需大纲概览
                    max_lines = max(5000, min(max_lines, 100000))
                except Exception:
                    max_lines = 50000

                text = ""
                try:
                    sc = getattr(proxy, "sc", None)
                    if sc is not None:
                        total = sc.SendScintilla(sc.SCI_GETLINECOUNT)
                        n = min(max_lines, total)
                        # 性能：一次性取全文再切片，避免逐行跨 Qt/Python 边界
                        # （20 万行逐行 sc.text(i) 约 0.7s，整取再切约 0.1s）
                        raw = sc.text() or ""
                        lines = raw.splitlines()
                        if len(lines) > n:
                            lines = lines[:n]
                            self._outline_note = "（文件过大，仅解析前 %d 行）" % n
                        else:
                            self._outline_note = ""
                        text = "\n".join(lines)
                    else:
                        text = proxy.get_text()
                except Exception:
                    try:
                        text = proxy.get_text()[:500_000]
                    except Exception:
                        text = ""

                self._current_symbols = self.parser.parse(text, language, filepath)

                self._merge_plugin_symbols(text, filepath, language)
                self._provider_count = provider_count

            # 兜底：大纲定时器可能在文件**加载中途**触发，把空符号缓存
            # 在"同一 filepath"上；之后 filepath 未变就再也不会重解析。
            # 内容已就绪但符号仍为空时补一次解析（含插件符号合并）。
            if not self._current_symbols and self._current_filepath:
                try:
                    sc = getattr(proxy, "sc", None)
                    if sc is not None and sc.length() > 0:
                        total = sc.SendScintilla(sc.SCI_GETLINECOUNT)
                        n = min(50000, total)
                        _text = "\n".join(sc.text(i) for i in range(n))
                        self._current_symbols = self.parser.parse(
                            _text, self._current_language, self._current_filepath
                        )
                        self._merge_plugin_symbols(
                            _text, self._current_filepath, self._current_language
                        )
                except Exception:
                    pass

            self._render()

        except Exception as e:
            print(f"[OutlinePanel] 更新失败: {e}")
            self.status_label.setText(f"错误: {e}")

    def _merge_plugin_symbols(self, text, filepath, language):
        """合并插件 symbol provider（v2.3，NPP functionList 等价）"""
        try:
            collector = getattr(self.main_window, "collect_plugin_symbols", None)
            if not callable(collector):
                return
            items = collector(text, filepath or "", language)

            def _to_nodes(raw, depth=0):
                nodes = []
                if depth > 8:
                    return nodes
                for it in raw or []:
                    try:
                        node = SymbolNode(
                            name=str(it.get("name") or "?"),
                            type=str(it.get("type") or "unknown"),
                            line=int(it.get("line") or 0),
                            col=int(it.get("col") or 0),
                            end_line=int(it.get("end_line") or 0),
                            indent=int(it.get("indent") or depth),
                            signature=str(it.get("signature") or ""),
                        )
                        for child in _to_nodes(it.get("children") or [], depth + 1):
                            node.add_child(child)
                        nodes.append(node)
                    except Exception:
                        continue
                return nodes

            extra = _to_nodes(items)
            if not extra:
                return
            existing = {(n.name, n.line) for n in self._current_symbols}
            merged = list(self._current_symbols)
            for node in extra:
                if (node.name, node.line) not in existing:
                    merged.append(node)
            self._current_symbols = merged
        except Exception as e:
            print(f"[OutlinePanel] 合并插件符号失败: {e}")

    def update_symbols(self, editor=None):
        """
        更新符号（外部调用接口）。

        参数:
            editor: 编辑器实例（忽略，使用 main_window 获取）
        """
        self.schedule_update()

    # ========================================================
    # 渲染
    # ========================================================
    def _render(self):
        """渲染符号树"""
        keyword = self.search_edit.text().strip().lower()
        filter_key = self._current_filter if self._enhanced else "all"

        self.tree.setUpdatesEnabled(False)
        try:
            self.tree.clear()

            for symbol in self._current_symbols:
                self._add_symbol_item(None, symbol, keyword, filter_key)

            # 展开所有
            self.tree.expandAll()

            self._update_status()
        finally:
            self.tree.setUpdatesEnabled(True)

    def _add_symbol_item(self, parent_item, symbol, keyword: str, filter_key: str) -> bool:
        """
        递归添加符号项。

        返回: 是否添加了该项（用于搜索过滤的父节点保留判断）
        """
        # 类型筛选
        if filter_key != "all":
            if filter_key == "class" and symbol.type not in (
                "class",
                "interface",
                "struct",
                "enum",
            ):
                if not symbol.children:
                    return False
            elif filter_key == "function" and symbol.type != "function":
                if not symbol.children:
                    return False
            elif filter_key == "method" and symbol.type != "method":
                if not symbol.children:
                    return False
            elif filter_key == "variable" and symbol.type != "variable":
                if not symbol.children:
                    return False
            elif filter_key == "constant" and symbol.type != "constant":
                if not symbol.children:
                    return False

        # 搜索匹配
        text = (symbol.name + " " + symbol.signature).lower()
        self_match = (not keyword) or (keyword in text)

        # 创建项
        if parent_item:
            item = QTreeWidgetItem(parent_item)
        else:
            item = QTreeWidgetItem(self.tree)

        # 图标 + 名称
        icon = SYMBOL_TYPE_ICONS.get(symbol.type, "•")
        item.setText(COL_SYMBOL, f"{icon} {symbol.name}{symbol.signature or ''}")
        item.setText(COL_LINE, str(symbol.line + 1))

        # 类型列（仅增强模式）
        if self._enhanced:
            type_name = SYMBOL_TYPES.get(symbol.type, symbol.type)
            item.setText(COL_TYPE, type_name)

        # 数据（供右键菜单和双击使用）
        item.setData(COL_SYMBOL, Qt.UserRole, symbol)
        item.setData(COL_SYMBOL, Qt.UserRole + 1, symbol.line)

        # 颜色
        color = SYMBOL_TYPE_COLORS.get(symbol.type)
        if color:
            item.setForeground(COL_SYMBOL, QBrush(color))

        # 加粗类/接口
        if symbol.type in ("class", "interface", "struct", "namespace"):
            font = item.font(COL_SYMBOL)
            font.setBold(True)
            item.setFont(COL_SYMBOL, font)

        # 递归子节点
        any_child = False
        for child in symbol.children:
            if self._add_symbol_item(item, child, keyword, filter_key):
                any_child = True

        # 如果自己不匹配且无子节点匹配 → 删除
        if not self_match and not any_child:
            if parent_item:
                parent_item.removeChild(item)
            else:
                self.tree.takeTopLevelItem(self.tree.indexOfTopLevelItem(item))
            return False

        # 有子节点匹配时展开
        if any_child:
            item.setExpanded(True)

        return True

    # ========================================================
    # 语言检测
    # ========================================================
    def _detect_language(self, filepath: str) -> str:
        """根据文件扩展名检测语言"""
        ext = os.path.splitext(filepath)[1].lower()

        language_map = {
            ".py": "Python",
            ".pyw": "Python",
            ".js": "JavaScript",
            ".jsx": "JavaScript React",
            ".ts": "TypeScript",
            ".tsx": "TypeScript React",
            ".c": "C",
            ".cpp": "C++",
            ".cc": "C++",
            ".cxx": "C++",
            ".h": "C",
            ".hpp": "C++",
            ".java": "Java",
            ".go": "Go",
            ".rs": "Rust",
            ".rb": "Ruby",
            ".php": "PHP",
        }

        return language_map.get(ext, "")

    # ========================================================
    # 跟随光标高亮（增强）
    # ========================================================
    def _on_item_clicked(self, item, column):
        """单击 — 更新面包屑 + 发出信号"""
        symbol = item.data(COL_SYMBOL, Qt.UserRole)
        if not symbol:
            return

        self._update_breadcrumb(item)
        self.symbol_selected.emit(symbol.name, symbol.line)

    def _update_breadcrumb(self, item):
        """更新面包屑显示"""
        if not self.breadcrumb_label:
            return

        parts = []
        current = item
        while current:
            s = current.data(COL_SYMBOL, Qt.UserRole)
            if s:
                parts.insert(0, s.name)
            current = current.parent()

        if parts:
            self.breadcrumb_label.setText(" › ".join(parts))
        else:
            self.breadcrumb_label.setText("")

    def _highlight_current_symbol(self, proxy):
        """跟随光标，高亮光标所在符号"""
        try:
            cursor_line, _ = proxy.get_cursor_position()

            def _find_symbol(item) -> Optional[QTreeWidgetItem]:
                symbol = item.data(COL_SYMBOL, Qt.UserRole)
                if not symbol:
                    return None

                if symbol.line <= cursor_line <= symbol.end_line:
                    # 优先匹配最深的子符号
                    for i in range(item.childCount()):
                        child = item.child(i)
                        found = _find_symbol(child)
                        if found:
                            return found
                    return item

                return None

            best_match = None
            for i in range(self.tree.topLevelItemCount()):
                item = self.tree.topLevelItem(i)
                found = _find_symbol(item)
                if found:
                    best_match = found

            if best_match:
                self.tree.setCurrentItem(best_match)
                self.tree.scrollToItem(best_match)
        except Exception:
            pass

    # ========================================================
    # 交互
    # ========================================================
    def _on_symbol_activated(self, line: int):
        """符号激活（双击）"""
        self.symbol_clicked.emit(line)

        # 跳转到主编辑器
        if self.main_window:
            proxy = self.main_window.tabs.current_proxy()
            if proxy:
                try:
                    proxy.goto_line(line)
                    proxy.sc.setFocus()
                except Exception:
                    pass

        # 获取符号名称
        item = self.tree.currentItem()
        if item:
            symbol = item.data(COL_SYMBOL, Qt.UserRole)
            if symbol:
                self.symbol_selected.emit(symbol.name, line)

    def _on_search_changed(self, text: str):
        """搜索框变化"""
        self._render()

    def _on_filter_changed(self, index: int):
        """筛选变化（增强模式）"""
        if not self.filter_combo:
            return
        self._current_filter = self.filter_combo.currentData() or "all"
        self._render()

    def _on_sort_changed(self, index: int):
        """排序变化（增强模式）"""
        if not self.sort_combo:
            return
        self._current_sort = self.sort_combo.currentData() or "line"
        self._apply_sort()
        self._render()

    def _apply_sort(self):
        """对顶层符号列表排序"""
        if self._current_sort == "line":
            self._current_symbols.sort(key=lambda s: s.line)
        elif self._current_sort == "name":
            self._current_symbols.sort(key=lambda s: s.name.lower())
        elif self._current_sort == "type":
            self._current_symbols.sort(key=lambda s: (s.type, s.line))

    def _collapse_all(self):
        """折叠全部"""
        self.tree.collapseAll()

    def _expand_all(self):
        """展开全部"""
        self.tree.expandAll()

    def _on_cursor_moved(self, event: CursorEvent):
        """光标移动（增强模式：跟随高亮）"""
        if not self._enhanced:
            return
        if self.main_window:
            proxy = self.main_window.tabs.current_proxy()
            if proxy:
                self._highlight_current_symbol(proxy)

    def _on_file_opened(self, event):
        """文件打开"""
        self.schedule_update()

    def _update_status(self):
        """更新状态栏"""
        # 统计各类型数量
        counts: Dict[str, int] = {}

        def _count(nodes):
            for s in nodes:
                counts[s.type] = counts.get(s.type, 0) + 1
                if s.children:
                    _count(s.children)

        _count(self._current_symbols)

        total = sum(counts.values())

        if total == 0:
            note = getattr(self, "_outline_note", "")
            text = f"{self._current_language or '未知'} · 无符号"
            if note:
                text += " " + note
            self.status_label.setText(text)
        else:
            parts = [f"{self._current_language or '?'} · {total} 符号"]
            if self._enhanced:
                for t in ("class", "function", "method"):
                    if t in counts:
                        parts.append(f"{SYMBOL_TYPES.get(t, t)}: {counts[t]}")
            note = getattr(self, "_outline_note", "")
            text = " · ".join(parts)
            if note:
                text += " " + note
            self.status_label.setText(text)

    # ========================================================
    # 显示/隐藏
    # ========================================================
    def showEvent(self, event):
        """显示事件"""
        super().showEvent(event)
        # 显示时更新一次
        self.schedule_update()

    # ========================================================
    # 公共接口
    # ========================================================
    def get_all_symbols(self) -> List[Tuple[str, int]]:
        """获取所有符号（供命令面板使用）"""
        result: List[Tuple[str, int]] = []

        def _collect(nodes):
            for s in nodes:
                result.append((s.name, s.line))
                if s.children:
                    _collect(s.children)

        _collect(self._current_symbols)
        return result

    def get_symbol_count(self) -> int:
        """获取符号数量"""
        return len(self.get_all_symbols())

    def clear(self):
        """清空"""
        self.tree.clear()
        self._current_symbols = []
        self._current_filepath = None
        self.status_label.setText("")
        if self.breadcrumb_label:
            self.breadcrumb_label.setText("")

    def focus_search(self):
        """聚焦搜索框"""
        self.search_edit.setFocus()
        self.search_edit.selectAll()

    # ========================================================
    # 调试
    # ========================================================
    def dump(self) -> str:
        """导出面板信息"""
        lines = ["OutlinePanel", "=" * 60]
        lines.append(f"当前文件: {self._current_filepath}")
        lines.append(f"当前语言: {self._current_language}")
        lines.append(f"符号数: {self.get_symbol_count()}")
        lines.append(f"过滤: {self.search_edit.text()}")
        lines.append(f"增强模式: {self._enhanced}")
        if self._enhanced:
            lines.append(f"筛选: {self._current_filter}")
            lines.append(f"排序: {self._current_sort}")

        # 符号列表
        symbols = self.get_all_symbols()
        if symbols:
            lines.append("")
            lines.append("符号列表:")
            for name, line in symbols[:20]:
                lines.append(f"  {line + 1:5d}  {name}")
            if len(symbols) > 20:
                lines.append(f"  ... 及其他 {len(symbols) - 20} 个")

        return "\n".join(lines)

    def __repr__(self) -> str:
        return (
            f"<OutlinePanel file={self._current_filepath!r} "
            f"symbols={self.get_symbol_count()} "
            f"enhanced={self._enhanced}>"
        )


# ============================================================
# 模块测试
# ============================================================


if __name__ == "__main__":
    import sys

    from PyQt5.QtWidgets import QApplication, QMainWindow

    app = QApplication(sys.argv)

    # 创建主窗口
    win = QMainWindow()
    win.setWindowTitle("OutlinePanel 测试（合并版）")
    win.resize(1000, 700)

    # 测试代码
    test_python = '''#!/usr/bin/env python
# -*- coding: utf-8 -*-

import sys
import os

MAX_VALUE = 100
MIN_VALUE = 0

@decorator
class MyClass:
    """示例类"""

    def __init__(self, value):
        self.value = value

    def get_value(self):
        return self.value

    @property
    def double_value(self):
        return self.value * 2


def main():
    """主函数"""
    obj = MyClass(42)
    print(obj.get_value())
    return 0


def helper_function(x, y):
    return x + y


if __name__ == '__main__':
    main()
'''

    print("=== 测试符号解析器 ===")
    parser = SymbolParser()
    symbols = parser.parse(test_python, "Python")

    def print_symbols(nodes, indent=0):
        for node in nodes:
            print(f"{'  ' * indent}{node.display_name} (行 {node.line + 1})")
            print_symbols(node.children, indent + 1)

    print_symbols(symbols)
    print()

    # 测试 1：基础模式
    panel_basic = OutlinePanel(main_window=None, enhanced=False)
    panel_basic.show()
    panel_basic.tree.clear()
    for s in symbols:
        panel_basic._add_symbol_item(None, s, "", "all")
    panel_basic._current_symbols = symbols

    print("=== 基础模式 ===")
    print(panel_basic.dump())
    print()

    # 测试 2：增强模式
    panel_enhanced = OutlinePanel(main_window=None, enhanced=True)
    panel_enhanced.show()
    panel_enhanced.tree.clear()
    for s in symbols:
        panel_enhanced._add_symbol_item(None, s, "", "all")
    panel_enhanced._current_symbols = symbols
    panel_enhanced._current_language = "Python"

    print("=== 增强模式 ===")
    print(panel_enhanced.dump())
    print()

    # 测试筛选
    print("=== 测试筛选 '类/接口' ===")
    panel_enhanced._current_filter = "class"
    panel_enhanced._render()
    print("筛选后（应该只显示类）")
    print()

    # 测试搜索
    print("=== 测试搜索 'value' ===")
    panel_enhanced._current_filter = "all"
    panel_enhanced.search_edit.setText("value")
    print("搜索后（应该只显示含 'value' 的符号）")
    print()

    # 定时退出
    from PyQt5.QtCore import QTimer

    QTimer.singleShot(2000, app.quit)

    sys.exit(app.exec())
