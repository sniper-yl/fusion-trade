# 交付 · DS-DEV-017 · AR-068 落地：decision_date 字段实装 + 引擎取数排序修正 · 开发

> **派单**：`流转/派单-DS-DEV-017-AR068落地decision_date字段实装与引擎取数排序修正-开发.md`（PM 派发，2026-11-25 11:0x）
> **裁定依据**：`流转/裁定-DS-AR-064-滚动重算落地数据模型缺口决策日字段与is_latest共存-架构.md`（**AR-068**，2026-11-25）
> **承接**：开发（真独立会话）
> **台账回合**：DEV-017（DEV 段前最大 016→017，索引 #405，只增不复用）

---

## 一、交付摘要（一句话）

AR-068 Q1+Q2 落地：`factor_validation_results` 加 `decision_date TEXT` 列（R-1）+ 存量 12 行确定性回填（R-3）+ 引擎取数排序改「window_end 优先、静态优先」并加 source 审计日志（R-4/R-5）+ 38 单测全过（R-6）；**R-2 UNIQUE 部分索引脚本就绪但被存量真重复（id1338=1339/1340=1341）物理阻塞，须待 DS-DE-160 删重后执行**（跨单依赖，见 §五 上报 PM）。

---

## 二、任务项交付

### R-1 加列 `decision_date TEXT` ✅

- 脚本：`scripts/dsdev017/add_decision_date_column.py`（`--apply` 子命令，幂等：列已存在跳过）
- 六步留痕（DS-DE-008 + AR-063 新判据）：备份 → fp_before → apply → fp_after → diff → verify，取证 `data/dsdev017/`
- **fp_diff**（`data/dsdev017/fp_diff.json`）：`changed_tables=[factor_validation_results]`、`unexpected=[]`、`target_changed=[factor_validation_results]` ✅
- 全库 48 表逐表指纹（4GB 库，后台跑 ~2min）；改前 fv md5=`ce19e454…`→改后 `fd27e430…`（仅 12 行新增 decision_date 值，行数 1346 未变）

### R-3 存量 12 行回填 decision_date ✅（禁手填、禁造数）

回填规则（`--apply` 内建，公式/既有字段提取，**无任何手填值**）：

| 行类别 | source | decision_date 来源 | 行数 |
|---|---|---|---|
| 静态行 | post_close | **NULL**（AR-068 §Q3，不破坏 R7） | 3（id1335/1336/1337） |
| 滚动(截面)行 | rolling_cross_sectional | 本行 `monotonicity` JSON 的 `"D"` 字段 | 3（id1344/1345/1346，D=2026-11-20） |
| 滚动(ICIR)行 | rolling_icir | **DE-159 apply 取证** `data/dsde159/rolling_apply_plan.json` 按 `(factor,holding_period,window_end,icir)` 唯一匹配 → `"D"` | 6（id1338-1343，D∈{09-30,10-30}） |

> 注：派单 R-3 称「滚动行按 monotonicity.D 回填」，但实测 `rolling_icir` 行（id1338-1343）的 `monotonicity=NULL`、无 D 字段——D 实际载体是 DE-159 B1 落库取证 `rolling_apply_plan.json`。本交付据该取证提取 D（仍属「公式/既有字段提取」，不违禁手填/禁造数）。id1338=1339、id1340=1341 回填后同键（同 D=09-30），系 DE-159 二次 INSERT 未 upsert 的真重复，归 DS-DE-160 删。

回填后 12 行实测（`--verify`/直查双证）：

