# 结案评审：DS-DE-299 + DS-QA-337 · O-4 审计链更正写库执行（A′ 方案）· PM

> **单**：DS-DE-299（#688，待复核→结案）｜**R11**：DS-QA-337（#689，已派发→结案）
> **R11 报告**：`复核报告-DS-QA-337-DS-DE-299写库审计链-测试质量.md`（16,825B / mtime 2026-12-23 00:32，返工合规版；旧版 `…rejected-20261222T1829Z.md` 18,880B 为 PM-1536 打回前版，保留不删）
> **R11 回执**：**缺**（`sessions/qa/DONE_DS-QA-337.md` 与 `state/receipts/DONE_DS-QA-337*.md` 均不存在）——见 §四 处置
> **交付件**：`交付-DS-DE-299-O4审计链更正写库执行-数据工程.md`（31,271B / 17:31:05）
> **粗评**：`粗评-DS-DE-299-O4审计链更正写库执行-PM.md`（PM-1528，PASS）
> **结案评审回合**：PM-1566　**结论**：**结案**（PASS_WITH_CAVEAT 接受）

---

## §一 三源核验

| 源 | 实测 | 判 |
|---|---|---|
| 索引 #688 | 「待复核」 | ✅ 与卡片 `tasks/test-review/DS-DE-299.json`（`stage_done[test]` 10:30:02Z）一致 |
| 索引 #689 | 「已派发」 | ⚠️ 卡片 `tasks/check/DS-QA-337.json` 停 check（无回执可推进）→ 本回合按报告结论收口，索引改「结案」 |
| 台账 | `PM-1528 粗评` → `PM-1529 派 R11` → `PM-1536 受理检查不过（缺三必答+Evidence Matrix、B5 CAVEAT-2 事实错误）→ 打回 check` → QA 返工报告 00:32 | ✅ 链完整 |
| R11.1 | 报告 mtime 00:32 晚于派单件 23:54:05、交付 17:31:05、粗评 17:31:11 | ✅ 成立（旧版倒挂属既判豁免名单内，见 hold 警告） |

---

## §二 PM 抽样亲核（独立只读查生产库，不采信 R11/DE 自述）

命令（`mode=ro` 只读 URI，禁 `immutable=1`）：

```bash
.venv/bin/python -I -c "import sqlite3; con=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True); ..."
```

| # | 核项 | 实测输出 | 与 R11 报告 |
|---|---|---|---|
| 1 | 表总行数 | `1944` | ✅ 一致 |
| 2 | `id∈{1335,1336,1337}` 状态列 | `(1335,0) (1336,0) (1337,0)` —— 仅 `is_latest` 1→0 | ✅ 一致 |
| 3 | AUDIT 审计占位 3 行 | `2565/2566/2567`，`evaluation_method='AUDIT_CORRECTION_PENDING'`、`passed=NULL`、`window_end=NULL` | ✅ 一致 |
| 4 | 硬编码信号已关停 | `is_latest=1 AND passed=1` → **0 行** | ✅ 一致 |
| 5 | B5 C-1 更正值 | `is_latest=1 AND window_end IS NULL AND level_tag='advice' AND passed=0` → **23 行，id 区间 1312–1334** | ✅ 与 R11「23 行」一致（PM 独立复算） |
| 6 | 同族未判行（补充口径） | 同上条件但 `passed IS NULL` → 49 行（`admission` 缺 `window_end IS NOT NULL` 谓词的既有缺口，与 SL-AR-037/O-4 记事同源） | 新增登记，非本单缺陷 |
| 7 | 库模式 | `journal_mode = wal`（`mode=ro` 为唯一正确读法） | ✅ 与 R11 B1 一致 |

---

## §三 R11 报告合规性与 CAVEAT 处置

- **合规性**：`## Evidence Matrix` 七列（E1–E5：命令 / 输出摘要 / 产物路径 / mtime / size / MD5）齐全；三必答声明（数据口径 / 指标来源 / 未成交）齐；结论 **PASS_WITH_CAVEAT**；B1–B6 + O-1~O-4 逐项有可复跑命令与原始输出（`/tmp/qa337r/e*.txt`）。**结构门可过**。
- **CAVEAT 处置**：
  1. **C-1 / B5 CAVEAT-2 已更正**：23 行 `is_latest=1 + advice + passed=0 + window_end NULL`（id 1312–1334）存在且被 `admission.py` 读到（NULL 排末、`passed=0` 不达准入）——PM 亲核第 5 项**独立复算命中**，采信更正版，旧版该条事实错误作废。
  2. **三因子 601 行 `window_end IS NULL` = 0**（CAVEAT 表述），与「23 行属其他 23 个因子」不冲突，不处置。
  3. **`admission.py` 缺 `window_end IS NOT NULL` 谓词**（49 行 `passed IS NULL` 同族）：既有观察项，不属本单范围，登记转策略线/后续单（已在 SL-AR-037 + SL-QA-131 更正链有档）。

---

## §四 两处流程缺陷处置（本回合）

1. **QA-337 回执缺**（报告在案、结构合规、结论 PASS_WITH_CAVEAT）：`v1bridge` 收 DONE 是卡片推进机制，**非 R11 规范要件**（规范要件 = 复核报告）；本回合按 **QA 卡惯例路径**（索引 `结案` → `advance` → `sync_from_index[结案]→done`，DS-QA-335/336 同款）收口，**不另起会话补回执**（避免为一行回执再烧一次独立复核量级 token）。缺口按 C-3 同族登记：派单/`ensure_pending` 应向执行方明确「回执是卡片推进必需件」，且 `wakeup` 对「报告已在案但无回执」应能识别。
2. **DE-299 重复卡**：`tasks/test/DS-DE-299.json`（tracked，停在 test）与 `tasks/test-review/DS-DE-299.json`（untracked，含 `stage_done[test]` 10:30:02Z）并存 → 后者为权威卡、前者为 `save_task` 跨态残留。本回合把残留卡移 `tasks/archive/DS-DE-299_20261223T0815Z.json` 留证 + `git rm` 其 tracked 路径，只保留 done 卡。

---

## §五 结案动作

1. 索引 #688 → **结案**（解除 drift hold：索引级 3 → 5 对齐台账证据级）；#689 → **结案**（备注登记回执缺与收口路径）。
2. 卡片：`DS-DE-299` test-review→done、`DS-QA-337` check→done（`sync_from_index[结案]`）。
3. 交付件 31,271B + 粗评 + R11 派单 + 复核报告（含 `.rejected` 旧版留档）+ 本结案评审入 git。
4. **不写库**：本回合除 `mode=ro` 只读查询外零写操作；写库动作由 DS-DE-299 已于 2026-12-22 17:17:32 完成并通过 R11 复核，本回合不再触碰生产库。
5. **清理**：`/tmp/qa337r/` 取证物（R11 报告 E1–E5 引用）**保留至 O-4 后续修复单完成**后同批删除；`/tmp/pm356r` 已于 PM-1565 删除。

*PM · 2026-12-23 · PM-1566 · 结案评审 DS-DE-299 + DS-QA-337（PASS_WITH_CAVEAT → 结案）*