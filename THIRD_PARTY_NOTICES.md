# 第三方组件许可与来源清单（QingCao Editor v2.26.51）

> 最后更新：2026-12-18。依据：`requirements-lock.txt`（27 个锁定包，含 sha256）与当前
> Windows 构建环境的 `importlib.metadata`。许可证字段来自包元数据。**本文件不是法律意见**；
> 如有疑问请由许可证持有人/律师确认。

## 0. 本项目的许可证路线（2026-12-18 决定）

**采用方案 B：按 GPLv3 合规分发。**

- 项目**自有代码**继续以 **MIT License** 提供：见 [LICENSE](LICENSE)。
- 发行版（安装包、便携 ZIP、源码归档）因包含 **PyQt5** 与 **QScintilla**（均为 GPLv3 / Riverbank
  商业双许可），作为组合作品按 **GNU GPL v3** 的条款分发：全文见 [COPYING](COPYING)。
- 随 PyQt5 wheel 附带的 Qt 5 运行库（PyQt5-Qt5）采用 **LGPL v3**：全文见
  [COPYING.LESSER](COPYING.LESSER)。
- 每个 Release 同时提供对应源码归档 `QingCaoEditor-v<version>-source.zip`（含构建脚本与依赖锁）。
- 发行版说明：[LICENSE_DISTRIBUTION.txt](LICENSE_DISTRIBUTION.txt)（安装器的许可页也显示该文件）。

## 1. GPL / LGPL 组件与上游源码