| id | factor | hp | source | window_end | decision_date |
|---|---|---|---|---|---|
| 1335 | gtja191_171 | h5 | post_close | 2026-10-14 | NULL |
| 1336 | alpha101_040 | h20 | post_close | 2026-11-04 | NULL |
| 1337 | gtja191_144 | h20 | post_close | 2026-11-04 | NULL |
| 1338 | alpha101_040 | h20 | rolling_icir | 2026-09-29 | 2026-09-30 |
| 1339 | alpha101_040 | h20 | rolling_icir | 2026-09-29 | 2026-09-30（真重复，待 DE-160 删） |
| 1340 | gtja191_144 | h20 | rolling_icir | 2026-09-29 | 2026-09-30 |
| 1341 | gtja191_144 | h20 | rolling_icir | 2026-09-29 | 2026-09-30（真重复，待 DE-160 删） |
| 1342 | gtja191_171 | h5 | rolling_icir | 2026-09-07 | 2026-09-30 |
| 1343 | gtja191_171 | h5 | rolling_icir | 2026-10-14 | 2026-10-30 |
| 1344 | alpha101_040 | h20 | rolling_cross_sectional | 2026-11-04 | 2026-11-20 |
| 1345 | gtja191_144 | h20 | rolling_cross_sectional | 2026-11-04 | 2026-11-20 |
| 1346 | gtja191_171 | h5 | rolling_cross_sectional | 2026-10-14 | 2026-11-20 |

自证：总行 1346（未删行）、we非空=12、dd非空(滚动)=9、dd=NULL(静态)=3、**MIN(ts)=2026-11-02T11:17:09 未动**（AR-064 ✅，脚本内 assert 强制）。

### R-2 UNIQUE 部分索引 ⚠️ 脚本就绪、执行待 DS-DE-160（见 §五）

- 脚本：`scripts/dsdev017/add_decision_date_column.py --create-index`（幂等，含前置重复自证）
- 索引：`ux_fv_factor_hp_source_decision_date` ON `UNIQUE(factor,holding_period,source,decision_date) WHERE window_end IS NOT NULL`
- **实测阻塞**：无损验证 + 生产库 `--create-index` 试跑均坐实——存量真重复（id1338=1339、id1340=1341 回填后同键）使 UNIQUE 部分索引**物理上无法创建**（IntegrityError）。裁定 AR-068 §Q3.1 亦明确「需先删存量重复再建约束」。
- **静态行 decision_date=NULL 不受约束**已单测证实（SQLite 部分索引 WHERE + NULL 不等语义，test_B2）。

### R-4 引擎取数排序修正 ✅

`src/selection/weight_adaptive.py::load_icir_from_validation`：

- SELECT 增取 `source` 列；ORDER BY 由 `factor, ts` 改为：
  ```sql
  ORDER BY factor, window_end DESC,
           CASE WHEN source='post_close' THEN 0 ELSE 1 END, ts DESC
  ```
- 语义：window_end 最大（信息最闭合）优先 → 同 window_end 静态(post_close)优先于滚动 → ts 最新兜底。**不改 is_latest 写入逻辑、ts 仅排序保留（AR-064 一字不动）**。
- 效果：gate1 静态权威行不再被滚动行按「最新 ts」静默覆盖（test_C1/test_D1 端到端证实）。

### R-5 引擎取数日志标注 source ✅

取数结果经 `logging.getLogger(__name__).info` 记录每因子来源（静态 post_close / 滚动），供 AR-068 §临时口径事后审计（不改运行时返回值 `{factor: icir}`，向后兼容）。

### R-6 单测 ✅（隔离 slim 临时副本）

- 新增 `tests/test_decision_date_ar068.py`（9 测试）：A 回填正确（静态NULL/滚动D）、B UNIQUE 防重（同键滚动被拒/静态NULL不受约束）、C 新排序（静态胜滚动/window_end大者胜/as_of前视不回归/双口径禁混合）、D 生产库端到端（gate1不被覆盖 + as_of=10-30取滚动）
- 适配 `tests/test_window_end_caliber.py::test_C5`：原断言写死「回填后 prod 仅 3 行非空 window_end」，DE-159 滚动回填后实为 12 行；更新为 as_of=10-30 h20 取滚动 09-29 行（无前视、数值正确）——即 AR-068 §Q2 效果③预期行为
- **全套 38 测试全过**（`FT_TEST_DB=data/fusiontrader_slim.db`，含 test_factor_weight_adaptive + test_window_end_caliber + test_decision_date_ar068）

