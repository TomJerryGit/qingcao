# -*- coding: utf-8 -*-
# ruff: noqa: F401, F403, F405
"""AI 配置对话框（v2.24 拆出）。"""

from .ai_common import *  # noqa: F401,F403,F405
from .ai_detect import detect_config


class _DetectThread(QThread):
    """后台探测本机服务与环境变量，避免阻塞配置对话框。"""

    done = pyqtSignal(object)

    def run(self):
        try:
            self.done.emit(detect_config())
        except Exception as e:  # noqa: BLE001 - 探测失败只提示，不影响手工配置
            self.done.emit({"error": str(e)})


def persist_api_key(api_key: str) -> bool:
    """把 API Key 写入系统密钥环，返回是否"已加密保存"。

    返回 False 表示当前环境没有可用的安全后端（或写入失败），
    调用方必须在降级保存时显式告知用户，而不是静默写明文。
    """
    try:
        from core.secure_storage import get_secure_storage

        storage = get_secure_storage()
        if not storage.is_secure:
            return False
        if api_key:
            return bool(storage.save("ai_api_key", api_key))
        storage.delete("ai_api_key")
        return True
    except Exception:
        return False


class AIConfigDialog(QDialog):
    """
    AI 配置对话框。

    配置 Provider / API Key / Model / Base URL。
    """

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle(tr("ai.config_title", "AI 助手配置"))
        self.resize(520, 420)

        self._build_ui()
        self._apply_style()
        self._load_settings()

    def _build_ui(self):
        """构建 UI"""
        layout = QVBoxLayout(self)

        # 说明
        info = QLabel(
            "配置 AI 服务。支持 OpenAI、DeepSeek、Ollama（本地）、"
            "通义千问、Moonshot、智谱 GLM、Claude 等。"
        )
        info.setWordWrap(True)
        info.setStyleSheet("color: #888; padding: 8px; font-size: 12px;")
        layout.addWidget(info)

        # 表单
        form = QFormLayout()

        # Provider
        self.provider_combo = QComboBox()
        if AIClientFactory:
            try:
                providers = AIClientFactory.list_providers()
                for key, display in providers:
                    self.provider_combo.addItem(display, key)
            except Exception:
                self._add_fallback_providers()
        else:
            self._add_fallback_providers()

        self.provider_combo.currentIndexChanged.connect(self._on_provider_changed)
        provider_row = QHBoxLayout()
        provider_row.addWidget(self.provider_combo, 1)
        self.detect_btn = QPushButton("🔍 自动识别")
        self.detect_btn.setToolTip(
            "自动探测本机 AI 服务（Ollama / LM Studio / vLLM / LocalAI）\n"
            "以及环境变量里的云端 Key（OPENAI_API_KEY 等）。\n"
            "识别结果只填充表单，仍然可以手工修改。"
        )
        self.detect_btn.clicked.connect(self._on_detect)
        provider_row.addWidget(self.detect_btn)
        form.addRow("提供商:", provider_row)

        # API Key
        self.api_key_edit = QLineEdit()
        self.api_key_edit.setPlaceholderText("sk-...")
        self.api_key_edit.setEchoMode(QLineEdit.Password)
        form.addRow("API Key:", self.api_key_edit)

        # Model
        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        form.addRow("模型:", self.model_combo)

        # Base URL
        self.base_url_edit = QLineEdit()
        self.base_url_edit.setPlaceholderText("留空使用默认地址（如 https://api.openai.com/v1）")
        form.addRow("Base URL:", self.base_url_edit)

        layout.addLayout(form)

        # Ollama 探测结果提示（仅在 provider=ollama 时显示）
        self.ollama_hint = QLabel("")
        self.ollama_hint.setWordWrap(True)
        self.ollama_hint.setStyleSheet("color: #4ec9b0; font-size: 11px; padding: 4px 0;")
        self.ollama_hint.setVisible(False)
        layout.addWidget(self.ollama_hint)

        # 自动识别结果提示（识别后显示，说明探测到了什么）
        self.detect_hint = QLabel("")
        self.detect_hint.setWordWrap(True)
        self.detect_hint.setStyleSheet("color: #9cdcfe; font-size: 11px; padding: 4px 0;")
        self.detect_hint.setVisible(False)
        layout.addWidget(self.detect_hint)

        # 结果缓存开关
        self.cache_check = QCheckBox("复用结果缓存（相同代码 + 相同动作不重复请求）")
        self.cache_check.setToolTip(
            "开启后，若 provider / 模型 / 温度 / token 上限 / 提示词完全相同，\n"
            "直接显示上次结果，省一次请求。\n"
            "多轮追问不使用缓存。缓存仅存内存，退出即清空。\n"
            "如需强制重新生成，取消勾选此项。"
        )
        try:
            self.cache_check.setChecked(
                QSettings("QingCao", "AI").value("result_cache", True, type=bool)
            )
        except Exception:
            self.cache_check.setChecked(True)
        layout.addWidget(self.cache_check)

        # 会话窗口开关
        self.session_check = QCheckBox("复用同一个 AI 对话窗口（非模态，保留上下文）")
        self.session_check.setToolTip(
            "开启（默认）：所有 AI 动作共用一个非模态窗口，\n"
            "切换标签、继续操作都不会丢上下文，可直接追问。\n"
            "关闭：每次动作弹一个独立模态对话框（旧行为）。"
        )
        try:
            self.session_check.setChecked(
                QSettings("QingCao", "AI").value("session_window", True, type=bool)
            )
        except Exception:
            self.session_check.setChecked(True)
        layout.addWidget(self.session_check)

        # 隐私模式（禁网）
        self.privacy_check = QCheckBox("隐私模式（禁止联网：不使用任何远程 AI 服务）")
        self.privacy_check.setToolTip(
            "开启后拒绝所有网络请求；仅影响本插件发起的外部调用。\n"
            "适合敏感代码/离线环境；本地 Ollama 不受影响。"
        )
        try:
            self.privacy_check.setChecked(
                QSettings("QingCao", "AI").value("privacy_mode", False, type=bool)
            )
        except Exception:
            self.privacy_check.setChecked(False)
        layout.addWidget(self.privacy_check)

        # 提示
        hint = QLabel(
            "💡 提示：\n"
            "  · Ollama 本地模型无需 API Key；模型列表会自动从本机 Ollama 读取\n"
            "  · 更完整的模型管理（拉取/删除/已加载）见：工具 → AI 助手 → 🦙 Ollama 管理面板\n"
            "  · API Key 优先存入系统密钥环；无可用密钥环时才明文保存并弹窗提示（审计 V-4）"
        )
        hint.setStyleSheet("color: #888; font-size: 11px; padding: 8px;")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        layout.addStretch()

        # 按钮
        btn_layout = QHBoxLayout()

        self.test_btn = QPushButton("🔌 测试连接")
        self.test_btn.clicked.connect(self._on_test)
        btn_layout.addWidget(self.test_btn)

        btn_layout.addStretch()

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)
        btn_layout.addWidget(buttons)

        layout.addLayout(btn_layout)

    def _add_fallback_providers(self):
        """添加后备提供商列表"""
        fallback = [
            ("OpenAI", "openai"),
            ("Ollama (本地)", "ollama"),
            ("DeepSeek", "deepseek"),
            ("通义千问", "qwen"),
            ("Moonshot", "moonshot"),
            ("智谱 GLM", "zhipu"),
            ("Anthropic Claude", "claude"),
        ]
        for display, key in fallback:
            self.provider_combo.addItem(display, key)

    def _apply_style(self):
        """应用样式"""
        self.setStyleSheet("""
            QDialog {
                background-color: #1e1e1e;
                color: #d4d4d4;
            }
            QLabel { color: #d4d4d4; }
            QLineEdit, QComboBox {
                background-color: #3c3c3c;
                color: #d4d4d4;
                border: 1px solid #555;
                border-radius: 3px;
                padding: 4px 8px;
                font-size: 12px;
                min-height: 20px;
            }
            QLineEdit:focus, QComboBox:focus {
                border-color: #007acc;
            }
            QComboBox::drop-down { border: none; width: 20px; }
            QComboBox QAbstractItemView {
                background-color: #2d2d2d;
                color: #d4d4d4;
                selection-background-color: #094771;
            }
            QPushButton {
                background-color: #0e639c;
                color: white;
                border: none;
                border-radius: 3px;
                padding: 6px 14px;
                font-size: 12px;
                min-width: 70px;
            }
            QPushButton:hover { background-color: #1177bb; }
            QPushButton:disabled {
                background-color: #3c3c3c;
                color: #666;
            }
        """)

    def _load_settings(self):
        """加载已有配置"""
        try:
            settings = QSettings("QingCao", "AI")
            provider = settings.value("provider", "openai", type=str)
            model = settings.value("model", "", type=str)
            base_url = settings.value("base_url", "", type=str)

            # API Key 优先从系统密钥环读取；读不到再回退旧版明文（兼容历史配置）
            api_key = ""
            try:
                from core.secure_storage import load_secret

                api_key = load_secret("ai_api_key", "") or ""
            except Exception:
                api_key = ""
            if not api_key:
                api_key = settings.value("api_key", "", type=str)

            # 选中 provider
            for i in range(self.provider_combo.count()):
                if self.provider_combo.itemData(i) == provider:
                    self.provider_combo.setCurrentIndex(i)
                    break

            self.api_key_edit.setText(api_key)
            self.model_combo.setCurrentText(model)
            self.base_url_edit.setText(base_url)
            try:
                self.privacy_check.setChecked(settings.value("privacy_mode", False, type=bool))
            except Exception:
                pass

            # 更新模型列表
            self._on_provider_changed()

        except Exception as e:
            print(f"[AI插件] 加载配置失败: {e}")

    def _on_provider_changed(self):
        """Provider 变化 → 更新模型列表"""
        provider = self.provider_combo.currentData()

        # 清空
        self.model_combo.clear()

        # 从工厂获取默认模型
        models = []
        if AIClientFactory:
            try:
                models = AIClientFactory.get_default_models(provider)
            except Exception:
                pass

        # 后备默认模型
        if not models:
            defaults = {
                "openai": ["gpt-4o", "gpt-4o-mini", "gpt-4-turbo"],
                "ollama": ["llama3.2", "llama3.1", "qwen2.5"],
                "deepseek": ["deepseek-chat", "deepseek-coder"],
                "qwen": ["qwen-plus", "qwen-turbo", "qwen-max"],
                "moonshot": ["moonshot-v1-8k"],
                "zhipu": ["glm-4", "glm-4-plus", "glm-4-flash"],
                "claude": [
                    "claude-3-5-sonnet-20241022",
                    "claude-3-5-haiku-20241022",
                ],
            }
            models = defaults.get(provider, [])

        # Ollama：优先用本地服务真实安装的模型（覆盖硬编码列表）
        # 硬编码列表只是"连不上时"的兜底提示，避免下拉框为空。
        ollama_note = ""
        if provider == "ollama":
            models, ollama_note = self._fetch_ollama_models(models)

        for m in models:
            self.model_combo.addItem(m)

        # Ollama 不需要 API Key
        if provider == "ollama":
            self.api_key_edit.setPlaceholderText("（本地模型无需 Key）")
        else:
            self.api_key_edit.setPlaceholderText("sk-...")

        # 把 Ollama 的探测结果提示给用户
        if ollama_note:
            try:
                self.ollama_hint.setText(ollama_note)
                self.ollama_hint.setVisible(True)
            except Exception:
                pass
        else:
            try:
                self.ollama_hint.setVisible(False)
            except Exception:
                pass

    def _fetch_ollama_models(self, fallback: List[str]):
        """向本机 Ollama 查询已安装模型。

        返回 (模型名列表, 提示文本)。查询失败时回退到 fallback，
        并把失败原因作为提示返回 —— 不阻塞、不抛异常。
        """
        try:
            host = self.base_url_edit.text().strip() or OllamaClient.DEFAULT_HOST
            # base_url 可能是 OpenAI 兼容端点（带 /v1），去掉后用于原生 API
            host = host.rstrip("/")
            if host.endswith("/v1"):
                host = host[:-3]
            cli = OllamaClient(host)
            ok, models = cli.list_models()
            if not ok:
                return fallback, (
                    "⚠️ 未能连接 Ollama（%s）。下拉框显示的是"
                    "常见模型名，请确认服务已启动：ollama serve" % host
                )
            if not models:
                return fallback, (
                    "⚠️ Ollama 已连接，但尚未安装任何模型。"
                    "先运行：ollama pull qwen2.5:7b   "
                    "（或使用 工具 → AI 助手 → 🦙 Ollama 管理面板）"
                )
            names = [m["name"] for m in models]
            return names, (
                "✅ 已从本机 Ollama 读取 %d 个模型：%s"
                % (len(names), "、".join(names[:5]) + ("…" if len(names) > 5 else ""))
            )
        except Exception as e:
            return fallback, "⚠️ 查询 Ollama 失败：%s" % e

    # ---------- 自动识别（只填表，手工配置始终可用） ----------
    def _on_detect(self):
        """后台探测本机服务与环境变量 Key"""
        thread = getattr(self, "_detect_thread", None)
        if thread is not None and thread.isRunning():
            return
        self.detect_btn.setEnabled(False)
        self.detect_btn.setText("识别中...")
        self._detect_thread = _DetectThread(self)
        self._detect_thread.done.connect(self._on_detect_done)
        self._detect_thread.start()

    def _on_detect_done(self, result):
        self.detect_btn.setEnabled(True)
        self.detect_btn.setText("🔍 自动识别")
        if not isinstance(result, dict) or result.get("error"):
            reason = (result or {}).get("error", "未知错误") if isinstance(result, dict) else result
            QMessageBox.warning(self, "自动识别失败", "探测过程中出错：%s" % reason)
            return
        suggestion = result.get("suggestion")
        if not suggestion:
            QMessageBox.information(
                self,
                "未发现可用服务",
                "没有探测到本地 AI 服务，也没有发现常见的云端 API Key 环境变量。\n\n"
                "可以继续手工配置：选择提供商，填写 Base URL 与 API Key。",
            )
            return
        self._apply_detection(suggestion)
        summary = self._describe_detection(result, suggestion)
        self.detect_hint.setText(summary)
        self.detect_hint.setVisible(True)
        QMessageBox.information(
            self,
            "已自动识别",
            summary + "\n\n如不符合预期，可直接在表单里手工修改。",
        )

    def _apply_detection(self, suggestion):
        """把识别结果填进表单（不保存、不覆盖手工输入以外的东西）"""
        provider = suggestion.get("provider", "")
        idx = self.provider_combo.findData(provider)
        if idx >= 0:
            self.provider_combo.setCurrentIndex(idx)
        if suggestion.get("base_url"):
            self.base_url_edit.setText(suggestion["base_url"])
        models = suggestion.get("models") or []
        if models:
            self.model_combo.clear()
            self.model_combo.addItems(models)
            self.model_combo.setCurrentText(suggestion.get("model") or models[0])
        elif suggestion.get("model"):
            self.model_combo.setCurrentText(suggestion["model"])
        if suggestion.get("api_key"):
            self.api_key_edit.setText(suggestion["api_key"])

    @staticmethod
    def _describe_detection(result, suggestion):
        lines = ["已采用：%s" % (suggestion.get("label") or suggestion.get("provider", ""))]
        if suggestion.get("model"):
            lines[0] += "，模型 %s" % suggestion["model"]
        for server in result.get("servers", []):
            models = server.get("models") or []
            detail = "模型：" + "、".join(models[:5]) if models else "未列出模型"
            lines.append("• 本地 %s（%s）%s" % (server.get("label", ""), server.get("base_url", ""), detail))
        for cred in result.get("credentials", []):
            lines.append("• 环境变量 %s → Provider %s" % (cred.get("env", ""), cred.get("provider", "")))
        return "\n".join(lines)

    def _on_test(self):
        """测试连接"""
        provider = self.provider_combo.currentData()
        api_key = self.api_key_edit.text().strip()
        model = self.model_combo.currentText().strip()
        base_url = self.base_url_edit.text().strip()

        if provider != "ollama" and not api_key:
            QMessageBox.warning(self, "测试失败", "请先填写 API Key")
            return

        if not _AI_CLIENT_OK:
            QMessageBox.warning(self, "测试失败", "core.ai_client 模块不可用，无法测试连接")
            return

        if not _requests_ok():
            QMessageBox.warning(self, "测试失败", "缺少 requests 库\n请运行: pip install requests")
            return

        self.test_btn.setEnabled(False)
        self.test_btn.setText("测试中...")

        try:
            client = AIClientFactory.create(
                provider=provider,
                api_key=api_key,
                model=model,
                base_url=base_url,
            )

            result = client.chat(
                prompt="请回复：OK",
                system="你是一个测试助手，只需回复 OK。",
            )

            QMessageBox.information(self, "测试成功", f"✓ 连接成功！\n\n返回：{str(result)[:200]}")
        except Exception as e:
            QMessageBox.critical(self, "测试失败", f"✗ 连接失败：\n\n{e}")
        finally:
            self.test_btn.setEnabled(True)
            self.test_btn.setText("🔌 测试连接")

    def _on_save(self):
        """保存配置"""
        provider = self.provider_combo.currentData()
        api_key = self.api_key_edit.text().strip()
        model = self.model_combo.currentText().strip()
        base_url = self.base_url_edit.text().strip()

        try:
            settings = QSettings("QingCao", "AI")
            settings.setValue("provider", provider)
            settings.setValue("model", model)
            settings.setValue("base_url", base_url)
            # 结果缓存开关
            try:
                settings.setValue("result_cache", self.cache_check.isChecked())
                settings.setValue("session_window", self.session_check.isChecked())
                settings.setValue("privacy_mode", self.privacy_check.isChecked())
            except Exception:
                pass

            # API Key 优先存入系统密钥环（P1-4：原先无条件明文写 QSettings）
            key_encrypted = persist_api_key(api_key)

            if key_encrypted:
                # 清掉历史明文，避免同一个 Key 同时留在注册表里
                try:
                    settings.remove("api_key")
                except Exception:
                    pass
            else:
                settings.setValue("api_key", api_key)

            settings.sync()

            if api_key and not key_encrypted:
                QMessageBox.warning(
                    self, "密钥未加密保存",
                    "当前环境没有可用的系统密钥环，API Key 只能以明文保存在本机配置中。\n\n"
                    "安装 keyring 后重新保存即可改为加密存储：pip install keyring",
                )

            QMessageBox.information(self, "保存成功", "AI 配置已保存")
            self.accept()

        except Exception as e:
            QMessageBox.critical(self, "保存失败", str(e))


# ============================================================
# Ollama 管理面板
# ============================================================
