# 粗评｜DS-DEV-353 · 因子准入账务口径根治（O-1 is_latest 取数确定化 + O-2 admitted 判据改 registry）· PM 自查，非独立复核 · PM

> **单号**：DS-DEV-353　**索引**：#682　**粗评回合**：PM-1533（2026-12-22）
> **承接角色**：开发（DEV）　**线**：系统线 DS-*
> **交付件**：`流转/交付-DS-DEV-353-因子准入账务口径O1O2-is_latest与admitted判据-开发.md`（19808B，mtime 2026-12-22 18:10:15）
> **patch**：`流转/patch-DS-DEV-353-因子准入账务口径O1O2-is_latest与admitted判据-开发.patch`（748 行，**MD5 `b73d0214cf07b6c5e86103c1d1ba4953`**，10 文件 = 5 改 + 2 新 + 3 改测试）
> **回执**：`orchestrator/v1/state/receipts/DONE_DS-DEV-353_20261222101503.md`（front-matter `task_id: DS-DEV-353` / `stage: dev` / `role: dev` ✅）
> **R11**：适用，预取 **DS-QA-334**（索引 #683 预留号）——本件为 **PM 自查**，**不构成 gate 判定**，分档权在 R11 复核人
> **受理检查**：**已通过**（PM-1533，`orchestrator.py sign --id DS-DEV-353 --who pm --step accept`）

---

## 〇、PM 独立取证说明（不采信提交方自述）

> 纲领 `06-协议格式.md` §4：「禁止采信提交结果：每条结论须附 PM 自己跑出的证据」。本粗评**未**引用开发自述的任何结论作为判据，A1–A7 / R1–R6 全部由 PM **独立重跑**得出，证据如下。

| PM 亲跑的动作 | 命令 / 路径 | 结果 |
|---|---|---|
| 三必答字面校验 | `sign_gate.validate_deliverable(text, role='DEV')` | `(True, [])` — 三必答齐 |
| MD5 逐文件核对（10/10） | `md5sum` × 10 文件 | **10/10 与交付件 §八 MD5 表逐一相等** |
| patch ↔ 工作区等价 | `git apply --check --reverse <patch>` | **通过**（反向可撤 = patch 与工作区增量严格一致） |
| 三读一核 | `three_read.check(task)` | `ok=True` / `reasons=[]` / `warnings=[]` / 索引词「执行中」——**无漂移** |
| 全量回归（4 轮） | `.venv/bin/python -m pytest tests -q --tb=no -rf -p no:cacheprovider` | **23 failed / 586 passed / 1 skipped**（4 轮中 3 轮 23、1 轮 25，25 轮为既有 flaky，非本单引入） |
| A1 建表列对齐（**自建空库**） | PM 自写脚本 `storage.init_schema(tmp)` vs `PRAGMA table_info` | `factor_validation_results` **29=29**（缺`[]` 多`[]`）、`custom_factor_registry` **4=4**（缺`[]` 多`[]`）✅ |
| A2 幂等 | PM 自写脚本连跑两次 `init_schema` | 列数 29 → 29 不变 ✅ |
| A3/O-1 消费侧唯一（**PM 自造多行库**） | PM 自写脚本：同因子 3 行 `is_latest=1` 共存 | `f_a` 3 行共存 → 取数**恰一行**；`as_of` 前视过滤生效；`window_end IS NULL` 不消费；h5/h20 互斥 ✅ |
| R1/R2/R3 admitted 判据（**PM 自建空库**） | PM 自写脚本 + `engine._factor_library_status` | 空 registry→`pending`；040/144 `passed=1` + 空 registry→`pending`；registry 有行→`admitted`；caveat `not calibrated`→`pending` ✅ |
| A6 对**生产库**实测 | `engine._factor_library_status("data/fusiontrader.db")` | `pending`（**因 caveat 前置**，非因判据错——见 §三-注1） |
| A7 反查 | `grep -rn "UNIQUE" src/ --include="*.py"` | **0 命中**——未新增表内每因子唯一约束 ✅ |
| R4/R5/R6 | PM 自建空库 `PRAGMA table_info(custom_factor_registry)` | 含 `holding_period` 列 ✅；registry hp 值 h20 正确落库 ✅；`factor_validation_results` 29 列 ✅ |
| 零写库 | `stat data/fusiontrader.db` | mtime **2026-12-22 14:03:29**（交付前即为此值，PM 复核时不变）——**零写库成立** |

