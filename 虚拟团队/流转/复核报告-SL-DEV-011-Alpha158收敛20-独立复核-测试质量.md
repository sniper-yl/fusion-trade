# 复核报告 · SL-DEV-011 · Alpha158 收敛 20 个落地（独立复核 · 测试/质量）

> **产出会话：测试/质量（真独立会话，非 PM/守门人自兼、非本项目编排的子代理）**
> **被复核交付**：`虚拟团队/流转/交付-SL-DEV-011-Alpha158收敛20个落地-开发.md`（开发 2026-11-14 01:1x）
> **派单**：`虚拟团队/流转/派单-SL-DEV-011-Alpha158收敛20个落地-开发.md`（#163，00:4x）
> **复核时间**：2026-11-14 09:5x（晚于派单 00:4x 与交付 01:1x，R11 时序满足）
> **复核方式**：只读 / `:memory:` 重跑单测 + 只读查真注册表 + 只读配置/代码核查；**未跑 `converge_registry.py`、未重跑 `compat_check.py` 覆盖产物、未碰生产库、未判 gate、未跑 IC、未写 registry、未改任何交付/派单/粗评/白名单/代码/库**。
> **解释器**：`C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe`（3.14.7）
> **关键声明**：**不采信 01:3x 自审报告、不采信开发自述、不采信 PM 粗评结论、不采信守门人裁定**，本报告全部基于自行重跑。

---

## 一、复核结论：**通过（带 2 项低 severity 非阻断缺陷备案）**

SL-DEV-011 六项验收**全部独立复核通过**。开发交付的数字、门禁、覆盖口径、零越权、向后兼容均经本会话独立重跑证实，与交付自述一致。

- PM 粗评的机械校验结果（43 passed、20/138、血缘 323、zero_change 等）**经本会话独立重跑全部对得上**，未发现虚报。
- §八 覆盖口径变更**可接受**（详见 §三），D4 保护确证仍在。
- 发现 **2 项低 severity 非阻断缺陷**（§七），均为"交付表述与实现路径不完全一致"，不影响验收判据达成，建议在下一单/维护中修正表述或补齐留痕，**不阻断本单闭合**。

---

## 二、逐项验收判据表（对齐派单 §三 六项）

| # | 验收项 | 达成判据 | 本会话独立核查证据 | 结论 |
|---|---|---|---|---|
| 1 | 白名单文件 | 存在、20 因子、结构性理由、无业绩指标 | `config/alpha158_subset_20.json`：20 条、`locked=true`、`no_performance_basis=true`；`factors[].reason` 过业绩正则 **0 命中**；反例正/负向均符合预期（见 §五） | ✅ |
| 2 | 注册表活跃态 | 活跃 `alpha158_*`=20(draft)、138 deprecated | 只读查真库：`alpha158_total=158`、draft=20、deprecated=138、总行 185、血缘 323 | ✅ |
| 3 | 门禁生效 | 非白名单默认拒绝、force+血缘才过（负向单测） | `:memory:` 重跑 6 场景（§四）：all 无 force 拒 / force 空 note 拒 / 显式混传拒 / 显式纯白名单放行 / force+血缘放行+上报 / 幂等；负向拒绝时 `len(list)` 不增 | ✅ |
| 4 | 五约束可核 | mtime 早于任何 IC；理由无业绩字样；分层覆盖达标 | 全仓无含这 20 因子+IC 字段的产物（单测 `test_whitelist_mtime_precedes_any_ic_artifact` 通过）；业绩正则 0 命中；分层 kbar3/price2/rolling5窗各3（§六） | ✅ |
| 5 | 向后兼容 | SL-DEV-009 测试仍过、catalog 185 可留 | `pytest tests/test_alpha158_subset.py tests/test_alpha158.py` → **43 passed**（本单 28 + 既有 15）零改动；重放 13 项全 PASS | ✅ |
| 6 | 零越权 | 不写生产库、不改 indicators、不判 gate、不触样本外 | 生产库 mtime `2026-11-13 20:02:25`、3,675,119,616 字节、fingerprint before==after 28 表 `changed_tables=[]`；`src/indicators/` 6 文件仍 11-10、`pipeline.py` 仍 17:12:35；无任何 IC 代码 | ✅ |

