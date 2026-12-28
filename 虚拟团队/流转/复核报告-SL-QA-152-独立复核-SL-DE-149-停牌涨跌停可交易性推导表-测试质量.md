# 复核报告：SL-QA-152 · 独立复核 SL-DE-149 停牌/涨跌停可交易性推导表（G2 · DATA-2）

> 独立性声明：本报告由测试/质量会话独立产出，不采信开发/PM/守门人自述；所有数字/结论均由复核方独立重跑或构造探针得到，附可复跑证据。
> 被复核单：SL-DE-149（#5070，数据工程）｜粗评：SL-394（PASS_WITH_CAVEAT）｜复核日期：2026-12-28

## 三必答声明

- **数据口径声明**：复核方按派单口径独立重推——交易日历取 `trade_calendar.is_open=1`；昨收取本股上一可用交易日 `stock_daily.close`（不复权、不填充、不插值）；涨跌停以价格公式法判定（`round_half_up(昨收×(1±限幅), 2)`）；限幅比例主板/创业板/科创板 10%/20%/20%、北交所 30%、ST 5%、首日无涨跌幅限制；停牌按「开市日缺行」与「volume=0 零成交行」分列。所有对拍数字由复核方独立重跑得到。
- **指标来源声明**：本单不涉指标计算；未使用任何指标层代码，无盘后/实时双管线问题。
- **未成交·未执行记录声明**：本复核为纯只读，未下单、未触发成交、未写任何表（只读 URI `mode=ro`），未消耗 R3。

## 〇、输入校验

| 件 | 声称 | 复核方复算 | 结果 |
|---|---|---|---|
| 交付件 `交付-SL-DE-149-…数据工程.md` | 11,335 B / `3a1f6a217f9f92ee746713b8bdfb0490` | 11,335 B / `3a1f6a21…` | ✅ 一致 |
| 粗评件 `粗评-SL-DE-149-…数据工程.md` | 5,944 B / `a2ee95533aa88ea065f20bd31351e0e6` | 5,944 B / `a2ee9553…` | ✅ 一致 |
| 派单原文 `派单-SL-DE-149-…数据工程.md` | 3,994 B / `012929182c0a02454a01764ad051c475`（QA 派单记载） | 6,526 B / `8467c2798be2f0306721570c48af50e8` | ⚠️ 不符，见下 |

**派单 MD5 不符的核查与裁定**：现文件为 6,526 B，台账 SL-370 记载派单原件为 3,994 B / `012929…`，后续回合（索引 #5070 行）记载 R7 并行约束追加后 5,523 B / `7e452551…`、再追加后 6,526 B / `8467c279…`（三处追加均只增不改）。现文件 mtime 2026-12-28 12:30 早于 QA 派单落盘时间（20:22），且 `git log` 仅 d6d7c35 一版；QA 派单记载的是**原件 MD5（已过期）**，非内容被篡改。复核按现文件（唯一在册版本）执行，判据 8 条 + §三 与索引 #5070 记载一致。

## 一、patch 重放

- 方法：把 `patch-SL-DE-149-v11.patch` 复制到 `/tmp/slde149_replay2` 空 git 仓，`git apply --check` 后 `git apply` 提取三脚本，与工作区 `scripts/slde149_*.py` 逐文件 MD5 比对。
- 结果：`git apply --check` OK；提取件 MD5 与工作区完全一致：
  - `scripts/slde149_tradability.py` → `f6cecbb55ca7a328741830e004728e19`（484 行）
  - `scripts/slde149_audit.py` → `891d3c0a54da7d419234069e2b5fac87`（329 行）
  - `scripts/slde149_acceptance.py` → `bd455fe686b51e7d4fa67375250b75f1`（267 行）
- 结论：✅ patch 可原样重建三脚本，与工作区逐字节一致。

## 二、生产库只读核验（只读 URI，未写任何表）