---

## 三、硬边界自查

| 红线 | 合规 |
|---|---|
| 不回填 ts（AR-064） | ✅ MIN(ts)=2026-11-02T11:17:09 未变，脚本 assert 强制 |
| 不造数 | ✅ decision_date 全部由 monotonicity.D 或 DE-159 取证 D 提取，静态 NULL，无手填 |
| 不删任何行（归 DE-160） | ✅ 总行 1346 未变 |
| 不改指标定义 | ✅ 仅加列+回填+引擎排序，未触因子/ICIR 计算 |
| 不判 gate/admission/OOS | ✅ |
| 双口径禁混合（SL-AR-009） | ✅ 引擎 holding_period 过滤不回归（test_C4） |
| 单测隔离 slim | ✅ tmp_path 临时副本，不写生产库 |
| 不装包/不常驻/不起子代理 | ✅ |
| R7 只增不改 | ✅ 加列+NULL 兼容，非破坏性 schema 演进 |

---

## 四、取证路径（可复跑）

| 文件 | 用途 |
|---|---|
| `scripts/dsdev017/add_decision_date_column.py` | 加列/回填/建索引/六步（`--backup/--fp-before/--apply/--create-index/--fp-after/--diff/--verify`） |
| `data/dsdev017/fp_before.json`/`fp_after.json`/`fp_diff.json` | 全库指纹 + diff（unexpected=[]） |
| `data/dsdev017/backup_dsdev017_*.db` | 六步备份（4GB，在线备份 API） |
| `data/dsde159/rolling_apply_plan.json` | rolling_icir 行 decision_date 唯一来源（D 提取） |
| `tests/test_decision_date_ar068.py` | R-6 单测（9 测试） |

复跑：
```
C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe scripts/dsdev017/add_decision_date_column.py --verify
FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q
```

---

## 五、⚠️ 上报 PM：R-2 跨单顺序矛盾（非我擅自可解）

**问题**：本单 R-2 要求「随 R-1 同批建 UNIQUE 部分索引」，但 id1338=1339、id1340=1341 回填后同键重复，**UNIQUE 部分索引在有存量重复时物理上无法创建**（已无损验证 + 生产库试跑双证，IntegrityError）。裁定 AR-068 §Q3.1 原文亦明确「需先删存量重复再建约束」。而删这 2 行归 **DS-DE-160**，其派单又「待 DEV-017 R-1 完成后」执行——形成 DEV-017(R-2) ↔ DE-160 的真实依赖环。

**本交付处置**（不越权、不删行）：R-1 加列 + R-3 回填先行（此为 DE-160 的执行前置，已达成），R-2 建索引脚本就绪但**留待 DE-160 删重后执行**（`--create-index` 幂等，含前置重复自证，DE-160 删完跑一次即落地）。**UNIQUE 部分索引当前尚未在位**（`--verify` 显示 False），这是裁定 §三 生效链「①②③完成」的预期中间态，非缺陷。

**请 PM 裁定**：R-2 建索引归入 DS-DE-160 删重后的收尾步骤（推荐，符合 AR-068 §Q3.1「先删后建」），或另立微单。R-1/R-3/R-4/R-5/R-6 已全部交付、可进粗评 + R11。

---

## 六、边界声明

本交付仅：加列（schema 演进）+ 存量回填（既有字段提取）+ 引擎取数排序/日志 + 单测。**未删行（归 DE-160）、未回填 ts、未造数、未改指标定义、未判 gate/admission/OOS、未起子代理**。UNIQUE 部分索引未在位系跨单依赖（§五），非本单交付缺口。**交付后待 PM 粗评 + 必派 R11。**

---

*开发 · 2026-11-25 · DS-DEV-017 AR-068 落地 · decision_date 加列六步（unexpected=[]）· 12 行确定性回填（静态NULL/滚动D，ts未动）· 引擎 window_end优先+静态优先排序+source审计日志 · 38 单测全过 · R-2 索引脚本就绪待 DE-160 删重（跨单依赖上报 PM）*
