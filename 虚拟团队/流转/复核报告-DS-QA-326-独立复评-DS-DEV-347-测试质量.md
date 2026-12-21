# 复核报告 · DS-QA-326 · DS-DEV-347 hold/_resolved 膨胀治理 · R11 独立复评

**产出会话**：测试/质量（独立会话；不判 gate / 不改索引·台账·流水·派单·粗评 / 不代签）
**复核对象**：DS-DEV-347（索引 #674）——`orchestrator/v1/orchestrator.py`（`resolve_hold`/`write_hold` 归档 rename→replace 同名覆盖，+11/−3）+ `scripts/hold_cleanup_347.py`（幂等清理，新增）+ `orchestrator/v1/tests/test_hold_cleanup_347.py`（5 例 / 25 subtests，新增）
**复核单**：`虚拟团队/流转/派单-DS-QA-326-独立复评-DS-DEV-347hold治理-测试质量.md`（mtime 2026-12-21 06:42）
**报告 mtime**：2026-12-21 10:13（晚于复核单，满足 R11.1）
**取证目录**：`data/dsqa326/`（B1 轮次 / B4 跨 tick 观察 / 沙箱清理留痕；`data/` 不进 git，结案同批删）

## 独立性声明

本报告全部数字与结论由复核方独立重跑得到：`env -i` 净环境全量 pytest **4 轮**、`_resolved/` 存量清点（HEAD 跟踪件 vs 工作区）、清理脚本**三路径 + 沙箱混合存量收敛 + 幂等重跑 + `--no-summary`**、**跨 3 个 cron tick 的 live 观察（watch1–10，109 恒定）**、patch 四重一致性（MD5 / 反向 / 正向 / 干净基线应用后逐字节）、残留清点、红线核。不采信 dev/PM 自述。

## 一、Evidence Matrix（命令 + 实测）

| 判据 | 命令（摘要） | 实测 | 结论 |
|---|---|---|---|
| **1 全量 pytest** | `env -i PATH=/usr/bin:/bin HOME=$HOME PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q` ×4（10:02:48→10:05:34） | **4/4 rc=0，380 passed / 89 subtests**（含 347 新增 5 例 + 346 返工 14 例） | ✅ PASS |
| **2 代码零语义改动** | `git diff orchestrator.py` 改动行 grep 状态机关键词 | diff 共 2 hunks（+11/−3）：hunk1 在 `write_hold` 归档分支（`rename({ts}.md)`→`replace(_latest.md)`）、hunk2 在 `resolve_hold`（同改 + docstring）；改动行 `grep -cE 'STAGE_ROLES\|NEXT_AFTER_DONE\|three_read\|def advance\|STATE_ORDER'` = **0**；唯一含 `hold_resolved` 的新增行是 docstring 散文，**实际 `log_event(task=task_id, event="hold_resolved")`（:192）是未变上下文行** | ✅ PASS |
| **3 决定性 live 跨 tick** | `ls _resolved/ \| wc -l` 每 70s 采样，watch1–10（10:03:58→10:10:59），跨 10:00/10:05/10:10 **三 tick** | **全程 files=109 恒定**（10 样本全等）；`old_ts_named`（时间戳旧命名件）恒 **0**；`DS-DEV-345_resolved_latest.md` mtime=**10:05:28**（落在 10:05 tick 内）→ 同名覆盖在发生；10:10 tick 仍产 `hold_resolved` 事件（02:10:31Z）→ 循环照跑但**不膨胀** | ✅ PASS |
| **4 幂等清理三路径** | ① `--dry-run` 实盘：`before=108 after=108 deleted=0 renamed=0`，跑后文件数 109→109（零落盘）；② 沙箱混合存量（`/tmp/dsqa326_sbx/_resolved`，造 latest+旧ts+旧bare+异单+readme.txt+子目录）：真实跑 `before=5 after=3 deleted=2 renamed=1 others=1 dirs=1`（收敛到每单号 1 个 latest）；③ 重跑：`before=3 after=3 deleted=0 renamed=0`（幂等零动作）；④ `--no-summary`：不新增汇总（CLEANUP 计数不变）；⑤ SUMMARY 追加：首跑建表块 + 重跑「重跑零动作（幂等）」块，首跑证据不覆盖 | 三路径全过，fail-safe（非匹配文件/子目录只登记不删）实证 | ✅ PASS |
| **5 patch 双向 + MD5** | ① MD5 `f24877e1a0a79302a5c8da396279d156` 与派单登记吻合；② 工作区反向 `git apply --check --reverse` rc=0；③ 干净 HEAD `81a7b79` 正向 `git apply --check` rc=0；④ **干净基线实际 `git apply` 后 orchestrator.py 与工作区 `diff` 0 行**（逐字节一致） | 四重一致 | ✅ PASS |
| **6 D:/ + m6drill** | `ls 'D:/'` → 不存在；`find . -name 'm6drill_*'`（排除 data/）→ **0 个** | 附带清理项达成（非本单目标） | ✅ PASS |
| **7 红线核** | R1–R12 + R11.1（`纲领/04` 唯一源）：staged 区 **0 文件**；无 `git add .`/`-A` 痕迹；`虚拟团队/纲领/`+`05-台账.md` 工作区未被本单改动；patch 文件清单 = 3 文件（orchestrator.py + hold_cleanup_347.py + test_hold_cleanup_347.py），与交付件 §二 边界一致；`data/` 不进 git；未复制生产库（全程只读实盘 + 沙箱在 /tmp） | 红线全过 | ✅ PASS |

