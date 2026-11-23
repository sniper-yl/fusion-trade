# 交付 · DS-DE-124 · DS-AR-053 澄清落地：因子表 ALTER + de038 双条件过滤改造（数据工程 · 系统线）

> **单号**：DS-DE-124（PM-424 §三派单）· **台账**：DE-148 · **交付时点**：2026-11-21 23:5x
> **承接角色**：数据工程（真独立会话）
> **任务性质**：架构澄清落地实施（新派单·非返工）——承接 `裁定-DS-AR-053`（台账 AR-054）§三「ALTER 施工 / de038 改造 → PM 派数据工程」
> **架构澄清结论**：Q1 选(乙)版本共存（放弃 B1 CHECK、保留 B3 caliber_version）；Q2 撤回 A2 绝对差 0.02、全因子统一相对差 0.001

---

## 〇、一句话说清

架构把先前两处矛盾裁清后，本单把结论落到 `post_close_daily_factors` 表（实时库）与 `de038_parity_check.py`：**块A 表结构 ALTER（加 caliber_version + 两列改名 + 唯一索引）+ 写入管道列名同步 + dry-run 自证；块B de038 B 侧双条件过滤 + 撤回绝对差 + 描述同步；块C schema rebuild 本轮不做**。只做结构与判定口径落地，**不跑 de038 真实补跑、不写生产业务库、不判 gate**。

---

## 一、块 A（必做·表结构 ALTER）：post_close_daily_factors 加版本列 + 两列改名

**改库**：`data/store_sys_realtime.db` 的 `post_close_daily_factors`（实时库，非生产库）。

### A1. 实测基线（执行前）
表存在、2728 行、9 列（`code/trade_date/factor_json/price_caliber/source_tag/hist_rows/as_of/ingested_at/note`）；`source_tag` 全 `post_close_pipeline_raw`、`price_caliber` 全 `raw`；无 `caliber_version`；SQLite 3.50.4（支持 RENAME COLUMN ≥3.25）。

### A2. 按 AR-053 Q1-2 DDL 全文执行（原文照抄·不增不减）
```sql
ALTER TABLE post_close_daily_factors ADD COLUMN caliber_version INTEGER NOT NULL DEFAULT 1;
ALTER TABLE post_close_daily_factors RENAME COLUMN source_tag TO factor_source;
ALTER TABLE post_close_daily_factors RENAME COLUMN note TO audit_note;
CREATE UNIQUE INDEX IF NOT EXISTS ux_post_close_daily_factors_pk
    ON post_close_daily_factors (code, trade_date, caliber_version);
```
- **不执行** B1 的 `ck_price_caliber_raw` CHECK（SQLite ALTER 不支持 CHECK + 架构裁定放弃 B1）。
- 本轮**不做** schema rebuild 加 CHECK（架构 §三：未来 hfq 回填前暂缓）＝块C。

### A3. 写库六步留痕（备份→副本验证→主库→前后指纹→差异→自证）
| 步 | 动作 | 结果 |
|---|---|---|
| 1 | 备份 | `data/dsde124/backup_dsde124_20261121_234918.db`（5.9MB 可回滚） |
| 2 | 副本干跑 | ALTER 4 条成功、2728 行 caliber_version=1、factor_source 值保留、唯一索引建成 |
| 3 | 主库执行 | 4 条 ALTER 全过 |
| 4 | 前后指纹 | pre `8a6813c2…` → post `fb7dcad8…`（结构变）；行数恒 2728 |
| 5 | 差异核对 | 全表 2728 行零丢失、caliber_version 全=1、factor_source 全=post_close_pipeline_raw |
| 6 | 自证 | 10 列 `code/trade_date/factor_json/price_caliber/factor_source/hist_rows/as_of/ingested_at/audit_note/caliber_version` + 唯一索引在位（`blockA_audit.json`） |

