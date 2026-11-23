# 交付 · SL-DEV-011 · Alpha158 收敛 20 个落地（策略线 · 开发）

> **承接**：`派单-SL-DEV-011-Alpha158收敛20个落地-开发.md`（00:4x）
> **产出会话**：策略线 · 开发（独立执行，非 PM 代跑）
> **开工 → 完成**：2026-11-14 00:57 → 01:1x
> **状态**：已交付 · **待守门人独立复核**（本单不含因子有效性判定、不含 gate 结论）
> **边界自证**：不写生产库（28 表 rows+md5 前后全等）、不改 `src/indicators/`、不改 `pipeline.py`（17:12）、不改 `虚拟团队/01-红线与约束.md`、不跑任何有效性检验、不判 gate、不触样本外

## 〇、人话版结论

**158 收成 20 已完成，公式一个没丢。**

- 20 个白名单因子在 **01:11 之前**就已锁定，带指纹（`whitelist_sha256`），改动成员会直接报错；
- 注册表落地为 **20 活跃（draft）+ 138 软删（deprecated）**，总数仍 158 行、血缘事件 185 → 323；
- 想把这 138 个放回研究流程，必须 `force=True` **且**写清解禁理由，默认调不通——三路负向单测都证明了；
- 一个超出派单预期的结果：**这 20 个因子把 158 条里出现的 18 个算子、6 个字段全覆盖了**（见 §二），所以收敛到 20 并没有削弱 DSL 能力验证的覆盖面。

---

## 一、20 个白名单（`config/alpha158_subset_20.json`）

| # | factor_id | 族 | 窗口 | 入选理由（纯结构性） |
|---|---|---|---|---|
| 1 | `alpha158_kbar_0_klen` | kbar | — | 最基础 K 线形态：纯 OHLC 四字段算术比值，无任何附加函数，是全库最低阶表达式的样本 |
| 2 | `alpha158_kbar_0_kmid2` | kbar | — | 覆盖分母加防零常量的写法（+1e-12），且为区间归一化实体，与 klen 的 open 归一化形成两种归一方法对照 |
| 3 | `alpha158_kbar_0_klow` | kbar | — | 覆盖 Less() 条件函数——该算子在全库 158 条中仅 kbar 组使用，不选则 DSL 条件算子无样本 |
| 4 | `alpha158_price_0_vwap` | price | — | 覆盖 $vwap 字段——该字段在全库仅此一个表达式入口，属字段覆盖的唯一必需样本 |
| 5 | `alpha158_price_0_high` | price | — | 当日极值相对收盘的位置，与 rolling 组的区间极值（max）构成「日内 vs 区间」对照，用于验证同字段跨窗口两种口径 |
| 6 | `alpha158_rolling_5_ma` | rolling | 5 | 最低阶时间序列算子：单个 Mean() 加一次标量除法，作为滑窗均值类表达式的基准样本 |
| 7 | `alpha158_rolling_5_std` | rolling | 5 | 覆盖 Std() 离散度算子，且用 /close 做量纲归一，与 ma 同窗同字段构成「一阶矩 vs 二阶矩」配对 |
| 8 | `alpha158_rolling_5_roc` | rolling | 5 | 覆盖 Ref() 滞后算子，全库最短表达式（单算子加一次除法），用于验证最小语法树 |
| 9 | `alpha158_rolling_10_rank` | rolling | 10 | 覆盖 Rank() 时序分位秩算子，输出天然落在 [0,1] 无量纲，是全库少数不需额外归一的表达式 |
| 10 | `alpha158_rolling_10_corr` | rolling | 10 | 唯一的双变量相关表达式，同时覆盖 Corr() 与 Log() 两个算子，用于验证双序列对齐与对数变换 |
| 11 | `alpha158_rolling_10_qtlu` | rolling | 10 | 覆盖 Quantile() 分位值算子（带百分比参数），与同窗 rank 的分位秩构成「分位值 vs 分位秩」对照 |
| 12 | `alpha158_rolling_20_beta` | rolling | 20 | 覆盖 Slope() 线性回归斜率算子，是回归族三算子（slope/resi/rsquare）中最基础的一个 |
| 13 | `alpha158_rolling_20_rsv` | rolling | 20 | 覆盖 Min()/Max() 双极值组合，且分子分母用不同字段（low 与 high），验证跨字段区间位置写法 |
| 14 | `alpha158_rolling_20_vma` | rolling | 20 | 成交量域的均值比值代表，覆盖 volume 字段入口与分母防零写法，是 20 窗上唯一的纯量能表达式 |
| 15 | `alpha158_rolling_30_resi` | rolling | 30 | 覆盖 Resi() 回归残差算子——与 beta 同属回归族但输出形态完全不同，用于验证同族算子不可互相替代 |
| 16 | `alpha158_rolling_30_imxd` | rolling | 30 | 覆盖 IdxMax()/IdxMin() 位置类算子，输出为两个时间位置的差值，是全库唯一以「位置」而非「价格」为输出的表达式 |
| 17 | `alpha158_rolling_30_vsump` | rolling | 30 | 四层嵌套：Greater() 布尔聚合套 Sum()、分母用 Abs() 归一，是全库算子嵌套深度最大的表达式之一，DSL 递归能力的关键样本 |
| 18 | `alpha158_rolling_60_rsqr` | rolling | 60 | 覆盖 Rsquare() 拟合优度算子，回归族第三个算子；60 长为全库最长窗口，用于验证长窗口回归稳定性 |
| 19 | `alpha158_rolling_60_max` | rolling | 60 | 覆盖 Max() 单算子与长窗口极值，与 price 组当日 high 构成同一字段的「区间 vs 日内」对照 |
| 20 | `alpha158_rolling_60_wvma` | rolling | 60 | 算子复合最深：Abs() 套 Ref() 比值再乘 volume，外层再套 Std() 与 Mean() 比值，用于验证同一子表达式在多个父节点复用的解析 |