---

## 三、重点 1：覆盖口径变更（交付 §八）——**可接受**

### 3.1 新口径实现核查（`src/factors/alpha158_registry.py:231-268`）

`verify_catalog_coverage` 新口径核心逻辑（本会话逐行读实现确认）：

```
excluded        = FACTOR_FUNCS - whitelist                 # 138 个合法 deprecated
expected_active = want_all(catalog 185) - excluded         # = 47
missing         = expected_active - active                 # 应活跃却未活跃
extra           = present - want_all
alpha158_unexpected_active = (active ∩ alpha158) - whitelist   # force 解禁如实上报
ok = 无 missing 且 无 extra 且 whitelist⊆active_a158 且 ALPHA158_COUNT==158
```

**口径变更合理性判断**：合理且必要。旧口径下 138 个 deprecated 会被判"缺项"导致覆盖永远 FAIL；新口径把"合法软删"从 `missing` 中剔除，同时用 `whitelist⊆active_a158` 与 `missing=应活跃却未活跃` 保留"该在的必须在"的强约束。这是一次**口径跟随数据形态的必要调整**，非削弱校验。

### 3.2 D4 保护确证仍在（`:memory:` 实测）

软删白名单成员 `alpha158_rolling_5_roc` 后：

| 断言 | 实测 | 结论 |
|---|---|---|
| `ok` | `False` | ✅ |
| `missing` | `['alpha158_rolling_5_roc']`（指名道姓） | ✅ |
| `alpha158_active` | `19`（从 20 降） | ✅ |

原因：白名单成员不在 `excluded`（138）内，故软删后落入 `expected_active - active` → `missing`。**D4 保护逻辑上等价旧口径"软删不算覆盖"，删一个照样 FAIL。** 对应单测 `test_coverage_fails_when_whitelist_member_soft_deleted`（`test_alpha158_subset.py:339`）通过。

### 3.3 `alpha158_unexpected_active` 如实上报 force 解禁

force 解禁真非白名单因子 `alpha158_rolling_5_cord` 后：`alpha158_unexpected_active == ['alpha158_rolling_5_cord']`、`alpha158_active` 升至 21、该因子 `status=draft`。**不隐藏。** 对应单测 `test_coverage_reports_forced_unlock` 通过。

### 3.4 SL-DEV-009 四断言在新口径下成立（`:memory:` 重放）

| SL-DEV-009 断言 | 新口径实测 | 结论 |
|---|---|---|
| `alpha158_added == 158` | 158 | ✅ |
| `registry_total == 185` | 185 | ✅ |
| `coverage.ok is True` | True | ✅ |
| `coverage.registry == 185` | 185 | ✅ |
| 负向（软删 roc）`ok=False` + 指名 | False / `['alpha158_rolling_5_roc']` | ✅ |

**结论**：口径变更本身**可接受**，SL-DEV-009 四断言不受影响，D4 保护与 force 上报均正常。

---

## 四、重点 3：门禁生效（`:memory:`，未动真库）

本会话在 `FactorRegistry(":memory:")` 上独立重跑门禁场景（首版脚手架误把白名单成员 `alpha158_rolling_5_std` 当"非白名单"，导致 C/D/G 假失败；改用真非白名单 `alpha158_rolling_5_cord` 后全部正确）：

| 场景 | 期望 | 实测 | 结论 |
|---|---|---|---|
| `subset="all"` 无 force | `SubsetGateError` | 抛错，点名列出 138 个（前 6） | ✅ |
| 拒绝时是否写行 | 不写 | `len(list)==27`（仅 builtin，alpha158 行 0） | ✅ |
| `subset="all"` + force + note 空/空白/None | 拒 | 三种均抛 `SubsetGateError` | ✅ |
| 显式混传 `[白名单成员, 真非白名单]` 无 force | 拒 | 抛 `SubsetGateError` | ✅ |
| 显式纯白名单 无 force | 放行 | `added=20` | ✅ |
| force+血缘 解禁真非白名单 | 放行 | `added=[cord]`、status=draft、`unexpected_active=[cord]` | ✅ |
| 未知 factor_id | `FactorNotFoundError` | 抛对 | ✅ |
| 重复默认调用（幂等） | `added=[]`、`skipped=158`、20 活跃不变 | 全符 | ✅ |
| 迁移幂等（158 全 draft → 默认） | `added=138`、`skipped=20`、20 draft | 全符（单测 `test_migration_from_full_draft`） | ✅ |