| 项 | 交付声称 | 复核方独立实测 | 结果 |
|---|---|---|---|
| DDL | 16 列、主键 `(code, trade_date)`、2 个自定义索引 | 16 列；PK `(code,trade_date)`；`idx_stock_tradability_buysell(trade_date,tradable_buy,tradable_sell)` + `idx_stock_tradability_date(trade_date)`；共 3 索引 | ✅ |
| 行数 | 15,075,959 | 15,075,959 | ✅ |
| 覆盖代码数 | 5,861 | 5,861 | ✅ |
| 日期范围 | 2010-01-04 ~ 2026-12-25 | 2010-01-04 ~ 2026-12-25 | ✅ |
| spec_version | 全 `tradability_v1.1`（无 v1 残留） | 全 `tradability_v1.1`（15,075,959/15,075,959） | ✅ |
| source_tag | 全 `derived_local` | 全 `derived_local` | ✅ |
| suspend_basis | trading 14,666,001 / missing_row 402,527 / zero_volume 1,571 / listed 5,860 / other 0 | 完全一致（无 other） | ✅ |
| is_suspended | 1 → 404,098 | 1 → 404,098 | ✅ |
| limit_pct | None 408,387 / 0.05 90,382 / 0.10 10,484,693 / 0.20 3,798,645 / 0.30 293,852 | 完全一致 | ✅ |
| first_day | 1 → 3,801 | 1 → 3,801（且 limit_pct/涨跌停列全 NULL） | ✅ |
| st_known | 1 → 2,498,320 | 1 → 2,498,320 | ✅ |
| is_limit_up | 1 → 185,936 | 1 → 185,936（NULL 409,925 = 402,527+5,860+1,538 零量无昨收） | ✅ |
| is_limit_down | 1 → 90,251 | 1 → 90,251（NULL 409,925） | ✅ |
| tradable_buy | 1 → 14,485,925 | 1 → 14,485,925 | ✅ |
| tradable_sell | 1 → 14,581,610 | 1 → 14,581,610 | ✅ |
| 行数恒等式 | rows = daily + missing_row | 15,075,959 − 402,527 = 14,673,432 = `stock_daily` 行数（独立复算） | ✅ |
| `trade_calendar` 指纹 | 4128:11988e81aae1fde6d05439db7d1113a54f865166f5a598dc43855cc7489447ac | 独立重算 sha256 逐行流式 = 同值 | ✅ |
| `stock_daily` 行数 | 14,673,432 | 14,673,432（全量 sha256 指纹因 9.36 GB 库 I/O 争用未重算，见 §五） | ⚠️ 部分 |

## 三、独立重推对拍（核心证据）

- 方法：复核方**独立实现**推导逻辑（不 import 交付脚本，按派单口径重写），对分层抽样 41 只代码逐行重推 16 列，与库内行逐字段比对。
- 样本：随机 25 只 + 定向 16 只（`sz.000078`、`bj.920570/920000/920001/920002`、`sh.688009/688001/688002`、`sz.300657/300921/301697/301583`、ST 股 5 只、2026 新上市 3 只）。
- 结果：**41 只代码、103,174 行，逐字段差异 0**（行集、停牌四分类、prev_close、limit_pct、涨跌停价、is_limit_up/down、tradable_buy/sell、first_day、st_known、spec_version、source_tag 全一致）。
- 边界抽查：
  - 新上市首日（`sz.301697` 2026-09-01、`sz.301583` 2026-07-10、`sh.688835` 2026-08-25）：`listed`、limit_pct NULL、is_limit_up/down NULL、tradable 1/1、first_day=1 ✅
  - 北交所（`bj.920570/920000`）：非首日 limit_pct=0.30 ✅
  - ST 股：limit_pct=0.05 ✅

## 四、粗评 CAVEAT 逐项复核

### ① ST 差异 158 条对 tradable_buy/sell 的影响（**实质发现**）

