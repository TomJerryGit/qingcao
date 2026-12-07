# v2.26.50 发布验证记录

- **发布日期**：2026-12-07（`published_at` 2026-12-07T08:46:35Z）
- **Tag**：`v2.26.50` → 提交 `48199eb`
- **Release**：id `472013423`，https://github.com/TomJerryGit/qingcao/releases/tag/v2.26.50
- **CI 运行**：Release `#165`，结论 **success**（含 `Verify release assets`）。
  这是连续第二次全自动成功发布（#164、#165）。

## 资产清单（API 记录）

| 文件 | 大小 | GitHub 记录的 sha256 digest |
|---|---|---|
| `QingCaoEditor-v2.26.50-windows.zip` | 63,892,627 B（60.93 MB） | `8b0652cb1204a50b6b633faa619b8673d1e078f1113a7025470d3ef810e103bb` |
| `QingCaoEditor-v2.26.50-windows.zip.sha256.txt` | 102 B | `a5bd8b016ab934c5736b4976688cc288c0adb69f00f25d40cf22b8744a8723c0` |
| `QingCaoEditor-v2.26.50-windows.zip.sig` | 88 B | `a8d65eb4ba5843c575f3f14a1f20ea9179521950e63ae38ccdbdebe50e8241c6` |
| `QingCaoEditor_Setup_v2.26.50.exe` | 46,201,171 B（44.06 MB） | `f63361afaeff6ffd742e60be019e8fb95042d865244588ae99a4020ecad9d65f` |

相对上一发布（v2.26.49）ZIP **−1.23 MB（−2.0%）**。

## 独立复核（本次实测）

```
gh release download v2.26.50 --repo TomJerryGit/qingcao \
   --pattern '*sha256*' --pattern '*.sig' --pattern '*windows.zip'

计算=8B0652CB1204A50B6B633FAA619B8673D1E078F1113A7025470D3EF810E103BB
期望=8B0652CB1204A50B6B633FAA619B8673D1E078F1113A7025470D3EF810E103BB
匹配=True

# Ed25519 验签（resources/trusted_keys.json）
1f32f745 -> False
2a039275 -> True
```

## 本版内容

稳定性修复：远端面板刷新在 GC 期间的原生崩溃（`QDockWidget.destroyed` 回调在 GC
中途重入解释器）已根除；原用例移出 quarantine；TODO 债务口径更正为 0。

详见 `docs/release_notes_v2.26.50.md` 与审计附录 AA。

## 结论

- 四个资产齐全，SHA256 与 Ed25519 签名均通过独立验证；
- CI 全链路（测试 → 构建 → 安装包 → 发布 → 验签）成功；
- 发布说明与实际产物一致。
