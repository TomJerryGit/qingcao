# QingCao Editor v2.26.47 发布说明

> 2026-12-07 · 上一发布：v2.26.45

> v2.26.46 因发布环节受阻未产生 Release，本版已合并其全部内容。

## AI 助手：配置自动识别 + 可操作的错误提示

- 配置对话框新增 **🔍 自动识别**：
  - 本机服务：Ollama(11434)、LM Studio(1234)、vLLM(8000)、LocalAI(8080)；
  - 环境变量：`OPENAI_API_KEY` / `DEEPSEEK_API_KEY` / `DASHSCOPE_API_KEY` /
    `MOONSHOT_API_KEY` / `ZHIPUAI_API_KEY` / `ANTHROPIC_API_KEY`；
  - 识别结果只填充表单，**不会保存**，手工配置始终可用。
- 404 错误提示可操作化：
  - Ollama 缺模型时直接给出 `ollama list` / `ollama pull <模型>`；
  - 其他 Provider 显示 Provider / Model / base_url，并提示 /v1 后缀问题。

## 安全

| 项 | 变化 |
|---|---|
| 外链 | 统一到 `core/safe_links.py`，只放行 http/https；覆盖插件市场列表/详情、Markdown 预览、AI 结果 |
| 响应上限 | 宿主 HTTP 代理：普通响应 4 MiB、流式 8 MiB，超限中止 |

## 发布与 CI

- 发布步骤：**15 分钟硬超时 + 无缓冲日志**（卡住时日志能看到进度）；
- job 超时从 120 分钟收紧到 60 分钟；
- 发布改为 **草稿 → 上传 → 校验 → 发布**，失败不再留下空 Release；
- 自托管 runner 清理被忽略的生成文件（旧版本号文件、旧 ZIP、旧安装包）；
- `requirements-linux-ci.txt` 审计转为阻断。

## 稳定性

- 插件子进程 RPC 重入修复：回调内发起宿主调用时不再丢弃后续回调
  （隔离调试器 e2e 的 15 秒超时根因）；
- 远程面板 refresh 增加 `_stopping` 守卫。

## 工具

- `push.cmd` / `tools/push_release.py`：预检 → 提交 → 推送 → 打/移 tag；
  支持 `--dry-run`、`--retag`、`--no-push`，push 失败自动重试。

## 已知限制

- 隔离调试器断点 e2e 与远程面板刷新用例仍在 `tests/flaky_quarantine.json`；
- Authenticode 仍未启用（需证书），安装包会触发 SmartScreen；
- 大文件（10 MB / 2 MB Python）打开耗时仍超内部阈值。

## 包信息

| 文件 | 说明 |
|---|---|
| `QingCaoEditor-v2.26.47-windows.zip` | 免安装版 |
| `QingCaoEditor-v2.26.47-windows.zip.sha256.txt` | SHA256 |
| `QingCaoEditor-v2.26.47-windows.zip.sig` | Ed25519 签名 |
| `QingCaoEditor_Setup_v2.26.47.exe` | Windows 安装包 |
