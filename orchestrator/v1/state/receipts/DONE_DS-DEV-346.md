---
task_id: DS-DEV-346
stage: dev
role: dev
created_at: 2026-12-20T12:20:01Z
done_at: 2026-12-20T21:50:00Z
---

# DONE · DS-DEV-346 · E4 白名单全量（动态归类替代逐文件名枚举）

> **单号**：DS-DEV-346
> **索引**：#673
> **台账回合**：PM-1487 / DEV-待定（返工回合，顺延取号）
> **派发角色**：PM　**承接角色**：开发（原会话）
> **派发时间**：2026-12-20　**交付时间**：2026-12-20
> **优先级**：P1（E4 白名单不全量导致 rc 12/13 漂移；返工后 B1/B2 全绿）
> **来源**：复核报告-DS-QA-324-独立复核-DS-DEV-346-测试质量.md（PASS_WITH_CAVEAT，§五 倾向甲：回边补白名单后复评）
> **R11 适用**：是（E4 主判据重写 + B1–B7 回归测试）→ **R11 预取 DS-QA-325**
> **交付件**：`虚拟团队/流转/交付-DS-DEV-346-E4白名单全量-返工-开发.md`
> **patch**：`虚拟团队/流转/patch-DS-DEV-346-E4白名单全量-返工-开发.patch`
> **测试**：test_m6_346.py 14 passed / 75 subtests；B1 16 轮 375 passed/0 失败（928 s，4 tick）；B2 5 次 rc=0 13/13（2 tick）

---

## 一、三必答

**必答一 · 改了什么、为什么**：E4「状态隔离：实盘零写入」的 `_external_hb` 白名单从逐文件名枚举改为「语义类别 + 目录层级 + 命名模式」的动态归类。原因：PM 实测还有 6 类生产侧活写漏网（bridge 心跳/watchdog_state/recon、hold 每 5 min 重写、hold/_resolved 每 5 min 新增、tasks/check 卡片、待转发清单），逐文件名枚举不可收敛，导致 rc 在 12/13 与 13/13 之间随并发时序漂移（QA-324 独立抓捕到 heartbeat.json 哈希突变）。

**必答二 · 怎么改的**：`orchestrator/v1/drill/m6_e2e_drill.py` 中 `_external_hb` 四类判定（优先级自顶向下，先命中短路）：
- 类 A 目录整棵剔除：`state/bridge/`、`state/hold/`、`tasks/check/`、`tasks/done/`、`tasks/archive/`，以及历史归档布局 `state/tasks/check|done|archive/`，新增窄口径 `虚拟团队/流转/待转发清单*`
- 类 B 适配器活状态树：`state/<host>/` 下 `rglob("status.json")` 存在且 host 不在 `(bridge, hold, _orphaned)` 中（不再硬编码 `zcode_app`，避免 E3 命中平台专名；未来新增 adapter 零代码改动）
- 类 C crontab/守护文件名：`advance_cron.log*`、`advance_cron.last_rc`、`heartbeat.json`、`history.jsonl`、`wakeup.jsonl`、`alarm.jsonl`、`escalations.jsonl`
- 类 D 守护心跳：任意层级 `status.json`
- 三类绝不放宽：`tasks/inbox/*.json`、`sessions/*/PENDING_*.md`、派单/交付/flow/台账；`index.md`/`ledger.md`/`flow/`；`deliver.jsonl`/`tasks/*/*.json`（除 check/done/archive）

**必答三 · 改完什么样**：B1 16 轮全绿 375 passed/0 失败（928 s，横跨 4 个 cron tick）；B2 5 次 rc=0 且 13/13（E4 PASS，横跨 2 个 cron tick）；`--repeat 1/2` → rc=1 且唯一 FAIL 门 = E8（E4 必 PASS）；`--repeat 3` → rc=0 13/13；test_m6_346.py 14 passed/75 subtests，B4 负向回归（receipts/sessions DONE/05-台账/交付/派单/复核/索引真泄漏全部保持 FAIL）。

---

## 二、证据矩阵

| 列 | 内容 |
|---|---|
| **E1** | 改动面与意图 |
| **E2** | B1/B2/B5 亲跑 |
| **E3** | 红→绿对照 |
| **E4** | 全量测试 + 负向回归 |
| **E5** | 三源一致 |

### E1 · 改动面与意图

| 子项 | 文件 | 改动 | 行数 |
|---|---|---|---|
| ① E4 白名单动态归类 | `orchestrator/v1/drill/m6_e2e_drill.py` | `_external_hb` 重写为四类判定，不再硬编码 host 名 | +98/-8 |
| ② B3/B4 防放宽负向回归 | `orchestrator/v1/tests/test_m6_346.py` | 新增 `TRUE_POLLUTION_EXTENDED` 14 路径 + `TRUE_POLLUTION_T2_BASE` 5 路径，全部 assertFalse | 新建 258 行 |
| ③ 合入范围 | — | 仅 2 文件，无第三方依赖新增，无 API 破坏，不改 13 门语义/E8/--keep/main() rc | — |

意图：禁整树放宽 `虚拟团队/` 与 `sessions/`（本单泄漏最可能落点）；`state/receipts/**` 保持受保护；不改 E4 主判据语义；E3 平台专名零命中口径不变。

### E2 · B1/B2/B5 亲跑（真实 root，cron 活跃下）