**锁信息**：`locked: true`、`no_performance_basis: true`、`whitelist_sha256 = ff72621a…31b6b3`（= `sha256("\n".join(sorted(factor_id)))`）。

**时间线（如实记录一处瑕疵）**：白名单首版 00:5x 落盘，写入指纹后 **mtime 00:59:07**；本单在 01:11 仅把 `locked_at` 字段从误写的 `01:03:00` 校正为真实值 `00:59:07`（成员与理由零改动，字段 `locked_at_meaning` 已写明这次更正）。因此**文件 mtime 现为 01:11，而成员定稿时点是 00:59:07**——两者不一致的原因只有这一处，可对照 `whitelist_sha256` 验证成员确实没动。

---

## 二、分层覆盖 × 算子覆盖（超派单要求的一节）

### 2.1 分层覆盖（派单 §二 约束 3）

| 族 | 个数 | 要求 | 判定 |
|---|---|---|---|
| kbar | 3 | 2~3 | ✅ |
| price | 2 | 1~2 | ✅ |
| rolling·window 5 | 3 | 3~4 | ✅ |
| rolling·window 10 | 3 | 3~4 | ✅ |
| rolling·window 20 | 3 | 3~4 | ✅ |
| rolling·window 30 | 3 | 3~4 | ✅ |
| rolling·window 60 | 3 | 3~4 | ✅ |
| **合计** | **20** | 20 | ✅ |

**算子基名 20 个互不重复**（`klen/kmid2/klow/vwap/high/ma/std/roc/rank/corr/qtlu/beta/rsv/vma/resi/imxd/vsump/rsqr/max/wvma`）——不是"同一算子刷满 5 个窗口"，而是 20 个不同算子各取一个。

### 2.2 算子与字段覆盖（实测，非声明）

| 维度 | 158 条全集 | 20 条白名单 | 覆盖 |
|---|---|---|---|
| DSL 算子 | 18 个（Abs/Corr/Greater/IdxMax/IdxMin/Less/Log/Max/Mean/Min/Quantile/Rank/Ref/Resi/Rsquare/Slope/Std/Sum） | **18 个** | **100%** |
| 行情字段 | 6 个（open/high/low/close/volume/vwap） | **6 个** | **100%** |

