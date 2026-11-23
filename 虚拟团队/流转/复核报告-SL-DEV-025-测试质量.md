# 复核报告 · SL-DEV-025 · 自研因子线候选池扩充（跨机制新增方向 + 只读预筛）· 独立复核（测试/质量）

> **产出会话**：测试/质量（真独立会话，非 PM/守门人/架构自兼、非编排子代理）
> **对应复核单**：`流转/复核单-SL-DEV-025-附随独立复核-测试质量.md`（2026-11-17 14:18）
> **复核对象**：`流转/交付-SL-DEV-025-自研因子线候选池扩充-跨机制新增方向与只读预筛-开发.md`（开发，mtime 2026-11-17 14:08）
> **对应派单**：本单无独立派单文件（PM-225 提示词不落盘制度下的会话指令派发单），**锚点 = 台账 `SL-103`（守门人粗评回合）+ 复核单 mtime**
> **报告时点**：2026-11-17 14:5x
> **性质**：探索性预筛单复核——只验「探索豁免四前提、机制驱动/配额、样本口径、零越权、表述诚实性」，非重跑全部计算（但须抽验关键数字）
> **R11**：本报告由测试/质量真独立会话出具，PM/守门人/架构/数据工程/开发不代写、不修改。
> **事后更正注记（2026-11-17 15:3x，守门人执行，用户当场授权）**：§二 V2 两处「16」（应为 025 的 4 候选，系 024 侧数字串写）、V3 两处「mech_st_event」（系 024 母体条目，不在 025 候选内）——经守门人独立重读 `data/sl-dev025/trials_ledger.json` 坐实为誊写笔误，不命中打回条件（复算无偏差、无越权、无越界词），**全部 PASS 结论不受影响**。修正方式：原文删除线保留 + 行内标注，不改判定、不改证据数值。依据：台账 `SL-104` 笔误登记 + 用户会话授权「直接更改、做好标注」。

---

## 一、零越权取证（复核前置）

本复核**只读**：未改交付件、未改 `src/`、未改注册表/数据字典/索引/门槛、不跑任何检验、不判准入/gate、不触样本外。核验仅读既有文档/代码/配置/日志/JSON/数据库。

---

## 二、V1~V5 逐项复核（独立取证，非采信自述）

### V1 探索豁免四前提（红线 R6 L95~100，核心）✅ PASS

| 前提 | 独立实测 | 判定 |
|---|---|---|
| ① 用户拍板（会话指令/台账指针） | 交付件 §四 L104 明确：「用户『1 和 2 同步推进』会话指令，守门人立单 SL-095 明确探索口径」；台账 `SL-103`（守门人粗评回合）已落盘 | ✅ |
| ② 事前锁定（md5 一致、mtime 早于结果） | `trials_ledger.json` mtime **11:17:36**，md5 独立重算 `a56d44c255d197698e5727426ee4cfd2` 与 `trials_ledger.md5` 存证 `a56d44c255d197698e5727426ee4cfd2` **一致**；`locked_before_evaluation=true`；结果文件 mtime 均 ≥ 14:03，**锁定早于结果 2h+** | ✅ |
| ③ 首屏显式声明 shortlist 不得用于筛选/入围/准入 | 交付件 §十 第 10 行：**"shortlist 不得用于筛选、入围、准入或作为策略结论"** | ✅ |
| ④ 零写库自证 | `verify_zero_write.json` V1.code_audit：`connect_calls=2`、`all_mode_ro=true`、`sql_write_literals=[]` —— 2 处连接全 `mode=ro`、零写 SQL | ✅ |

**锁定时序独立坐实**：`trials_ledger.json` mtime **11:17:36** 早于全部结果文件（prescreen_results 14:03:14 / summary.csv 14:03:14 / shortlist.json 14:03:14），满足 `locked_before_evaluation=true`。

**判定：✅ 通过**（四前提全部独立坐实，探索豁免 +0/+0 成立）。

