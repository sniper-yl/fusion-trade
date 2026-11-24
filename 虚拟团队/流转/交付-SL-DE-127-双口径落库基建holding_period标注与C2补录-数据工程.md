# 交付 · SL-DE-127 · 双口径落库基建（holding_period 标注 + C2 补录）· 数据工程

**承接**：数据工程（真独立会话）· 2026-11-24 16:1x~16:3x
**派单**：`派单-SL-DE-127-双口径落库基建holding_period标注与C2补录-数据工程.md`（PM 16:0x）
**台账**：回合 **DE-187**（虚拟团队/05-台账.md）
**性质**：落库基建——SL-AR-009 双口径并行裁决⑤落地，为转正执行单 SL-DEV-035 步骤④升格登记提供 holding_period 载体。

---

## 一、任务对应

- **任务①** schema 变更：`custom_factor_registry` + `factor_validation_results` 各加 `holding_period TEXT` 列
- **任务②** C2 补录：gate1 已过因子验证记录（171@h5 / 040@h20 / 144@h20）带 holding_period 标注落库
- **任务③** 权重引擎按 holding_period 过滤取数（禁混合加权的取数前提）

## 二、改了什么

### 任务① schema 变更（R7 只增不改）

| 表 | 改前 | 改后 | 方法 |
|---|---|---|---|
| `custom_factor_registry` | 3 列（name/expr/ts）| 4 列（+holding_period TEXT）| 幂等 ALTER ADD COLUMN |
| `factor_validation_results` | 26 列 | 27 列（+holding_period TEXT）| 幂等 ALTER ADD COLUMN |

- 改动文件：`scripts/slde127_schema_backfill.py`（新增，六步脚本）
- **未改**：`src/data/storage.py`（既有 migrate_schema 迁移逻辑未动，本单 schema 变更由独立脚本执行；后续新库 init 后如需对齐由架构定，本单不擅自改 storage 既有逻辑）

### 任务② C2 补录（3 行，id 1335/1336/1337）

| 因子 | holding_period | icir | passed | ts（实测完成时刻）| 六门 | 依据 |
|---|---|---|---|---|---|---|
| gtja191_171 | **h5** | 0.646295 | 1 | 2026-11-24T11:21:38 | 全过 + Bonferroni 显著 | AR-009 裁决③绑 h5 |
| alpha101_040 | **h20** | 0.528107 | 1 | 2026-11-24T11:49:28 | 全过 + Bonferroni 显著 | AR-009 裁决②h20 通道 |
| gtja191_144 | **h20** | 0.527996 | 1 | 2026-11-24T11:49:28 | 全过 + Bonferroni 显著 | AR-009 裁决②h20 通道 |

- evaluation_method=CALIBRATED_CROSS_SECTIONAL、code=CROSS_SECTION、holding_period 标注 h5/h20 分行
- 数值逐位取自 gate1 实测产物 `data/sldev034/gate1_results_v3.json`(h5) / `validation_h20.json`(h20)

### 任务③ 权重引擎（R7 只增不改）

- 改动文件：`src/selection/weight_adaptive.py` —— `load_icir_from_validation` 加可选参数 `holding_period=None`
- **向后兼容**：None（默认）=不过滤，SL-DEV-013/014 历史调用字节级不变
- 传 'h5'/'h20' = 只取该持有期口径的 is_latest=1 非空 ICIR
- 新增脚本：`scripts/slde127_verify_weight_engine.py`（验证 V1~V4）

## 三、怎么验收（可复跑步骤）

```bash
PY="C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe"

# A. schema + C2 自证（只读）
$PY scripts/slde127_schema_backfill.py --verify
# 期望：registry 列=[name,expr,ts,holding_period]、fv 列数=27、fv 总行数=1337、
#       id 1335=gtja191_171 h5 icir 0.6463、1336=alpha101_040 h20 0.5281、
#       1337=gtja191_144 h20 0.5280、按口径计数 h5=1 h20=2

# B. 指纹差异（只读，复跑 fp_diff）
$PY scripts/slde127_schema_backfill.py --diff
# 期望：changed_tables=[factor_validation_results]、unexpected=[]

# C. 权重引擎按口径过滤（只读）
$PY scripts/slde127_verify_weight_engine.py
# 期望：V1 默认 26 因子；V2 h5={gtja191_171:0.646295}；V3 h20={alpha101_040,gtja191_144}；
#       V4 h5∩h20=∅；9 项检查全 ✅

# D. 回滚（若需）
# data/slde127/backup_slde127_20261124_161554.db（4.04GB 改前完整备份）
```

## 四、自查结果（实测）