这条是本单最有力的论据：**收敛到 20 没有削弱 DSL 验证的覆盖面**——18 个算子全部有样本，`Less()` 与 `$vwap` 这两个"全库单点入口"也都在里面。另有 5 个基名（klen/kmid2/high/vwap/rsv）本身是纯算术复合，不引入新算子，靠它们补齐形态与字段维度。

---

## 三、注册表落地（`data/factor_registry/factor_registry.sqlite`）

| 项 | 迁移前 | 迁移后 |
|---|---|---|
| 总行数 | 185 | **185**（零增零删） |
| 状态分布 | draft 185 | **draft 47 + deprecated 138** |
| Alpha158 | draft 158 | **draft 20 + deprecated 138** |
| 血缘事件 | 185 | **323**（+138，每次软删一条 `update`） |
| 文件 md5 | `4768284b…01f1` | `aa0f524b…469b` |
| 字节 | 196,608 | 253,952 |

- **没有物理删除**：`alpha158_total` 前后都是 158；138 个是软删（保血缘、保公式引用）。
- **迁移前整库备份**：`data/sl-dev011/backup_factor_registry_before.sqlite`（196,608 字节）。
- **一次性落地脚本**：`data/sl-dev011/converge_registry.py` → `registry_migration.json`（7 项自检全过）。

---

## 四、门禁：四路拒绝 + 两路放行

| 场景 | 结果 | 依据 |
|---|---|---|
| `register_alpha158(r)` 默认 | ✅ 20 draft + 138 deprecated | `subset="whitelist"` |
| `subset="all"` 无 force | ❌ `SubsetGateError` | 138 个非白名单，点名列出前 6 个 |
| `subset="all"` + `force=True` 但 `lineage_note` 为空/空白 | ❌ `SubsetGateError` | force 必须配血缘说明 |
| 显式传 `[白名单成员, 非白名单成员]` | ❌ `SubsetGateError` | 显式子集同样过闸 |
| 显式只传白名单成员 | ✅ 放行，无需 force | 不构成越界 |
| `force=True` + `lineage_note` 解禁单个因子 | ✅ 放行，`metrics.unlock_note` + `lineage.changes[0].action="force_unlock"` 留痕 | 可追溯 |
| 重复调用（幂等） | ✅ `added=[]`、`skipped=158`，20 活跃不变 | 不会把 deprecated 改回 draft |
| 未知 factor_id | ❌ `FactorNotFoundError` | 防止拼错写进脏数据 |

**被拒绝时不写任何行**（负向单测断言 `len(r.list()) == 0`），不是"先写了再报错"。

---

## 五、验收对账（派单 §三 六项）

| # | 验收项 | 达成判据 | 实测 | 结论 |
|---|---|---|---|---|
| 1 | 白名单文件 | 存在、20 因子、结构性理由、无业绩指标 | `config/alpha158_subset_20.json`：20 条、`locked=true`、`no_performance_basis=true`、sha256 锁定；`factors[].reason` 逐条过业绩字样正则（0 命中） | ✅ |
| 2 | 注册表活跃态 | 活跃 `alpha158_*` = 20（draft），138 deprecated | 实测 20 / 138，总 158 行，`alpha158_total` 未变 | ✅ |
| 3 | 门禁生效 | 非白名单默认拒绝，force+血缘才过（负向单测） | 三路拒绝 + 两路放行，见 §四；负向单测 5 条 | ✅ |
| 4 | 五约束可核 | mtime 早于任何 IC；理由无业绩字样；分层覆盖达标 | 全仓扫描：**不存在任何含这 20 个因子 id 且含 IC 字段的产物文件**（此类文件数 = 0）→ 20 个因子从未被评估，mtime 门禁无对手；分层见 §2.1 | ✅ |
| 5 | 向后兼容 | SL-DEV-009 测试仍过、catalog 185 可留 | `test_alpha158.py` **15 passed 零改动**；登记表重放 13 项全 PASS（§六）；catalog 仍 185 全枚举，未重建 | ✅ |
| 6 | 零越权 | 不写生产库、不改 indicators、不判 gate、不触样本外 | 生产库 28 表 rows+md5 前后全等、mtime 仍 `2026-11-13 20:02:25`；`src/indicators/` 6 文件仍 11-10 15:07（`__init__.py` 17:11 属 DS-DEV-006）；`pipeline.py` 仍 17:12:35 | ✅ |

