# 复核报告 · SL-QA-023 · SL-DEV-023 gate1 截面准入补齐（G5/G6/G7/单调性）· 独立复核（测试/质量）

> **产出会话**：测试/质量（真独立会话，非 PM/守门人/开发自兼、非编排子代理）
> **对应复核单**：`流转/复核单-SL-QA-023-独立复核-SL-DEV-023-测试质量.md`（守门人，2026-11-16 16:14）
> **复核对象**：`流转/交付-SL-DEV-023-gate1截面准入补齐G5换手率G6衰减G7真实共线性与单调性诊断-开发.md`（开发，mtime 2026-11-16 16:08:12）+ `data/sl-dev023/` 全部产物 + `src/factors/validation.py` 改动
> **对应派单**：`派单-SL-DEV-023-…-开发.md`（2026-11-16 15:07:03）
> **前置裁定**：台账 `SL-092`（2 个旧单测夹具加厚裁定——修夹具不修门逻辑）
> **报告时点**：2026-11-16 16:4x
> **性质**：工程实现单（R6 +0/+0）的独立质量判定——只验「四门实现对不对、有没有偷偷改门槛、有没有越权、测试有没有放水」，不判 gate、不判 admitted、不触样本外
> **R11**：本报告由测试/质量真独立会话出具，守门人/PM/开发不代写、不修改。

---

## 一、零越权取证（复核前置）

本复核**只读**：未改交付件、未改 `data/sl-dev023/`、未改 `src/`、未改注册表/索引/gate 标记、未触样本外、未判任何 admitted。QA 取证产物隔离至 `data/slqa023/`。

---

## 二、V1~V5 逐项复核（独立取证，非采信自述）

### V1 四门实现正确 ✅ PASS

**独立重跑手算对拍**：`pytest data/sl-dev023/test_dev023_manual.py -q` → **12 passed in 5.91s**（开发称 12 项，实测一致）。

**但不止于采信其脚本**——QA 另写独立探针直调被测函数，重点核 G6 边界与 passed 语义：

| 探针 | 独立实测输出 | 判定 |
|---|---|---|
| `RECENT_WINDOW`/`EARLY_WINDOW` 常量 | 60 / 126，和 = **186** | ✅ |
| **G6 边界 n=184** | `decay=None, gate=None, note='insufficient (pending)'` | ✅ 不可判 |
| **G6 边界 n=185** | `decay=None, gate=None, note='insufficient (pending)'` | ✅ **185→None**（关键边界） |
| **G6 边界 n=186** | `decay=0.7500000000000002, gate=True, note='ok'` | ✅ **186→可判**（关键边界） |
| G6 n=187 / n=201 | `decay=0.75, gate=True` | ✅ 稳定可判 |
| **G7 池空** | `corr_ok=True, pool_empty=True, pool_size=0`（**显式标注，非静默恒 True**） | ✅ |
| **passed（3 期 → G6 pending）** | `passed=None, note='门不可判·未验证'`，`gates.G6_IC_decay='pending'` | ✅ **不可判不当 True** |
| **passed（0 有效期）** | `passed=None, note='样本不足·未验证'` | ✅ 历史语义保留 |
| **单调性不进 gates** | `'monotonicity' in gates == False`；`monotonicity` 输出 5 层 directions | ✅ 仅诊断不卡准入 |

**源码级确认**（`src/factors/validation.py`）：
- L327 `if n < RECENT_WINDOW + EARLY_WINDOW: return None,...,"insufficient (pending)"` —— 185 < 186 成立 → None；
- L333-336 异号 → `-1.0, False`；同号 → `decay >= 0.5`；
- L414-422 `gates_all = [gate1,gate2,gate3,gate_valid_periods,gate5,gate6_decay,gate7]`；`any(g is None)` → `passed=None + "门不可判·未验证"`；`valid_periods==0` → `None + "样本不足·未验证"`；否则 `all(g is True)`；
- G5（`_cross_section_turnover`）样本不足 → `turnover_ok=None`，不默认 True。

