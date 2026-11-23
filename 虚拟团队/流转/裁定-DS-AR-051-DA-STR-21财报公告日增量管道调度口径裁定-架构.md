# 裁定 · DS-AR-051 · DA-STR-21 财报公告日增量管道调度口径裁定（架构）

> **裁定角色**：架构（真独立会话，非 PM/守门人/开发/数据工程/测试自兼、非编排子代理）
> **裁定时点**：2026-11-20 16:4x
> **线别**：系统线（DA-STR-21 财报公告日增量管道 · 调度注册流程第 1 步）
> **性质**：**调度口径裁定单**（非执行单、非写库单、非注册单）。只裁定四个"是什么/怎么判"问题；自动调度落地单由 PM 据此另立实施单派发（DS 号由 PM 统一分配）。
> **触发背景**：PM-342 §四 流程启动第一步。守门人核对表确认 C1~C4 四前置条件全部达成（`核对表-DASTR21调度注册放行条件达成-守门人.md`）；用户 2026-11-20 14:3x 基于 SL-199（SL-DE-105 V3 + SL-QA-044 PASS 闭环）拍板 GO。PM 派单 DS-AR-051 提请本裁定。
> **台账**：架构段自取 **AR-051**（自检：台账 AR 段前最大 AR-050，未撞号）。

---

## 一、结论速览（直接可用）

| 裁定项 | 结论 | 一句话依据 |
|---|---|---|
| **Q1** as_of 动态化取值 | **强制运行时点动态生成、禁固化任何历史时点**；`actual_disclosure_date / announce_date ≤ as_of` 为硬门 | R1 前视红线 + SL-DE-090 前车之鉴（固化 `2026-11-19 12:11:43` 导致口径漂移）+ `scripts/slde105_scheduler_hardened.py` L46~48 已实现 `now_as_of()` 动态化 |
| **Q2** 数据能否进 admitted | **不进 admitted**；本管道仅写 `stock_disclosure_schedule` 定**准入边界/事实型归属**，validation 具体判定**归守门人另判** | 管道职责＝公告日程表的事实记录（source_tag/cninfo 优先/as_of 留痕），非因子验证；admitted 判定属守门人 gate 体系（SL-005 §5.3），架构不越权替判 |
| **Q3** OOS 封存边界 | **不涉样本外、不污染封存样本**；OOS 封存起点 2026-11-06 与本管道数据流物理隔离 | 守门人核对表 C3/SL-199 确认本管道不涉 OOS；本管道仅增量 UPSERT 公告日程表、不读样本外分区、不写验证层表 |
| **Q4** 写库白名单 + 两源对拍守卫 | **严格仅 `stock_disclosure_schedule`**（白名单断言已在代码 L36~37）；两源守卫固定 CNINFO 一手优先 > 交易所 > 东财兜底，差异告警留痕、不越界写库 | 代码 L36~37 `assert TARGET_TABLE == "stock_disclosure_schedule"` + L430 来源优先级链路 + L377~379 冲突记录仅留痕不扩大写库范围 |

---

## 二、逐项裁定依据

### Q1：as_of 动态化取值（硬条款）

**裁定条款**（供数据工程落地实现，逐条必守）：

| # | 口径条款 | 依据 | 违反后果 |
|---|---|---|---|
| 1.1 | **as_of 必须在运行时由 `datetime.datetime.now()` 动态生成**（精确到秒），**禁止固化任何历史时点**（含旧 SL-DE-090 的 `2026-11-19 12:11:43`、或任何写死的字符串/常量） | R1 前视红线（`01-红线与约束.md` L16~22）：前视偏差硬约束＝数据一律按 as-of 截断、禁以库内首个交易日起算复权、禁财务填充、禁固化时点；SL-DE-090 固化时点已导致口径漂移隐患（PM-342 §一.3） | 固化时点即构成前视偏移风险，回测/验证层数据失真，触发 R1/R7 红线 |
| 1.2 | **写入行的 `actual_disclosure_date / announce_date ≤ as_of[:10]`（日期级比对）为硬门**；违反者该行**拒绝写入、记入告警留痕**，不得以"补数"名义绕过 | `scripts/slde105_scheduler_hardened.py` L290~292 `selfcheck_s4` 已实现 `forward_actual` 检查（`actual > as_of[:10]` 计为违规）；S4 自检门要求 `fwd == 0` | 前视数据写入 validation 层污染因子验证/回测基线，属 R1 造数范畴 |
| 1.3 | **as_of 写入精度＝秒级**（`%Y-%m-%d %H:%M:%S`），不降级为日级；日级 as_of 无法支撑同日多批次增量的时序区分 | 调度器加固代码 L46~48 `now_as_of()` 返回秒级；CNINFO API 返回毫秒级时间戳，秒级足以区分同日多批次 | 日级 as_of 导致同日多批次增量无法区分先后，破坏幂等/审计链 |