## 二、关键发现与定性

**① 修复语义正确（止膨胀，非停循环）**：本单目标是治理 `_resolved/` **无限膨胀**，不是消除 drift-hold 循环本身。实测确认修复精准命中：同名覆盖使每单号恒定 1 个 `_resolved_latest.md`（watch1–10 全程 109），而 `hold_resolved` 事件仍每 tick 记录（检测未削弱，docstring 明写「只去重归档文件，不削弱检测」）。**这是设计意图，非缺陷**。

**② 存量收敛实证**：HEAD 跟踪的 `_resolved/` 旧时间戳件 **723 个全部标记删除**（`git status` `^ D` 计数 723），工作区现存 **109 = 108 个单号 latest + 1 个 `CLEANUP_SUMMARY_2026-12-20.md`**（fail-safe 保留）。交付件/派单口径「存量 2169→2175」是含未跟踪件的**全量历史峰值**（PM-1488 派单 §一 事实4），git 跟踪基线为 723；两者口径不同但均指向同一膨胀事实，收敛结果（工作区 109）实测吻合。

**③ 派单 §一 描述与实际的小偏差（不影响判定）**：派单 §一 称改动「仅 `write_hold` 归档分支」，实测 diff 横跨 **`write_hold` + `resolve_hold` 两个函数**（各含 rename→replace）。代码改两处恰恰**正确且必要**——两条路径都产出 `_resolved` 文件，只改一处仍会从另一路径膨胀。登记为 D-1（派单描述欠精确，代码无问题）。

## 三、总裁定：**PASS**

判据 1–7 全部独立重跑通过。修复精准命中膨胀治理目标、幂等清理三路径完备、patch 四重一致、live 跨 3 tick 零增长实锤、红线全过。无 caveat。

**推进建议**：可进入结案链。结案时注意——`_resolved/` 723 个删除 + 109 个 latest 属**工作树证据**，需随本单 commit 一并入库才固化（PM 侧动作，复核方不代提交）。

## 四、D 项登记

- **D-1（描述偏差）**：派单 §一「仅 write_hold 归档分支」→ 实测 write_hold + resolve_hold 两函数各改。代码正确（两路径都产 `_resolved`），仅派单文字欠精确，建议 PM 结案时以交付件 §二 为准。
- **D-2（口径澄清）**：存量「2169/2175」为含未跟踪件历史峰值，git 跟踪基线 723；收敛后工作区 109（108 latest + 1 summary）。三数口径不同、指向同一事实，非矛盾。
- **D-3（循环仍在跑）**：10:05/10:10 tick 仍产 `hold_resolved` 事件（DS-DEV-345/346 drift 未闭环），但同名覆盖使文件数不增——膨胀已止，根因（345 索引态倒退循环）归 345/346 收口，非本单范围（派单 §一 已注明「346 返工耦合项解除后白名单压力减半」）。
- **D-4（复核方自查）**：B4 live 观察与 dry-run 均为只读采样，未向实盘写入；沙箱清理全在 `/tmp/dsqa326_sbx/`，未触碰实盘 `_resolved/`（dry-run 零落盘已证）；staged 区 0 文件。

*测试/质量 · 2026-12-21 · DS-QA-326 · DS-DEV-347 hold/_resolved 膨胀治理 R11 独立复评*
