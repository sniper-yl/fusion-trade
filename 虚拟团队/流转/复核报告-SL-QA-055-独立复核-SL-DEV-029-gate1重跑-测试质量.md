# 复核报告 · SL-QA-055 · 独立复核 SL-DEV-029 gate1 重跑（454 因子 × 200 期六硬门槛）（测试/质量）

> **产出会话**：**测试/质量（真独立会话，非 PM/守门人/开发/数据工程自兼、非编排子代理）**
> **复核对象**：`data/sl-dev029/gate1_results_v2.json`（mtime 2026-11-23 00:26:09）+ 交付件 `虚拟团队/流转/交付-SL-DEV-029-gate1重跑IS窗口扩展198期-开发.md`（含 R7 更正注记）+ `data/sl-dev029/shards/`（77 npz）+ `factor_cube.dat`
> **复核依据**：`复核单-SL-QA-055-独立复核-SL-DEV-029-gate1重跑-测试质量.md`（mtime 2026-11-23 10:46:19）、派单-SL-DEV-029、粗评-SL-DEV-029-守门人、复核报告-SL-DEV-029-测试质量.md（QA-029）、gate单-SL-DEV-029-gate1复裁-守门人、01-红线与约束.md R1–R11/C1–C8
> **复核时间**：2026-11-23 12:5x~14:0x
> **取证**：`data/slqa029/`（脚本+stdout 全套可重跑，见 §五；其中 `qa055_full_scan.py` 结果与三独立探针矛盾、已弃用不采信，如实登记）

## 总评（人话版先行）

**FAIL。** 一句话：gate1 的 JSON 和验证代码本身没有算错——但喂给它的因子数据底库（cube）在"组装"环节把**没算出来的空缺位置默认当成了 0 值样本**混进统计，这些假样本的下一期收益平均高达 16.8%（真样本只有 0.9%），系统性地抬高了因子表现。用原始 shard 逐位回溯后，**两个准入因子之一的 alpha101_054 在真实口径下 G2 门槛翻转不过（ICIR 0.518→0.335）、passed True→False**；gtja191_171 仍过（0.756→0.646）。守门人"2 因子 admitted"的结论中 054 的根基被污染，nomination（升 active）应暂缓待重裁。另有派单 §5.3 分市况披露、§5.4 落库两项验收未履行且交付未声明偏差，JSON 主产物残留"本轮不判"旧表述。

## R11 三机械校验自证表（首屏必填）

| 校验项 | 结果 |
|---|---|
| 1. mtime 正序 | ✅ 本报告（2026-11-23 14:0x）> 复核单 SL-QA-055（10:46:19）> gate 单（10:09:23）> 交付件（10:08:40）> JSON（00:26:09） |
| 2. 首屏真独立签名 | ✅ 首屏署名「测试/质量（真独立会话…）」，本会话独立取证产出，未起子代理 |
| 3. 证据可复跑 | ✅ `data/slqa029/` 11 件（verify/shard-cube/fake_sample/materiality×2/fake0_character/bitmap_check/bitmap_debug/holes_scan 全链），命令见 §五；生产库 md5 复核一致 |

## 三个必答声明（复核侧）

- **数据口径声明**：本复核全程只读（SQLite `mode=ro`，生产库 md5=`4c3164482ca10697ed6edaf883afd650` 复核前后一致）；全部数值经 `shards/*.npz` 原始 JSON、`factor_cube.dat`（memmap）、`fwd5_cache.npz` 独立重算，未填充/插值/造数。
- **指标来源声明**：判定口径以 `src/factors/validation.py::validate_factor_cross_sectional`（mtime 11-16，本单未改）官方函数直接调用重算（B 口径），未采信开发/守门人自述；QA-029 报告结论仅作交叉参照、全部数字本会话独立复算。
- **未成交/未执行记录**：本复核无信号、无回测、无成交、零写库、未改任何交付件/取证/代码；未判 admitted、未判 gate、未触 OOS 封存、未改 registry。

---

## §一 执行摘要

复核分两层：**A 口径**（cube+fwd5→逐因子重算，与 JSON 对拍，QA-029 同层但本会话扩展到 shard 与 G5/G6decay 数值级）与 **B 口径**（shard 原始 JSON 真值→剔除空洞→官方函数重算，本轮新增，R1 复核单明确要求"从 shards/ + JSON 逐位复算"）。