**工程落地硬条款（数据工程自动调度落地单必遵守）：**
- 调度器主流程入口第一行即调用 `now_as_of()`，**不得**接受外部传入的 as_of 参数（防测试/手动跑时传入固定值）
- 单元测试/手动验证时，如需固定 as_of，**仅允许在测试专用代码路径（`if __name__ == "__main__"` 之外）通过环境变量/参数注入**，生产调度代码路径零硬编码
- 历史存量回补（如有）另立单，**不在此调度器范围内**；回补单须显式标注 `as_of=回补运行时点`、`source_tag=cninfo_backfill`，与增量管道物理隔离

---

### Q2：数据能否进 admitted（定位裁定，不越权）

**裁定结论**：**本管道产出的数据不直接进入 admitted 准入体系**。

| 维度 | 裁定内容 | 依据 |
|---|---|---|
| **管道产出定位** | `stock_disclosure_schedule` = **公告日程事实表**（exhibit/事实型留痕）。记录：某标的某报告期的首次预约/实际披露日期、来源标记（cninfo/eastmoney）、as_of 运行时点、变更次数 | SL-DE-105 交付 §五 数据口径声明："写目标表 stock_disclosure_schedule 1 行...source_tag=cninfo, as_of=2026-11-20 13:38:59"；核对表 §三 如实标注"增量管道已具备 CNINFO 一手源能力，历史存量 241,313 行仍为东财转引" |
| **准入边界/归属** | 本管道**定准入边界**：source_tag 标明一手/转引、as_of 留痕运行时点、change_count 记录修订次数，供后续 validation 层**读取使用** | AR-009/AR-024 裁定：事实型数据双源可入但须标注来源；双层 universe 模型（数据字典 §二）：交易标的池 ⊇ 研究 universe，公告日程表为基础设施层 |
| **validation 判定归属** | **具体 validation 判定（如：该公告日是否可信、是否用于因子验证、admitted 门槛）归守门人另判**，架构不替守门人判 gate、不升 admission | `01-红线与约束.md` R11 角色分工：守门人派单、gate 打勾；架构裁定口径一致性、不判策略能否进下一阶段（`架构师启动提示词.md` 硬规矩第 3 条） |
| **admission 字段** | `data_source_registry.admission` **本管道不修改**；若后续守门人裁定该源可进 admitted，由守门人派单、数据工程另行更新 registry | SL-DE-105 交付 §八 边界声明："未升 admission：data_source_registry.admission 字段未修改" |

**给数据工程的约束**：
- 调度器代码/落地单**不得**包含任何 `admission` 判定/写入逻辑
- 调度器仅负责：按 CNINFO 优先级抓取 → UPSERT `stock_disclosure_schedule` → 留痕 run/error log
- 后续若需"该源进 admitted"，由 PM 派守门人裁定单 → 守门人出 gate 单 → PM 派数据工程更新 registry（独立单号）

---

### Q3：OOS 封存边界（从简确认）

**裁定结论**：**本管道运行不触 OOS、不污染封存样本**。

| 边界项 | 裁定 | 依据 |
|---|---|---|
| **样本外分区** | OOS 封存起点 2026-11-06（守门人核对表/SL-199），本管道仅增量 UPSERT 当期/近期报告期公告日程，**不读、不写、不依赖** 样本外分区 | 核对表 §二 C3："本管道不涉样本外验证（OOS 封存起点 2026-11-06）" |
| **数据流向** | 仅写 `stock_disclosure_schedule`（基础设施层事实表），**不写** `factor_validation_results` / `stock_daily` / `universe_snapshot` 等验证层/回测层表 | 代码 L36~37 白名单断言 + SL-DE-105 交付 §八"仅写目标表 1 行" |
| **时间边界** | 抓取窗口 `_PERIOD_WINDOWS`（L103~108）覆盖 2026-01-01 至 2026-11-30，**不抓取** 2026-11-06 以后的"未来报告期"（不存在）；`actual_disclosure_date ≤ as_of` 硬门（S4）双重保证 | 代码 L103~108 + L290~292 S4 检查 |