**结论**：门禁"默认拒绝、force+血缘才过、拒绝不写行、幂等"全部成立。交付 §四 的三路拒绝 + 两路放行 + 幂等**经独立重跑证实**。

---

## 五、重点 2：注册表写入合规性 + 零越权（§十 第 3 点）——**合规**

### 5.1 唯一写入的库确为注册表，且软删非硬删（只读查真库）

| 项 | 实测 | 判据 |
|---|---|---|
| `factor_meta` by_status | `deprecated:138, draft:47` | ✅ |
| `total_rows` | 185（零增零删） | ✅ |
| `alpha158_total` | 158（138 是软删、行仍在） | ✅ |
| `alpha158` draft / deprecated | 20 / 138 | ✅ |
| `factor_lineage` 事件数 | 323 | ✅ |
| lineage by action | `register:185, update:138` | ✅ 软删走 update |
| **`hard_delete` 事件数** | **0** | ✅ **无硬删** |

**结论**：138 个 deprecated 是 `status='deprecated'` 的软删（`registry.delete` 默认软删，`registry.py:261-274`），行与公式/血缘全保留；`hard_delete=0` 确证无物理删除。**"允许写注册表"合规**——派单 §一.2 明确要求"138 标 deprecated（软删，保留血缘与公式引用，不物理删除）"，且 §四红线限定"注册表落 `data/factor_registry/`（独立于生产库）"。

### 5.2 备份完整可回滚（只读 attach）

`backup_factor_registry_before.sqlite`：196,608 字节、total=185、by_status={draft:185}、alpha158_draft=158、lineage=185 —— 与 `registry_migration.json.before` 逐项一致。**备份完整性 PASS，可回滚。**

### 5.3 生产库零改动（独立重算）

| 项 | 实测 |
|---|---|
| mtime | `2026-11-13 20:02:25`（早于本单首个产物 00:59，本单全程未触） |
| bytes | 3,675,119,616 |
| fingerprint before==after | 完整 JSON 相等，28 表，`changed_tables=[]`，`zero_change=true` |
| 本会话独立重算整文件 md5 | `72a6137191e9df7da0367d7944e6db61`（与 20:02:25 未变 mtime 一致，佐证文件内容未被改） |

`src/indicators/` 6 文件仍 `2026-11-10 15:07:37`（`__init__.py` 17:11:30 属 DS-DEV-006，早于本单）；`pipeline.py` 仍 `17:12:35`。**零越权成立。**

---

## 六、重点 4 & 5：业绩字样检测口径 + 数字自洽抽验

### 6.1 业绩字样检测口径（§5.1）——**可接受**

- **正则只跑 `factors[].reason`、不跑全文件**：本会话确证 `selection_rule` 含"严禁引用任何业绩指标…"禁令，且若全文件扫描会**误命中禁令本身**（实测全文件扫命中 `"业绩"` 一词，来自禁令句）。故"只扫 reason"是**正确且必要的口径**，非规避。
- **reason 逐条 0 命中**（正则覆盖 IC/ICIR/IR/RankIC 词边界、t值/t=、p值/p<、收益/胜率/夏普/回撤/超额/绩效/表现/业绩）。
- **反例验证充分**：正向 `"IC 最高的 20 个"` → 命中 ✅；负向 `"覆盖 Less() 条件函数"` → 不命中 ✅。
- 单测 `test_whitelist_reason_is_structural_only`（`test_alpha158_subset.py:94`）用同口径 BANNED 正则守护，通过。

### 6.2 数字自洽抽验（交付 §一/§2.1/§2.2 vs 实际配置+代码）

