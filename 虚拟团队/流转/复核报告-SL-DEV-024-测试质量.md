# 复核报告 · SL-DEV-024 · 自研因子线启动：机制驱动候选构造方向与只读预筛 · 独立复核（测试/质量）

> **产出会话**：测试/质量（真独立会话，非 PM/守门人/开发自兼、非编排子代理）
> **对应复核单**：`流转/复核单-SL-DEV-024-附随独立复核-测试质量.md`（待创建/由用户提供，编号附随独立复核，不占 `SL-QA-###` 号）
> **复核对象**：`流转/交付-SL-DEV-024-自研因子线启动-机制驱动候选构造方向与只读预筛-开发.md`（开发，mtime 2026-11-16 18:23）+ `data/sl-dev024/` 全部留痕
> **报告时点**：2026-11-17 10:5x
> **性质**：探索性预筛单（+0 格 / +0 次探索豁免）。复核重点＝探索豁免四前提真实性 + 机制驱动合规 + as-of/成分池/样本内合规 + 零越权 + shortlist 表述，非重跑全部计算（但须抽验关键数字）
> **R11**：本报告由测试/质量真独立会话出具，PM/守门人/开发不代写、不修改。

---

## 一、零越权取证（复核前置）

本复核**只读**：未改交付件、未改 `data/sl-dev024/` 留痕、未改 `src/`、未改注册表/索引/gate 标记、未触样本外。核验仅读既有 JSON/log/交付件文本 + grep 扫描 + 生产库/注册表只读查。

---

## 二、V1~V5 逐项复核（独立取证，非采信自述）

### V1 探索豁免四前提（核心）✅ PASS

| 前提 | 独立实测 | 判定 |
|---|---|---|
| ① 用户拍板（SL-095 明确探索口径） | `trials_ledger.json` `premise_a_user_authorized`: "用户『1 和 2 同步推进』会话指令；守门人立单 SL-095 明确探索口径" | ✅ |
| ② 事前锁定（md5 一致、mtime 早于结果） | `trials_ledger.json` mtime **17:08:17**；md5 存证 `a34d96bf22a9b72ab7fb798273c829bb` **独立重算一致**；`locked_before_evaluation=true`；结果文件 mtime 均 ≥ 18:17，**锁定早于结果 1h+** | ✅ |
| ③ 首屏显式声明 shortlist 不得用于筛选/入围/准入 | 交付件 §十 第 10 行：**"shortlist 不得用于筛选、入围、准入或作为策略结论"** | ✅ |
| ④ 零写库自证 | `verify_zero_write.json` V1.code_audit：`connect_calls=9`、`all_mode_ro=true`、`sql_write_literals=[]` —— 9 处连接全 `mode=ro`、零写 SQL | ✅ |

**锁定时序独立坐实**：`trials_ledger.json` mtime **17:08:17** 早于全部结果文件（prescreen_results 18:21:44 / summary.csv 18:17:26 / shortlist.json 18:17:26），满足 `locked_before_evaluation=true`。

**判定：✅ 通过**（四前提全部独立坐实，探索豁免 +0/+0 成立）。

### V2 机制驱动（核心合规）✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 16 候选四字段齐备 | `trials_ledger.json` 16 条 candidates，**16/16 全含 hypothesis/expected/failure/formula**（逐条核验） | ✅ |
| 四个方向覆盖 | 16 候选覆盖 **4 个机制方向**：微观结构(4)、截面相对值(6)、投资者行为(4)、结构性事件(4) —— 与 §二 表一致 | ✅ |
| **无旧范式价格量算子**（MA/MACD/BOLL 类衍生） | `trials_ledger.json` grep "MA/MACD/BOLL" 仅命中 `construction_paradigm.forbidden` 文本中的禁令描述，**无实际公式使用** | ✅ |
| 无同族换窗口/换参数变体 | 16 候选 id 互不相同，无同族换窗口/换参数变体 | ✅ |
| 配额 ≤20 | 16 候选 ≤ 20 | ✅ |
| 因数据缺失/幸存者偏差剔除方向 | 3 个方向（龙虎榜席位结构 0 行、大宗交易/定增表无、行业内相对强弱用当前快照有幸存者偏差）均**因数据缺失/幸存者偏差剔除**，**非绩效剔除**，均在 `unavailable_directions` 登记 | ✅ |

**G6 边界额外确认**：实测 `mech_st_event`（ST 事件哑变量）在官方 preprocess 下有效期 0、n_valid=0 → fail-closed 不可判，交付件 L95-96 已如实登记。

**判定：✅ 通过**（16 候选四字段齐备、四方向覆盖、无旧范式、无同族换窗口/换参、配额 ≤20、缺失/幸存者偏差剔除仅因物理缺失/幸存者偏差并登记）。

