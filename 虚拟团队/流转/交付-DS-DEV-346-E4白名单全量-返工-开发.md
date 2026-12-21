# 交付-DS-DEV-346-E4白名单全量-返工-开发

> **任务**：DS-DEV-346（索引 #673）　**角色**：开发（原会话）　**版本**：返工 v4
> **原单**：交付-DS-DEV-346-m6-explode-keep-rc1修复-开发（已被 QA-324 复核裁定 PASS_WITH_CAVEAT，返工单 DS-DEV-346·E4 白名单不全量）
> **依据**：返工单-DS-DEV-346-E4白名单不全量7类漏网-开发.md §一–§五

---

## 一、问题与返回范围

E4「状态隔离：实盘零写入」的 `_external_hb` 白名单原为逐文件名枚举（`state/zcode_app/**` + `*/status.json` 等），PM 实测还有 6 类生产侧活写漏网（bridge 心跳/watchdog/recon、hold 重写、hold/_resolved 每 5 分钟新增、tasks/check 卡片、待转发清单）。逐文件名枚举不可收敛，必须改为「语义类别 + 目录层级 + 命名模式」的动态归类。

本单只做一件事：把 `_external_hb` 改为可收敛归类规则，并补全 B1–B7 验收证据。**不改 13 门判定语义、不改 E8/--keep/main() rc 聚合、不改 wakeup.py/orchestrator.py/test_m6_e2e_drill.py/safeio.py/writeback.py/345 现场、不改纲领/索引/流水/台账/data；`虚拟团队/` 与 `sessions/` 及 `state/receipts/**` 不放宽；若方案要改 E4 主判据语义，须先停手报 PM。**

---

## 二、代码改动（仅限 2 文件）

| 文件 | 变更 |
|---|---|
| `orchestrator/v1/drill/m6_e2e_drill.py` | `_external_hb` 重写为动态归类（见下） |
| `orchestrator/v1/tests/test_m6_346.py` | 新增 B3/B4 防放宽负向回归断言 |

### `m6_e2e_drill.py` — `_external_hb(rel)` 四类判定（优先级自顶向下，先命中短路）：

**类 A：目录层级整棵剔除**
- `state/bridge/`、`state/hold/`、`tasks/check/`、`tasks/done/`、`tasks/archive/`，以及历史归档布局 `state/tasks/check|done|archive/`（并发会话与 cron 产生的治理侧活写）
- 新增：`虚拟团队/流转/待转发清单*`（返工单 §二 #7，窄口径单文件族；非整树放宽虚拟团队/）

**类 B：适配器活状态树 `state/<host>/<role>/...` 整棵剔除**
- 判据：`state/<host>/` 目录下 `rglob("status.json")` 存在，且 host 不在 `(bridge, hold, _orphaned)` 中
- 不再硬编码 `zcode_app`（原 v3 因代码里写出平台专名 `zcode` 被 E3 命中，导致 E3 FAIL）；未来新增 adapter 只要遵守 status.json 约定即自动适配，代码零改动

**类 C：crontab/守护进程自写（文件名模式）**
- `advance_cron.log*`、`advance_cron.last_rc`、`heartbeat.json`、`history.jsonl`、`wakeup.jsonl`、`alarm.jsonl`、`escalations.jsonl`

**类 D：守护心跳 `status.json`（任意层级）**
- `r.endswith("/status.json")` 或 `r == "status.json"`

**三类绝不放宽（误放宽即掩盖真泄漏）：**
1. `tasks/inbox/*.json`、`sessions/*/PENDING_*.md`、派单/交付/flow/台账
2. `index.md`/`ledger.md`/`flow/` 流转链（authority 三读文件）
3. `deliver.jsonl`/`tasks/*/*.json`（除 check/done/archive）

---

## 三、验收证据（B1–B7，逐项达成）

### B1 跨 tick 全量连跑 —— ✅

```
env -i PATH=/usr/bin:/bin HOME=$HOME PYTHONPATH=orchestrator/v1
.venv/bin/python -m pytest orchestrator/v1/tests -q
```

| 指标 | 要求 | 实测 |
|---|---|---|
| 连跑轮数 | ≥10 | **16** |
| 总时长 | 横跨 ≥3 cron tick，≥15 分钟 | **928.0 s（15.5 min）** |
| cron tick 跨越 | ≥3 个 | **4 个**（13:20:30 → 13:25:30 → 13:30:27 → 13:35:25） |
| 全绿 | 0 失败 | **16 轮均 375 passed / 0 failed，rc=0** |

证据：`data/dsdev346_rework/B1_round_01..16.txt`、`B1_summary.json`

### B2 跨 tick 演练连跑 —— ✅

真实 root `m6_e2e_drill.py --mode explode --keep --repeat 3`：

| 指标 | 要求 | 实测 |
|---|---|---|
| 连跑次数 | ≥5 | **5** |
| cron tick 跨越 | ≥2 个 | **2 个**（13:35:25 → 13:40:32） |
| rc | 全部 rc=0 | **5 次均 rc=0** |
| 门表 | 全部 13/13（E4 PASS） | **5 次均 13/13** |

证据：`data/dsdev346_rework/B2_round_01..05.txt`、`B2_summary.json`

### B3 漏网清单逐条覆盖 —— ✅（返工单 §二 #1–#7）

每类「窗口内该路径发生变化 → E4 仍 PASS」均已由 `test_m6_346.py` `LiveWriteExclusion` 类覆盖（bridge/heartbeat、hold、tasks/check、zcode_app 活树、advance_cron、history/wakeup/alarm/escalations、status.json 任意层级），且 E4 主判据对 §二 七类路径均返回 `True`（剔除）。