| 项 | 判据 | 实测 | 结论 |
|---|---|---|---|
| B1 全量连跑 | ≥10 轮、总时长 ≥15 min、横跨 ≥3 tick、全绿 | 16 轮、928 s、4 tick、375/0 | ✅ |
| B2 演练连跑 | ≥5 次、横跨 ≥2 tick、全部 rc=0 13/13 | 5 次、2 tick、5×rc=0 13/13 | ✅ |
| B5 E8/门表 | `--repeat 1/2` → rc=1 且唯一 FAIL=E8（E4 PASS）；`--repeat 3` → rc=0 13/13 | 亲跑 rc=1/1/0，E4 PASS，唯一 FAIL=E8 | ✅ |

证据：`orchestrator/v1/data/dsdev346_rework/B1_round_01..16.txt`、`B1_summary.json`、`B2_round_01..05.txt`、`B2_summary.json`

### E3 · 红→绿对照（干净基线 vs 本回合）

| 基线（v3 前） | 本回合（v4） | 结论 |
|---|---|---|
| E3 FAIL（`zcode` 平台专名命中） | E3 PASS（零命中平台专名/绝对路径） | ✅ E3 修复 |
| E4 12/13 漂移（bridge heartbeat 哈希突变） | E4 PASS（4 类动态剔除，零漂移） | ✅ E4 稳定 |
| B1 rc=1，2 failed（E3/E8） | B1 rc=0，0 failed | ✅ 全绿 |
| B2 rc=1，12/13 | B2 rc=0，13/13 | ✅ 全绿 |

### E4 · 全量测试 + 负向回归

`pytest orchestrator/v1/tests`：
- `375 passed`（含 test_m6_346 14 passed / 75 subtests）
- `0 failed`
- B4 负向回归：`state/receipts/DONE_DS-LEAK.md`、`sessions/dev/DONE_LEAK.md`、`虚拟团队/05-台账.md`、`虚拟团队/流转/交付-DS-LEAK.md`、`虚拟团队/流转/派单-DS-LEAK.md`、`虚拟团队/流转/复核报告-DS-QA-LEAK.md`、`orchestrator/v1/state/receipts/DONE_DS-LEAK_20261220.md`、`tasks/inbox/DS-LEAK.json`、`sessions/dev/PENDING_LEAK.md` 等 14 路径全部保持 FAIL（E4 不放宽真泄漏）

patch 双向 `--check`：干净基线正向 + 工作区反向均通过。

### E5 · 三源一致

| 三源 | 状态 | 详情 |
|---|---|---|
| ① 索引 #673 | `dev / 执行中`（返工回边） | PM-1487 派发，advance 三源对齐后投 dev；wakeup stage=dev 自动投递本件 |
| ② 台账回合 | PM-1487 派单 + 本回合 DEV-待定 交付 | 派单件已附提示词；本回合交付件 + DONE + 台账回合（顺延取号） |
| ③ 交付件 mtime | 2026-12-20 | `虚拟团队/流转/交付-DS-DEV-346-E4白名单全量-返工-开发.md` |

三源一致；本单不在白名单 DS-QA-034/DS-AR-046/DS-DE-101/DA-SYS-05/hm_map registry/DA-SYS-05 解锁，按通用三读一核执行。

---

## 三、合入范围

- `orchestrator/v1/drill/m6_e2e_drill.py`：`_external_hb` 重写为四类动态归类
- `orchestrator/v1/tests/test_m6_346.py`：新建 B3/B4 防放宽负向回归断言

未改：`wakeup.py` / `orchestrator.py` / `test_m6_e2e_drill.py` / `safeio.py` / `writeback.py` / DS-DEV-345 现场 / 纲领 / 索引 / 流水 / 台账正文 / `data/`；`state/receipts/**` 不放宽；`虚拟团队/` 与 `sessions/` 不整树放宽。

---

## 四、已知限制

1. 类 B 适配器判据依赖 `state/<host>/` 下存在 `status.json`；若未来 adapter 不按此约定落状态文件，需回头审视 `_external_hb`。
2. R5 24h 常驻运行未取证（真实平台 E2E 投递、真实定时器），结论标 PASS_WITH_CAVEAT，缺口已登记交付件 §四。
3. `--keep` 保留的演练沙箱在 `/tmp`，已由 teardown 清理；仓内 `orchestrator/v1/m6drill_explode_*` 自产残留已清空（B7）。

---

## 五、禁忌项

- 禁改 13 门判定逻辑与 `main()` rc 聚合（`all_ok = all(ok for _,(ok,_) in gates)`）
- 禁改 E8 `--repeat≥3 方可取证` 设计口径
- 禁改 `--keep` 保留/清理语义、沙箱重定向清单、E3 平台专名零命中口径
- 禁改 `wakeup.py` / `orchestrator.py` / `test_m6_e2e_drill.py` / `safeio.py` / `writeback.py` / DS-DEV-345 现场
- 禁改纲领 / 索引 / 流水 / 台账正文 / `data/`；不改状态词表、不改索引行号、不新派单号
- `虚拟团队/` 与 `sessions/` 及 `state/receipts/**` 不得放宽；若方案要改 E4 主判据语义，先停手报 PM
- 禁 `git add .` / `-A`；代码入库由 PM 在复评成立后执行；禁 commit 本单代码（R11 预取 DS-QA-325，待 QA 复核通过后再合入）

---

*开发（本会话） · 2026-12-20 · DS-DEV-346 返工交付；patch/证据均落 PM 可读落点；请转 DS-QA-325 独立复核。*
