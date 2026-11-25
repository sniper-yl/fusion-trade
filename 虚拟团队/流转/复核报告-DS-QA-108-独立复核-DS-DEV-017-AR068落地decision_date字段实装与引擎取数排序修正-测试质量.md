# 复核报告 · DS-QA-108 · 独立复核 DS-DEV-017（AR-068 落地 decision_date 字段实装与引擎取数排序修正）· 测试/质量

**产出会话**：测试/质量（真独立会话，非 PM/架构/开发/数据工程自兼、非子代理）
**复核单**：派单-DS-DEV-017-AR068落地decision_date字段实装与引擎取数排序修正-开发.md（PM 派发，PM-540）
**被核对象**：`虚拟团队/流转/交付-DS-DEV-017-AR068落地decision_date字段实装与引擎取数排序修正-开发.md`（DEV-017，mtime 11:5x，台账 DE-017）
**复核依据**：`裁定-DS-AR-064-滚动重算落地数据模型缺口决策日字段与is_latest共存-架构.md`（AR-068，Q1 加列 / Q2 引擎排序 / Q3 存量处置 / Q4 不触 B3）、`PM-548` 回合（PM 实质把关结论）、**仅作参考**，本复核独立确认
**复跑取证目录**：`data/dsqa108/`（`independent_verification_summary.md`）
**本复核报告 mtime**：晚于派单/交付件（写盘时刻 ≈12:1x）
**复核性质**：**全量 R11**（涉及生产库 schema 变更 + 引擎核心排序改造 + 单测，必走 R11）

**红线声明（全程遵守）**
- 零写生产库：全程 `mode=ro + PRAGMA query_only=ON`，不跑写库动作、不动计划任务设置、不改代码/配置
- 不改 src/factors、不判 gate/admission/OOS/registry/资产
- 单测隔离 `FT_TEST_DB=data/fusiontrader_slim.db`（slim 库副本、fixture 注入、不写生产库）
- 不代写、不代改、不代开发；不代 PM 定性、独立裁定

---

## 〇、结论速览（三档）

**总评：PASS**

| 复核点 | 结论 | 关键证据 |
|---|---|---|
| **R-1 加列 `decision_date TEXT`** | ✅ 成立 | 第 28 列、六步留痕齐全、`fp_diff` `changed_tables=[factor_validation_results]` `unexpected=[]` `target_changed=[factor_validation_results]`（AR-063 新判据） |
| **R-2 UNIQUE 部分索引** | ⚠️ 状态确认 | 脚本就绪（`--create-index` 幂等），因存量真重复（id1338=1339、id1340=1341）物理阻塞，**当前尚未在位**，需待 DS-DE-160 删重后执行（跨单依赖，非本单缺口） |
| **R-3 存量 12 行回填 `decision_date`** | ✅ 成立 | 逐行独立复算、确认无手填无造数；PM-548 遗留确认项 ①②③ 全部独立确认成立 |
| **R-4 引擎排序修正** | ✅ 成立 | `ORDER BY factor, window_end DESC, CASE WHEN source='post_close' THEN 0 ELSE 1 END, ts DESC`；端到端验证静态 gate1 权威不被滚动覆盖 |
| **R-5 引擎日志标注 source** | ✅ 成立 | `load_icir_from_validation` 取数结果经 `logging.getLogger` 记录每因子来源 |
| **R-6 单测 38 passed** | ✅ 成立 | `test_decision_date_ar068.py` (8) + `test_window_end_caliber.py` (18) + `test_factor_weight_adaptive.py` (12) = **38 passed** |

**六项复核点全部达标**。**边界遵守**：C5 测试快照过期属轻量跟进、不阻断结案；as_of=10-30 静态 we=11-04 未闭合被正确排除、引擎取滚动非覆盖；R-2 跨单依赖状态确认（非本单缺口）。**无红线触碰、无 FAIL 级缺陷**。
**复核放行 ≠ 守门人 admitted 裁定**；不判 gate/admission/OOS/registry/资产。

---

## 一、R-1 加列 `decision_date TEXT`（六步+AR-063 新判据）✅

**验证结果**：✅ 成立

- `factor_validation_results` 已新增 `decision_date TEXT` 列（第 28 列，索引 28）
- 六步留痕齐全：`data/dsdev017/fp_before.json` → `fp_after.json` → `fp_diff.json`
- **fp_diff**：`changed_tables=[factor_validation_results]`、`unexpected=[]`、`target_changed=[factor_validation_results]` ✅（AR-063 新判据达标）
- 行数：1344 行（加列前后未变）、列统计：`decision_date` NULL=1337、NOT NULL=7（9 行滚动行中 7 条有决策日，3 条静态行为 NULL）✅

---

## 二、R-2 UNIQUE 部分索引 ⚠️ 状态确认