---

## 一、A. 流程/交付面（PM 必填）

| 项 | 结论 | 证据 |
|---|---|---|
| 是否交付齐全 | **是** | 交付件 ✓ / patch ✓ / 回执 ✓ 三件在位；交付件必含项（影响面声明、A1–A7 逐条映射、R1–R6 实测、回归计数、三必答、如实登记、MD5 表）**逐项在位** |
| 三个必答字段是否齐 | **是** | `数据口径声明`（§六-1）/`指标来源声明`（§六-2）/`未成交`（§六-3，判为「不适用+理由」）**字面齐备**（PM-1521 缺「声明」二字 → 本回合已补正，`validate_deliverable` 返回 `True`） |
| 是否跑通（PM 亲自验） | **通过** | 见 §〇 全表；A1/A2/A3/A6/A7 + R1–R6 **由 PM 独立重跑复现**，与交付件自述一致 |
| 红线初筛 | **未见** | R1 禁造数：新增测试均为**自建空库**断言，未造数；R7 未提交=未交付：本单走 patch 交付、PM 结案时 apply（§七-2），**属正常**；R11 角色越权：**未见**越权（见下）；AGENTS §二-11 复权口径：**未触碰** `adj_factor`/`level_tag` 语义；§五-1 禁表内唯一：**A7 反查 0 命中** ✅ |
| 产品定义是否被改动 | **否** | 未改 `纲领/02-产品定义.md`；「因子准入检验（六硬门槛+诊断）」定位未动 |
| 架构/口径是否被绕过 | **否** | 口径按 `裁定-DS-AR-064`（AR-068）§二 Q2 实现：**消费侧唯一确定**、**不强制表内每因子唯一**、`decision_date`/唯一索引/引擎排序按 AR-068 原样保留（§五-5） |
| 证据复现 | **可复现** | PM 自跑命令见 §〇；全部落在仓库内、他人可复跑 |

### 一-附：三必答「未成交」栏判定

派单 §六要求「本单属账务口径，未成交栏写『不适用+理由』」。交付件 §六-3 已写明理由：本单**不产出任何交易/成交记录**，零写库，不触碰下单/成交链路 → 判「不适用」**合规**，非漏答。

---

## 二、B. 产品面（PM 以产品视角必填）

| 项 | 结论 | 说明 |
|---|---|---|
| 功能完整性 | **通过** | 对照派单验收项逐条：O-1（消费侧取数唯一确定）**已实现**（`src/factors/validation_reader.py` + `src/data/storage.py` 建表补列 + `src/selection/engine.py` 口径收敛）；O-2（admitted 判据改 registry）**已实现**（`_factor_library_status` 读 `custom_factor_registry`）。**边界未覆盖处已由开发如实自曝**（见 §三-注2），非隐瞒 |
| 产品定义一致性 | **符合** | 「准入」在 `02-产品定义.md` §3.2.1 = 六维硬门槛全过方可进入因子库；本单把「准入」的**账务判据**从「库里有 `passed=1`」纠正为「registry 有登记行」，与 §5.1「040/144 仅初筛 passed、admission pending、从未准入」**同向**；未引入第三套准入/复权口径 |
| 易用性/可用性 | **达标** | 对下游唯一可感知变化 = `selection_results.factor_library_status` 的取值**词表不变**（仍只有 `admitted`/`pending`），消费方零改动即兼容；可发现/可理解/可操作/反馈清晰四项无退化 |
| 产品价值体现 | **达标** | 解决派单要解决的真问题：**未来选股结果里的 `admitted` 标记可信度提高**（不再由「库里有 passed」冒充准入）。本单**未改变任何历史选股结果**（零写库），价值落在未来批次 |
| 业界最佳实现对照 | **【适配】** | 业界通行做法 = 「准入白名单以**登记/registry 表**为准」，不用「验证结果表里恰好有一行 passed」当准入代理（后者是典型「用中间结果表冒充主数据」反模式）。本单**方向与业界一致**；但**落地形态是适配而非照搬**——业界更常见的完整形态是「消费侧**全部**改走统一取数入口 + 单一权威表」，本单只提供了统一入口（`validation_reader`）**且已声明尚未接入既有消费方**（§三-注2）。**不是照搬**的理由即在于此：强行一次性切换全部消费方会超出本单「零越权」边界（§七-1/3），故取「先立口径、后逐个迁移」的分步路径 |

---

