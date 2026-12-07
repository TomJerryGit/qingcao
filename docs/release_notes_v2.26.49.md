# QingCao Editor v2.26.49 发布说明

> 2026-12-07 · 上一发布：v2.26.48

## AI 助手：多文件上下文与对话体验

| 能力 | 说明 |
|---|---|
| 附加参考文件 | 📎 按钮或**直接拖文件进对话框**；最多 5 个、单文件 5 万字符、总量 20 万字符 |
| 附件标签 | 可点击 **✕ 移除**；**拖动 chip 可调整顺序**，顺序即发送顺序 |
| 附带当前文件 | 追问时自动带上当前编辑器全文（默认勾选，2 万字符截断；与最初分析代码相同则去重） |
| 发送前摘要 | 「附件 N 个 · 当前文件 ✓/— · 历史 M 轮 · 约 K 字符（≈T tokens）」，输入防抖更新 |
| 折叠历史 | 只显示最近 2 段，标注"已折叠更早的 N 段" |
| 清空显示 | 只清界面、**保留对话上下文**（与新会话区分） |
| 导出 Markdown | 标题、导出时间、附件清单（含截断标记）、原始代码字符数、正文 |
| 追问模板 | 更简洁 / 加中文注释 / 补充单元测试 / 解释原因 / 给使用示例；追加不覆盖、重复不叠加 |

所有附件仅作为**只读上下文**拼入 prompt，不保存、不上传；上限可避免一次性塞入整仓库。

## 发布流程

- 修复"发布成功却步骤 exit 1"：`Start-Process` 的 `ExitCode` 可能为 `$null`，
  且 GitHub powershell 包装会 `exit $LASTEXITCODE` —— 现在以日志中的 `RELEASE_OK`
  兜底判定，并在成功路径显式 `exit 0`（附守卫测试）。

## 验证

- `tests/test_ai_context.py`：14 个用例（含对话框冒烟：附加、排序、移除、摘要、模板、
  折叠、导出、清空）；
- `ai_result_dialog.py` 897 行（架构上限 900）；
- `ruff check` 与 `ruff format --check` 全绿。

## 已知限制

- 附件排序目前只支持在同一对话框内拖动；跨会话不保存附件；
- token 预估为粗估（中英混合约 2 字符/token），仅用于提示；
- 隔离调试器断点 e2e 与远程面板刷新用例仍在 `tests/flaky_quarantine.json`；
- Authenticode 未启用（按决定不做）。

## 包信息

| 文件 | 说明 |
|---|---|
| `QingCaoEditor-v2.26.49-windows.zip` | 免安装版 |
| `QingCaoEditor-v2.26.49-windows.zip.sha256.txt` | SHA256 |
| `QingCaoEditor-v2.26.49-windows.zip.sig` | Ed25519 签名 |
| `QingCaoEditor_Setup_v2.26.49.exe` | Windows 安装包 |