**判定：✅ 通过**（四门实现正确、G6 两个关键边界 185/186 精确、不可判态一律 None 且 note 明确、单调性确实不卡准入）。

### V2 零阈值改动 ✅ PASS

**QA 自写正则逐键比对**（不用开发的 `threshold_diff.py`），比对 `data/sl-dev023/validation_py_before.py` vs 现 `src/factors/validation.py`：

| 门槛常量 | before | after | 一致 |
|---|---|---|---|
| COST_BPS_PER_SIDE | `3.0` | `3.0` | ✅ |
| PERIODS_PER_YEAR | `50` | `50` | ✅ |
| RECENT_WINDOW | `60` | `60` | ✅ |
| EARLY_WINDOW | `126` | `126` | ✅ |
| MIN_CROSS_SECTION_N | `30` | `30` | ✅ |
| G1 IC min | `0.03` | `0.03` | ✅ |
| G1 RankIC min | `0.03` | `0.03` | ✅ |
| G2 ICIR min | `0.5` | `0.5` | ✅ |
| G3 \|t\| min | `2.0` | `2.0` | ✅ |
| G6 decay min | `0.5` | `0.5` | ✅ |
| G7 corr max | `0.7` | `0.7` | ✅ |
| 双边成本分母 | `10000.0` | `10000.0` | ✅ |

**diff 为空（12/12 一致）**。grep 确认 `RECENT_WINDOW = 60`、`EARLY_WINDOW = 126` 常量在位（L16-17）。

**判定：✅ 通过**（12 项门槛数值逐键一致、diff 为空）。

### V3 零越权 ✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 生产库指纹 `diff before after` | **无差异**（exit=0，33 表 changed=[]） | ✅ |
| 注册表 md5 | `aa0f524be32e25bad161e231598f469b` = 基线 | ✅ |
| 注册表行数 / 状态 | 185 / `{'deprecated':138,'draft':47}` | ✅ |
| **未判 admitted** | `factor_validation_results` 列中**无 `admitted` 列**；行数 **1334**（与 11-15 QA-019 基线 1334 一致，**零新增**） | ✅ |
| 生产库 mtime | **2026-11-15 13:55:30**（早于本单 15:07，无 11-16 异动） | ✅ |
| 样本外 | 全部 ≤2026-11-06（未触） | ✅ |

**判定：✅ 通过**（指纹零变化、注册表未变、准入表零新增行、未判 admitted、生产库未写）。

### V4 全量单测不降 ✅ PASS

**QA 独立重跑**：`FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q` → **253 passed, 117 warnings in 48.75s**，**0 failed / 0 skipped / 0 xfail**（与开发 253 passed 一致，基线不降）。

**排查无放水**：
- `grep -rn "pytest.mark.skip\|xfail\|@skip\|@xfail\|pytest.skip" tests/` → 仅 1 处命中 `tests/test_factors_preprocess.py:195`，为**历史既存的条件守卫**（`if not os.path.exists(path): pytest.skip("SL-DEV-007 原型脚本不存在")`），该文件 mtime **11-13 22:52**（早于本单 3 天，**非本单引入**）；且 QA 实测 `data/sl-dev007/prototype_sl007.py` **存在** → 该 skip **实际不触发**（253 passed 中无 skipped 可证）。
- 无 `pytest.mark.skip`/`xfail` 标记、无 `-k` 过滤、无删除测试。

**两夹具加厚核查**（逐行读源码）：