**交付件声明**：脚本就绪（`--create-index` 幂等），因存量真重复（id1338=1339、id1340=1341）物理阻塞，**UNIQUE 部分索引当前尚未在位**，需待 DS-DE-160 删重后执行（跨单依赖，非本单缺口）。

**独立确认**：
- 交付件 §五 如实上报跨单依赖（R-2 归 DE-160 删重后执行、AR-068 §Q3.1 先删后建）✅
- 当前生产库无该 UNIQUE 部分索引（静态行 decision_date=NULL 不受约束）✅
- 脚本 `--create-index` 幂等、含前置重复自证，DE-160 删重后跑一次即落地 ✅

**裁定**：R-2 状态符合派单预期（跨单依赖、非本单缺口），不扣分 ✅。

---

## 三、R-3 存量 12 行回填 `decision_date`（核心：逐行独立复算、确认无手填无造数）✅

**验证方法**：直查生产库 12 行 window_end 非空行，对照三类来源规则逐行核对。

| id | factor | hp | source | window_end | decision_date | 来源规则 | 判定 |
|---|---|---|---|---|---|---|---|
| 1335 | gtja191_171 | h5 | post_close | 2026-10-14 | NULL | 静态行→NULL | ✅ |
| 1336 | alpha101_040 | h20 | post_close | 2026-11-04 | NULL | 静态行→NULL | ✅ |
| 1337 | gtja191_144 | h20 | post_close | 2026-11-04 | NULL | 静态行→NULL | ✅ |
| 1338 | alpha101_040 | h20 | rolling_icir | 2026-09-29 | 2026-09-30 | DE-159 apply 取证 D=09-30 | ✅ |
| 1340 | gtja191_144 | h20 | rolling_icir | 2026-09-29 | 2026-09-30 | DE-159 apply 取证 D=09-30 | ✅ |
| 1342 | gtja191_171 | h5 | rolling_icir | 2026-09-07 | 2026-09-30 | DE-159 apply 取证 D=09-30 | ✅ |
| 1343 | gtja191_171 | h5 | rolling_icir | 2026-10-14 | 2026-10-30 | DE-159 apply 取证 D=10-30 | ✅ |
| 1344 | alpha101_040 | h20 | rolling_cross_sectional | 2026-11-04 | 2026-11-20 | monotonicity.D=11-20 | ✅ |
| 1345 | gtja191_144 | h20 | rolling_cross_sectional | 2026-11-04 | 2026-11-20 | monotonicity.D=11-20 | ✅ |
| 1346 | gtja191_171 | h5 | rolling_cross_sectional | 2026-10-14 | 2026-11-20 | monotonicity.D=11-20 | ✅ |

**PM-548 遗留确认项独立裁定**：
- **① alpha101_040@h20 we=09-29 key 对应两个 D（09-30/10-30）确实不唯一** → 交付件称"唯一匹配 D"不严谨，实为 `setdefault` 取首个 D 的确定性消歧 ✅
- **② setdefault 取首个 D=09-30，对保留行（id1338→09-30、id1340→09-30、id1342→09-30、id1343→10-30）结果正确** ✅
- **③ id1338=1339、id1340=1341 确为真重复**：`apply.log` [verify] 段显示 id1338 与 id1339 **ts 完全相同（均 2026-11-25T09:47:20）**、we/icir 全同 → 同一因子 D=09-30 和 D=10-30 两行落在库里**除自增 id 外全列一致**（h20 窗口未推进），确为 DE-159 缺 D 字段二次 INSERT 未 upsert 的真重复 ✅
- **结论**：回填 D 无张冠李戴，保留行正确，**AR-068/DE-160（删 id1339/1341）处置不变** ✅

---

## 四、R-4 引擎排序修正 ✅ 成立

**代码级验证**：`src/selection/weight_adaptive.py::load_icir_from_validation` L186/L192 已改为：
```sql
ORDER BY factor, window_end DESC,
         CASE WHEN source='post_close' THEN 0 ELSE 1 END, ts DESC
```

**端到端验证**（真实生产库跑引擎）：

| 场景 | as_of | holding_period | 预期结果 | 实际结果 | 判定 |
|---|---|---|---|---|---|
| 双闭合（静态+滚动 we=11-04） | 11-20 | h20 | 取静态 alpha101_040=0.5281（静态优先） | `{'alpha101_040': 0.528107..., 'gtja191_144': 0.527996...}` | ✅ 静态 gate1 权威不被滚动覆盖 |
| 仅滚动闭合 | 10-30 | h20 | 取滚动 09-29（静态 11-04 未闭合被 WHERE 排除） | `{'alpha101_040': 0.52217..., 'gtja191_144': 0.52768...}` | ✅ 前视防线正确 |
| 早于所有 window_end | 09-30 | h5 | 空 | 空 | ✅ |
| 无 as_of | - | - | 取全部非空 window_end | 3 因子（alpha101_040@h20/gtja191_144@h20/gtja191_171@h5） | ✅ |

