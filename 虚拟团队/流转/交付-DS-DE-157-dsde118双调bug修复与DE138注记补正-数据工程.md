# 交付 · DS-DE-157 · dsde118 双调 bug 修复 + DE-138 三项更正注记补正 → 数据工程

| 项 | 内容 |
|---|---|
| 任务号 | DS-DE-157（派单 PM-535，索引 #398；来源 DS-QA-087 C-CAVEAT① + DS-QA-078 C-2） |
| 承接 | 数据工程（真独立会话，非 PM/架构/测试自兼、非子代理） |
| 台账回合 | DE-198（DE 段前最大 DE-197 → 198，落盘前 `grep -c DE-198`=0 自检未撞号） |
| 交付时间 | 2026-11-25 12:4x |
| 取证目录 | `scripts/dsde157/` → 实为 `data/dsde157/`（派单 §三指定）+ 新增测试 `tests/test_dsde157_single_fetch.py` |
| 结论 | **✅ 全项达标**：每票 fetch 调用次数 1（反向验证非假绿）、异常全走 R-2 降级、8/8 单测、DE-138 R7 三项注记原文零改、生产库 md5 前后一致 |

---

## §零 人话版结论

**两件整改都做完了。第一件：查 CNINFO 公告原来同一只票查两遍，第二遍出错还会让整个程序崩掉——现在删掉了多余的第二遍，一只票只查一遍，出错也老老实实跳过并记录。用"改回旧代码测试就该失败"证明了这个修复是真的（不是测试写着玩的）。第二件：一份老交付件漏写的三条更正说明，补在文末了，原文一个字没动。数据库一个字节都没改。**

## §一 执行内容

| 项 | 内容 |
|---|---|
| R-A 代码 | `scripts/dsde118_disclosure_scheduler.py::build_records` 删除原 L374 第二次 `fetch_cninfo_active` 裸调用；保留 L359-372 try 内 R-2/R-3 降级逻辑原样不动；复用已带降级的 `anns` |
| R-B 文档 | `流转/交付-DS-DE-138-…md` 文末追加 R7 注记（DS-DE-157 三项更正），原文一字不改 |
| 零写库 | 生产库 `data/fusiontrader.db` md5 前 `3a46558792d4aa5a5e0b13bdfb4622d0` == 后 `3a46558792d4aa5a5e0b13bdfb4622d0` |

## §二 R-A 修复与证据

**代码 diff（唯一功能性变更，全文见 `data/dsde157/code_diff.txt`）**：

```diff
-        anns = fetch_cninfo_active(code6)     # 原 L374 第二次裸调用（无降级保护、覆盖第一次）
+        # DS-DE-157 R-A：原 L374 的第二次裸调用已删除。
+        # 复用上方 try 内已带 R-2/R-3 降级的 anns：每票只请求一次、异常全走降级、不再静默覆盖。
         if not anns:
             continue
```

**静态守卫**：`grep -n fetch_cninfo_active` → 定义 L279 + 唯一调用点 L360（`grep` 中 L374 仅为注释文字、非调用）。代码 md5 改前 `c224f6c4…` → 改后 `db9a7703…`。

**验收对照**：

| 验收项 | 期望 | 实测 | 判定 |
|---|---|---|---|
| ①每票只调一次 fetch | 调用次数=1 | T1：2 票 `mock_fetch.call_count == 2`（每票 1 次）；T3：源码调用点恰 1 处 | ✅ |
| ②异常全走 R-2 降级 | 不冒泡、失败票收录、error log | T2：`RetriesExhausted` 不抛出、2 失败票收录（`last_status=503`）、`write_error_log` 被调用、东财兜底票保留 | ✅ |
| ③既有 5/5 单测全过 | 5/5 | `test_dsde118_hardening.py` 5 passed | ✅ |
| ④反向验证非假绿 | 旧代码测试必失败 | 用备份旧代码跑新增测试：`F.F`（T1 `actual 4`、T3 `实际 2`），修复后 `3 passed` 且全量 8 passed | ✅ |
| ⑤零写生产库 | md5 一致 | 前后 md5 逐位相同 `3a4655…` | ✅ |

