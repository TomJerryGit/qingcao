# QingCao Editor v2.26.45 发布说明

> 2026-12-04 · 上一版本：v2.26.44

## 稳定性：隔离插件不再丢回调

修复插件子进程 RPC 的重入缺陷：插件回调里调用宿主 API 时会重读 stdin，
期间收到的下一条 `host.callback` 被丢弃，宿主只能等到 15 秒超时
（隔离调试器 e2e 在 CI 并行时必现）。

- 无关消息改为进入 `DeferredInbox` 队列，主循环优先消费；
- 新增 `tests/test_plugin_host_reentrancy.py`（2 个用例）；
- 隔离调试器 e2e 移出 flaky quarantine；3 进程并发由 3/3 失败转为 3/3 通过。

## 安全：AI 助手的三处加固

| 项 | 变化 |
|---|---|
| 外部链接 | AI 结果里的链接只允许 http/https；`file:`、`smb:`、自定义协议点击不再交给系统处理器 |
| 响应上限 | 宿主 HTTP 代理对普通响应限 4 MiB、流式响应当 8 MiB，超限中止（此前流式无上限） |
| 配置说明 | 密钥存储提示改为与实现一致：密钥环优先，无后端才明文并弹窗 |

## CI：Linux 依赖审计转阻断

`requirements-linux-ci.txt` 的 `pip-audit` 去掉 `continue-on-error` 与 `|| true`，
发现漏洞即红（与锁文件审计一致）。

## 已知限制（延续）

- 隔离调试器断点 e2e 仍登记在 `tests/flaky_quarantine.json`；
- Qt 长跑/并行下的偶发原生崩溃属既有问题，继续分片 + 重试缓解；
- 签名密钥当前使用 runner 本地文件兜底（Secret 读到空值），Secret 恢复后应删除兜底。

## 包信息

| 文件 | 说明 |
|---|---|
| `QingCaoEditor-v2.26.45-windows.zip` | 免安装版 |
| `QingCaoEditor-v2.26.45-windows.zip.sha256.txt` | SHA256 |
| `QingCaoEditor-v2.26.45-windows.zip.sig` | Ed25519 签名 |
| `QingCaoEditor_Setup_v2.26.45.exe` | Windows 安装包 |
