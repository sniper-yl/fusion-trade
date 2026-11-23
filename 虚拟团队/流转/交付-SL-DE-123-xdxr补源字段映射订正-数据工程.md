# 交付 · SL-DE-123 · xdxr 补源字段映射订正（数据工程·策略线）

> **单号**：SL-DE-123（承接 `gate单-SL-DE-119` C-1 处置 + `复核报告-SL-QA-049` V1 实质缺陷；轻量订正，改本轮 SL-DE-119 自增 2 行两列，不违 R7）
> **承接角色**：数据工程（真独立执行会话、非 PM/架构/测试自兼、非子代理）
> **执行时点**：2026-11-22 09:5x
> **台账取号**：**DE-156**（数据工程 DE 段当前最大 DE-155，落盘前 `grep -c '^## 回合 DE-156'`=0 自检未撞号）
> **性质**：轻量字段语义订正（仅 2 行 plan/latest 两列交换），不造数（R1），不改历史行（R7）

---

## 〇、一句话说清做了什么

订正 `stock_xdxr_event` 茅台（sh.600519）本轮 SL-DE-119 新增 2 行的字段映射倒置：把 `plan_announce_date`/`latest_announce_date` 两列值交换，恢复「预案公告日（早）→ plan、实施公告日（晚）→ latest」的既有行惯例。全表 51,219 行 `latest < plan` 倒序异常从 2 条降为 **0 条**。

---

## 一、改动对象与范围

- **目标库**：`data/fusiontrader.db`
- **目标表**：`stock_xdxr_event`（51,219 行）
- **目标行**：仅 SL-DE-119 本轮自增 2 行（`code='sh.600519'`，`ex_date IN ('2022-12-27','2023-12-20')`）
- **改动列**：`plan_announce_date`、`latest_announce_date`（两列值交换）
- **零越权**：未改 `stock_daily`/`daily_market_cap`/`adj_factor` 等任何业务表；未改历史行；未写 src/；未判 gate；未触 OOS；未升 admission；未起子代理；未创建复核报告（R11 归测试/质量）

---

## 二、字段交换前后对照

| ex_date | 改前 plan_announce_date | 改前 latest_announce_date | 改后 plan_announce_date | 改后 latest_announce_date |
|---|---|---|---|---|
| 2022-12-27 | 2022-12-21（实施公告日） | 2022-12-15（预案公告日） | **2022-12-15（预案公告日·早）** | **2022-12-21（实施公告日·晚）** |
| 2023-12-20 | 2023-12-14（实施公告日） | 2023-12-07（预案公告日） | **2023-12-07（预案公告日·早）** | **2023-12-14（实施公告日·晚）** |

依据 THS 原始语义（`scripts/de082_fetch_xdxr.py` L71/L75 映射基准）：`plan_announce_date`=股东大会预案公告日（早）；`latest_announce_date`=实施公告日（晚）。两值均真实来自 THS，仅字段语义错位，非造数。

---

## 三、六步写库留痕

| 步骤 | 动作 | 结果 |
|---|---|---|
| 1 备份 | `data/slde123/fusiontrader_before_SLDE123_20261122_095637.db`（sqlite3.backup 一致性快照，4,002,750,464 字节） | quick_check=ok，stock_xdxr_event=51,219，倒序异常=2 |
| 2 副本验证 | `data/slde123/replica_SLDE123.db` 上跑同一 UPDATE + 校验 | affected=2、全表 51,219、倒序异常 0、目标行值与预期逐字段一致，replica_pass=true |
| 3 主库写入 | `data/fusiontrader.db` 上执行同一 UPDATE（`WHERE code='sh.600519' AND ex_date IN (...) AND plan_announce_date > latest_announce_date`） | affected_rows=2 |
| 4 前后指纹/核验 | 改前倒序异常=2 → 改后=0；全表行数 51,219 不变；目标 2 行 plan<latest 恢复正序 | main_pass=true |
| 5 diff 留痕 | `data/slde123/main_update_SLDE123_*.json`（before/after 逐字段 + counts + 备份/副本路径） | 仅目标 2 行变化、其余行零改动 |
| 6 audit 归因 | 本回合台账 DE-156 + 本交付件 | 零越权声明完整 |

---

## 四、核验结果

- [x] 2 行字段交换完成，`plan_announce_date < latest_announce_date` 恢复正序
- [x] 全表倒序异常从 2 条降为 **0 条**（`SELECT COUNT(*) WHERE plan IS NOT NULL AND latest IS NOT NULL AND latest < plan`）
- [x] 仅改 SL-DE-119 本轮自增 2 行（ex_date=2022-12-27/2023-12-20）、历史行零改动
- [x] 改前备份 + 副本验证 + diff 留痕完整（`data/slde123/`）
- [x] 零越权：未写业务表（除 stock_xdxr_event 目标 2 行）、未改 src/、未判 gate、未触 OOS、未起子代理、未创建复核报告
- [x] 未写「双源交叉验证通过」（PM-088）

---

## 五、边界与后续

- **本单≠ SL-DE-119 整体闭环**：gate 单已判 SL-DE-119 主体放行（PASS_WITH_CAVEAT），C-1 缺陷由本单落地修复；修复完成后 SL-DE-119 可整体闭环（守门人/PM 裁定）。
- **后续**：本单属轻量订正、非源码改动，按 R11 是否需独立复核归守门人/PM 裁定（本单未代判）。

---

**依据**：`派单-SL-DE-123`；`gate单-SL-DE-119` C-1 处置；`复核报告-SL-QA-049` V1；`scripts/de082_fetch_xdxr.py` L71/L75；`data/slde123/{备份 db、副本 db、main_update_SLDE123_*.json}`；`01-红线与约束.md` R1/R5/R7/R11；PM-088。

---

*数据工程独立执行 · SL-DE-123 / DE-156 · 仅 2 行字段交换、全表倒序异常归零、六步留痕完整 · 不写其他业务表、不判 gate、不触 OOS*