### A4. 连带改造（PM 实质把关补入·架构 §三未点破，但不做则写入直接报错）
`scripts/dsde115_post_close_factors.py`（md5 `654ba71e…→7910ee0c…`）：
- L142~161 两处 INSERT/UPSERT：列名 `source_tag→factor_source`、`note→audit_note`、新增 `caliber_version` 列，VALUES 10 占位符、`excluded.*` 引用同步改。
- DDL（L41~55）：列名同步 + 加 `caliber_version` + `CALIBER_VERSION=1` 常量。
- buf 构造（L132~）：加 `CALIBER_VERSION` 第 10 元素。
- **写入断言（AR-053 Q1-2 脚本层断言）**：`assert "raw"=="raw" and CALIBER_VERSION==1`（默认 1、不写 hfq）。
- **run log 键选择（L179）**：`"source_tag"` → `"factor_source"`，并加 `"caliber_version"` 键——**选择同步改名**，理由：与表列名一致避免「run log 键 vs 表列名」语义歧义；`price_caliber` 键保留。

### A5. dry-run 自证（不真写库·副本/dry-run 模式）
在已 ALTER 的实时库上对改写后的 10 列 INSERT/UPSERT 双路径干跑（新行 INSERT + 同键 upsert），**均无 `no such column` 报错**（影响行数各=1），事务回滚、实时库 2728 行零改动（`blockA_dryrun.json`）。

---

## 二、块 B（必做·de038 改造）：双条件过滤 + 撤回绝对差

**改文件**：`scripts/de038_parity_check.py`（md5 `bc6a564f…→6df45d69…`）。

### B1. B 侧过滤从单条件扩为双条件
`b_factors()` L233~：SELECT 增加 `caliber_version`，过滤条件加 `AND price_caliber='raw' AND caliber_version=1`（AR-053 Q1-5）；保留现有 `if cal!="raw" or cv!=1: continue` 防御逻辑（不放松）。

### B2. 阈值 0.001 与分母算法逐字不动（撤回 A2 绝对差）
- `THRESH["indicator_rel_parity"]=0.001` **保持**，未引入 A2 绝对差 0.02（AR-053 Q2 认定构成 R5 放宽并撤回）。
- macd 三项与其余 20 因子统一走 `compare_factor_maps` 相对差判据，不分层、不豁免。
- **分母算法 L119 逐字不动**：`den = abs(avf) if abs(avf)>1e-12 else (abs(bvf) if abs(bvf)>1e-12 else 0.0)`（1e-12 下限+双侧回退+双侧零视为一致）。
  - ⚠️ **PM 实质把关发现（已坐实）**：AR-053 Q2-3 称「改用分母下限 1e-6、与现行 L119 行为一致、零成本撤回」**不实**——现行 L119 实为 1e-12 双侧回退，非 1e-6 单边下限。故**本单不按 1e-6 改分母算法**，「撤回 A2」的落地方式＝**不改阈值、不改分母**，而非引入新下限。本单未引入任何 1e-6（单测 V4c 断言）。
- 若需改分母算法须停下报 PM 另立口径澄清（本单判断**无需改**，故未停手）。

### B3. B 侧描述同步（L281）
`source_tag=post_close_pipeline_raw` → `factor_source=post_close_pipeline_raw`（随块A 列名同步，避免与表结构矛盾）。

### B4. 单测补证（`data/dsde124/test_blockB_double_filter.py`）
9 项全 PASS：V1 caliber_version=2 行被排除 / V2 hfq 行被排除 / V3 raw v1 正常进对拍 / V4a-d 阈值 0.001 在位+分母 1e-12 逐字未改+未引入 1e-6+双条件 SQL 在位 / V5 表无 caliber_version 列时优雅降级 {}（不崩）。

