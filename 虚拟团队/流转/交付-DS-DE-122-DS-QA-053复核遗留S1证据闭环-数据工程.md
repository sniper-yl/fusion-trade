# 交付 · DS-DE-122 · DS-QA-053 复核遗留 S-1 证据闭环（数据工程 · 系统线）

- **单号**：DS-DE-122（PM 统一分配）· **台账**：DE-145 · **日期**：2026-11-21 22:0x
- **性质**：遗留补证（新派单非返工）——承接 DS-QA-053 R11 复核 PASS_WITH_CAVEAT 的 S-1 CAVEAT
- **块 A**：本轮已交付（纯文档）；**块 B**：触发式，12 月首个交易日真实月度跑后回填（本轮不触发，工具已备）

---

## 一、结论速览

| 任务块 | 状态 | 说明 |
|---|---|---|
| A · 交付-DS-DE-121 §四 追加【勘误 C · DS-QA-053】注记 | ✅ 本轮完成 | 三要素逐字包含、20 项关键词机械核验全过、R7 原文保留 |
| B · 12 月首跑后核对回填 | ⏸ 触发式待命 | 核对工具 `scripts/dsde122_check_dec_run.py` 已备并经两项自检 |
| S-2 处置 | ✅ 按 PM 判定不实施 | 块 A 第 3 要素文档层消歧（不改脚本） |

---

## 二、任务块 A（本轮交付）

**落点**：`交付-DS-DE-121-DSDE119三项遗留交付件勘误与缓存TTL落地-数据工程.md` §四——L54「随 `run_*.json.per_code[].adjust.sina_cache` 落盘」原句**一字不动保留**，紧随其后（L56~59）追加【勘误 C · DS-QA-053】注记。

**三要素逐字包含（缺一即未交付）**：
1. **验证期实证落点**：字段落盘机制已由 DS-QA-053 真实主流程隔离跑验证，证据文件 `data/dsqa053/run_iso/run_20261121_214221.json`，12/12 标的 `per_code[].adjust.sina_cache` 含 7 字段（`cache_mtime`/`age_sec`/`hit`/`refreshed`/`ttl_sec`/`sym`/`was_stale`）；
2. **交付自带证据缺位的说明**：`data/dsde119/run_*.json` 5 份生成于脚本 2026-11-21 20:59 改动之前、不含缓存字段属实；正式生产 run 证据待 12 月首个交易日真实月度跑后回填（块 B，落 `data/dsde121/run_202612XX_sina_cache_check.json`）；
3. **NOT_RUN 无字段消歧（兼作 S-2 处置）**：`adjust` 不含 `sina_cache` 键的标的系 `len(tdx)<20` 早退（`spotcheck_adjust()` L202~203）、压根未调用 sina 缓存，属「未用缓存」而非「漏记」，下游不得据缺字段判数据缺失。

**验收自检**（追加脚本内置断言 + 关键词核验）：锚句唯一定位 count=1；md5 `4618b9834cc7…` → `579aabb1e721…`；20 项关键词（三要素全部关键串 + `S-1`/`S-2`/`DS-QA-053`）全在；原句保留=True。R7 只增不改，未动 A/B 既有勘误、未动其他段落。

---

## 三、任务块 B（触发式·本轮不触发）

**当前状态核实**：`data/dsde119/` 现存 5 份 run 全部为 2026-11-21（19:36~19:43，均早于脚本改动），无 12 月文件；`FusionTrader-DSDE119-Spotcheck` 作业 `last_run_month=2026-11`，11-22~30 静默 SKIP，**下一次真实产出＝12 月首个交易日盘后**（12-01 为周二交易日，预计 12-01 18:30 任务触发窗口）。本轮按派单不造假触发、不预造 JSON。

**已备核对工具**：`scripts/dsde122_check_dec_run.py`
- 自动选取 `run_*.json` 中日期前缀 ≥20261201 的最新一份（或 `--run-file` 指定）；
- 逐标的核对 `per_code[].adjust.sina_cache` 与 7 键集合逐项对齐；**消歧口径**：`status=NOT_RUN` 且无 `sina_cache` 键＝合法早退（未调缓存），不计 missing，单独计数；
- 输出 `data/dsde121/run_<日期时间>_sina_cache_check.json`，含派单要求的 `run_file` / `codes_total` / `with_sina_cache` / `missing_fields[]` / `all_pass` 字段；
- 任一非 NOT_RUN 标的缺字段 → `all_pass=false`、退出码 1、stderr 明示「**不得自行改脚本，立即报 PM 另立返工单**」（派单 §二.3 / DS-DE-121 §五.5）。

**工具自检（两项，本轮完成）**：
1. 无 12 月 run 时正确拒绝并列出 5 份现状（不误产正式交付物）✅
2. 用 dsqa053 隔离 run（12/12 含全 7 字段）验证解析逻辑：codes_total=12 / with_sina_cache=12 / missing=0 / all_pass=true ✅（该次输出已改名 `TOOL_SELFTEST_…` 前缀，与块 B 正式回填产物严格区分）

**12 月执行序（届时操作，写入此段备忘）**：① 确认 `data/dsde119/` 出现 12 月新 run；② 跑本工具生成核对 JSON；③ 若 all_pass=true → 本交付件追加回填记录 + 台账注记；若 false → 停手报 PM。

---

## 四、S-2 处置（按派单 §三 PM 判定执行）

`spotcheck_adjust()` L202~203 NOT_RUN 早退不带 `sina_cache` 字段：**本轮不实施脚本改动**（改脚本须另立 R11、成本大于收益；缺字段符合事实=未调缓存）。文档层消歧已落在块 A 勘误 C 第 3 要素。若后续下游消费方因缺字段出现实际误判，再单独立单。**本项不视为遗留未闭环。**

---

## 五、硬边界遵守声明

- **R7 只增不改**：仅在 §四 L54 句后追加注记，原文与 A/B 既有勘误未动；
- 未改 TTL 逻辑 / `sina_factors()` / 抽查源四常量 / `REL_THRESHOLD=0.001` / PM-088 声明；
- 未写生产库/实时库（全程不连库；块 B 工具只读 run json、只写 `data/dsde121/`）；
- 未改计划任务、未判 gate（0/23）、不触 OOS、未升 admission（DA-CMN-02/06 维持 admitted）、不起子代理、不写 `复核报告-*.md`（R11 归测试）、未改索引主表（PM 更新）；
- **口径**：本单是证据闭环补证——复核放行 ≠ 抽查达标 ≠ 改 admission ≠ R5 闭环 ≠ DS-DE-108 结案；2 项 AUDIT（sh.688237/sz.002881）人工复核不在本单，抽查口径归守门人。

---

## 六、交付物清单

| 类别 | 路径 |
|---|---|
| 块 A 勘误注记（落位） | `交付-DS-DE-121-…md` §四 L56~59（【勘误 C · DS-QA-053】） |
| 块 A 追加脚本 | `scripts/dsde122_append_errataC.py`（含锚句唯一定位+三要素核验） |
| 块 B 核对工具 | `scripts/dsde122_check_dec_run.py`（触发式，工具自检产物 `data/dsde121/TOOL_SELFTEST_run_20261121_214221_sina_cache_check.json`） |
| 本交付件 | `虚拟团队/流转/交付-DS-DE-122-…md` |
| 台账 | `05-台账.md` DE-145 |

---

*数据工程独立交付 · 2026-11-21 · DS-DE-122 · DE-145 · 块 A 本轮闭环（纯文档 PM 审核即可）；块 B 待 12 月首个交易日真实月度跑后回填*
