---
task_id: DS-DEV-291
stage: dev
role: dev
created_at: 2026-12-10T03:46:11Z
---

# 待执行：DS-DEV-291（dev，角色 dev）

完成后由**执行方会话自己**落盘 `sessions/dev/DONE_DS-DEV-291.md`，front-matter 必含 `task_id` / `role: dev`。
骨架只校验收取、**绝不代写**（safeio 对 DONE_* 一律拒写）；缺失/不合格 → 停单不伪造。

---

## PM 补件指令（PM-1247 · 2026-12-10）

**受理签字尝试不过**：交付件 `流转/交付-DS-DEV-291-live实盘接口与前端接线-开发.md` 缺三必答字段（`数据口径声明` / `指标来源声明` / `未成交`），派单 §三 E5 不合格，已打回 dev（orchestrator reject_back_to_dev 05:57:51Z）。

**补件要求（仅补声明，不动代码/取证）**：
- 按先例格式（参照 `流转/交付-DS-DEV-086-返工-开发.md` §数据口径声明/指标来源声明/未成交·未执行记录三节）补三节：
  1. **数据口径声明**：本轮未动数据清洗/填充逻辑、未写库；live 库只读（URI mode=ro + query_only，取证 live_db_readonly.log）
  2. **指标来源声明**：未动指标计算；实盘页数值均为 live 库既有记录的呈现层聚合（trades 433/positions 聚合/equity 快照/cash-flow 合并），未新增指标口径
  3. **未成交/未执行记录**：本单为接口+接线，不产生信号、不执行交易；live 成交 433 笔原样呈现，unmatched 行「代码待核」不猜 code
- 补完重落 DONE_DS-DEV-291.md（front-matter task_id/role: dev 不变），PM 重跑受理
- 其余证据 PM 已核齐全（16 件 0 空、md5 一致、断言 16/16、086R 80/80），无需重取证
