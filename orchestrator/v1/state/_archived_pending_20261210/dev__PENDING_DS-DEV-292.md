---
task_id: DS-DEV-292
stage: dev
role: dev
created_at: 2026-12-10T03:55:28Z
---

# 待执行：DS-DEV-292（dev，角色 dev）

完成后由**执行方会话自己**落盘 `sessions/dev/DONE_DS-DEV-292.md`，front-matter 必含 `task_id` / `role: dev`。
骨架只校验收取、**绝不代写**（safeio 对 DONE_* 一律拒写）；缺失/不合格 → 停单不伪造。

---

## PM 补件指令（PM-1247 · 2026-12-10）

**受理签字尝试不过**：交付件 `流转/交付-DS-DEV-292-指数板块K线接线-开发.md` 缺三必答字段（`数据口径声明` / `指标来源声明` / `未成交`），派单 §三 E5 不合格，已打回 dev（orchestrator reject_back_to_dev 05:58Z）。

**补件要求（仅补声明，不动代码/取证）**：
- 按先例格式（参照 `流转/交付-DS-DEV-086-返工-开发.md` 三节）补：
  1. **数据口径声明**：本轮未动数据清洗/填充逻辑、未写库；index_K 只读 store_sys_benchmark（mode=ro）、sector/K 只读 zs_index 元数据（readonly_check.log 指纹未变）
  2. **指标来源声明**：未动指标计算；K 线点位/成交量均为本地库既有序列呈现层渲染，未新增指标口径；板块未采集显式 not_collected 不造点值
  3. **未成交/未执行记录**：本单为接口+图表接线，不产生信号、不执行交易；无回测撮合记录
- 补完重落 DONE_DS-DEV-292.md（front-matter task_id/role: dev 不变），PM 重跑受理
- 其余证据 PM 已核齐全（15 件 0 空、只读指纹未变、断言 12/12、086R 80/80），无需重取证