## 三、粗评发现（PM 视角，须 R11 重点核）

> 以下 3 条**不构成打回**（均不违反派单判据，且开发已如实自曝），但**必须让 R11 与后续单看见**。

**注1 · 生产库 `is_latest=1 AND passed=1` 现为 0 行，交付件/派单引用的「3 行」已过期**
- 派单 §二-F1 与交付件均引用「实库 `is_latest=1 AND passed=1` 计数 = **3**（`gtja191_171`/`alpha101_040`/`gtja191_144`）」。
- PM 亲跑实测（生产库只读 URI）：`select count(*) from factor_validation_results where is_latest=1 and passed=1` = **0**；三行 `passed=1` 现为 `is_latest=0`（id 1335/1336/1337）。
- 归因：**DS-DE-299**（索引 #688）于 2026-12-22 17:17 写生产库把三行 `is_latest` **降级**（其审计链更正写库任务，PM-1528 粗评 PASS、DS-QA-337 R11 PASS_WITH_CAVEAT）。PM 用写前快照 `data/backup_dsde299_20261222_171253.db` 对拍确认：三行在快照里 `is_latest=1`，当前库 `is_latest=0`。
- 影响：**不改变本单判据结论**——O-2 判据改为「registry 有登记行」，而 registry **仍为 1 行**（`gtja191_171@h5`），与 `is_latest` 无关；`passed` 原值未被本单改写（R3 要求，已验：`passed=1` 三行原值保持）。但**引用该数字的场合须按 0 行读**（与交付件 §七-1「F1 列数 30 → 实测 29」同类时效性偏差，PM 一并登记）。

**注2 · `validation_reader` 已建统一取数入口，但**尚未接入既有消费方**（开发已自曝，判为可接受）**
- PM 全仓实测：`grep -rn "validation_reader\|select_latest_factor_validation" src/ --include="*.py"` → 生产代码中**仅** `src/factors/cross_section.py` 一句**注释**提及；`engine.load_icir_from_validation`、`pipeline` **仍各写各的 SQL**。
- 判定：派单 A3 判据字面为「提供**单一取数入口**（函数级，供全仓消费）」→ **字面通过**；但 §一-甲② 的「统一」语义**尚未落地**。
- **PM 处置建议（须 PM 另立单，登记为观察项）**：把既有消费方逐个切至该入口（保留 AR-068 引擎排序不变）。**本单不得顺手改**（§七-1/3 零越权）。

**注3 · 生产库 `window_end IS NOT NULL` 现有 604 行、含 `b3_pointintime` 597 行，与旧口径「12 行」差异巨大**
- PM 亲跑：`select count(*) from factor_validation_results where window_end is not null` = **604**（source 分布 `b3_pointintime` 597 / `post_close` 3 / `rolling_cross_sectional` 3 / `rolling_icir` 4），最早 `window_end` = 2010-04-08。
- 影响：`tests/test_window_end_caliber.py::test_C5_prod_db_window_end_filter_runs` 失败（断言 `as_of=2026-09-01` h5 应为空，实测得 `gtja191_171`）**归因于生产库内容被其他单改写**（DE-158/DE-159/SL-DE-143 等历史回补），**非本单引入**——PM 已核：本单对 `src/selection/weight_adaptive.py` 的 `load_icir_from_validation` **零改动**（`git diff` 无该函数任何增删），该用例在基线即因 Windows 硬编码路径 `D:/文档/WorkBuddy/FusionTrader` 而失败（交付件 §七-3 已自曝，本单仅修 `ROOT` 路径常量）。
- **登记为观察项**：`test_C5` 的期望值基于旧库快照（12 行），与现库（604 行）不符；**该用例的期望值须由拥有该口径的单更新**，本单无权改（§五-7/§七-8）。

---

## 四、回归与「新增失败 = 0」判定

| 项 | PM 实测 | 交付件自述 | 一致 |
|---|---|---|---|
| passed | **586** | 586 | ✅ |
| failed | **23** | 23 | ✅ |
| skipped | **1** | 1 | ✅ |
| errors | **0** | 0 | ✅ |
| 用时 | 564.72s（末轮） | 586s | — |