| 层 | 结论 |
|---|---|
| V1 判定层（JSON↔cube 重算） | ✅ 454 因子逐门零不一致、passed 合成逻辑零不一致、summary 计数全吻合、OOS 未触 |
| V3 数值层（8 因子+G5/G6decay 增量） | ✅ 前轮未做的 G5/G6decay 数值级独立重算全部一致 |
| R1 shard→cube 写入链 | ✅ 6 票 × 全因子 × 全期 377,391 cells 逐位零差异——shard 里算出来的值进 cube 无错 |
| **R1 cube 组装完整性（B 口径）** | ❌ **build_cube.py memmap 未预填 NaN + finalize_validate.py 以 isfinite 过滤——shard 未写入的空洞 cell 默认 0.0 被当真实样本进入截面统计（假值），坐实 R1 违反** |
| 影响面（边界 5 因子 B 口径官方重算） | ❌ **alpha101_054：G2 True→False、passed True→False（ICIR 0.5177→0.3353）；gtja191_143：G2 True→False；gtja191_171：仍全过（ICIR 0.7563→0.6463）；048/015：不变** |
| V7 零越权 | ✅ md5/mtime、不判 gate、不触 OOS、不起子代理 |
| 派单验收履行性 | ❌ §5.3 分市况披露完全缺失；§5.4 factor_validation_results 落库未履行（表 max_ts=2026-11-12T13:13:55 早于本轮执行）且交付 §五反向声称"未写生产业务表✅"未声明该偏差；JSON `summary.note_G5_G6decay_G7` 残留"本轮不判"旧表述（R7 更正只覆盖交付件文字） |

QA-029 判 PASS_WITH_CAVEAT 与本单 FAIL **不冲突**：QA-029 复核到"JSON 忠实反映了 cube"（A 层，本单也复现通过），但复核单当时未展开 shard↔cube 数据层交叉验证；本复核单 §一 R1 行明确写"可从 shards/ + gate1_results_v2.json 逐位复算"，进入该层后空洞假值才暴露。JSON 无算错，错在 cube 的构造把"未计算"带进了统计样本——A 层复算越吻合，恰恰证明污染被忠实传递。

## §二 V1–V7 逐项复核

### V1 · 全量重跑逐因子逐门吻合 —— ✅（A 口径成立）

`qa055_verify.py`：从 cube+fwd5+validation.py 逻辑独立重判 454 因子 G1/G2/G3/G6有效期数，`gate_mismatch_count=0`、`passed_logic_mismatch_count=0`；summary `n_passed_code_true=2, n_pass_G1=13, G2=5, G3=249, G6=444` 全部复现；`is_start=2010-02-26`/`is_end=2026-09-30`/`oos_sealed_max=2026-11-06` 在位、`oos_violation=false`；池分布 {academic_classic:4, alpha101:101, gtja191:191, alpha158:158}，因子名 454=unique 454。
**注**：此项吻合仅证明"JSON=对 cube 的正确计算"，不豁免 §三 的 cube 数据源缺陷。

### V2 · Bonferroni 分母 298→454 去重明细 —— ✅

4 池并集 101+4+191+158=454、无跨池重名；`n_factors_total_298_unde=298`/`n_factors_after_dedup=454` 双登记；α=0.05/454≈0.000110（守门人 gate 单已裁 m=454，与派单"去重后以实际数写明"一致）。

### V3 · G1/G2/G3 判定逻辑 + **G5/G6decay 数值级增量重算**（本轮新增，前轮仅核布尔形态）

抽 8 因子（054/171/015/048/143/007/172/186）：ic/rankic/icir/t/win/per_period_n 逐位吻合（relerr 0）；**G5 按 `_cross_section_turnover` 公式（rank/n、net=ic_mean−turnover×2×3bps/10000）与 G6decay 按 `_cross_section_ic_decay`（60/126 期、<186 pending）独立重实现，8 因子全部与 JSON 一致**——支撑守门人 gate 单"G5/G6decay 全 True"读数（A 口径下）。

### V4 · 入围因子显著性 —— ✅（A 口径）/ ❌（B 口径，见 §三）