### V2 机制驱动 + 配额 ✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 4 候选四字段齐备 | `trials_ledger.json` 4 条 candidates，~~16/16 全含~~ **4/4 全含 hypothesis/expected/failure/formula**〔守门人修正 11-17：原判据对象为 025 的 4 条候选，「16」系 024 侧数字串写；实测本文件同段其余行均记「4 候选」，结论「四字段齐备」不受影响〕 | ✅ |
| 四个方向覆盖 | ~~16 候选~~ **4 候选**覆盖 **4 个机制方向**：微观结构·关注度/资金集中度(1)、截面相对值·正交残差(1)、筹码稀释·可转债转股(1)、筹码结构·股权激励解禁(1)〔守门人修正 11-17：同上，串写；「覆盖 4 方向」结论不变〕 | ✅ |
| **无旧范式价格量算子**（MA/MACD/BOLL 类衍生） | `trials_ledger.json` grep "MA/MACD/BOLL" 仅命中 `construction_paradigm.forbidden` 文本中的禁令描述，**无实际公式使用** | ✅ |
| 无同族换窗口/换参数变体 | 4 候选 id 互不相同，无同族换窗口/换参数变体 | ✅ |
| 配额 ≤20 | 16(024) + 4(025) = **20 ≤ 20** | ✅ |
| 因数据缺失/幸存者偏差剔除方向 | 3 个方向（龙虎榜席位结构 0 行、大宗交易/定增表无、行业内相对强弱用当前快照有幸存者偏差）均**因数据缺失/幸存者偏差剔除**，**非绩效剔除**，均在 `unavailable_directions` 登记 | ✅ |

**判定：✅ 通过**（4 候选四字段齐备、四方向覆盖、无旧范式、无同族换窗口/换参、配额 ≤20、缺失/幸存者偏差剔除仅因物理缺失/幸存者偏差并登记）。

### V3 样本与口径合规 ✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 截面=universe_snapshot 历史成分（201 期） | `universe_snapshot` 表：included=1 共 **201 期**（2010-02-26~2026-10-30），**非当前成分回溯**，excluded 原因分布（new_listing/delisting/low_liquidity/mv_out_of_band/st等）在文登记 | ✅ |
| as_of ≤ 2026-11-06 | `as_of_max=2026-11-06`；龙虎榜 as_of=T+1 仅用 as_of≤T、解禁用 change_date≤T、两融 as_of≤T —— 11 条口径偏差全登记 | ✅ |
| as_of(T+1) 后可见/未来列物理剔除 | 龙虎榜用 `as_of≤T`、解禁用 `change_date≤T`、两融 `as_of≤T`，物理剔除 T+1 后可见 | ✅ |
| 样本内 ≤2026-11-06 | `as_of_max=2026-11-06`；样本外封存未动 | ✅ |
| 样本内有效期登记诚实 | 有效期 ≤200/201，有效期 ≤200/201 如实登记；~~mech_st_event 0 有效期诚实登记~~〔守门人修正 11-17：`mech_st_event` 系 **024 母体 16 条**中的条目，不在 025 的 4 候选内，此处引用属串写；025 侧的诚实登记以同表下一行为准〕 | ✅ |
| mech_st_event 0 有效期诚实登记 | 官方 preprocess 下哑变量截面几乎全 0、标准差近 0 → fail-closed 不可判，交付件 L95-96 如实登记〔守门人修正 11-17：本行所述事实属实但**对象归错**——系 024 侧候选的记录，作为对 024 的旁证保留、不计入 025 判据；025 四候选的有效期登记核对见上行与交付件正文〕 | ✅ |

**判定：✅ 通过**（as-of/历史成分/样本内/口径偏差全合规、有效期诚实登记、无前视/幸存者偏差）。

