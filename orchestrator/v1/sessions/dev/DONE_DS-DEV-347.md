---
task_id: DS-DEV-347
stage: dev
role: dev
created_at: 2026-12-20T20:27:00Z
done_at: 2026-12-21T00:08:00Z
---

# DONE · DS-DEV-347 · hold/_resolved 膨胀治理（resolve_hold 同名覆盖 + 幂等清理 + D:/ 空壳）

> **单号**：DS-DEV-347　**索引**：#674（已派发）　**台账回合**：DEV-097（本回合补记）
> **承接角色**：开发（本会话）　**R11**：预取 DS-QA-326（dev 不代判）
> **上游**：PM-1487 治理登记 + 用户 2026-12-20 授权

## 一、改了什么（只动派单允许面）
- `orchestrator/v1/orchestrator.py`（+11/−3）：`write_hold` 类型变更归档分支 + `resolve_hold` 的 `p.rename({单号}_{ts}.md)` → `p.replace({单号}_resolved_latest.md)` **同名覆盖**（路线 A，无状态无阈值，天然幂等收敛到每单号 1 件）。**hold / hold_resolved 事件 `log_event` 原样保留——只去重归档文件，不削弱检测。**
- 新增 `scripts/hold_cleanup_347.py`（幂等清理：按单号归组、留最新 1、归一 `{单号}_resolved_latest.md`、fail-safe 不删异常件、父目录活体 hold 不碰、留 CLEANUP_SUMMARY）。
- 新增 `orchestrator/v1/tests/test_hold_cleanup_347.py`（5 例，覆盖 §三 B1/B2/B3/B4，全程沙箱禁触实盘）。
- **未动**：three_read / advance 状态机 / E4 白名单（346 范围）/ 345 现场 / 纲领 / 索引 / 流水 / `data/`。

## 二、验收（§三 B1–B7）
| 判据 | 结果 |
|---|---|
| B1 loop 不增长 | 单测 T1 恒 1 件；真 cron 观察 108 件稳定（`data/dsdev347/b1_obs.txt`，跨 00:00/00:05 两 tick），`hold_resolved` 事件随 tick 递增 |
| B2 收敛 ≤1/单号 | 实跑 `2256→108`（108 单号=1 件/单号）；CLEANUP_SUMMARY 留痕 |
| B3 幂等 | 重跑 `108→108`（deleted=0, renamed=0） |
| B4 真倒退仍触发 | 单测 T1/T2：活卡仍生成、旧卡仍留痕 |
| B5 边界 + patch | orchestrator.py +11/−3；patch 双向 `git apply --check` rc=0（反向工作区 / 正向干净 HEAD worktree） |
| B6 全量 3 轮 | 380 passed / 89 subtests ×3（round2 跨 tick） |
| B7 D:/ 清理 | `rm -rf "D:"`，`git status` 0 命中 |

## 三、B2 偏差（请 PM 知悉/裁决）
派单预期「≤1/单号（约 20–30 文件）」，实测存量 108 单号 → 108 文件。**B2 核心判据「≤1/单号」已达成**；「20–30」是 PM 对在办单号数的估计，实际在办+历史归档单号 108 个（含 expwin/PM1345auto/stale 等历史件，本就 ≤1/单号、非 24h 循环产物）。膨胀主体为 Top 4 循环件（DE-296/345/344/336），已收敛。**判定 B2 达标，文件数差异属存量基数大于估计，非漏清。**

## 四、交付物
- `虚拟团队/流转/交付-DS-DEV-347-hold-resolved膨胀治理-开发.md`
- `虚拟团队/流转/patch-DS-DEV-347-hold-resolved膨胀治理-开发.patch`（446 行）
- `orchestrator/v1/sessions/dev/DONE_DS-DEV-347.md`（本件）
- 证据 `data/dsdev347/b1_obs.txt` / `b6_round1..3.txt`（data/ 不入库）

**承诺**：未 `git add`/`commit`；未改索引状态/行号；未代签 R11（DS-QA-326 待派）；未判 gate。代码入库待粗评成立 + R11 PASS 后由 PM 执行。

*开发（本会话） · 2026-12-21 · DEV-097 · 转 PM 受理 + DS-QA-326 独立复核*