A 口径：t=icir·√n 恒等 relerr=0；054 p=5.9×10⁻¹²、171 p=2.2×10⁻²¹，α=0.05/298 与 0.05/454 两口径均显著。B 口径下 054 的 G2 门已破，显著性讨论失去前提（详见 §三）。

### V5 · 10 个样本不足因子 pending —— ✅ 但归因存疑（caveat）

JSON 标 `note=样本不足·未验证`、`passed_code=None`、无填充——**形态如实**。但 shard 层核验发现这 10 因子（academic_size、academic_turnover、alpha101_056、alpha101_100、gtja191_030、gtja191_075、gtja191_149、gtja191_181、gtja191_182、alpha158_price_0_vwap）在**全部 77 shard 全部票中一个键都未写入**（非"早期缺、部分期有"），且 cube 切片全零。结合 `run_gate1_v2_batched.py` L147-148 `except Exception: continue`，更可能的根因是"因子函数在 worker 中整票抛异常被静默吞掉"（如全期 NaN/长度不匹配），而非交付件推测的"市值/股本列早期缺失"。pending 判定本身不受影响（常数序列不计期→0 期→pending，A/B 口径同形），但归因表述不实登记 caveat，返工时随重跑一并复核。

### V6 · 名单与口径一致性 —— ✅

G2=True 名单恰 5 因子（048/054/015/143/171）与交付件一致；C4：≥186 期因子=440、G6 有效期数≥2=444（440+… 口径自洽：444 为 n_valid_periods≥2 计数、440 为 ≥186 计数）。

### V7 · 零越权 + 三个必答声明 —— ✅

生产库 md5 `4c3164482ca10697ed6edaf883afd650` 一致、mtime 未动；全链 `mode=ro&query_only=1`；未判 admitted、未改 registry、未触 OOS、不起子代理；交付件 §五声明与实测相符（除 §5.4 落库项，见下）。

## §三 关注点 A-1~A-4 独立裁定 + 本轮核心新发现（R1 空洞假样本）

### 核心发现 · cube 组装缺陷引入假 0 样本（**FAIL 定性依据**）

**机制链（全部代码原文坐实）**：
1. `build_cube.py` L50-52：`np.lib.format.open_memmap(CUBE, mode="w+", ...)` 建 1.67GB memmap——**无任何 NaN 预填**，磁盘初值为 0；
2. worker（`run_gate1_v2_batched.py` L137-141）对每票每因子只写 `finite` 的 cell（NaN 自然不落键——这步本身合规 R1"不回看补值"）；
3. `finalize_validate.py` L122：`if np.isfinite(fv) and np.isfinite(r)` 取样本——**0.0 是有限值**，shard 未写入的空洞与真算出的 0.0 在 cube 里不可区分，一并进入截面；
4. `validation.py::cross_sectional_ic_one_period` 对常数序列有 `nunique()<2` 防线，但空洞 0 混在真值里不构成常数——**防线不拦截**。

**物证**（`qa055_shard_cube_stdout.txt`、`qa055_materiality_probe_stdout.txt`、`qa055_fake0_character_stdout.txt`、`qa055_holes_scan_stdout.txt`）：
- shard→cube 写入本身无损：6 票抽样（601100/688088/603611/001270/600004/302132）377,391 cells **逐位零差异**——问题不在序列化，在"未写入位置"的默认值语义；
- 054 零值统计：cube 零 cell 309,428 vs shard 真实写入 0.0 仅 19,648 → **≈29 万空洞**，其中落在 fwd 有效样本位、实际进入统计的 **1,759 个假样本**（1,327 只票 × 187 期、单票≤7 期随机分布——与"整票缺/部分期缺"模式一致）；
- 假样本非随机、系统性偏多：1,759 个空洞 cell 的 5 日前瞻收益**均值 16.78%/中位 8.13%，真样本仅 0.86%/0.73%**，fwd>0 占比 63.5% vs 55.4%——因子值恒 0（截面最低档）配最高一档收益，正相关被机械放大；
- per_period_n 直接对不上：JSON 逐期 N vs shard 真值口径，054 有 187/200 期虚高（max+58）、171 **200/200 期虚高（max+1022）**（`qa055_fake_sample_probe_stdout.txt`）；
- 全池规模（`qa055_holes_scan.py` 稳健版）：空洞占样本比 median=0.03%（多数因子无害）、p90=0.3%、**max=20.1%（alpha101_071）**；>10% 的有 8 个因子（071/088/094/140/179/121/097/143），gtja191_143 达 12.2%。