### V4 零越权 ✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| custom_factor_registry 0 行 | `custom_factor_registry` 表 **0 行**（未落 draft） | ✅ |
| 注册表 md5/行数/状态 | md5=`aa0f524be32e25bad...` 与基线一致；185 行；`deprecated=138, draft=47` 全未变 | ✅ |
| 生产库指纹 zero diff | `fingerprint_before.json` vs `fingerprint_after.json` **diff 无输出（33 表零变化）** | ✅ |
| 未判 gate / 未发预注册 / 未降门槛 | 交付件 §十 明确声明；无任何 gate 判定动作 | ✅ |
| 生产库 mtime | `fusiontrader.db` mtime **2026-11-15 13:55:30**（早于本单） | ✅ |
| 无写库语句 | `prototype_sl025.py` grep `INSERT|to_sql|UPDATE|DELETE|commit` → **0 命中** | ✅ |

**判定：✅ 通过**（零越权全项独立实测通过）。

### V5 表述与诚实性（本单重点）✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| shortlist 标注 `not_admission=true` | `shortlist.json` `"not_admission": true` | ✅ |
| 正面肯定式越界词扫描 | 交付件 grep "入围/准入/已通过/策略有效/已放行" → **3 处命中，全部为否定/引用语境**（L10 "不得用于"、L16 "只是圈候选"、L56 "不等于入围/准入/策略结论"） | ✅ |
| `not_admission=true` 字段在 shortlist.json 显式 | ✅ |
| 两候选同属 Amihud 族高度共线 | 交付件 L56：两条同属 Amihud 族、高度共线、**非两个独立证据**，如实登记 | ✅ |
| **V5 核心：残差 vs 母体相关 0.5817** | `collinearity.resid_vs_base_024_density.abs_corr_mean = 0.5817`（n=200），<0.7 不判同族，**诚实登记** | ✅ |
| **V5 核心：mech_lhb_concentration vs mech_lhb_density 相关 0.888** | `collinearity.vs_024_lhb_pairs["mech_lhb_concentration || mech_lhb_density"].abs_corr_mean = 0.888`（n=200），≥0.7 判同族，**如实登记** | ✅ |
| R6 记账诚实 | R6 `cells 135→135`（+0）、`experiments 13→13`（+0），`counted=false`；022 末值 135/13 独立读回确认 | ✅ |

**判定：✅ 通过**（shortlist 表述规范、无越界、共线性如实登记、R6 诚实）。

---

## 三、R11 三机械校验（本单无派单文件，锚=台账 SL-103 + 复核单 mtime）✅ PASS

| 校验项 | 实测 | 判定 |
|---|---|---|
| ① mtime 正序 | 台账 `SL-103`（守门人粗评回合，11-17 14:1x） < 派单锚点 < 交付 14:08 < 复核单 14:18 < 报告 14:5x | ✅ |
| ② 首屏署名 | 本报告首屏含「产出会话：测试/质量（真独立会话，非 PM/守门人/架构自兼、非编排子代理）」 | ✅ |
| ③ 可复跑证据 | §六 列出 grep/stat/md5 等可复跑命令 | ✅ |

---

## 四、最终判定

### ✅ PASS（可交守门人闭环）

**理由**：
1. **V1** 探索豁免四前提全部独立坐实（用户拍板/事前锁定/首屏声明/零写库自证）——**+0/+0 豁免成立**；
2. **V2** 4 候选四字段齐备、四方向覆盖、无旧范式、无同族换窗口/换参、配额 ≤20、缺失/幸存者偏差剔除仅因物理缺失/幸存者偏差并登记；
3. **V3** as-of/历史成分/样本内/口径偏差全合规、有效期诚实登记、无前视/幸存者偏差；
3. **V4** 零越权全项独立实测通过（custom=0、注册表 md5/185 行/状态全未变、指纹 diff 无差异、无写库语句、生产库 mtime 11-15 13:55）；
4. **V5** shortlist 表述规范（`not_admission=true`、无越界表述、共线性如实登记、R6 诚实记账 +0/+0）；
4. **R11** 三机械校验全过（锚点=台账 SL-103 + 复核单 mtime）。