| 夹具 | 加厚 | 原断言保留 | 增强 |
|---|---|---|---|
| `test_cs_n_ge_30_aggregate` | mock 3 期 → **190 期**（≥186） | `assert r["passed"] is not None` **保留原意** | **新增** `assert all(v != "pending" for v in r["gates"].values())`（全 7 门可判）——实质增强，旧版仅 5 门 |
| `test_admission_uses_cross_section_end_to_end` | `fake_collect` 3 期 → **190 期** | `assert res["cross_section"] == {"factors":1,"admitted":1,"unverified":0}` **原意保留** | 数量断言 `cross_section_periods` 2→190、`min_period_n` 20→40 随期数同步（**非弱化**，是口径一致的必然调整） |

**判定：✅ 通过**（253 passed/0 failed/0 skipped，两夹具加厚至 190≥186 且原断言保留、另有增强，无 skip/xfail/删除/断言弱化）。

### V5 表述合规与 G6 口径张力登记 ✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 越界表述扫描 | 全文「已放行/已准入/已通过」**3 处命中全为否定或引用语境**：L114「**未判**任何因子 admitted」、L126「**不等于** gate1 已放行、六门已通过或任何因子已准入」、L140 扫描说明本身 | ✅ 无越界 |
| `admitted` 出现 | 4 处，全为「**未判** / 核心断言保留 / V3 未重跑准入」语境，无本单判定 | ✅ |
| R6 声明 | L3/L155 均明确 **+0 / +0（工程实现单，非检验单）**，D-1 配置变更登记 1 次 | ✅ |
| **G6 口径张力登记** | §七.2 完整登记：按「期」计 vs 规范「交易日」、60 期≈5 年/126 期≈10.5 年、**「本单明令不改任何窗口常量或阈值」**、留后续单点裁定、真实月度 201 期≥186 可判、不得据此豁免夹具 | ✅ **齐备** |
| 实现注释同步 | `validation.py` L321-325 docstring 同登记该张力 | ✅ |

**判定：✅ 通过**（无越界表述、R6 +0/+0 声明清晰、G6 口径张力在交付件与源码双处登记齐备）。

---

## 三、关键独立发现（如实登记）

| 项 | 说明 | 判定 |
|---|---|---|
| **G6 边界精确匹配** | QA 独立探针实测 **185→None（insufficient pending）**、**186→decay=0.75 gate=True**，与交付件「185 不可判/186 可判」声明**逐点吻合**——这是本单元最重要的防呆机制，独立坐实 | ✅ |
| **仅 1 处 skip 且不触发** | `tests/test_factors_preprocess.py:195` 为历史条件守卫（11-13，非本单），且 `prototype_sl007.py` 存在 → 实际不触发；全量跑 **0 skipped** | ✅ 不构成本单放水 |
| **`src/factors/validation.py` mtime 15:29:03** | 该 mtime 与 md5 变化属**本单（SL-DEV-023）正常实现改动**（本单正是改此文件），与 DS-DE-066（15:07）无关；两单时间线独立 | ✅ 归属正确 |
| **单调性不进 gates** | 独立验证 `'monotonicity' not in gates`，仅返回 5 层 directions 供诊断——符合「仅诊断不卡准入」要求 | ✅ |
| **G7 空池显式标注** | `pool_empty=True, pool_size=0` 而非静默恒 True——独立探针确认 | ✅ |

---

## 四、最终判定

### ✅ PASS（可交守门人闭环）

**理由**：
1. **V1** 四门实现正确：12 项手算对拍全过 + QA 独立探针坐实 **G6 边界 185→None / 186→可判**、**不可判一律 None 不冒充 True**、G7 空池显式标注、单调性不卡准入、`passed=all(7门)` 任一门 None→passed=None；
2. **V2** 零阈值改动：QA 自写正则逐键比对 12 项门槛 **diff 为空**；
3. **V3** 零越权：指纹无差异、注册表 md5/185 行/状态全未变、`factor_validation_results` **零新增行（1334）且无 admitted 列**、生产库 mtime 停 11-15；
4. **V4** 全量单测不降：QA 独立跑 **253 passed / 0 failed / 0 skipped**；两夹具加厚至 **190 期（≥186）**且**原断言保留 + 新增增强断言**；仅 1 处历史 skip 且不触发；
5. **V5** 表述合规：无越界放行/准入表述、R6 声明 **+0/+0**、**G6 窗口口径张力在交付件与源码双处登记齐备**。