**B 口径影响面（官方 `validate_factor_cross_sectional` 直接调用，剔除空洞；三脚本交叉验证：probe2 / bitmap_debug 单因子 / holes_scan 结果全一致）**：

| 因子 | 空洞数 | A(ic/icir/passed) | B(ic/icir/G2/passed) | 翻转 |
|---|---|---|---|---|
| alpha101_054 | 1,759 (0.3%) | 0.04764/0.5177/True | 0.03016/**0.3353**/False | **G2→False、passed→False**；G1 擦线过(0.03016≥0.03)、t 7.32→4.74 |
| gtja191_171 | 24,741 (4.0%) | 0.03251/0.7563/True | 0.03066/0.6463/True | 无翻转，六门仍全 True（admitted 结论在真值口径下仍成立） |
| gtja191_143 | 66,923 (12.2%) | 0.06840/0.5821/None | 0.07213/**0.3525**/False | **G2→False** |
| alpha101_048 | 1,302 | icir 0.5130→0.5127 | G2 维持、passed=False 不变 | 无 |
| gtja191_015 | 186 | icir 0.7122→0.7102 | G2 维持、passed=False 不变 | 无 |

**R1 定性**：空洞 0.0 是"未经计算的默认值冒充样本"，属红线 R1 字面禁止的"假值"（与 QA-073 的"拼接清单冒充实测"同类性质——不是数值算错，而是数据语义失真）。且非边缘瑕疵：直接翻转本轮唯一新增 admitted 因子之一（054）的门槛判定，波及守门人 gate 单"2 因子 admitted"与提名单升 active 的结论。

**取证纪律登记**：首轮全池扫描 `qa055_full_scan.py` 的聚合位图实现与三个独立探针（显式 dict 法、单因子位图法、holes_scan 官方函数法）结果矛盾（054 B 口径给 ic≈0.005），该脚本结果**已弃用、不作为证据**（其 stdout 保留备查），最终采用与 QA-029/`bitmap_debug` 互证一致的 `qa055_holes_scan.py` 数字。

### A-1 · 2 个入围因子显著性是否成立 —— **054 不成立（根基污染），171 成立**

A 口径下两因子 p（10⁻¹²/10⁻²¹）两口径显著、判定无误（QA-029 已核，本单复现）；但 B 口径独立重算证明 054 的 G2 读数依赖假样本抬升（ICIR 虚高 0.5177 vs 0.3353），**准入前提被破坏**；171 剔空洞后六门全 True、t 9.14（p≈10⁻¹⁷ 仍显著），结论稳健。admitted 名单的最终重裁归守门人（本复核不越权代判），事实层已交付。

### A-2 · gate1 六门槛口径是否漂移 —— **实现层无漂移（R7 合规），数据层失真**

阈值/公式/窗口逐项对派单锁定表未放宽（G1 正向不取绝对值、G2>0.5、|t|≥2、Bonferroni 不静默改分母、IS 窗口 198→实跑 200 期为预注册扩展口径本身）——此层 QA-029 已核、本单复现。失真在数据组装层（见核心发现），不属 R7 参数漂移，属 R1。

### A-3 · 10 个 pending 因子是否影响整体结论 —— **不影响判定，归因表述存疑（caveat）**

见 V5：pending 形态如实、不虚报通过；但"样本不足"的实际根因更可能是 worker 静默异常致全期未计算，返工时复核。

### A-4 · R7 更正闭环情况 —— **交付件文字闭环，JSON 机读字段未清（caveat）**

QA-029 四项 caveat 已由开发 R7 更正闭环（交付件层面），本单复算确认更正后表述与代码一致。但 `gate1_results_v2.json` `summary.note_G5_G6decay_G7="本轮不判（截面路径未实现…）"` 字符串仍在主产物中（R7 更正只改了交付件文字未重跑 JSON）——机读产物与已更正结论不一致，返工重跑时一并清除。

### 新增缺口 G-1 / G-2 · 派单验收履行性

