---
task_id: DS-DEV-314
stage: check
role: dev
status: done
line: DS
index_row: 641
delivered_at: 2026-12-22
r11_prefetch: DS-QA-332
baseline: 1244466
---

# DONE · DS-DEV-314 · 信号台账展示放开两列 + 全景页边界文案更正

## 交付三件套（同批已导出，PM 可读）

| 件 | 落点 | MD5 |
|---|---|---|
| 交付件 | `虚拟团队/流转/交付-DS-DEV-314-信号台账放开两列与全景页文案-开发.md` | 见回执登记（自指不列） |
| patch | `虚拟团队/流转/patch-DS-DEV-314-信号台账放开两列与全景页文案-开发.patch` | `138de33c81ab9e74621054ef9906a94b`（48 行） |
| 本回执 | `orchestrator/v1/sessions/dev/DONE_DS-DEV-314.md` | — |

> 回执落点按 `dispatch_template.md` §十一 ④ 与 PM-1518 口径：`sessions/<role>/DONE_<单号>.md` 为唯一投递点。

## 改了什么（仅 3 文件）

- `web/src/api.ts`：第 325 行注释更正（放开展示两列，操作建议列仍禁展示）。
- `web/src/components/BacktestView.tsx`：信号台账 8→10 列，新增「置信度」（confidence ×100 显示百分比）与「触发因子」（原样字符串）；列序=日期/代码名称/方向/置信度/触发因子/依据批次/信号价/现价/5日收益/结果。
- `web/src/copy.ts`：`PANORAMA.boundary` 去掉「；不展示 IC/门槛/通过率等研究结论」一句。

## 验证摘要（本回合实跑）

| 判据 | 实测 |
|---|---|
| A1 两列展示 | 两列 dataIndex = `confidence` / `trigger_factor`，均取自既有 `/api/signals` 返回；零后端改动 |
| A2 position_suggestion 不展示 | `grep -rn position_suggestion web/src/components web/src/views` = **0** |
| A3 copy 文案 | `grep -rn "不展示 IC/门槛/通过率" web/src` = **0**；构建产物同句 = **0** |
| A4 api.ts 注释 | 已更正，不再声称两列不展示 |
| R1 null 渲染 | `null` → `—`（DSH）；`0.87` → `87.0%`；无 `NaN`/异常 |
| R2 展示层零引用 | 0 命中（API 类型声明保留字段，见交付件 §六-2 如实登记） |
| R3 文案零残留 | 代码域/产物 0；治理文档 6 处为规则引用，不改写 |
| 构建 | `tsc --noEmit` rc=0；`vite build --outDir /tmp/dsdev314_dist --emptyOutDir` rc=0（独立目录，未覆盖 `web/dist/`） |
| 改动范围 | `git diff -- web/src` = 3 files, +5 −3 |

## 待 R11（DS-QA-332）判定的 3 点

1. R2 的「接口无该字段」按字面未满足——API 类型仍声明 `position_suggestion`（后端契约），展示层零引用；是否需要连类型删除请 R11/PM 裁定。
2. `confidence` 显示口径=百分比（×100 一位小数）；若要求显示原值需调整。
3. R3 的「全仓 grep 零命中」在代码域成立；台账/索引/派单 6 处属规则记录，不在本单可改范围。

## 边界声明

未写 `复核报告-*` / `粗评-*`；未改索引状态列、未改台账；未改后端接口/数据口径；未 `git add .`/`git add -A`；未 commit/push；未判 gate、未消耗 R3；未碰 `SL-*`。