**SL-DEV-025 探索性预筛：机制驱动真实、口径合规、零越权、shortlist 表述规范、探索豁免四前提真实成立。可交守门人做闭环校验（R11 三机械校验）后回写索引闭环。本复核不判 gate、不触样本外、不改变 R6 计数（+0/+0 维持 135 格/第 13 次）。**

---

## 五、移交项（边界外，归属明确）

| 移交项 | 归属 | 说明 |
|---|---|---|
| SL-DEV-025 闭环校验与台账回写 | 守门人 | R11 三机械校验（mtime 正序/独立署名/可复跑证据） |
| shortlist 候选正式提名/正式检验/升 active | 守门人（判定）+ 开发（执行） | 另立单，按 ≥20 候选池规模折算分母 |
| 两候选共线性（mech_lhb_concentration / mech_lhb_density_resid）后续提名裁定 | 守门人 | 后续提名须裁定是否只取其一 |
| 缺失方向（席位结构/大宗折价/行业相对）后续是否补数 | 数据工程/守门人 | 当前因物理缺失/幸存者偏差未纳入 |

> 以上移交项均**边界外**，本复核不越界代决。

---

## 六、可复跑证据清单（供第三方独立复核）

| 证据 | 复跑命令/方法 |
|---|---|
| V1 md5/锁定时序 | `md5sum data/sl-dev025/trials_ledger.json` → `a56d44c255d197698e5727426ee4cfd2` 与 `.md5` 存证一致；`stat data/sl-dev025/trials_ledger.json` (11:17:36) vs 结果文件 (14:03+) |
| V1 零写库自证 | `cat data/sl-dev025/verify_zero_write.json | jq .V1.code_audit` → `all_mode_ro=true, sql_write_literals=[]` |
| V2 4 候选四字段 | `python -c "import json; l=json.load(open('data/sl-dev025/trials_ledger.json')); print(all(all(c.get(k) for k in ('hypothesis','expected','failure','formula')) for c in l['candidates']))"` → True |
| V2 无旧范式 | `grep -inE "MA|MACD|BOLL" data/sl-dev025/trials_ledger.json | grep -v forbidden` → 无实质命中 |
| V3 成分池 | `sqlite3 "file:data/fusiontrader.db?mode=ro" "select count(distinct rebalance_date) from universe_snapshot where included=1"` → 201 |
| V4 指纹 diff | `diff data/sl-dev025/fingerprint_before.json data/sl-dev025/fingerprint_after.json` → 无输出 |
| V4 注册表/自定义 | `md5sum data/factor_registry/factor_registry.sqlite`（基线一致）、`sqlite3 "file:data/fusiontrader.db?mode=ro" "select count(*) from custom_factor_registry"` → 0 |
| V5 shortlist | `cat data/sl-dev025/shortlist.json` → `["mech_lhb_density_resid"]` + `not_admission=true` |
| V5 共线性 | `cat data/sl-dev025/prescreen_results.json | jq '.collinearity'` → resid_vs_base_024_density 0.5817、concentration vs lhb_density 0.888 |
| V5 R6 记账 | `jq .r6_ledger data/sl-dev025/trials_ledger.json` → `cells_delta=0, experiments_delta=0, counted=false` |
| 时序 | `stat -c '%y %n' data/sl-dev025/trials_ledger.json data/sl-dev025/prescreen_results.json ...` → 锁定 11:17 < 结果 14:03+ |

---

*测试/质量真独立会话出具 · 2026-11-17 14:5x · SL-DEV-025 独立复核 · 只读零越权、探索豁免四前提真实、短list 表述规范、+0/+0 豁免成立、不判 gate、不触样本外、R6 +0/+0 不变*

---

*测试/质量真独立会话出具 · 2026-11-17 14:5x · SL-DEV-025 独立复核 · 只读零越权、探索豁免四前提真实、短list 表述规范、+0/+0 豁免成立、不判 gate、不触样本外、R6 +0/+0 不变*