| 检查 | 结果 |
|---|---|
| 两表加 holding_period | ✅ registry 4 列 / fv 27 列（--verify）|
| C2 三行落库 | ✅ id 1335/1336/1337，值逐位对齐 gate1 产物（--verify）|
| ts 禁回填 | ✅ 171 ts=11:21:38、040/144 ts=11:49:28，均 > 调仓日 2026-10-30（脚本 assert 强制）|
| AR-063 指纹 fp_diff | ✅ `unexpected=[]`、仅 target 表变化（registry 空表加列内容 md5 恒定=必然，schema 由 --verify 证）|
| 权重引擎过滤 | ✅ 9/9 全过，h5∩h20=∅ 口径互斥（--verify_weight_engine exit=0）|
| 只补 gate1 已过 | ✅ 171 h20 FAIL 不补、040/144 h5 未过不补（负结果留痕 R7）|
| 不判 gate/admission/不升 active | ✅ passed=1 是 gate1 实测既成结论，未改 registry 状态、未升 active |
| 不触 OOS | ✅ 全在 IS（2010-02-26~2026-09-30）验证记录 |
| 不改 src/factors 因子逻辑 | ✅ 未触任何因子代码 |

## 五、数据口径声明（必答）

**本轮动过数据清洗/填充逻辑？否。** schema 变更（加列）+ 验证记录补录，未动任何行情/财务清洗填充逻辑。三行补录均为 **gate1 已实测完成的真实验证统计量**（非插值/非填充/非回填）：ic/rankic/icir/t_value/ic_win_rate/n_samples/cross_section_periods/min_period_n 逐位取自 `data/sldev034` gate1 产物；`passed=1` 是 gate1 六门全过既成结论（AR-009 已裁定 171/040/144 的 gate1 事实），非本单新判。**ts=验证真实完成时刻（取产物 generated_at），禁回填**——脚本 assert 强制 ts > 调仓日 2026-10-30。holding_period 标注按 AR-009 绑定规则（171 绑 h5 因其 h5 六门实证、040/144 绑 h20）。

## 六、指标来源声明（必答）

**本轮未动指标计算逻辑。** 未改 `src/indicators`/`src/factors` 任何计算代码。补录的三行是 gate1 验证结果（已结束历史窗口 2010-02-26~2026-09-30 上的截面验证统计），本单只负责"落库 + 标注"，不重算指标。盘后与实时口径：本单不涉实时因子，三行均为盘后 CALIBRATED_CROSS_SECTIONAL 口径；权重引擎 `load_icir_from_validation` 加的是取数过滤参数、不改 ICIR 计算或来源，盘后/实时因子消费链路未受影响。

## 七、未成交/未执行记录（必答）

**本单不涉回测或信号触发。** SL-DE-127 是数据层落库基建（schema + 验证记录补录 + 取数过滤能力），不跑选股、不跑回测、不产生交易信号，故无"信号触发但未成交/未执行"记录。

## 八、遗留 / 风险

1. **口径缺口（上报不擅自处理）**：现有 fv 1334 行加列后 holding_period 为 NULL，其 ts=2026-11-12，实为 **h5 口径 IS 验证遗留产物**。本单**未批量回填**（改历史行超出本单"补录"范围）。影响：`load_icir_from_validation(holding_period='h20')` 只返回新补 2 行（不受历史 NULL 污染，h20 因子取数纯净）；但若后续要按 h5 口径统一治理历史窗口（如 DS-DE-156 ICIR 历史补齐），须架构/守门人裁定历史 NULL 行统一补标口径，另立单。
2. **registry 空表加列的指纹说明**：`custom_factor_registry` 0 行，ALTER 后内容 md5 恒 `d41d8cd9…`（空串），指纹不反映列结构——其 schema 变更由 --verify `registry 列=[name,expr,ts,holding_period]` 单独证明，已如实登记（AR-063 指纹按行内容算）。
3. **registry 本单只加列、不写因子行**：gtja191_171/alpha101_040/gtja191_144 是内置族（非用户自定义表达式），历史上由 `custom.register` 写入 registry。升 active 时写入 registry 行（含 holding_period）归 **SL-DEV-035 步骤④升格登记**，本单不越权代转正。

## 九、红线自查

不造数（只落 gate1 实测记录）、不改 src/factors 因子逻辑、schema 走六步+指纹（AR-063 新判据）、ts 禁回填、不判 gate/admission、不升 active（归 SL-DEV-035）、不触 OOS。

---

*交付 · 数据工程（真独立会话）· 2026-11-24 · 台账 DE-187 · 待 PM 粗评 + R11 独立复核 → 解锁 SL-DEV-035 双通道转正执行*