**边界条款（写入落地单）：**
> "DA-STR-21 调度器运行全程不涉样本外数据（OOS 封存起点 2026-11-06）、不读不写验证层表、不参与任何因子验证/回测流程。OOS 污染风险＝0。"

---

### Q4：写库白名单 + 两源对拍守卫

**裁定结论**：**白名单严格仅 `stock_disclosure_schedule`；两源守卫固定 CNINFO > 交易所 > 东财，差异告警留痕不越界。**

| 项 | 裁定口径 | 代码实证 | 违反处置 |
|---|---|---|---|
| **写库白名单** | **仅 `stock_disclosure_schedule`**，禁止扩大到任何其他表（含 `data_source_registry`、`stock_daily`、验证层表等） | L36~37 `assert TARGET_TABLE == "stock_disclosure_schedule"` + L225~228 `assert_target_table()` 写前断言 | 越界写库即触发 R7 红线（文档层造数/口径漂移），需架构裁定降级/回滚 |
| **来源优先级** | **固定顺序：CNINFO 一手源优先 → 交易所接口（未实装时跳过）→ 东财兜底**；优先级不得动态调整、不得按成功率/延迟倒置 | L430 打印"来源优先级：CNINFO（可达） > 东财兜底"；L165~191 `fetch_eastmoney` 仅作兜底 | 擅自倒置优先级导致一手源被覆盖，属口径漂移（R5） |
| **两源对拍** | CNINFO 与东财同一主键 `(code, report_period)` 下 `actual_disclosure_date` 不一致时：**记入 `conflicts` 列表（L377~379）+ 写 run/error log 告警留痕**，**不自动以任一方覆盖、不写生产库之外的对象** | L371~379：`date_mismatch` 记录 old/new actual + source + reason；不自动决策、留痕供人工复核 | 自动决策覆盖一手源＝R1 造数风险；不留痕＝审计链断裂 |
| **增量判定** | 仅当 `actual_disclosure_date` 非空且（主表无记录 / 日期不一致）时才 UPSERT（L350~381）；无 actual / 日期一致 → skip（不计入更新） | L350~381 `do_upsert` 逻辑 | 宽松判定导致无效 UPSERT 污染 change_count/as_of 审计链 |

**工程落地硬条款（数据工程自动调度落地单必遵守）：**
1. **白名单断言保留**：部署版代码必须保留 `assert TARGET_TABLE == "stock_disclosure_schedule"` 与 `assert_target_table()` 写前断言
2. **来源优先级硬编码**：CNINFO 抓取函数在东财抓取**之前**调用；CNINFO 成功获取到该主键的 actual 即停止该主键的东财兜底抓取（当前代码 L433~444 已按单标的样本验证，全量部署时须扩展为全标的循环但保持优先级顺序）
3. **冲突留痕不决策**：`date_mismatch` 冲突记录写入 `conflicts` 列表 + run log，**不在调度器内部自动以 CNINFO/东财任一方覆盖**；人工复核后由数据工程另单处理（如需）
4. **告警留痕完整**：成功写 `run_YYYYMMDD_HHMMSS.json`、失败写 `error_YYYYMMDD_HHMMSS.json`（含 stack_trace），目录 `data/slde090r/`，保留 ≥90 天

---

## 三、PM-342 §四 第 2 步可否进入

**裁定结论**：**可进入**。

| 步骤 | 状态 | 说明 |
|---|---|---|
| PM-342 §四 第 1 步（架构裁定调度口径） | ✅ **本裁定完成** | 四问全部明确、硬条款清单已出、无前置缺口 |
| PM-342 §四 第 2 步（数据工程自动调度落地单） | ✅ **可派单** | 无阻塞项；PM 直接据本裁定起系统线实施单派数据工程（DS 号由 PM 统一分配） |
| PM-342 §四 第 3 步（PM 粗评 + 派测试/质量 R11 独立复核） | ⬜ 待第 2 步交付后 | 复核重点：动态 as_of、白名单断言、两源守卫、S1~S4 自检门、OOS 零污染 |
| PM-342 §四 第 4 步（复核放行后注册启用） | ⬜ 待第 3 步放行后 | 注册启用动作由执行会话（数据工程/开发）完成，非架构/守门人/ PM 越权操作 |

**无需补齐的前置项**：守门人核对表 C1~C4 已全达成、SL-DE-105 V3 已经 SL-QA-044 独立复核 PASS（SL-199 闭环）、as_of 已动态化、白名单/守卫已在代码落实。

---