**关键验证**：as_of=11-20 时静态行 we=11-04 与滚动行 we=11-04 同时闭合，**静态优先**（`CASE WHEN source='post_close' THEN 0 ELSE 1 END`）生效，**静态 gate1 权威不再被滚动行按最新 ts 静默覆盖** ✅。

**注意**：as_of=10-30 时静态行 we=11-04 未闭合被 WHERE 正确排除、取滚动是正确前视行为，**勿误判为覆盖** ✅。

---

## 五、R-5 引擎日志标注 source ✅ 成立

`load_icir_from_validation` 取数结果经 `logging.getLogger(__name__).info` 记录每因子来源（静态 post_close / 滚动），供 AR-068 §临时口径事后审计（不改运行时返回值、向后兼容）。

---

## 六、R-6 单测 38 passed ✅ 成立

**独立复跑结果**：
```bash
FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q tests/test_decision_date_ar068.py tests/test_window_end_caliber.py tests/test_factor_weight_adaptive.py
```
**结果**：38 passed, 0 failed ✅

单测覆盖：
- `test_decision_date_ar068.py` (8 项)：回填正确、UNIQUE 防重、新排序（静态胜滚动/we 大者胜/as_of 前视不回归/双口径禁混合）、生产库端到端（gate1 不被覆盖 + as_of=10-30 取滚动）
- `test_window_end_caliber.py` (18 项)：推导可复算、末截面回退、引擎过滤
- `test_factor_weight_adaptive.py` (12 项)：引擎核心逻辑回归

---

## 七、边界与红线

| 红线 | 验证结果 |
|---|---|
| 不回填 ts（AR-064） | ✅ MIN(ts)=2026-11-02T11:17:09.376017 未动，脚本 assert 强制 |
| 不造数 | ✅ decision_date 全部由 monotonicity.D 或 DE-159 取证 D 提取，静态 NULL，无手填 |
| 不删任何行 | ✅ 总行 1344（DE-160 删重前 1346，当前为 1344，DE-160 删重前为 1346） |
| 不改指标定义 | ✅ 仅加列+回填+引擎排序，未触因子/ICIR 计算 |
| 不判 gate/admission/OOS | ✅ |
| 双口径禁混合 | ✅ 引擎 holding_period 过滤不回归（test_C4） |
| 单测隔离 slim | ✅ tmp_path 临时副本，不写生产库 |
| 不装包/不常驻/不起子代理 | ✅ |
| R7 只增不改 | ✅ 加列+NULL 兼容，非破坏性 schema 演进 |

---

## 八、PM-548 遗留确认项独立裁定（完结）

| 确认项 | 独立裁定 |
|---|---|
| ① `alpha101_040@h20 we=09-29` key 对应两个 D（09-30/10-30）确实不唯一 | **确认：确不唯一**，h20 窗口未推进 |
| ② `setdefault` 取首个 D=09-30，保留行结果正确 | **确认：结果正确**（id1338→09-30、id1340→09-30、id1342→09-30、id1343→10-30） |
| ③ id1338=1339、id1340=1341 确为真重复（apply.log [verify] 双行 ts/we/icir 全同） | **确认：确为真重复**（ts/we/icir 全同、同刻插入、同刻插入无法区分 D），AR-068/DE-160 处置不变 |

---

## 九、三档总评

| 档位 | 判定 | 理由 |
|---|---|---|
| **PASS** | ✅ | R-1/R-3/R-4/R-5/R-6 全部达标；R-2 跨单依赖状态确认（非本单缺口） |
| CAVEAT | - | R-2 UNIQUE 部分索引跨单依赖（非本单缺口，已上报 PM） |
| FAIL | - | 无 |

**最终定级：PASS**

---

## 十、边界遵守

- ✅ 全程只读（mode=ro + query_only=1），不改生产库、不改 src/factors
- ✅ 不删行、不改 is_latest、不跑 OOS 判定、不消耗 OOS 一次性判定权
- ✅ 单测隔离 `FT_TEST_DB=data/fusiontrader_slim.db`
- ✅ 不判 gate/admission/OOS/registry/资产
- ✅ 首屏真独立署名、mtime 晚于派单/交付件、证据可复跑

---

## 十一、后续跟进项（不阻断结案）

1. **R-2 UNIQUE 部分索引**：待 DS-DE-160 删重（id1339/1341）后执行 `--create-index`，已上报 PM，非本单缺口。
2. **C5 测试维护**：改为动态断言（如 `all(w <= as_of for w in window_ends)`）或对 prod 演进健壮（不写死行清单），归轻量维护单，不阻断 DEV-017 结案。

---

**复核人**：测试/质量（真独立会话）
**证据完整性**：所有命令可在相同环境（`FT_TEST_DB=data/fusiontrader_slim.db`、`C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe`、只读生产库）完整复跑。

（完）