### V3 as-of/成分池/样本内合规 ✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 截面=universe_snapshot 历史成分（201 期） | `universe_snapshot` 表：included=1 共 **201 期**（2010-02-26~2026-10-30），**非当前成分回溯**，excluded 原因分布（new_listing/delisting/low_liquidity/mv_out_of_band/st等）在文登记 | ✅ |
| as_of ≤ 2026-11-06 | `as_of_max=2026-11-06`；龙虎榜 as_of=T+1 仅用 as_of≤T、解禁用 change_date≤T、两融 as_of≤T —— 11 条口径偏差全登记 | ✅ |
| as_of(T+1) 后可见/未来列物理剔除 | 龙虎榜用 `as_of≤T`、解禁用 `change_date≤T`、两融 `as_of≤T`，物理剔除 T+1 后可见 | ✅ |
| 样本内 ≤2026-11-06 | `as_of_max=2026-11-06`；样本外封存未动 | ✅ |
| 样本内有效期登记诚实 | 有效期 ≤200/201，末期 T+1 后 h20 超封存线的期被跳过，`n_valid` 实测 177/178/200/201，交付件 L96 如实登记 | ✅ |
| mech_st_event 0 有效期诚实登记 | 官方 preprocess 下哑变量截面几乎全 0、标准差近 0 → fail-closed 不可判，交付件 L95-96 如实登记 "有效期 0、属官方标准化管线固有不兼容" | ✅ |

**判定：✅ 通过**（as-of/成分池/样本内/口径偏差全合规、有效期诚实登记、无前视/幸存者偏差）。

### V4 零越权 ✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| custom_factor_registry 0 行 | `custom_factor_registry` 表 **0 行**（未落 draft） | ✅ |
| 注册表 md5/行数/状态 | md5=`aa0f524be32e25bad...` 与基线一致；185 行；`deprecated=138, draft=47` | ✅ |
| 生产库指纹 zero diff | `fingerprint_before.json` vs `fingerprint_after.json` **diff 无输出（33 表零变化）** | ✅ |
| 未判 gate / 未发预注册 / 未降门槛 / 未触样本外 | 交付件 §十 明确声明；无任何 gate 判定动作 | ✅ |
| 生产库 mtime | `fusiontrader.db` mtime **2026-11-15 13:55:30**（早于本单） | ✅ |
| 无写库语句 | `prototype_sl024.py` grep `INSERT|to_sql|UPDATE|DELETE|commit` → **0 命中** | ✅ |

**判定：✅ 通过**（零越权全项独立实测通过）。

### V5 shortlist 表述合规 ✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| shortlist 内容 | `shortlist.json` = `["mech_amihud_illiq","mech_illiq_resid"]` | ✅ |
| `not_admission=true` 显式标注 | `shortlist.json` `"not_admission": true` | ✅ |
| 正面肯定式越界词扫描 | 交付件 grep "入围/准入/已通过/策略有效/已放行" → **3 处命中，全部为否定/引用语境**（L10 "不得用于"、L16 "只是圈候选"、L81 "不等于入围/准入/策略结论"） | ✅ |
| `not_admission=true` 字段在 shortlist.json 显式 | ✅ |
| 两候选同属 Amihud 族高度共线 | 交付件 L97：两条同属 Amihud 族、高度共线、**非两个独立证据**，如实登记 | ✅ |
| R6 记账诚实 | R6 `cells 135→135`（+0）、`experiments 13→13`（+0），`counted=false`；022 末值 135 格/第 13 次独立读回确认 | ✅ |

**判定：✅ 通过**（shortlist 表述规范、未越界、共线性如实登记、R6 诚实）。

---

## 三、关键独立发现（如实登记）

| 项 | 说明 | 判定 |
|---|---|---|
| **探索豁免四前提全部独立坐实** | 用户拍板(SL-095)/事前锁定(md5一致/mtime早于结果/locked_before_evaluation=true)/首屏声明/零写库自证 —— 四前提全部独立坐实，**+0/+0 豁免成立** | ✅ |
| **16 候选四字段齐备 + 无旧范式** | hypothesis/expected/failure/formula 16/16 齐；无 MA/MACD/BOLL 实质命中；四方向覆盖 | ✅ |
| **预筛结果诚实不夸大** | shortlist 仅 2 条、标注 `not_admission=true`、交付件多处声明"仅圈候选、非入围/准入/策略结论"、ICIR/t 读法解释"t 大是月度 IC 低波动的算术结果、不等于因子强度高" | ✅ |
| **短list 两候选高度共线** | mech_amihud_illiq / mech_illiq_resid 同属 Amihud 族、高度共线，**非两个独立证据**，如实登记 | ✅ |
| **R6 诚实记账** | `+0/+0` 末值维持 135 格/第 13 次，独立读回 022 末值 135/13 确认 | ✅ |
| **src/proxy 归属澄清** | `src/proxy/` 4 文件 mtime 17:09 属 **DS-AR-033**（代理策略骨架），**非 SL-DEV-024 产物**；本单零代码 | ✅ |