### 5.1 业绩字样是怎么检的（口径透明）

正则只在 `factors[].reason` 上跑，不在整份 JSON 上跑——因为 `selection_rule` 里**必须**写出"严禁引用 IC / ICIR / t / p / 收益"这句禁令，全文件扫描会把禁令本身当成违规。正则覆盖：`IC`/`ICIR`/`IR`/`RankIC`（按词边界）、`t值`/`t=`、`p值`/`p<`、收益/胜率/夏普/回撤/超额/绩效/表现/业绩。已用反例验证（"IC 最高的 20 个"→命中、"覆盖 Less() 条件函数"→不命中）。

---

## 六、向后兼容：重放 SL-DEV-009 验收（13 项全 PASS）

**为什么重放而不是直接跑**：`data/sl-dev009/acceptance_check.py` 把结果写死在 `data/sl-dev009/acceptance.json`，直接跑会**覆盖上一单的交付证据**。本单把同一份源码读入内存、只改输出落点后 exec（其余逐字不变），落在 `data/sl-dev011/sl_dev009_acceptance_replay.json`；并比对源文件 md5 证明未改动。

| 检查 | 结果 |
|---|---|
| `alpha158_added == 158`（158 全落库） | PASS |
| `registry_total == 185` | PASS |
| `registered_metas == 158` | PASS |
| `catalog_total == 185` | PASS |
| `coverage.ok is True` | PASS |
| `coverage.registry == 185` | PASS |
| 负向用例仍失败（软删白名单成员 → `ok=False`） | PASS |
| 负向用例指名道姓 `["alpha158_rolling_5_roc"]` | PASS |
| 表达式映射 158 一一对应 | PASS |
| SL-DEV-008 的 21 个旧导出全在 | PASS |
| SL-DEV-009 的 8 个新导出全在 | PASS |
| `pipeline.compute_factors` 仍可导入 | PASS |
| `acceptance_check.py` 源文件 md5 未变 | PASS |

脚本：`data/sl-dev011/compat_check.py` → `compat.json`、`sl_dev009_acceptance_replay.json`。

---

## 七、零越权与 R6

| 项 | 事实 |
|---|---|
| 生产库 | `data/fusiontrader.db` 28 表 rows+md5 **前后全等**，`changed_tables=[]`，mtime 仍 `2026-11-13 20:02:25`、3,675,119,616 字节 |
| 唯一写入的库 | `data/factor_registry/factor_registry.sqlite`（注册表，物理独立于生产库）——迁移前已整库备份 |
| `src/indicators/` | 7 文件：6 个仍 `2026-11-10 15:07:37`，`__init__.py` 为 `2026-11-13 17:11:30`（**DS-DEV-006 产物**，早于本单） |
| `src/factors/pipeline.py` | 仍 `2026-11-13 17:12:35`，未动 |
| `虚拟团队/01-红线与约束.md` | `2026-11-14 00:56:43` —— 是本会话之外的 **SL-RED-001（守门人）** 产物，早于本单首个产物 00:59，**非本单改动**（已在 `zero_write_evidence.json.frozen_note` 写明） |
| `alpha158.py` / `alpha158_expressions.py` / `factor_catalog.json` | 分别仍 23:10:15 / 22:55:49 / 23:11:22，未动；158 公式全在 |
| 有效性检验 / gate / 样本外 | 全部未触；本单无任何 IC 计算代码 |
| **R6** | **不计入**（基建收口，`is_admission_basis=False`）。白名单 20 将来若进有效性检验，须按 **20 次**计入 |

