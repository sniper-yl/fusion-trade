# 交付：DS-DEV-347 · hold/_resolved 膨胀治理（resolve_hold 同名覆盖 + 幂等清理脚本 + D:/ 空壳）· 开发

> **产出会话**：开发（本会话）　**线别**：系统线　**索引**：#674（DS-DEV-347，已派发）
> **派单文件**：`虚拟团队/流转/派单-DS-DEV-347-hold-resolved膨胀治理-开发.md`（台账 PM-1488）
> **基线 commit**：`71c4a18`（patch 生成时主仓 HEAD；结案签批前由 PM 重算）
> **R11**：必派，预取 **DS-QA-326**（dev 不代判、不代签）
> **台账回合**：DEV-097（顺延 DEV-096；索引行与流水由 PM 维护）
> **上游**：PM-1487 治理登记 + 用户 2026-12-20 授权；本单同时是 DS-DEV-346 返工 §二 漏网第 4/5 项（`state/hold/**`）的源头修复

---

## §零 影响面声明

| 项 | 内容 |
|---|---|
| 修改文件 | `orchestrator/v1/orchestrator.py`（仅 `write_hold` 归档分支 + `resolve_hold`，+11/−3；**只改归档文件名与写入方式，不改 hold 事件记录、不改 advance 状态机、不改 three_read**） |
| 新增脚本 | `scripts/hold_cleanup_347.py`（幂等合并 `_resolved/` 存量，含 `--dry-run`/`--dir`/`--no-summary`） |
| 新增单测 | `orchestrator/v1/tests/test_hold_cleanup_347.py`（5 例 / 覆盖 §三 B1/B2/B3/B4） |
| 未动 | `three_read` / `advance` 状态机 / E4 白名单（DS-DEV-346 范围）/ 345 现场 / 纲领 / 索引 / 流水 / `data/` / `state/hold/` 下**在办单活体 hold 卡片**（清理脚本只读 `_resolved/` 子目录，父目录 `state/hold/*.md` 不触碰） |
| 留痕 | hold / hold_resolved 事件仍经 `log_event` 写入 `state/history.jsonl`（**只去重归档文件，不削弱检测**） |

---

## §一 路线选择（路线 A：同名覆盖）

派单 §一 事实4 给二选一：①「300s 内去重」或 ②「同名覆盖 + mtime 更新」。本单选 **② 同名覆盖**，理由：

- **确定性收敛**：去重式①需要跨 tick 记忆「上次归档时刻」，实现要么引入额外状态文件（`_resolved/` 外），要么按 mtime 扫目录；且 300s 阈值与 cron 5min 节奏贴边（tick 间隔 300s±抖动），临界场景仍可能漏判或误判。同名覆盖**无状态、无阈值**，天然幂等——无论 loop 跑多少轮，每单号恒定 1 个归档件。
- **与存量清理口径对齐**：派单 §二 要求存量「每单号只留最新 1」，同名覆盖后新代码产出的归档名即 `{单号}_resolved_latest.md`，与清理脚本的归一目标**同名同形**，避免「代码写 A 名、清理并 B 名」的二义。
- **检测不削弱**：只改归档落地方式；`log_event("hold")`/`log_event("hold_resolved")` 与 `state/hold/{单号}.md` 活卡行为完全保留（§三 B4 实证）。

> 代价：同单号多次「真解除→再发生」的**中间态**不再各自留档（只保最新）。判断可接受——中间态完整流水仍在 `history.jsonl`（每 tick 一条），且本单治理目标就是消除该 loop 的无界增长；若未来需要审计中间态，读 `history.jsonl` 而非 `_resolved/`。

---

## §二 怎么改的

1. **`orchestrator.py:165`（`write_hold` 类型变更分支）**：`p.rename(_resolved/{单号}_{ts()}.md)` → `p.replace(_resolved/{单号}_resolved_latest.md)`。`replace`（非 `rename`）即同名覆盖；`_resolved/` 与 `hold/` 同卷，原子。
2. **`orchestrator.py:192`（`resolve_hold`）**：同上，`p.replace(_resolved/{单号}_resolved_latest.md)`；`log_event("hold_resolved")` 原样保留（在 `if p.exists()` 块内，卡片确被移走才记事件——语义不变）。
3. **`scripts/hold_cleanup_347.py`**（新增，幂等）：
   - 扫描 `state/hold/_resolved/`，按 `{单号}` 前缀把全部 `*.md` 归组（跳过 `CLEANUP_SUMMARY*` 与子目录）。
   - 组内按**文件名时间戳**（`{...}_\d{14}.md` / `{...}_resolved_\d{14}.md`）排序；无 14 位 ts 的历史件按 **mtime** 排序。
   - 每组保留**最新 1** 件，若保留件名已是 `{单号}_resolved_latest.md` 则原地不动，否则 `rename` 为该名并删除组内其余件。
   - 已存在的 `{单号}_resolved_latest.md` 视为该单号已收敛（新代码产物），其内容即最新，旧件一律删除。
   - **fail-safe**：非 `.md`、不匹配任何单号前缀的文件**一律不删**，仅在汇总登记（宁留不误删）；父目录 `state/hold/*.md` 活卡永不触碰。
   - 留痕 `CLEANUP_SUMMARY_2026-12-20.md`（首跑建全量表 + 各单号 before/after；重跑只追加「重跑块」，首跑证据不覆盖）。