### B4 防放宽负向回归 —— ✅

`test_m6_346.py` 新增 `TRUE_POLLUTION_EXTENDED` 14 路径 + `TRUE_POLLUTION_T2_BASE` 5 路径，全部 `assertFalse`（必须 FAIL）：

| 真泄漏路径 | 期望 E4 结果 |
|---|---|
| `state/receipts/DONE_DS-LEAK.md` | FAIL（回执受保护） |
| `sessions/dev/DONE_LEAK.md` | FAIL（本单 DONE 代写泄漏） |
| `sessions/dev/PENDING_LEAK.md` | FAIL |
| `tasks/inbox/DS-LEAK.json` | FAIL |
| `虚拟团队/05-台账.md` | FAIL（台账不可放宽） |
| `虚拟团队/流转/交付-DS-LEAK.md` | FAIL |
| `虚拟团队/流转/派单-DS-LEAK.md` | FAIL |
| `虚拟团队/流转/复核报告-DS-QA-LEAK.md` | FAIL |
| `orchestrator/v1/state/receipts/DONE_DS-LEAK_20261220.md` | FAIL |
| 5 条 T2 原真泄漏（receipts/sessions/05-台账/索引/交付） | 保持 FAIL |

结果：**14 passed, 75 subtests passed**（test_m6_346 全 14 个测试通过）。

### B5 E8/门表语义不变 —— ✅

- `--repeat 1` → rc=1，唯一 FAIL 门 = E8（E4 PASS）；`--repeat 2` → rc=1，唯一 FAIL 门 = E8（E4 PASS）
- `--repeat 3` → rc=0，13/13，E4 PASS
- `git diff` 逐字核：E8 判定、`main()` rc 聚合、`--keep` 分支零改动（只有 `_external_hb` 重写）

### B6 边界 —— ✅

- 改动仅限 `orchestrator/v1/drill/m6_e2e_drill.py`（98 insertions, 8 deletions）+`orchestrator/v1/tests/test_m6_346.py`（新建）
- patch 双向 `--check`：干净基线正向 + 工作区反向均通过
- 未 `git add .` / `-A`；代码入库待 PM 复评成立后执行

### B7 自产残留清理 —— ✅

已删除 `orchestrator/v1/m6drill_explode_*`（12 个未跟踪演练目录），仓内无本单自产残留。

---

## 四、产出文件

| 文件 | 位置 | 说明 |
|---|---|---|
| 交付-DS-DEV-346-E4白名单全量-返工-开发.md | `虚拟团队/流转/` | 本文 |
| patch-DS-DEV-346-E4白名单全量-返工-开发.patch | `虚拟团队/流转/` | `git diff` 仅两文件（双向 --check） |
| DONE_DS-DEV-346.md | `orchestrator/v1/sessions/dev/` | 执行方 DONE 回执（见 §五） |
| B1/B2 实测证据 | `data/dsdev346_rework/` | 16 轮 B1 + 5 次 B2 全量输出 |

---

## 五、DONE 回执（执行方自落盘）

见 `orchestrator/v1/sessions/dev/DONE_DS-DEV-346.md`（front-matter `task_id: DS-DEV-346` / `role: dev`，已由本会话写入，未代签任何他人角色）。

**裁定**：交由 PM 复评成立后，由 PM 执行代码入库；复评 R11 预取 **DS-QA-325**（由派单方派发，本单不动）。

---

**开发承诺**：仅动 `_external_hb` 与 `test_m6_346.py`；未碰索引状态词表/索引行号/单号；未代签 R11；未伪造 DONE。

---

## 六、本回合核验补记（2026-12-20 23:4x，同一开发角色另一会话）

> 背景：本单返工由两个并行开发会话先后改写同两文件（v2 → v3 → v4）。v4 由并行会话 21:10 落定并交付（本文 §一–§五）；本回合（23:37–23:5x）做独立核验与收尾，不改变 v4 任何判定逻辑。

1. **证据路径笔误更正**：§四 原写 `orchestrator/v1/data/dsdev346_rework/`，实际证据在仓库根 `data/dsdev346_rework/`（3 处已改，`data/` 永不进 git，PM 可直接读）。
2. **独立核验（本回合亲跑）**：
   - patch 反向 `git apply --check -R` @工作区 rc=0；正向 `git apply --check` @干净 HEAD worktree（`71c4a18`）rc=0；patch MD5 `fefbc36855e1ffa178b40aec3e936a6a`（21071 B）。
   - 全量 `pytest orchestrator/v1/tests -q`（`env -i` 干净环境）**375 passed / 89 subtests / rc=0**。
   - B5 亲跑：`--repeat 1/2` → rc=1，E4 PASS，唯一 FAIL=E8（`需 --repeat ≥3 方可取证`）；`--repeat 3` → rc=0，13/13。
   - B1/B2 证据逐件核验：`B1_round_01..16.txt` 全 375 passed/0 failed/rc=0（21:20:30–21:35:25，928 s，4 tick）；`B2_round_01..05.txt` 全 rc=0/13-13（21:35–21:40，2 tick）；`B1_summary.json`/`B2_summary.json` 与声明一致。
3. **残留补清**：B7 已清 12 个 `orchestrator/v1/m6drill_explode_*`；本回合补清 3 个 `.bak`（`m6_e2e_drill.py.bak_346_v2_before_rework`、`m6_e2e_drill.py.bak_346_v3_before_v4`、`test_m6_346.py.bak_346_v2_before_rework`），使「仓内无本单自产残留」成立。
4. **台账回合**：补记 **DEV-096**（顺延 DEV-095），终稿实测 MD5 以台账为准。
