# TODO / FIXME 盘点结论（2026-12-07）

## 结论

**不存在"121 处技术债" backlog。** 之前的 121 是**统计口径误计**：把产品词汇
（TODO 面板）、测试样例字符串与"检测 TODO 的工具本身"都算进去了。

按"注释形态的真实债务标记 + 排除产品/测试/工装文件"重新统计：

| 类别 | 数量 | 说明 |
|---|---|---|
| 产品词汇（todo_panel / i18n / 功能名） | 36 | 例如 `"TODO 面板"`、`"todo.count": "TODO: {n}"` |
| 测试样例数据 | 24 | 测试用的 markdown/源码样例里含 `# TODO: fix this` |
| 工具自身的 TODO 检测逻辑 | 12 | `health_check.py` 的"TODO 统计"、`code_smell.py` 的 TODO 正则 |
| 真正注释形态的债务 | **0**（2 处命中均为产品注释） | 无 `# TODO:` / `# FIXME:` / `# HACK:` 待办 |

## 建议的统计口径（后续沿用）

```python
# 只统计"注释形态"的债务，并排除产品/测试/工装
pattern = r"^\s*#\s*(TODO|FIXME|HACK)\b"      # 而非全文件 grep "TODO"
exclude = ("plugins/todo_panel/", "tests/", "tools/health_check.py",
           "tools/audit_stubs.py", "tools/new_plugin.py", "core/code_smell.py")
```

## 后续动作

1. 评估报告（v2.26.49）中"TODO 121 处"已更正为"0 条真实注释债务（121 为误计）"；
2. 如希望长期保持为 0，可把上面的口径加进 `tools/health_check.py` 的检查项，
   在 CI 中只对"新增注释债务"报警（用基线文件，避免历史噪声）；
3. 本轮新增的 AI 附件/导出等代码未引入 TODO 标记，无需清理。

## 附：完整命中清单的生成方式

```powershell
Get-ChildItem . -Recurse -File -Include *.py |
  Where-Object { $_.FullName -notmatch '\\\.git\\|\\build\\|\\dist\\|\\_archive\\' } |
  Select-String -Pattern 'TODO|FIXME|HACK'
```
再按上表分类；也可直接用 `python tools/health_check.py` 的"检查 6: TODO 统计"
（注意该工具输出的数字是**原始命中**，不是债务数）。