- 差异事实：`sz.000078`（ST海王）在 `stock_st_history` 中标 `is_st=0`（该表 ST 段自 2026-11-02 起），baostock `isST` 标 1；审计件记 158 条差异（JSON 差异清单按 30 条截断，首 2026-05-06、末 2026-06-16）。
- 复核方独立验证（价格行为法）：该段 2026-05-06 ~ 2026-10-20 出现 **33 个精确 5% 涨跌停收盘日**（收盘价 == `round_half_up(昨收×1.05/0.95, 2)`，13 个涨停 + 20 个跌停；其中 2026-11-10 落在本地 ST 段内、已正确标 5%）。**连续 14 个交易日（2026-05-06~05-26）精确 5% 跌停**，另有 6 个 5% 跌停日，非 10% 限幅股可能，**证明该股该段实为 5% 限幅（ST）**，本地 `stock_st_history` 缺该段。
- 下游影响：上述 32 天（12 涨停 + 20 跌停，剔除已正确的 11-10）在表内均为 `limit_pct=0.10`、`is_limit_up/down=0`、`tradable_buy/sell=1`；按 baostock ST 口径应为 5% 限幅、对应 `is_limit_up/down=1`、`tradable_buy/sell=0`。**即 32 天的可交易性标签与价格行为矛盾**。
- 裁定：交付件已披露 158 条差异并注明「待 SL-1 口径裁定」，粗评亦列为 CAVEAT；差异属**上游 ST 源数据缺口**（`stock_st_history` 该段漏标），非推导逻辑缺陷（推导逻辑已独立验证正确、且对 11-02 起的本地 ST 段正确标 5%）。影响面 32/15,075,959 行（0.0002%）、单只代码。**不阻断本单，但须在 SL-1 口径裁定前作为显著 CAVEAT 保留**，回测/检验引用该表时对 `sz.000078` 2026-05-06~2026-10-20 段需知悉。

### ② 两阶段写库（v1→v1.1）残留

- `spec_version` 全 `tradability_v1.1`，无 v1 残留（独立全表扫描）；`source_tag` 全 `derived_local`。✅
- 证据链小瑕疵：`slde149_write_report.json` 的 `count=15,075,683` 与终态表 15,075,959 差 276 行；台账 SL-394 已说明 write_report 记的是增量批（1,978,109 行），终态行数由验收件与本次独立扫描确认为 15,075,959。**不影响终态表正确性**，仅记证据口径差异。

### ③ 写前快照全量 md5

- `data/slde149final_20261228_165043.db`：复核方 `md5sum` = `b80b502f9d612f9140332587497f20d4`，8,975,568,896 B，与交付/写库报告一致。✅

### ④ first_day / 北交所推导约定

- 见 §三 边界抽查，全部符合声明。✅

## 五、红线 R1–R12 + R11.1 与 C1–C8 逐条核对

| 红线 | 结论 | 依据 |
|---|---|---|
| R1 数据不得造数 | ✅ | 全表由 `stock_daily`/`trade_calendar`/`stock_meta`/`stock_st_history` 派生；独立重推 103,174 行 0 差异，无填充/插值 |
| R2 滑点显式建模 | N/A | 本单不建滑点，仅建可交易性标签；未新增默认滑点 |
| R3 不跳步/不重复用 OOS | ✅ | 纯只读复核，未跑回测/OOS，未消耗 R3 |
| R4 指标不得双管线 | N/A | 无指标计算 |
| R5 口径对齐 | ✅ | 未引入第三套复权口径；`prev_close` 取本股上一可用交易日 `close`（不复权） |
| R6 预注册/试验次数 | N/A | 非策略单 |
| R7 未提交=未交付 | ✅（流程内） | 三脚本未跟踪 + patch 可原样重建；按派单 R7 §2，入库/提交由守门人/PM 执行，交付件与证据链齐全 |
| R8 计划字段开仓前写入 | N/A | 非交易单 |
| R9 IS 分解 | N/A | 非 IS 单 |
| R10 模拟盘数据层 | N/A | 非模拟盘单 |
| R11 角色不得越权代写复核 | ✅ | 本报告由测试/质量会话独立产出 |
| R11.1 独立复核独立性 | ✅ | 未采信 DE 自述，独立重写推导并逐行对拍 |
| R12 策略线禁用 DS 前缀 | ✅ | 交付件/证据无 `DS-` 前缀 |
| C1 技术栈固定 | ✅ | SQLite 建表 |
| C2 存储口径统一 | ✅ | 未混用 MySQL/Redis |
| C3 指标层独立 | N/A | 无指标 |
| C4 可见性分层 | ✅ | 表为后台验证引擎数据资产，可查可见 |
| C5 IS 分析早于实盘 | N/A | 非策略单 |
| C6 策略迭代上限 | N/A | 非策略单 |
| C7 批次/口径标签 | ✅ | `spec_version`/`source_tag` 逐行标注 |
| C8 无越界依赖 | ✅ | 脚本仅 stdlib + sqlite3；baostock 为既有数据回补依赖 |