| 抽验项 | 交付声称 | 实测 | 一致 |
|---|---|---|---|
| 白名单条数 / 唯一 id | 20 / 20 | 20 / 20 | ✅ |
| by_group | kbar3/price2/rolling15 | kbar3/price2/rolling15 | ✅ |
| by_window | 0:5, 5/10/20/30/60 各3 | 同 | ✅ |
| distinct_bases | 20 | 20 | ✅ |
| `counts` 三项与 factors 一致 | — | 一致 | ✅ |
| 算子覆盖 | 18/18 | 全库18、白名单18、`ops_wl==ops_all==set(OPS)` | ✅ |
| 字段覆盖 | 6/6 | 全库6、白名单6、`fld_wl==fld_all==set(FLDS)` | ✅ |
| 白名单 `qlib_expr` 与 `EXPRESSIONS` 逐字一致 | — | 全 20 条一致 | ✅ |
| `whitelist_sha256` | `ff72621a…31b6b3` | 重算 `ff72621a…31b6b3` | ✅ |
| sha256 三处全等（白名单/迁移产物/重算） | — | 全等 | ✅ |

**分层覆盖判定**（派单约束 3：kbar 2~3、price 1~2、rolling 五窗各 3~4）：kbar=3 ✅、price=2 ✅、rolling 5/10/20/30/60 各 3 ✅，合计 20。**达标。**

### 6.3 白名单 mtime（§十 第 1 点，守门人已决，作背景确认）

当前白名单文件 mtime 为 `01:24:26`（守门人裁定文本已追加进 `lock_note` 字段，晚于交付），但：
- 成员哈希 `whitelist_sha256 = ff72621a…` **三处全等**（白名单文件内 / 迁移产物 / 本会话重算），证明 **20 个成员未被替换**；
- `locked_at = 2026-11-14 00:59:07`（成员定稿时点）；
- 全仓不存在含这 20 因子+IC 字段的产物 → **约束 1（mtime 早于任何 IC）无对手，成立**。

此点守门人已裁定接受，本会话仅作背景确认，结论一致：**成员哈希为权威证据，成员零改动。**

---

## 七、缺陷清单（均低 severity、**均不阻断**）

### 缺陷 1（低 / 非阻断）：force 解禁"已存在 deprecated 因子"时，留痕标签与交付 §四 表述不符

- **现象**：交付 §四 称"`force=True`+`lineage_note` 解禁 → `metrics.unlock_note` + `lineage.changes[0].action="force_unlock"` 留痕"。但本会话实测：当被解禁因子**已存在且为 deprecated**（真实迁移态，138 个均如此）时，`register_alpha158` 走 `update` 分支（`alpha158_registry.py:214-219`），**不写** `metrics.unlock_note`、**不产生** `action="force_unlock"` 血缘。
- **根因**：`unlock_note`/`force_unlock` 仅在 `cur is None`（全新注册，`alpha158_registry.py:207-213`）分支写入。单测 `test_gate_force_unlock_passes_and_records_lineage`（`test_alpha158_subset.py:285`）用 `_empty()` 空注册表，恰好走全新注册分支，故断言通过——**单测未覆盖"已 deprecated 因子被 force 解禁"这条真实路径**。
- **实际影响**：update 分支仍在 `factor_lineage` 表留 `action="update"` 事件（含 `reason=<lineage_note>`）并在 `meta.lineage.changes` 追加 entry，故**并非无痕、可追溯性未丢**，只是留痕标签是 `update` 而非 `force_unlock`、且 `metrics.unlock_note` 缺失。
- **严重度**：低。门禁强制（force 必须显式 + 非空 note 否则拒）这条核心保护两条路径都成立；force 路径与默认路径语义不同属设计使然。**不阻断验收**（派单验收项 3 只要求"force+血缘才过"的门禁强制，不要求留痕标签形态）。
- **建议**：或在 `update` 分支补写 `metrics.unlock_note` + 显式 `force_unlock` 血缘标签（与 §四 表述对齐），或修正 §四 表述区分"全新注册"与"解禁已 deprecated"两条路径；并补一条覆盖真实迁移态的负向/正向单测。

### 缺陷 2（低 / 非阻断）：默认注册"恢复被软删的白名单成员"时 `whitelist_reason` 不补齐