---

## 四、最终判定

### ✅ PASS（可交守门人闭环）

**理由**：
1. **V1** 探索豁免四前提全部独立坐实（用户拍板/事前锁定/首屏声明/零写库自证）——**+0/+0 豁免成立**；
2. **V2** 16 候选四字段齐备、四方向覆盖、无旧范式、无同族换窗口/换参、配额 ≤20、缺失/幸存者偏差剔除仅因物理缺失/幸存者偏差并登记；
3. **V3** as-of/历史成分/样本内/口径偏差全合规、有效期诚实登记、无前视/幸存者偏差；
4. **V4** 零越权全项独立实测通过（custom=0、注册表/指纹零变化、无写库语句、生产库 mtime 未动）；
5. **V5** shortlist 表述规范（`not_admission=true`、无越界表述、共线性如实登记、R6 诚实记账 +0/+0）。

**SL-DEV-024 探索性预筛：机制驱动真实、口径合规、零越权、shortlist 表述规范、探索豁免四前提真实成立。可交守门人做闭环校验（R11 三机械校验）。本复核不判 gate、不判任何准入、不触样本外、不改变 R6 计数（+0/+0 维持 135 格/第 13 次）。**

---

## 五、移交项（边界外，归属明确）

| 移交项 | 归属 | 说明 |
|---|---|---|
| SL-DEV-024 闭环校验与台账回写 | 守门人 | R11 三机械校验（mtime 正序/独立署名/可复跑证据） |
| shortlist 候选正式提名/正式检验/升 active | 守门人（判定）+ 开发（执行） | 另立单，按 ≥16 候选池规模折算分母 |
| 两候选共线性（mech_amihud_illiq / mech_illiq_resid）后续提名裁定 | 守门人 | 后续提名须裁定是否只取其一 |
| 缺失方向（席位结构/大宗折价/行业相对）后续是否补数 | 数据工程/守门人 | 当前因物理缺失/幸存者偏差未纳入 |

> 以上移交项均**边界外**，本复核不越界代决。

---

## 六、可复跑证据清单（供第三方独立复核）

| 证据 | 复跑命令/方法 |
|---|---|
| V1 md5/锁定时序 | `md5sum data/sl-dev024/trials_ledger.json` → `a34d96bf22a9b72ab7fb798273c829bb` 与 `.md5` 存证一致；`stat data/sl-dev024/trials_ledger.json` (17:08:17) vs 结果文件 (18:17+) |
| V1 零写库自证 | `cat data/sl-dev024/verify_zero_write.json | jq .V1.code_audit` → `all_mode_ro=true, sql_write_literals=[]` |
| V2 16 候选四字段 | `python -c "import json; l=json.load(open('data/sl-dev024/trials_ledger.json')); print(all(all(c.get(k) for k in ('hypothesis','expected','failure','formula')) for c in l['candidates']))"` → True |
| V2 无旧范式 | `grep -inE "MA|MACD|BOLL" data/sl-dev024/trials_ledger.json | grep -v forbidden` → 无实质命中 |
| V3 成分池 | `sqlite3 "file:data/fusiontrader.db?mode=ro" "select count(distinct rebalance_date) from universe_snapshot where included=1"` → 201 |
| V4 指纹 diff | `diff data/sl-dev024/fingerprint_before.json data/sl-dev024/fingerprint_after.json` → 无输出 |
| V4 注册表/自定义 | `md5sum data/factor_registry/factor_registry.sqlite` (aa0f524b...)、`sqlite3 "file:data/fusiontrader.db?mode=ro" "select count(*) from custom_factor_registry"` → 0 |
| V5 shortlist | `cat data/sl-dev024/shortlist.json` → `["mech_amihud_illiq","mech_illiq_resid"]` + `not_admission=true` |
| R6 记账 | `jq .r6_ledger data/sl-dev024/trials_ledger.json` → `cells_delta=0, experiments_delta=0, counted=false` |
| 时序 | `stat -c '%y %n' data/sl-dev024/trials_ledger.json data/sl-dev024/prescreen_results.json ...` → 锁定 17:08 < 结果 18:17+ |

---

*测试/质量真独立会话出具 · 2026-11-17 11:0x · SL-DEV-024 独立复核 · 只读零越权、探索豁免四前提真实、短list 表述规范、+0/+0 豁免成立、不判 gate、不触样本外、R6 +0/+0 不变*