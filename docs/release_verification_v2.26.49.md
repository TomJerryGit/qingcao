# v2.26.49 发布验证记录

- **发布日期**：2026-12-07（`published_at` 2026-12-07T07:48:26Z）
- **Tag**：`v2.26.49` → 提交 `1a893d0`
- **Release**：id `471957454`，https://github.com/TomJerryGit/qingcao/releases/tag/v2.26.49
- **CI 运行**：Release `#164`，结论 **success**（含 `Verify release assets`
  的下载比对与验签）——这也是 Z-5 修复后的首次完整成功发布。

## 资产清单（API 记录）

| 文件 | 大小 | GitHub 记录的 sha256 digest |
|---|---|---|
| `QingCaoEditor-v2.26.49-windows.zip` | 63,893,117 B（60.93 MB） | `ff74b5a6a48610eb08291515d9278c7dcae3e1ba9051cf25f5af106e3fb7eac2` |
| `QingCaoEditor-v2.26.49-windows.zip.sha256.txt` | 102 B | `43c27841e1303af00207a07b8da0ac0495abf8dde3526ba335ca934f225d9240` |
| `QingCaoEditor-v2.26.49-windows.zip.sig` | 88 B | `22df791433aa84338fd903e8623d34a8bb595aef3bbb4bf562012a4e6e3e56a6` |
| `QingCaoEditor_Setup_v2.26.49.exe` | 46,197,853 B（44.05 MB） | `ebdd578b00bad4dd3963a661458fe685b6641e9b1cba9f3eea8c4044db5e4898` |

相对上一发布（v2.26.48）ZIP **−1.23 MB（−2.0%）**。

## 独立复核（本次实测）

```
gh release download v2.26.49 --repo TomJerryGit/qingcao \
   --pattern '*sha256*' --pattern '*.sig' --pattern '*windows.zip'

计算=FF74B5A6A48610EB08291515D9278C7DCAE3E1BA9051CF25F5AF106E3FB7EAC2
期望=FF74B5A6A48610EB08291515D9278C7DCAE3E1BA9051CF25F5AF106E3FB7EAC2
匹配=True

# Ed25519 验签（resources/trusted_keys.json）
1f32f745 -> False
2a039275 -> True
```

## 本版内容

AI 助手多文件上下文迭代：附件拖拽/排序/chip 移除、附带当前文件（2 万字符截断 +
与原始代码去重）、发送前摘要（附件/当前文件/历史/字符与 token 粗估）、折叠历史、
清空显示、导出 Markdown、追问模板；以及"发布成功却 exit 1"的流程修复（Z-5）。

## 发布过程中的两处修复

1. **测试收集阶段污染**：`tests/test_ai_context.py` 顶层 import 插件包，pytest 收集时
   即绑定真实 `QSettings`（隔离 fixture 尚未生效），导致 4 个顺序相关失败；
   改为 autouse fixture 延迟导入。
2. **沙箱审计基线**：导出 Markdown 引入写文件，审计报 `missing=filesystem`；
   `ai_assistant` 清单正式声明 `filesystem` 权限（version → 2.2.0），审计恢复
   `verdict=warn missing=-`，与基线一致。

## 结论

- 四个资产齐全，SHA256 与 Ed25519 签名均通过独立验证；
- CI 从测试到发布、验签全链路通过（Z-3/Z-4/Z-5 修复均生效）；
- 发布说明与实际产物一致。
