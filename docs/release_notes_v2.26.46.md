# QingCao Editor v2.26.46 发布说明

> 2026-12-04 · 上一版本：v2.26.45

## 安全：外链协议白名单收口

v2.26.45 只修了 AI 结果对话框；本版把规则统一到 `core/safe_links.py`，
并覆盖其余展示**第三方内容**的浏览器：

| 位置 | 内容来源 | 变化 |
|---|---|---|
| 插件市场列表（`ui/plugins_panel.py`） | 第三方插件元数据 | 只放行 http/https |
| 插件详情（`ui/plugin_detail.py`） | 第三方插件元数据 | 只放行 http/https |
| Markdown 预览（`plugins/markdown_preview`） | 用户文件（可能来自外部下载） | 只放行 http/https |
| AI 结果（`plugins/ai_assistant`） | 模型输出 | 复用同一规则 |

被拦截的链接会弹出提示，不会静默交给系统处理器——`file:`、`smb:`、`ms-msdt:`
等协议一次点击就可能打开本地文件、触发协议处理器或泄露网络凭据。

> 随包帮助文档（`ui/help_browser.py`）仍允许外链：内容是随发行版提供的可信文档。

## 发布：签名密钥来源可见

`Ensure signing key` 现在把密钥来源写进 Step Summary：

- `secret`：GitHub Secret 正常传入；
- `local-file`：使用 runner 本地兜底文件（`D:\actions-runner\qingcao_plugin_sign.key`）。

当摘要显示 `secret` 时，即可删除 `release.yml` 的兜底分支与本地密钥文件。

## 验证

- 新增 `tests/test_safe_links.py`（协议矩阵 + 三处浏览器改造的守卫断言）；
- 全量测试、`ruff`、格式、版本一致、纪律门禁全部通过。

## 已知限制

- `tests/test_v225_isolated_ui.py::test_todo_markdown_remote_panels` 登记为已知不稳定：
  完整套件同进程运行时远程面板 refresh 偶发原生崩溃（单跑与文件级稳定）。
  代码侧已加 `_stopping` 守卫降低概率；根因定位后移出（见审计附录 Y）。

## 包信息

| 文件 | 说明 |
|---|---|
| `QingCaoEditor-v2.26.46-windows.zip` | 免安装版 |
| `QingCaoEditor-v2.26.46-windows.zip.sha256.txt` | SHA256 |
| `QingCaoEditor-v2.26.46-windows.zip.sig` | Ed25519 签名 |
| `QingCaoEditor_Setup_v2.26.46.exe` | Windows 安装包 |