## 四、数据工程落地须遵守的硬条款清单（直接可作验收标准）

| # | 硬条款 | 来源裁定项 | 验收方式 |
|---|---|---|---|
| 1 | as_of 运行时动态生成（`now_as_of()`），零硬编码、零外部传入（测试路径除外） | Q1-1.1 | 代码审查：主流程无 as_of 参数/常量；部署版 grep `as_of` 仅出现在 `now_as_of()` 定义与调用处 |
| 2 | 写入行 `actual_disclosure_date / announce_date ≤ as_of[:10]`，违反即拒绝写入+告警 | Q1-1.2 | 单测/集成测：构造 future actual → 断言 skip + error log 含 forward_actual |
| 3 | as_of 精度秒级（`%Y-%m-%d %H:%M:%S`），不降级日级 | Q1-1.3 | 代码审查：`now_as_of()` 返回格式；run log as_of 字段含时分秒 |
| 4 | 写库白名单严格仅 `stock_disclosure_schedule`，断言保留 | Q4-白名单 | 代码审查：`assert TARGET_TABLE == "stock_disclosure_schedule"` + `assert_target_table()` 调用 |
| 5 | 来源优先级 CNINFO > 交易所 > 东财，硬编码顺序不可动态倒置 | Q4-来源优先级 | 代码审查：抓取循环先调 CNINFO、获取到 actual 即 break/continue 跳过东财 |
| 6 | 两源 `actual_disclosure_date` 不一致 → 冲突记入 `conflicts` + run log，**不自动覆盖、不越界写库** | Q4-两源对拍 | 单测：构造 CNINFO=08-15 / 东财=10-31 同主键 → 断言 UPDATE 以 CNINFO 为准 + conflicts 含该记录 + 无其他表写入 |
| 7 | S1~S4 自检门全过（S1 四列非空率=100% / S2 UPSERT 计数一致 / S3 指纹仅目标表变化 / S4 forward_actual=0/null_source_tag=0/null_as_of=0/neg_cc=0） | SL-DE-105 交付 §四 + Q1-1.2 | 部署后首次自动跑：run log `all_selfcheck_pass=true` + S1~S4 逐项 pass=true |
| 8 | 全程不触 OOS：不读不写验证层表、不依赖样本外分区、OOS 封存起点 2026-11-06 物理隔离 | Q3 | 代码审查：无 `factor_validation_results` / `stock_daily` 写操作；抓取窗口不含未来报告期 |
| 9 | 告警留痕完整：成功 `run_*.json`、失败 `error_*.json`（含 stack_trace），目录 `data/slde090r/` | SL-DE-105 交付 §三 + Q4 | 部署后首次自动跑：目录下生成对应 json、可读、含关键字段 |
| 10 | 历史存量回补**不在本调度器范围**；如需回补另立单、标注 `source_tag=cninfo_backfill`、`as_of=回补运行时点` | Q1-1.1 备注 | 落地单范围声明：仅增量 UPSERT、不含历史全量回补 |

---

## 五、边界声明

- **未写库**（生产库/实时库零改动）、**未改脚本/表/交付件/测试报告原文**（R11）、**未判 gate、不触 OOS、不升 admission、不自行注册调度、不起子代理、不改他人回合**。
- 本裁定**不构成任何数据族入库解锁、不构成 gate 放行、不替守门人判 validation/admitted**；自动调度落地单派单归 PM、执行归数据工程、复核归测试/质量，各归各位。
- AR-049/AR-050 既有裁定（R5② 双管线对账、首跑门槛/R5 死线）与此单**互不干涉、互不引用**，系统线两条独立在途线。

**依据链**：
- `核对表-DASTR21调度注册放行条件达成-守门人.md`（C1~C4 全达成）
- 台账 PM-342 §二/§三/§四、SL-199（C3 闭环）、SL-187（CNINFO 优先级）、SL-195（业绩预告单源复签）
- `交付-SL-DE-105-财报公告日增量调度器加固-数据工程.md`（全文）
- `scripts/slde105_scheduler_hardened.py`（L36~37 白名单、L46~48 `now_as_of()`、L103~108 抓取窗口、L290~292 S4、L371~379 冲突记录、L430 来源优先级）
- `01-红线与约束.md` R1/R4/R5/R7/R11
- `系统线任务派单编号规则.md` §五.2
- `架构师启动提示词.md` 硬规矩（架构不判 gate、不替守门人判 validation）

---

*架构独立裁定 · 2026-11-20 16:4x · AR-051 · 仅裁定、不执行、不越权*