**SL-DEV-023 四门实现正确、门槛零改动、零越权、测试未放水。可交守门人做闭环校验（R11 三机械校验）。本复核不判 gate、不判任何 admitted、不触样本外、不改变 R6 计数（+0/+0）。**

---

## 五、移交项（边界外，归属明确）

| 移交项 | 归属 | 说明 |
|---|---|---|
| SL-DEV-023 闭环校验与台账回写 | 守门人 | R11 三机械校验（mtime 正序/独立署名/可复跑证据） |
| G6 窗口口径张力（按期计 vs 交易日）裁定 | 架构/守门人 | 本单已按 R7 登记为已知偏差、未改其值；独立单点裁定 |
| gate1 放行判定 | 守门人 | 仍以「候选池达标」为硬前提（`SL-091 §二`），本单不改变放行状态 |
| D-1 配置变更登记 1 次回写 | 守门人/PM | 交付件已声明，台账侧回写 |

> 以上移交项均**边界外**，本复核不越界代决。

---

## 六、可复跑证据清单（供第三方独立复核）

| 证据 | 复跑命令（项目解释器全路径 `C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe`） |
|---|---|
| V1 手算对拍 | `python.exe -m pytest data/sl-dev023/test_dev023_manual.py -q` → **12 passed in 5.91s** |
| V1 G6 边界独立探针 | `python.exe -c "from src.factors.validation import _cross_section_ic_decay; print(_cross_section_ic_decay([0.8]*125+[0.6]*60)); print(_cross_section_ic_decay([0.8]*126+[0.6]*60))"` → 185 期 `(None,None,None,'insufficient (pending)',None,185)`；186 期 `decay=0.75, gate=True` |
| V1 passed 语义 | `python.exe -c "...validate_factor_cross_sectional('t', periods)..."` → 3 期 `passed=None, note='门不可判·未验证'`；0 期 `passed=None, note='样本不足·未验证'` |
| V2 阈值 diff | 自写正则比对 `data/sl-dev023/validation_py_before.py` vs `src/factors/validation.py` → 12 项全一致、diff 为空（或跑 `python.exe data/sl-dev023/threshold_diff.py` 复核 `diff_empty=true`） |
| V3 指纹 | `diff data/sl-dev023/fingerprint_before.json data/sl-dev023/fingerprint_after.json` → 无输出 |
| V3 注册表/准入表 | `md5sum data/factor_registry/factor_registry.sqlite`（`aa0f524b…`）；`sqlite3 "file:data/fusiontrader.db?mode=ro" "SELECT COUNT(*) FROM factor_validation_results"` → **1334** |
| V4 全量单测 | `FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q` → **253 passed, 117 warnings, 0 failed, 0 skipped** |
| V4 夹具 | `sed -n '21,60p;83,140p' tests/test_b4_cross_section.py` → 190 期 + 原断言保留 |
| V4 skip 排查 | `grep -rn "pytest.mark.skip\|xfail\|pytest.skip" tests/` → 仅 1 处历史条件守卫（11-13 mtime，不触发） |
| V5 表述 | `grep -n "已放行\|已准入\|已通过\|admitted" 交付-SL-DEV-023-*.md` → 全否定/引用语境；`grep -n "口径张力"` → §七.2 在文 |
| 时序 | `stat -c '%y %n'` 派单 15:07 → 交付 16:08 → 复核单 16:14 → 本报告 16:4x |

---

*测试/质量真独立会话出具 · 2026-11-16 16:4x · SL-QA-023 独立复核 SL-DEV-023 · 只读零越权、不判 gate、不判 admitted、不触样本外、R6 +0/+0 不变*