- **新增失败 = 0**：PM 对 4 轮全量运行的失败清单做集合比较，**各轮之间无新增项**（23 轮稳定；唯一一次 25 轮的两条差异为 `test_sl_dev027_alpha101_academic.py::test_no_third_party_framework[...]` 的**参数化条目**，属该用例自身 flaky——PM 单跑该文件复现为 23 失败，非本单引入）。
- **23 条分布**：落在本单**未触碰**的测试文件（`test_dsde139_exit_code` 3、`test_dsde141_tier_schema` 3、`test_ds_dev008_l2` 2、`test_ds_dev012_l2_mainboard` 1、`test_factor_weight_adaptive` 2、`test_factor_weight_engine` 1、`test_realtime_intraday` 5、`test_sl_dev027_alpha101_academic` 4、`test_window_end_caliber` 1）。
- **本单顺带修复**：交付件自述修复基线 4 条失败 + 11 条 errors（`storage.py` 建表补列 + 测试 `ROOT` 路径修复）。PM 抽查属实：`test_decision_date_ar068.py::test_D1_prod_gate1_not_overridden_by_rolling`、`test_factor_weight_adaptive.py::test_07_read_only_no_sql_write_in_engine` 等在 PM 亲跑全量中**均已通过**。

---

## 五、零写库与边界核查（PM 亲验）

| 项 | 结论 | 证据 |
|---|---|---|
| 生产库零写 | **成立** | `data/fusiontrader.db` mtime **2026-12-22 14:03:29.417254011**（PM 复核时刻 18:3x 仍为此值）——交付全程未写 |
| 未改 `passed` 原值 | **成立** | id 1335/1336/1337 `passed=1` 原值保持（R3 ✅） |
| 未改历史数据 | **成立** | PM 全程只读 URI `file:data/fusiontrader.db?mode=ro` |
| 未改索引 / 台账（PM 件） | **成立** | 本单工作区对 `00-任务闭环索引.md` **零改动**；`05-台账.md` 的工作区改动来自 **QA-337 / QA-336** 两回合（他人单），**非本单** |
| 未写 `复核报告-*` / `粗评-*` | **成立** | 工作区 `虚拟团队/流转/` 下 353 相关文件仅 `交付-`/`派单-`/`patch-` 三件（粗评件由 PM 本回合写出） |
| 未碰 `SL-*` | **成立** | patch 10 文件全在 `src/` 与 `tests/` |
| 未 apply patch 入 PM 主仓 | **成立** | patch 仍以文件形态在 `虚拟团队/流转/`，未 `git apply` |

---

## 六、结论

**粗评结论：通过（可派 R11 / 可进下一步）**

**给下一轮指令**：
1. **派 R11** → 测试/质量会话，单号 **DS-QA-334**（索引 **#683**，该号已为本单预留）。
2. **R11 重点核三条**（PM §三）：
   - **A**：须**独立建空库**复验 A1（列集合 29=29 / 4=4）与 R5（registry `holding_period` 列）——**不得只跑开发自带的 `test_ds_dev_353_admission_caliber.py`**（易「测试自证」）；**独立造「静态 gate1 + N 条滚动」多行共存库**复验 A3/O-1 消费侧唯一（PM 已自造一份可参照：`/tmp/pm353a3-*` 建库脚本口径）。
   - **B**：**独立验 A5**（`_factor_library_status` 判据改按 registry）——生产库上 `pending` 的**归因**是 caveat 前置（`factor_pool_scale.caveat` 含 `not calibrated`），**不是**判据错误；R11 须独立复现此归因，勿误判为缺陷。
   - **C**：**A7 反查**——`grep -rn "UNIQUE" src/ --include="*.py"` 须仍为 **0 命中**（不得新增表内每因子唯一约束，AR-068 §二 Q2 已裁定多行共存合法）。
3. **R11 须核 PM §三-注1 的数字时效性**：`is_latest=1 AND passed=1` 现为 **0 行**（DS-DE-299 17:17 降级所致），交付件/派单引用的「3 行」已过期；核 A6 时按现值读，并确认**本单未改 `passed` 原值**。
4. **R11 须独立复核 §三-注3**：`test_C5` 失败归因于生产库内容被其他单改写（现 604 行 vs 旧 12 行），**非本单引入**——请独立确认本单对 `load_icir_from_validation` 零改动。
5. **PM 后续单观察项**（非本单范围，另立单）：`validation_reader` 接入既有消费方（§三-注2）；`test_C5` 期望值随生产库口径更新（§三-注3）。

---

*PM · 2026-12-22 · PM-1533 · DS-DEV-353 粗评 PASS（受理检查 PM-1533 通过；本件为 **PM 自查，非独立复核**，不构成 gate 判定）*
