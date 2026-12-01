# 派单：SL-QA-110 · SL-DE-132 分钟线入库与 adj_factor 回补与 timer 挂载独立复核（测试/质量）

> **单号**：SL-QA-110
> **索引**：#470（新行，策略线任务表，待 PM 回写「已派发」）
> **台账回合**：SL-269（本回合，追加写）
> **派发角色**：守门人（策略线 SL-* 派单方）**承接角色**：测试/质量（单号角色段 QA，公共条款 §八 ✓；R11 唯一合法产出者）
> **任务性质**：独立复核（新派单，R11 必派——涉 yaml 配置改动 + adj_factor 写库变更 + timer 挂载）
> **优先级**：P0（12-18 OOS route A 成熟度前置；12-09 前全链就绪，12-11 就绪判定，12-18 行使）
> **完成时点**：2026-12-02 前

---

## 📋 派单前置状态核实表（已填）

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `grep SL-QA-110 白名单.md` | ☐ 否（非白名单，常规检查） | 守门人 / 2026-12-01 |
| 读索引实行 | `grep -n "SL-QA-110" 00-任务闭环索引.md` | 状态：无占用（策略线表最大 #468） | 守门人 / 2026-12-01 |
| 读台账最新回合 | `grep -A 20 "SL-QA-110" 05-台账.md` | 关键记录：无，首次登记 | 守门人 / 2026-12-01 |
| 读交付件/报告 mtime | `stat 交付-SL-DE-132-…-数据工程.md` | mtime 15:01:25（需数据工程重新提交更新 mtime） | 守门人 / 2026-12-01 |
| 三源一致性 | 索引=台账=交付件/生产库 | ☐ 一致（守门人重粗评件已落盘，三源对位） | 守门人 / 2026-12-01 |

> **派单人确认**：我已完成上述所有核查，确认三源一致，同意派单。
> **派单人/时间**：守门人 / 2026-12-01

---

## §一 复核对象与范围

**复核对象**：`交付-SL-DE-132-分钟线入库与adj_factor回补与timer挂载-数据工程.md`（DE 段回合，守门人 SL-267 派发，SL-269 重粗评 PASS）

**取证文件**（全部只读，禁改被复核文件）：
- `config/dsde155/dsde155_update.yaml`（A 项改动行）
- `data/slde132/`（13 件取证：回补脚本、yaml_diff.patch、fingerprint_before/after、gap_report、prod_md5_after、run_stats、timer_install_evidence、idempotent_run2.log、pair_check_10.json、no_factor_stocks.csv、adj_factor_before/after.csv、adj_factor_1130_summary.json、anchors.jsonl）
- 主库 `data/fusiontrader.db`（ro 直读，核实 11-30 adj_factor）

**必核项 Q1–Q6**：

| # | 必核项 | 要求 |
|---|---|---|
| Q1 | R-1 yaml 开关 | 独立 ro 直读 `config/dsde155/dsde155_update.yaml`：`incremental_import` 必须为 `true`；`minute.policy` 必须为 `incremental_import`；仅 `minute.` 两项变动，其余不动 |
| Q2 | R-2 adj_factor 回补 | 独立 ro 直读主库：11-30 `adj_factor nonnull > 0`（实测 5215）；6 只空锚（sh.600185/sh.600567/sh.601399/sh.603595/sz.000820/sz.300670）维持 NULL；回补基于真实复权因子计算，**R1 禁手动插值/倒推**；11-28/29 周末不处理 |
| Q3 | R-3 timer 挂载 | 验证 `fusiontrader-dsde155.timer` 每天 20:00，enabled/active；`timer_install_evidence.txt` 完整；系统状态正常 |
| Q4 | R-4 取证齐全 | `data/slde132/` 13 件取证齐全；回补脚本可复跑；yaml_diff.patch 完整；主库 ro 直读证明 11-30 nonnull > 0 |
| Q5 | 边界与红线 | 零写库（ro 直读）；未改 `LOCKED_CONFIG`/`run_sl_ar006_oos_full_r.py`/锁死判据；未引入第三套复权口径（硬规矩 11）；不判 gate/OOS，R3 留 #409，不消耗 R3/R6；`data/slde132/` 不入 git |
| Q6 | mtime 时序 | 被复核交付件 mtime 晚于派单 14:01:13；独立复核报告 mtime 晚于复核单 |

## §二 自造反例（复核结论须回应，不得照抄交付件）

| # | 反例 | 要求 |
|---|---|---|
| R-a | 「交付件已自证 PASS，复核可简化」 | 禁止简化：Q1–Q6 各须独立执行；Q1/Q2 必须独立 ro 直读库文件和 yaml，不得采信交付件自述 |
| R-b | 「yaml 只改了一半也能算开启」 | 必须确认 `incremental_import` 真正为 `true`，且 `minute.policy=incremental_import` 同值，否则不算开启 |
| R-c | 「adj_factor 回补可以手动插值」 | 必须确认回补基于真实复权因子计算，无真实源的票维持 NULL，否则 R1 违规 |

## §三 禁止事项

1. **只读**：生产库仅 `file:...?mode=ro&query_only=1`；禁写 `data/fusiontrader.db`、`data/slde132/`、`scripts/`、交付件/派单/取证文件；禁改 `LOCKED_CONFIG`/锁死判据。
2. **R1 红线**：Q2 若发现手动插值/造数，停手、不补数、不造数、立即报守门人。
3. 不判 gate/OOS 可用性；不消耗 R3/R6；`data/slqa110/` 取证不入 git。
4. 索引只文末追加变更记录，不改主表状态行。

## §四 交付物

1. `虚拟团队/流转/复核报告-SL-QA-110-SL-DE-132-分钟线入库与adj_factor回补与timer挂载独立复核-测试质量.md` —— 首屏三要素（产出会话：测试/质量 + 复核对象 SL-DE-132 + 对应派单 SL-QA-110）；Q1–Q6 逐条结论 + 自造反例回应 + 总评 PASS/FAIL。
2. 取证 `data/slqa110/`：独立重跑脚本/结果 + 日志（出仓即清，不入 git）。
3. 台账回合：QA 段自取号（落盘前 `grep` 自证，不得用 SL/DE/AR 段号）。
4. 索引文末变更记录（不改主表），通知守门人。

## §五 时点与链路

- **12-02 前完成**（链路预算：12-09 前全链就绪 → 12-11 就绪判定 → 12-18 OOS 行使，R3 留 #409）。
- SL-QA-110 与 SL-QA-108（SL-AR-026 复核，已结案）互不阻塞。

**依据**：`交付-SL-DE-132-…-数据工程.md`（DE 段回合）；`粗评-SL-DE-132-守门人.md`（SL-269 重粗评 PASS）；`派单-SL-DE-132-…`（SL-267）；`data/slde132/` 13 件取证；`纲领/05-公共条款.md` §四（R11 适用范围）/§八；`纲领/04-红线与约束.md` R1/R7；`纲领/01-状态与流程定义.md`。

> 📌 提示词见会话正文（场景 B），任务单文件留占位，不写提示词内容。