## 六、结论

**PASS_WITH_CAVEAT（放行）**。

- 交付 8/8 判据经复核方独立重跑/探针全部通过：patch 可原样重建三脚本；表结构/行数/分布/spec_version/指纹与交付一致；41 码 103,174 行独立重推 0 差异；写前快照 md5 一致；首行/北交所/ST 边界正确；无 v1 残留。
- **CAVEAT（须随单流转至 SL-1）**：`sz.000078` 的 `stock_st_history` 缺 2026-05-06~2026-10-31 ST 段，导致表内 32 天（12 涨停 + 20 跌停）可交易性标签与价格行为矛盾；属上游源数据缺口，非推导逻辑缺陷，影响面 32/15,075,959 行。**SL-1 口径裁定前，回测/检验引用该表时须对 `sz.000078` 该段知悉**。
- 证据链小瑕疵：write_report 的 `count` 与终态行数差 276 行（台账已说明为增量批口径），不影响终态表正确性。
- 本次未重算项：`stock_daily` 全量 sha256 指纹（9.36 GB 库 I/O 争用，改以行数恒等式 + `trade_calendar` 指纹 + 独立重推替代）；`PRAGMA quick_check` 因 I/O 争用未跑完（交付件未声称该项）。

## Evidence Matrix（复核方对交付 E1–E5 的复算）

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `.venv/bin/python -I scripts/slde149_acceptance.py --snapshot data/slde149final_20261228_165043.db --audit-json …/slde149_baostock_audit.json --write-report …/slde149_write_report.json --json-out …/slde149_acceptance.json` | npass=8/8；C1 rows=15075959 cols=16 pk=2 idx=2；C2 sampling bad=0；C3 formula bad=0；C4 suspend 117528/117528=1.000000、st 79652/79810=0.998020；C7 rows=15075959 daily=14673432 missing=402527 diff=0 | `_queue/outbox/SL-DE-149.1/slde149_acceptance.json` | 1798452310 | 1868 | fc1549e507db6fe29b688993e7933711 |
| E2 | `.venv/bin/python -I scripts/slde149_audit.py --sample 250 --baostock --full --out-dir …/SL-DE-149.1` | sample=250 days=117528 suspend mismatch=0；st match=79652 mismatch=158（sz.000078 单段） | `_queue/outbox/SL-DE-149.1/slde149_baostock_audit.json` | 1798448667 | 3164 | 79903e4b4b378fdb6fdc66b94af4c2e4 |
| E3 | `.venv/bin/python -I scripts/slde149_tradability.py --write --snapshot-db data/slde149final_20261228_165043.db --write-report …/slde149_write_report.json` | written=1978109 count=15075683 spec=tradability_v1.1 pre_md5_identical=true（增量批口径） | `_queue/outbox/SL-DE-149.1/slde149_write_report.json` | 1798449579 | 1225 | e390c47d82bbbd4322971f7a8e6f87a0 |
| E4 | `git apply --check` + `git apply`（空仓重放） | CHECK OK；三脚本 MD5 `f6cecbb5…`/`891d3c0a…`/`bd455fe6…` 与工作区逐字节一致 | `_queue/outbox/SL-DE-149.1/patch-SL-DE-149-v11.patch` | 1798452243 | 52131 | f37a2fea04b909838145a1bf3f252ea5 |
| E5 | 只读 URI `PRAGMA table_info/index_list` + 单遍扫描 15,075,959 行 | 16 列 / PK(code,trade_date) / 3 索引；rows=15075959 codes=5861 spec 全 v1.1；trade_calendar 指纹 4128:11988e81…；stock_daily rows=14673432 | `_queue/outbox/SL-DE-149.1/slde149_db_verify.json` | 1798452351 | 1607 | f8f5dea03f962752c4f0f1dbd97c39bb |

> 复核方独立产物（非交付件）：`/tmp/slde149_qa/verify_dist.out`（单遍分布）、`/tmp/slde149_qa/verify_sample.out`（41 码 103,174 行重推）、`/tmp/slde149_replay2/scripts/slde149_*.py`（patch 重放件）。