- **G-1（§5.3 分市况披露）**：派单硬要求"每组给出 IC 均值/ICIR/通过数"；JSON 全产物 grep `regime/market_regime/bull/bear/分组` **全部无命中**、无分市况字段；交付件未声明该偏差。目的（识别因子仅特定市况有效）恰是本轮长窗口核心价值所在，缺失非格式问题。
- **G-2（§5.4 落库）**：派单要求落 `factor_validation_results`（含 `cross_section_periods` 实际值）并明示这是"未写业务表"的唯一例外；生产库只读核查该表 `count=1334`、`max_ts=2026-11-12T13:13:55`——**早于本轮执行（11-22 13:4x 后）6 轮**，本轮未落库；交付件 §五"未写生产业务表✅ 全程 mode=ro"将未履行验收项表述为合规达成，未声明偏差。

## §四 R11 三机械校验（复核侧自证）

| 项 | 结果 |
|---|---|
| mtime 晚于复核单 | ✅ 本报告 14:0x > 复核单 10:46:19 |
| 产出会话为测试/质量真独立会话 | ✅ 本会话（非 PM/守门人/开发/数据工程、非子代理） |
| 证据可复跑 | ✅ §五全命令 + `data/slqa029/` 11 件产物；关键数字三脚本互证（materiality_probe2 / bitmap_debug / holes_scan） |

## §五 可复跑命令（证据在 data/slqa029/）

```bash
# 环境：项目解释器，勿用 PATH 裸 python（PM-144）
PY=C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe

# V1~V7 结构/判定/数值层（A 口径）+ G5/G6decay 增量 + md5：qa055_verify.py → qa055_evidence.json
$PY data/slqa029/qa055_verify.py

# R1 shard↔cube 逐位交叉抽验（6 票 377,391 cells bitwise_diff=0 + 444/454 因子名比对）
$PY - <<'EOF'   # 全文见 qa055_shard_cube_stdout.txt 头部命令记录
# 空洞假样本量化：per_period_n 虚高 / 零值三层计数 / 假0 fwd 画像
$PY data/slqa029/qa055_holes_scan.py   # 稳健版权威：B 口径官方函数重算边界 5 因子 + 全池空洞统计
```

（弃用件备查：`qa055_full_scan.py/json/stdout`——聚合位图实现与独立探针矛盾，结果不采信；`qa055_fake_sample_probe_stdout.txt`、`qa055_materiality_probe_stdout.txt`、`qa055_materiality_probe2_stdout.txt`、`qa055_fake0_character_stdout.txt`、`qa055_bitmap_check_stdout.txt`、`qa055_bitmap_debug_stdout.txt`。）

## §六 结论与返工建议

**总评：FAIL。** 定级依据（非"流程走完即 FAIL"式）：R1 假值红线实质违反且影响面触及本轮核心产出（admitted 名单中 054 门槛判定翻转）；另 G-1/G-2 两项派单硬验收未履行未声明、JSON note 残留。V1~V7 的 A 口径复算全部通过说明判定代码与阈值口径无错，返工面收敛在**数据组装层 + 验收补做**，不是全盘重做。

**返工建议（供 PM 立单，本复核不代交付）**：
1. **必修**：`build_cube.py` memmap 建后全片预填 NaN（`cube[:] = np.nan`）或改用显式 missing 语义；重跑 build_cube → finalize_validate → assemble，产出更正后的 `gate1_results_v2.json`；worker 对"整票整因子未写入"须留计数日志（关联 V5 的 10 因子归因复核）。
2. **连带**：重跑后边界 5 因子（至少 054/171/143）六门以真值口径重出；**守门人 gate 单与提名单须待新 JSON 后重裁**——本复核预告事实：054 现口径 admitted 依据不成立、171 稳健。
3. **补验收**：§5.3 分市况分组披露（或经 PM 裁定豁免并登记）；§5.4 `factor_validation_results` 正常落库（含 cross_section_periods）。
4. **清理**：JSON `summary.note_G5_G6decay_G7` 旧表述随重跑清除（R7 更正闭环至机读层）。

**边界声明**：本报告不判 admitted、不判 gate(0/23)、不改任何交付件/取证/代码/registry、不触 OOS；admitted 名单重裁归守门人，返工立单归 PM。