- **现象**：若某白名单成员此前被软删（deprecated），再次默认 `register_alpha158` 会经 `update` 分支把它恢复为 draft（`alpha158_registry.py:214-218`），`metrics` 只 `dict(cur.metrics, subset="whitelist")`，**不回填** `whitelist_reason`。
- **影响**：单测 `test_metas_default_is_20_active_138_deprecated`（`test_alpha158_subset.py:207`）要求活跃因子 `metrics.get("whitelist_reason")` 非空——但该单测用 `_empty()` 全新注册（走 `cur is None` 分支，reason 由 `_meta` 写入），故未触发此缺口。真实"恢复"路径下 `whitelist_reason` 会缺失，影响 `metrics` 完整性（不影响活跃态判定与覆盖校验）。
- **严重度**：低，**不阻断**。当前真库 20 个白名单成员均为全新注册路径写入，`whitelist_reason` 完整（覆盖校验 `ok=true` 佐证）；此缺口仅在"未来某个白名单成员被软删后再恢复"的假设场景才显形。

> 两项缺陷同源：`register_alpha158` 的"全新注册"与"更新既有行"两条路径在 `metrics`/血缘标签上不对称，而现有单测只用 `_empty()` 覆盖了全新注册路径。建议统一补一条"迁移态/恢复态"单测。**均不影响本单六项验收达成，不阻断闭合。**

---

## 八、可复跑证据（命令与关键输出）

本会话复核均为只读 / `:memory:`，以下命令可复跑（**不要跑 `converge_registry.py`、不要重跑 `compat_check.py` 覆盖产物、不要碰生产库**）：

```bash
P="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
cd "D:/文档/WorkBuddy/FusionTrader"

# 1) 单测（只读，43 passed）
FT_TEST_DB=data/fusiontrader_slim.db $P -m pytest \
  tests/test_alpha158_subset.py tests/test_alpha158.py -q
#   → 43 passed in 4.01s

# 2) 真注册表只读核查（软删真伪 / 血缘 / hard_delete=0）
$P -c "import sqlite3; con=sqlite3.connect('file:data/factor_registry/factor_registry.sqlite?mode=ro',uri=True); \
print(con.execute('SELECT status,COUNT(*) FROM factor_meta GROUP BY status').fetchall()); \
print('alpha158_total',con.execute('SELECT COUNT(*) FROM factor_meta WHERE factor_id LIKE \"alpha158_%"').fetchone()); \
print('hard_delete',con.execute('SELECT COUNT(*) FROM factor_lineage WHERE action=\"hard_delete\"').fetchone()); \
print('lineage',dict(con.execute('SELECT action,COUNT(*) FROM factor_lineage GROUP BY action').fetchall()))"
#   → [('deprecated',138),('draft',47)] / 158 / 0 / {'register':185,'update':138}

# 3) :memory: 门禁 + 覆盖口径（D4保护 / unexpected_active / SL-DEV-009四断言）
#    见本报告 §三、§四（本会话已逐场景实测，关键断言全 PASS）
```

> 本会话复核用的两个临时脚本（只读/`:memory:`）已在复核结束后删除，未在 `data/sl-dev011/` 留痕；上述命令为等价可复跑形式。

---

## 九、复核边界声明

- 本会话**只产出本复核报告这一个文件**；未改交付/派单/粗评/白名单/任何代码或库。
- 未跑 `converge_registry.py`（会改真注册表）、未重跑 `compat_check.py`（会覆盖产物）、未碰生产库、未判 gate、未跑 IC、未写 registry。
- 守门人已裁定的 §十 第 1 点（白名单 mtime）与第 4 点（`alpha158_rolling_5_roc` 兼任测试对象）作**已决项**，本会话仅作背景确认、未重复裁定。
- 本报告不含因子有效性判定、不含 gate 结论、R6 不计入。

---

**复核人**：测试/质量（真独立复核会话）
**结论**：**通过**（2 项低 severity 非阻断缺陷备案，见 §七）
**落盘**：`虚拟团队/流转/复核报告-SL-DEV-011-Alpha158收敛20-独立复核-测试质量.md`