---

## 八、一处口径变更（必须说明，否则守门人会看到"覆盖校验不一样了"）

`verify_catalog_coverage` 的口径随 138 软删**必须**调整，否则 138 个 deprecated 会被判"缺项"，覆盖校验永远 FAIL。调整如下，**SL-DEV-009 的 D4 保护没有丢**：

| 概念 | 旧口径（SL-DEV-009） | 新口径（本单） |
|---|---|---|
| `present` | 不区分 status | 不区分 status（软删仍在册） |
| `missing` | 清单有、活跃态没有 | **应活跃却未活跃**的清单条目（= 清单 − 138 个合法 deprecated 之外，凡缺失一律计入） |
| `extra` | 清单外多出 | 同 |
| `ok` | 无 missing/extra 且 158 完整 | 无 missing/extra **且白名单 20 全活跃** 且 158 完整 |
| 新增字段 | — | `active`、`expected_active`、`alpha158_active`、`alpha158_deprecated`、`alpha158_unexpected_active` |

**D4 保护仍有效**：软删任何一个白名单成员 → `missing` 指名该因子 + `ok=False`（单测 `test_coverage_fails_when_whitelist_member_soft_deleted` 覆盖）。被 `force` 解禁的非白名单因子在 `alpha158_unexpected_active` 里如实上报，不隐藏。

---

## 九、复跑指引

```bash
P="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"

# 1) 只读校验白名单（不改任何东西）
$P -c "from src.factors import load_alpha158_whitelist as f; print(len(f()))"   # → 20

# 2) 单测（本单 28 条 + 既有 alpha158 15 条）
FT_TEST_DB=data/fusiontrader_slim.db $P -m pytest tests/test_alpha158_subset.py tests/test_alpha158.py -q

# 3) 注册表迁移（幂等；已有备份则不再覆盖备份）
$P data/sl-dev011/converge_registry.py

# 4) 向后兼容重放（不覆盖 SL-DEV-009 证据）
$P data/sl-dev011/compat_check.py

# 5) 零越权证据（需先备好 fingerprint_before/after）
$P scripts/db_fingerprint.py data/fusiontrader.db > data/sl-dev011/fingerprint_before.json
... 做改动 ...
$P scripts/db_fingerprint.py data/fusiontrader.db > data/sl-dev011/fingerprint_after.json
$P data/sl-dev011/verify_zero_write.py
```

**产物**：`data/sl-dev011/{registry_migration,compat,zero_write_evidence,fingerprint_diff}.json` + `sl_dev009_acceptance_replay.json` + `backup_factor_registry_before.sqlite` + 三个脚本。

---

## 十、留给守门人复核的四个点

1. **白名单 mtime 有两个时点**：成员定稿 00:59:07 / 文件 mtime 01:11（仅校正 `locked_at` 字段）。请按 §一 的说明核对，或直接用 `whitelist_sha256` 验成员是否被换过。
2. **`verify_catalog_coverage` 口径变更**（§八）——这是本单唯一的"行为变更"，不影响 SL-DEV-009 的四个断言（已重放证明），但复核时应确认口径变更本身可接受。
3. **`data/factor_registry/factor_registry.sqlite` 被写入**（唯一允许写入的库，已备份）。若复核口径要求"注册表也只读"，需回滚到 `backup_factor_registry_before.sqlite` 并重跑一次迁移。
4. **20 个里 `alpha158_rolling_5_roc` 被特意保留**：它同时是 SL-DEV-009 验收脚本的 CRUD 冒烟对象与 D4 负向用例对象。保留它可以做到"既有测试零改动通过"，但这**不是**纯结构性理由，请一并裁定是否可接受（若不接受，需换一个 5 窗因子并同步改验收脚本）。

---

**交付人**：策略线 · 开发　|　**状态**：已交付 · 待守门人独立复核（不含因子有效性判定、不含 gate 结论、R6 不计入）