**反向验证说明**：本单特意新增独立测试 `tests/test_dsde157_single_fetch.py`（3 项），并**未删改既有 `test_dsde118_hardening.py` 任何断言**。为排除"新增测试恒真假绿"，将代码临时换回改动前备份跑同一测试——T1/T3 如预期失败（证明测试确实在检测双调）、T2 通过（降级路径原本正常），随后恢复修复版代码并复跑 8/8 全过。全过程 `cp` 恢复已确认，最终代码 md5 `db9a7703…`。

## §三 R-B DE-138 三项更正注记（R7 只增不改）

**原文件完整性机器验证**（`data/dsde157/` 备份比对）：

| 检查 | 结果 |
|---|---|
| 改前长度 / 改后长度 | 5740 / 6576 字符 |
| 原文完整前缀保持 | `True`（改后文件以改前全文开头，一个字未删未改） |
| 新增字符 | 836（纯文末追加） |
| 三项注记在位 | 全部命中（7/7、five **6**、n_factors=23） |

三项更正内容：①「7 用例全 PASS」→ 修复当时 7/7，现因 `test_intraday_timestamp_check` 存量脆弱用例间歇失败（归 DE-138/DE-148 域）；②「five=9」→ 本次窗口实写 five **6** 行、当日累计 16 含调试期；③「n_factors=0」→ 实库 `n_factors=23`。注记标注「DS-DE-157 追加 / 2026-11-25 / 只改文字不改代码」。

## §四 红线自查

| 红线 | 合规 |
|---|---|
| 只改 build_records 双调 + DE-138 文末注记 | ✅ diff 仅一删一注；DE-138 原文完整前缀保持 |
| 不改其他生产代码/单测断言 | ✅ `test_dsde118_hardening.py` 一字未动；仅新增独立测试文件 |
| 不改 src/factors、不改配置 | ✅ 未触碰 |
| 零写生产库 | ✅ md5 前 == 后；单测 FT_TEST_DB=slim 隔离 |
| R7 只增不改 | ✅ DE-138 原文一字未动 |
| 不判 gate/admission/OOS | ✅ |
| 不装包/不常驻/不起子代理 | ✅ 真独立会话 |
| 不自评闭环 | ✅ 交付后归 PM 粗评 + 必派 R11 |

## §五 取证与复跑

| 文件 | 用途 |
|---|---|
| `data/dsde157/dsde118_disclosure_scheduler.py.before` | 改动前代码备份（可回滚） |
| `data/dsde157/DE138_delivery.before.md` | DE-138 改动前备份（可回滚） |
| `data/dsde157/code_diff.txt` | 代码 diff |
| `data/dsde157/md5_before.txt` / `md5_after.txt` | 零写库 md5 前后对照 |
| `data/dsde157/pytest_hardening.txt` | 既有 5 项单测复跑 |
| `data/dsde157/pytest_dsde157_single_fetch.txt` | 新增 3 项防双调测试 |
| `data/dsde157/pytest_reverse_before_code.txt` | 反向验证（旧代码 F.F，非假绿证据） |
| `data/dsde157/pytest_final_all.txt` | 恢复修复后全量 8/8 |
| `tests/test_dsde157_single_fetch.py` | 新增回归测试（可复跑） |

复跑命令（单测隔离 slim、不写生产库）：
```
cd D:/文档/WorkBuddy/FusionTrader
set FT_TEST_DB=data/fusiontrader_slim.db
C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe -m pytest tests/test_dsde118_hardening.py tests/test_dsde157_single_fetch.py -q
```

## §六 移交与闭环路径

- **本单完成**：R-A 代码修复 + R-B 文档注记补正，验收五项全过、红线全守。
- **归 PM**：粗评 + 必派 R11（测试独立复核点：每票调用次数=1 复跑、反向验证证据、DE-138 原文完整性、零写库 md5）。本单不自判放行、不消耗 OOS 判定权。
- **关联**：DS-DEV-015（A3 文档更正单，索引 #399）为并行单，本单未触碰。
