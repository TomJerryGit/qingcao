# Windows 安装器验证（Sprint 4 / task-27）

日期：2026-11-19

## 环境

- Inno Setup 6.7.3（winget 已安装，路径：%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe）
- 修复：`build_installer.py` 增加 per-user Inno 路径；
- 缺失中文语言文件 `ChineseSimplified.isl` → 自动降级英文安装界面编译（`installer_local.iss`）。

## 构建

- 命令：`python build_installer.py`
- 结果：成功
- 产物：`installer/QingCaoEditor_Setup_v2.26.20.exe`（44.89MB）

## 验证

| 路径 | 结果 |
|---|---|
| 静默安装（/DIR=临时目录） | ✅ exit 0，14 个文件，主程序存在 |
| 覆盖安装（升级路径） | ✅ 两次安装均 exit 0 |
| 卸载 | ✅ exit 0，安装目录删除 |

## 遗留

- 中文安装界面需补充 `ChineseSimplified.isl`（当前英文）；
- 安装器资产未纳入 Release（仅本地验证）。

## 补充（2026-11-19）

- 中文语言文件已加入 `installer/ChineseSimplified.isl`（来源：kira-96 翻译项目）；
- 安装器编译**中文界面成功**；
- `ci_publish_release.py` 自动包含安装器资产；
- v2.26.20 Release 已补传：`QingCaoEditor_Setup_v2.26.20.exe`（44.9MB）。

---

# v2.26.43 复核（2026-12-02）

## 环境

- Inno Setup **6.7.3**，winget 安装于 **用户目录**：
  `%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe`（安装体积 32.6 MB）。
- `build_installer.py::find_inno_setup()` 覆盖该 per-user 路径；本次新增
  `python build_installer.py --check` 作为唯一判定入口，`release.yml` 在构建
  安装包前调用它（此前工作流里没有该检查，缺 ISCC 时会先发布再失败）。

## 构建

```powershell
python build.py --clean --no-upx --quiet    # dist/QingCaoEditor（约 146 MB）
python build_installer.py                    # 版本注入 + lzma 编译
```

| 项 | 结果 |
|---|---|
| 产物 | `installer/QingCaoEditor_Setup_v2.26.43.exe` |
| 大小 | **44.04 MB** |
| SHA256 | `E0AF7F395B3A39DB544E9114F92D7D77B3B2D4601B94D5A1F8B4E081EDAFAACD` |
| 版本注入 | `installer_version.iss` 生成 v2.26.43 并被 `installer.iss` 内联 |

## 静默安装 / 卸载冒烟

参数：`/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP- /NOICONS /DIR=<临时目录>`

| 阶段 | 结果 |
|---|---|
| 静默安装 | ✅ exit 0；471 个文件、150.8 MB；主程序与 `unins000.exe` 均存在 |
| 卸载项注册 | ✅ 安装后出现 `{8D4F5E7A-…}_is1`，卸载后归零 |
| 静默卸载 | ✅ exit 0；安装目录被删除，卸载项移除 |
| `QingCao.Document` 关联 | ✅ 已清理 |
| `.qc` 扩展名键 | ⚠️ `HKLM\Software\Classes\.qc` 保留，但**0 值 0 子键**（`uninsdeletevalue` 的标准行为：只删关联值，保留扩展名键，避免破坏他人关联） |

## 结论

安装、卸载、版本注入、资产命名全部符合 `ci_publish_release.py` 的预期；
`release.yml` 的 `Ensure Inno Setup`（调用 `build_installer.py --check`）可正确
识别 per-user 安装。若将来希望卸载后连空的 `.qc` 键也删除，把该行的
`Flags: uninsdeletevalue` 改为 `uninsdeletekey` 即可（`.qc` 为本应用独占扩展名，
风险可控）。