### B5. 可跑通验证（只读+新时间戳·不覆盖 11-20 旧报告）
第 2 项数据路径在本库可执行：双条件 SQL 在 2026-11-19 命中 2728 行（全 raw/v1 双条件等效单条件）、前 50 行 factor_json 可解析。**de038 `main` 全量跑在第 4 项（信号方向）处停**：L360 查 `signals.direction`，但生产库 `signals` 表实列 `signal_type`（无 `direction`），报 `no such column: direction`——**系既有缺陷，与本单改的第 2 项 b_factors 无关，不在本单范围**（硬边界：只改第 2 项+L281，不擅修第 4 项）。第 2 项数据路径跑通自证已落在 b_factors 双条件逻辑上。

---

## 三、块 C（触发式·本轮不实施）：schema rebuild 加 CHECK

AR-053 §三列「未来 hfq 回填前暂缓」。本轮**不做**——未预造 DDL、未改表约束。将来 adj_factor 回填完、要启用 hfq 口径时由 PM 另立单做 schema rebuild 加 `CHECK (price_caliber IN ('raw','hfq')) / (caliber_version IN (1,2)) / (factor_source IN (...))`。

---

## 四、硬边界（全守）

- **未写生产库业务表**（`data/fusiontrader.db`）：本单只动实时库 `post_close_daily_factors` 表结构 + de038/dsde115 脚本；生产库全程 `mode=ro`。
- **未跑 de038 真实补跑**（11-23 盘后 T+1 链条的事）；未改 `data/de038/` 11-20 旧报告原文（R7）。
- 未改 `裁定-DS-AR-052`/`裁定-DS-AR-053` 原文（R7）；未改抽查源四常量/PM-088 声明/gate/计划任务/admission/OOS。
- 未判 gate（0/23）、未触 OOS、未升 admission（复签归守门人）、未起子代理、未改索引主表（DE 段自取 DE-148）。
- **本单 ≠ R5 闭环 ≠ de038 出实测 ≠ DS-DE-108 结案 ≠ 升 admission**：ALTER+de038 改造只是让 11-23 真实补跑具备结构与判定前提；真正闭环仍须「T+1 因子作业落当日因子行 → adj_factor 口径（另链）→ de038 四项重跑 → 另立 R11 → PM 粗评」。

---

## 五、验收自查

- 块A：ALTER 后 2728 行 caliber_version 全 1✅、列名改对✅、唯一索引建成✅、factor_source/audit_note 值随 RENAME 自动保留✅、写入管道 dry-run 双路径无 `no such column`✅、实时库零数据丢失✅、六步留痕（备份可回滚）✅。
- 块B：de038 第 2 项数据路径可跑通（双条件 SQL+factor_json 解析）✅、单测 9/9 PASS（cv=2 排除）✅、`indicator_rel_parity` 0.001 与分母算法 L119 逐字未改✅、md5 变化有 diff 留痕✅、零写生产业务库✅、未跑真实 11-23 补跑✅。

**证据落点**：`data/dsde124/`（backup_dsde124_*.db / blockA_fp.json / blockA_audit.json / blockA_dryrun.json / test_blockB_double_filter.py）

**既有缺陷如实上报（不在本单范围）**：de038 L360 第 4 项查 `signals.direction`，但生产库 `signals` 表实列 `signal_type`（无 direction 列）→ 既有 `no such column` 缺陷，与本单第 2 项改造无关，建议 PM 评估是否另立单修。

**依据**：`裁定-DS-AR-053` §一/§二 Q1-2/Q1-5/Q2-3/§三；`裁定-DS-AR-052` §一 A2/B1/B3/C1/C3；台账 AR-054、PM-424；实测 `data/store_sys_realtime.db` schema（9→10 列·2728 行·SQLite 3.50.4）；`scripts/de038_parity_check.py` md5 `bc6a564f…`/L35~42/L119/L230~283；`scripts/dsde115_post_close_factors.py` L142~161；`01-红线与约束.md` R1/R5/R7/R11。

*数据工程独立交付 · 2026-11-21 · DS-DE-124 · DE-148 · 待 PM 粗评 + R11 复核*