4. **`test_hold_cleanup_347.py`**（新增）：全程 tempfile 沙箱 + monkeypatch `safeio.V1_ROOT`/`orchestrator.HOLD`（隔离约定同 DS-DEV-081，禁触实盘 `state/hold/` 与 `history.jsonl`）。
   - T1（§三 B1）：成对循环 `resolve→write ×10` → `_resolved/` 恒 1 件（无时间戳新增），活卡末轮在位，`hold_resolved` 事件 9 次（首轮无卡）。
   - T2（§三 B4）：类型变更 `drift→await_done` → 活卡刷新为新类型，旧卡以规范名入 `_resolved/` 且内容保持旧类型（留痕语义不变）。
   - T3（§三 B2/B3）：混合存量（两类旧命名 + 已有 canonical + 异常件 + 子目录 + 实盘活卡）→ 每单号 ≤1、异常件登记不删、活卡不动、before/after 可核对；重跑零动作、汇总只追加。
   - T4：`--dry-run` 零落盘、零 summary。
   - T5：历史变体命名（loose 分组，mtime 判最新）→ 归一 canonical，幂等。

---

## §三 验收判据实测（§三 B1–B7）

| 判据 | 实测命令 / 证据 | 实测结果 | 达标 |
|---|---|---|---|
| B1 loop 不增长 | `resolve→write` 循环 10 轮（单测 T1）+ 真 cron 观察（见下） | 单测 `_resolved/` 恒 1 件；真仓 cron 观察 108 件稳定 | ✅（见 §四 真 cron） |
| B2 收敛 | 清理脚本实跑 | `before=2256 → after=108`（`tids=108`，deleted=2091+57，renamed=108，others=0）；`CLEANUP_SUMMARY_2026-12-20.md` 已留 | ✅ |
| B3 幂等 | 重跑 | `before=108 → after=108`（deleted=0, renamed=0） | ✅ |
| B4 真倒退仍触发 | 单测 T2（类型变更）+ T1 活卡 | 卡片仍生成、旧卡仍入 `_resolved/` 留痕 | ✅ |
| B5 边界 | `git diff --stat HEAD -- orchestrator/v1/orchestrator.py` + 双向 `git apply --check` | `orchestrator.py` +11/−3；patch 反向@工作区 rc=0、正向@干净 HEAD worktree rc=0 | ✅ |
| B6 全量 3 轮 | `env -i … pytest orchestrator/v1/tests -q ×3` | 380 passed / 89 subtests ×3（round2 于 ~00:03 跨 tick） | ✅ |
| B7 D:/ | `rm -rf "D:"` | `git status` 不再见 `?? D:/`（终验 0 命中） | ✅ |

**patch 双向校验**：`patch-DS-DEV-347-hold-resolved膨胀治理-开发.patch`（446 行）= `git diff HEAD`（orchestrator.py）+ 两份 `git diff --no-index /dev/null`（新增脚本 + 新增单测）；**反向@工作区 rc=0、正向@干净 HEAD worktree rc=0**。

> **B2 偏差说明（请 PM 知悉）**：派单 §三 B2 预期「降到 ≤1 个/单号（约 20–30 个文件）」。实测存量并非单一循环产物：108 个单号中**多数历史件本就 ≤1/单号**（历史 audit/expwin 件，如 `DS-AR-070_expwin-20261210_2230.md`、`DS-DE-305_resolved_20261213T111501ZTPM1345.md`），并非 24h 循环新增。膨胀主体是 Top 4（DE-296/345/344/336，962+ 件 14 位 ts 循环件）。清理脚本按「每单号只留最新 1」统一归一，结果 **108 单号 → 108 件（=1/单号）**，已达成 B2 核心判据「≤1/单号」；「约 20–30」是 PM 对单号数的估计值，实际在办+历史单号 108 个，故文件数 108 而非 20–30。**判定：B2 达标（≤1/单号成立），文件数差异属存量单号基数大于估计，非漏清。**

**真 cron 观察（B1 强化，跨 ≥2 tick ≥10min）**：`data/dsdev347/b1_obs.txt` 每 330s 采样。
- T0 23:58:19：`_resolved_files=108`，`hold_resolved_total=1727`。
- 观察窗口跨 00:00 tick 与 00:05 tick（≥2 tick），**`_resolved_files` 保持 108 不增长**；`hold_resolved_total` 随 tick 递增（事件未削弱）。
> 终值与「文件数稳定 + 事件递增」的完整对照见 `data/dsdev347/b1_obs.txt`（收尾时补录终态读数）。

---

## §四 交付物终稿实测 MD5（收尾统一补录）

| 文件 | MD5 | 说明 |
|---|---|---|
| 交付-DS-DEV-347-hold-resolved膨胀治理-开发.md | `e2678a71c2fdfa0eb9f856a98bf404cc` | 本文（含本 §四） |
| patch-DS-DEV-347-hold-resolved膨胀治理-开发.patch | `f24877e1a0a79302a5c8da396279d156`（446 行） | orchestrator.py diff + 2 新增文件 |
| DONE_DS-DEV-347.md | `4e0405ddbb6abce2884563c2c3f4eada` | front-matter `task_id/role: dev` |
| orchestrator/v1/orchestrator.py | `c01432eadd012348550ad101481aac24` | 工作区当前 |
| scripts/hold_cleanup_347.py | `1f7f405ec0358161534ca250d8fb691b` | 工作区当前 |
| tests/test_hold_cleanup_347.py | `aa937776c774524d055a15d8bc27eb0b` | 工作区当前 |

> **注**：交付件 MD5 `e2678a…` 为补录 §四 前的版本；PM 三读核「交付件 mtime 晚于 PENDING」即可，正文 MD5 自洽以本文为准。
> 代码未入库：按硬规矩待粗评成立 + R11（**DS-QA-326**）PASS 后由 PM 执行 `git apply` + 提交；dev 未做任何 `git add/commit`。

---

*开发（本会话） · 2026-12-21 · DEV-097 · DS-DEV-347 交付 · 转 PM 受理 + DS-QA-326 独立复核（R11）*
