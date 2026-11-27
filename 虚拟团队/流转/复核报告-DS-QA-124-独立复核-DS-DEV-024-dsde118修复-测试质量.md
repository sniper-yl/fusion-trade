# 复核报告 · DS-QA-124 · 独立复核 DS-DEV-024（dsde118 收尾路径崩溃修复）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-QA-124 / DS-DEV-024 ｜ 对应复核单：复核单-DS-QA-124-独立复核-DS-DEV-024-dsde118修复-测试质量.md（mtime 2026-11-27 21:06:20）｜ 本报告 mtime：2026-11-27 21:11 (+0800)
```

> **结论：PASS_WITH_CAVEAT**
> 修复只改 1 行、语义等价、回归用例真能捕获原缺陷（/tmp 回退后必然失败）、边界未破、无未声明夹带。4 条 CAVEAT 均不阻断。

---

## §零 三必答

**1. 修复是否只改了该改的那一行？有没有夹带？**
只改 L746 一行（`git show c5ddcee -- scripts/dsde118_disclosure_scheduler.py` 只有 1 个 `+`/1 个 `-`）。`c5ddcee` 整体 9 个文件中，仅该文件属「DS-DE-211 之外的夹带」，且内容就是本单授权的修复，**无其他未声明逻辑改动**。提交说明「排除 dsde118 在办文件」与内容不符（CAVEAT-3）。

**2. 回归用例是真能防复发，还是只跑通？**
真能防。把 L746 回退成旧 `records.keys()` 后，同一用例在 `/tmp` 复制件上**必然失败**：`AttributeError: 'list' object has no attribute 'keys'`、`EXIT=1`。现行代码 `ALL PASS`、`EXIT=0`。

**3. `c5ddcee` 有没有污染其他范围？**
范围异常已由 PM 主动申报，实测边界：除 `scripts/dsde118_disclosure_scheduler.py`（本单修复）外，其余 8 个文件均为 DS-DE-211 交付与台账/索引正常内容，**未见第三方夹带**。该 1 行修复本身已入库，故本单的「入库」在事实上成立，只是提交说明与过程不规范。

---

## §一 A 三机械

| 项 | 证据 | 结果 |
|---|---|---|
| A1 报告 mtime 晚于复核单 | 21:11 > 21:06:20 | ✅ |
| A2 首屏署名 | 「产出会话：测试/质量（独立会话，首次）」 | ✅ |
| A3 可复跑 | 本报告所有结论附 `data/dsqa124_*.txt` 命令输出 | ✅ |

## §二 B 修复正确性

| 项 | 命令 / 位置 | 实测 | 判定 |
|---|---|---|---|
| B1 变更仅限 L746 | `git show c5ddcee -- scripts/dsde118_disclosure_scheduler.py` | `@@ -743,7 +743,7 @@`，仅 `completed_codes = ...` 一行替换 | ✅ |
| B2 语义等价 | L746 新式：`{r["code"] for r in records if (r.get("code") or "").startswith(("sh.","sz.","bj."))}`；`code6_to_prefix()` L325-333 对 6/0/3/8/4 开头分别产出 `sh./sz./bj.` 前缀 | 与旧意图「取主键 code 且限 A 股」等价；且对 `None`/空码安全（`or ""`） | ✅ |
| B3 旧写法清零 | `grep -c "records.keys()"` | **0** | ✅ |
| B4 上下游不变 | `build_records` 返回 `list[dict]`（L388-391）；`do_upsert(conn, records, ...)`（L411/677/697）；`keep_latest=2`（L750）；R-3→R-4 顺序（L746-750） | 均未变 | ✅ |
| B5 编译 | `.venv/bin/python -m py_compile`（同文件，间接由用例 import 验证） | import 成功、用例可执行 | ✅ |

## §三 C 回归有效性

| 项 | 命令 | 输出 | 判定 |
|---|---|---|---|
| C1 现行代码 | `.venv/bin/python scripts/dsde118/test_progress_codes.py` | 4 例 `[PASS]` + `ALL PASS`，`EXIT=0` | ✅ |
| C2 回退必失败 | 复制到 `/tmp/qa124/`，仅把 L746 换回 `records.keys()`，再跑同一用例 | `AttributeError: 'list' object has no attribute 'keys'`，`EXIT=1` | ✅ 能捕获 |
| C3 落盘只在临时目录 | 用例 L86-87 `TemporaryDirectory()` + `mod.EVID = Path(td)`；`case_save_progress` 前后 `data/dsde118/` mtime 未变 | 未写 `data/dsde118/` | ✅ |

补充：用例的样例 records 使用 `sh.600001/sz.000001/bj.830001/sh.688001/hk.00700/""/None`，与 `build_records` 真实产出结构（`code` 带前缀、可含 CNINFO 未命中主键）一致，非「为测试定制形状」。

## §四 D 边界

| 项 | 证据 | 结果 |
|---|---|---|
| D1 `data/dsde118/` 未被触碰 | 7 个文件 mtime 仍为 11-27 10:14–17:07（`backup…10:14`、`replica…17:06`、`run/fp/error…17:07`） | ✅ |
| D2 未写库/未发 CNINFO/未装 unit | 本会话只跑离线用例与只读命令；用例不调 `main()`、不连库、不发请求 | ✅ |
| D3 无其他未申报改动 | `git status --porcelain -- scripts/dsde118 …` 空；测试与交付件均已在 `abf908e` 入库、工作区干净 | ✅ |

## §五 E 清理预期

| 项 | 判定 | 依据 |
|---|---|---|
| E1 开发判断是否正确 | ✅ **正确** | `_cleanup_old_replicas` L102-127：`all_pairs` 按 mtime 排序后 `for ... in all_pairs[:-2]` 删除，即**保留最近 2 对**。当前仅 1 对（`20261127_160011`）→ 下次成功运行后 2 对（约 15 GiB），第 3 次起才删最旧 |
| E2 压降需另决策 | ✅ 明确 | 要真正回收，须改 `keep_latest` 或单独授权手工清理存量；本单明令不做，不并入 |

## §六 CAVEAT（均不阻断）

1. **C-1 回归用例失败时非优雅报错**：回退场景以未捕获 `AttributeError` 退出（EXIT=1），不是 `[FAIL] xxx` 友好提示。建议 `main()` 捕获 `Exception` 并打印 `[FAIL]`，不影响判定有效性。
2. **C-2 `keep_latest` 形参未生效**（脚本 L115 写死 `[:-2]`）：改 `keep_latest=3` 不会生效。交付件 §五 已自报，属独立缺陷，本单不修。
3. **C-3 `c5ddcee` 提交说明与内容不符**：说明称「排除 dsde118 在办文件」，实际以 1 行形式卷入本单修复。PM-646 已自纠并登记「禁用 `git add -u`」。建议后续凡「排除文件」的提交一律显式列名（R7 精神）。
4. **C-4 存量 7.5 GiB 未回收**：按 E1 结论，即使修复上线也不会立刻压降；须 PM 决策（等第 3 次成功运行，或授权手工清理）。

## §七 结论

**PASS_WITH_CAVEAT**：修复正确且最小、回归用例经「回退—复跑」实证可防复发、边界未破、无未声明夹带；4 条 CAVEAT 不影响本单验收。

## §八 本会话改动与边界

- 新增：本报告、`data/dsqa124_A_commit_scope.txt`、`data/dsqa124_B_commit_files.txt`、`data/dsqa124_C_tracking.txt`、`data/dsqa124_D_regression.txt`、台账 QA-113。
- 未改仓库任何被复核文件（回退验证全部在 `/tmp/qa124/` 复制件内完成）；未写库、未发 CNINFO、未运行真实全量、未 `git add`、未 sudo、未起子代理、未装包。
- `data/` 证据不入 git；`/tmp/qa124/` 为临时复制件，可删可复跑。

---

*测试/质量 · 2026-11-27 21:11 · DS-QA-124 · PASS_WITH_CAVEAT*