| 组件 | 锁定版本 | 许可证 | 上游源码入口（精确版本） |
|---|---:|---|---|
| PyQt5 | 5.15.11 | GPL v3（或 Riverbank 商业许可） | [PyQt5-5.15.11.tar.gz](https://files.pythonhosted.org/packages/0e/07/c9ed0bd428df6f87183fca565a79fee19fa7c88c7f00a7f011ab4379e77a/PyQt5-5.15.11.tar.gz) · [PyPI](https://pypi.org/project/PyQt5/5.15.11/) |
| QScintilla | 2.14.1 | GPL v3（或 Riverbank 商业许可） | [QScintilla-2.14.1.tar.gz](https://files.pythonhosted.org/packages/a9/f6/a7aa4b495dcee4c521b87205de9363fb62ee5fdc8eab91d4ddb97257c85b/QScintilla-2.14.1.tar.gz) · [PyPI](https://pypi.org/project/QScintilla/2.14.1/) |
| PyQt5-Qt5 | 5.15.2 | LGPL v3 | [Qt 5.15.2 源码目录](https://download.qt.io/archive/qt/5.15/5.15.2/single/) |
| PyQt5-sip | 12.19.0 | BSD-2-Clause | [PyPI](https://pypi.org/project/PyQt5-sip/12.19.0/) |

> 上表是 GPL/LGPL 覆盖组件的“对应源码”入口；项目自身的对应源码见每个 Release 的
> `QingCaoEditor-v<version>-source.zip`（包含 `requirements-lock.txt`、`build.py`、
> `installer.iss`、`.github/workflows/release.yml` 与全部许可文件）。
> 若上游 URL 失效，可从 PyPI 项目页按锁定版本查找 sdist。

## 2. 完整锁定清单（27 包，与 requirements-lock.txt 一致）

### 直接依赖（11）

| 组件 | 版本 | 许可证 |
|---|---:|---|
| PyQt5 | 5.15.11 | GPL v3（或 Riverbank 商业许可） |
| PyQt5-sip | 12.19.0 | BSD-2-Clause |
| QScintilla | 2.14.1 | GPL v3（或商业许可） |
| chardet | 7.4.3 | 0BSD |
| requests | 2.34.2 | Apache-2.0 |
| psutil | 7.2.2 | BSD-3-Clause |
| pywinpty | 3.1.2 | MIT（仅 Windows） |
| keyring | 25.7.0 | MIT |
| reportlab | 5.0.1 | BSD |
| pypinyin | 0.55.0 | MIT |
| cryptography | 50.0.1 | Apache-2.0 OR BSD-3-Clause |

### 传递依赖（16）

| 组件 | 版本 | 许可证 |
|---|---:|---|
| backports.tarfile | 1.2.0 | MIT |
| certifi | 2026.11.20 | MPL-2.0 |
| cffi | 2.1.0 | MIT-0 |
| charset-normalizer | 3.4.9 | MIT |
| idna | 3.20 | BSD-3-Clause |
| importlib_metadata | 9.0.1 | Apache-2.0 |
| jaraco.classes | 3.4.0 | MIT |
| jaraco.context | 6.1.2 | MIT |
| jaraco.functools | 4.6.0 | MIT |
| more-itertools | 11.1.0 | MIT |
| pillow | 13.0.0 | MIT-CMU |
| pycparser | 3.0 | BSD-3-Clause |
| PyQt5-Qt5 | 5.15.2 | LGPL v3 |
| pywin32-ctypes | 0.2.3 | BSD-3-Clause |
| urllib3 | 2.8.0 | MIT |
| zipp | 4.1.0 | MIT |

> 非 GPL 的宽松许可证要求保留各自的版权与许可声明；其完整文本可从对应发行包/上游项目获取。
> 本项目的发布门禁确保 `LICENSE`、`COPYING`、`COPYING.LESSER`、`LICENSE_DISTRIBUTION.txt`、
> `THIRD_PARTY_NOTICES.md` 出现在发行目录、便携 ZIP 与源码归档中。

## 3. 本项目如何履行 GPLv3（实施清单）

- [x] **对外声明**：README 许可证段与 [LICENSE_DISTRIBUTION.txt](LICENSE_DISTRIBUTION.txt) 写明
  「自有代码 MIT；发行版整体 GPLv3；Qt 运行库 LGPLv3」。
- [x] **许可证全文**：`COPYING`（GPLv3）、`COPYING.LESSER`（LGPLv3）、`LICENSE`（MIT）随附。
- [x] **构建产物**：`build.py` 把上述文件与 `THIRD_PARTY_NOTICES.md` 复制到 `dist/QingCaoEditor/`；
  复制缺失时构建失败；`installer.iss` 的 `LicenseFile` 指向 `LICENSE_DISTRIBUTION.txt`。
- [x] **对应源码**：发布工作流生成 `QingCaoEditor-v<version>-source.zip`（`git ls-files` 快照 +
  版本/提交 manifest），并作为 Release 资产上传。
- [x] **发布门禁**：`tools/check_release_licenses.py` 检查发行目录、Windows ZIP、源码归档都含
  `LICENSE`、`COPYING`、`COPYING.LESSER`、`LICENSE_DISTRIBUTION.txt`、`THIRD_PARTY_NOTICES.md`；
  `ci_publish_release.py` 与 `release_verify.py` 也要求源码归档存在并核对许可文件。
- [x] **不改额外限制**：README/发行说明中不含与 GPLv3 冲突的“禁止再分发/禁止商用”条款。
- [ ] **法务复核**：正式大范围分发前，由律师确认文本、源码提供方式与商业安排。
- [ ] **可选**：`pip-licenses` 对最终构建环境生成机器可读的第三方清单并附于 Release 说明。

## 4. 发布前检查（人工清单）

- [ ] 打 tag 的提交包含 `COPYING`、`COPYING.LESSER`、`LICENSE_DISTRIBUTION.txt`、`THIRD_PARTY_NOTICES.md`。
- [ ] Release 资产齐全：Windows ZIP、SHA256、签名（强制）、安装器、**源码归档**。
- [ ] `python tools/check_release_licenses.py` 通过（由 release.yml 在发布前运行）。
- [ ] 安装器能显示许可页，`{app}` 下能看到 LICENSE / COPYING / COPYING.LESSER / 发行版说明 / 第三方声明。
- [ ] Release 说明包含“对应源码：QingCaoEditor-v<version>-source.zip”。
- [ ] 保留 PyQt5 / QScintilla / Qt 的版权与许可文本；不得增加额外使用限制。
