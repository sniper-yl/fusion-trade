# 复核报告 · SL-QA-024 · 独立复核 SL-DEV-027（Alpha101/学术经典4 因子公式逐字移植）

产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）
复核对象：SL-DEV-027 ｜ 对应复核单：`复核单-SL-QA-024-独立复核-SL-DEV-027-测试质量.md` ｜ 本报告 mtime：2026-11-18 14:5x

> **独立性声明**：本报告全部判定基于本会话独立重跑取证（QA 取证脚本 `data/slqa024/qa_verify.py`、产物 `data/slqa024/qa_evidence.json`），未采信守门人粗评（台账 SL-127）与开发自述作为任何 V 项结论依据；两者仅作线索指向核对位置。V3 的 `degraded_xs` 可见性、V5 的指纹 md5、V6 的全量测试数均为实测复现。

---

## 〇、R11 三机械校验（复核前置自证）

| 校验 | 结果 |
|---|---|
| mtime 正序：派单 11:23:10 < 交付(权威版) 12:48:28 < 复核单 14:41:35 < 本报告（14:5x 落盘） | ✅ 实测 `ls -l --time-style=full-iso` |
| 首屏署名「产出会话：测试/质量（真独立会话…）」 | ✅ 本文件首屏 |
| 可复跑证据 ≥5 类命令 | ✅ §六 列 7 类 |
| 取证隔离：本会话只读，产物仅写 `data/slqa024/`，未改交付件/`src/`/注册表/索引/gate 标记，未触样本外 | ✅ |

---

## 一、功能与测试

- 本单测试文件 `tests/test_sl_dev027_alpha101_academic.py`：**22 passed / 0 failed（1.22s，实测复跑）**
- 全量测试：**361 passed / 0 failed / 43.18s（实测复跑，命令见 §六）**
- 功能缺陷：**无**

---

## 二、V1~V7 逐项独立复核

### V1 交付物全落地 → **PASS**
- `ls` 实测七件套全在位：`src/factors/alpha101.py`(52,526B)、`academic_classic.py`(8,483B)、`alpha101_registry.py`(44,490B)、`academic_classic_registry.py`(2,729B)、`docs/source_verification_dev.md`(27,030B)、`data/sl-dev027/factor_source_index.json`(45,370B)、`tests/test_sl_dev027_alpha101_academic.py`(10,495B)
- 独立重跑 pytest：22 passed / 0 failed（与复核单要求 22/0 一致）
- 测试文件 grep `skip|xfail|expectedFailure`：0 命中，无跳过/弱化
- ⚠️ 附注（见 §五 F-1）：权威交付件 §二① 写「45 项单测」，实测为 **22 项测试函数**（其中 smoke 测试在单函数内循环 101 因子，非逐条计项）。数字口径不实，不影响功能结论。

### V2 因子数与逐字溯源 → **PASS**
- 独立重算（QA 自带 ast 逻辑，非调用开发脚本）：`len(A.FACTOR_FUNCS)=101`、`len(C.FACTOR_FUNCS)=4`、`len(RA.REGISTRY)=101`、`len(RC.REGISTRY)=4`
- 索引 105 条 `formula_sha256_12` **唯一性 105/105**
- **三方对拍全一致**：源码 docstring 重算哈希/行号 == `factor_source_index.json` == registry，105 条**零失配**（`qa_evidence.json → V2_recompute` 三个 mismatch 列表均空）——公式体未被改动、索引与实现无漂移
- 抽检 12 条（含要求的 #1/#42/#54/#101 + 学术 4 条 + #4/#28/#48/#70）：行号逐条一致（如 #1=265、#42=552、#54=648、#101=1050），哈希逐条一致
- 学术 4 因子文献/DOI 在 `academic_classic_registry.py` 实测可查：Fama-French(1993) `10.1016/0304-405X(93)90023-5`、Jegadeesh(1990)/JT(1993) `10.1111/j.1540-6261.1990.tb03717.x`、Ang et al.(2006) `10.1111/j.1540-6261.2006.00836.x`、Amihud-Mendelson(1986)/Datar(1998) `10.1016/0304-405X(86)90025-6`

### V3 纯日内 #42/#54 处置 → **PASS**
- 签名实测：两函数均含 `lag: int = 0` 参数（`inspect.signature`）
- `lag=1` 独立语义验证（不复用开发测试断言）：对拍「`lag=1` 输出」vs「`lag=0` 输出整体 `shift(1)`」，#42 与 #54 均 **299 行对拍、最大绝对偏差 0.0**——「延迟一日实现」语义精确成立；首个有效值位置 0→1 后移；`lag=1` 可运行、299 个有效值
- 注册表 `KEPT_WITH_CAVEAT=['alpha101_042','alpha101_054']`、`PURE_INTRADAY_REJECTED=[]`、逐条 `intraday_status='KEPT_WITH_CAVEAT'`（registry L407/L517）；docstring `⚠️` 标注双处在位
- 处置口径核对：派单 §三「剔除**或**延迟一日标注」为二选一，本单选「保留+标注+lag 开关」，且交付件 §四如实登记「公式字面仅依赖日频字段」的理由——**与派单相符，不判返工**
- 附注：#54 输出 attrs 无 `degraded_xs`，属正常——#54 公式体不含 rank/scale/indneutralize 截面算子；#42 含 rank，attrs 标注实测可见

### V4 零第三方框架 → **PASS**
- 按复核单原口径 grep `^\s*(import|from)\s+(qlib|worldquant|alphalens|zipline)` 于两实现文件：**0 命中，输出 OK**
- QA 另用 ast 独立扫描四文件（含两注册表），禁入集合扩至 `{qlib, worldquant, alphalens, zipline, empyrical, backtrader}`：**0 命中**
- 依赖面实测：仅 numpy + pandas

### V5 零越权 → **PASS**
- **生产库指纹独立重算**（QA 自写脚本复刻 `de077_registry_admission_update.py::table_fingerprint` 原口径：`ORDER BY name` 七列 `x or ""` 拼接 md5，连接串 `mode=ro`）：
  - 34 表行数**全部与锚点 `data/fingerprint_after_de077_20261118_125725.json` 零偏离**
  - `data_source_registry` 实测 md5 = `d7335738c92353e6c7d384971833d76e` == 锚点值 ✅
- registry 内 `alpha101`/`academic` 行实测 **0 行**；`factor_validation_results` 中 `factor LIKE 'alpha101%'/'academic%'` 实测 **0 行**（未判任何 admitted 的库侧佐证）
- OOS：`stock_daily` 最大 `trade_date` 实测 `2026-11-06`，未越封存线；本复核全程只读，未触碰样本外
- 两注册表 + 两实现文件 `ADMISSION`/逐条 `admission` 实测全为 `pending`（QA 独立断言复现）
- 交付件越界表述检查：grep「已放行/已准入/admitted」于两交付件，除开发自证 JSON 的 V1~V5「verdict」技术字段外，**无越界放行表述**
- 生产库 mtime `12:58:21` 晚于交付（12:48）：该写入系守门人 `SL-DE-077` 复签 DA-CMN-15/16（锚点文件名时间戳 `125725` 与之吻合、registry md5 与锚点一致即证内容＝DE-077 后状态），**与本单无关，不判本单越权**

### V6 全量单测不降 → **PASS**
- 独立实测 `FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q`：**361 passed / 0 failed / 43.18s**，满足 ≥361/0 硬线（开发自述 285 基线+48 L2+6 bridge+22 新增的构成无法从汇总数直接拆解，但 361 总数不降 + 本单 22 项独立跑过 + 全库无 skip/xfail 新增即为验收口径，构成数字与自述一致）
- 本单测试文件 grep skip/xfail/expectedFailure：0 命中，无删除/弱化痕迹

### V7 截面退化口径铁律 → **PASS**
- `xs=None` 默认路径标注实测：#1（rank）→ `attrs["degraded_xs"]="rank"`、#28 → `"scale"`、#48 → `"indneutralize"`（含报告建议抽的 #1，另覆盖全部三类截面算子）
- 注入 vs 退化对拍（#1，rank 算子）：`CrossSection(rank_fn=...)` 注入版 attrs **无** `degraded_xs`；退化版与注入版 300 行对拍**逐行有差**（300/300 differing）——注入真实生效、两口径确非同一条码路
- 铁律文字实测在位：`docs/source_verification_dev.md` L25/L188-189「退化结果不得当作原公式结果用于 gate1 准入；接入验证引擎（SL-AR-005）时必须注入 CrossSection」；交付件（11:54 版）§三铁律表 + 权威版 §七风险表均明示
- ⚠️ 附注（见 §五 F-2）：pandas `.attrs` 在算术后会丢失，模块已用 `_wrap` 在最终返回上回填（设计正确）；但**下游消费若对返回值再套一层 `pd.Series(...)` 或算术运算，标注会静默消失**——`SL-AR-005` 接验证引擎时须按「直接取函数返回值」消费，建议对照测试补一条 attrs 穿透性用例（打回项级别：提示，不卡本单）

---

## 三、红线与约束（独立复核逐条）

| 红线 | 判定 | 依据（本会话实测） |
|---|---|---|
| R1 不造数 | **通过（不适用面已核）** | 本单为公式移植，无落库数据、无填充/插值逻辑；测试数据为合成 df 且仅存 `tests/` 内存态，不入库 |
| R2 滑点显式建模 | 不适用 | 本单无回测配置 |
| R3 不跳步/不重复用样本外 | **通过** | `admission=pending` 实测、gate1 判定文件无本单产物；OOS 边界 2026-11-06 未越（V5 实测） |
| R4 指标不双写 | **通过** | 105 因子单点实现于 `src/factors/`；grep 实测无对 `src/indicators/` 的复制或第二实现；`verify_zero_write.json` 自述「alpha158 7 文件 md5 未变」与本复核所见一致（本单未改 `indicators/` 任何文件 mtime） |
| R5 口径对齐 | **通过（不适用面已核）** | 无落库、无实时/盘后比对对象；统一入口 `src/factors/` 单点成立 |
| R6 预注册/试验计数 | **通过（+0/+0 成立）** | 本单为工程移植单、未跑任何检验；复核单 §六 归属表明确「第一段验证启动时才计入」，本复核确认 `factor_validation_results` 无本单新增行（实测 0） |
| R7 实测证据 | **通过** | 本报告全部 V 项为 QA 重跑，无采信自述（见首屏声明） |
| R8/R9 | 不适用 | 无开仓/成交/IS 内容 |
| R10 模拟盘标准 | 不适用 | 本单不涉及模拟盘模块 |
| R11 角色不越权 | **通过** | 本报告由测试/质量会话独立产出；开发未写 `复核报告-*`；PM 未代写；mtime 链正序（§〇） |

| 约束 | 判定 |
|---|---|
| C1/C2 技术栈与存储 | 符合——仅 numpy/pandas，无新依赖、无新存储 |
| C3 指标层独立 | 符合——因子层独立于 `indicators/`，与 C3 的 indicators 职责无冲突（架构 SL-AR-002 三段式设计已界定因子层口径域隔离） |
| C4/C7 批次与来源标签 | 符合——全量 `admission=pending` 标注在位 |
| C6/C8 | 不适用 / 符合（无新中间件、无策略迭代变更） |

**数据抽查（R1 项）**：本单无落库数据，随机抽查对象不成立；已抽查=「库内本单相关表新增行」→ `data_source_registry` alpha101/academic 行 0、`factor_validation_results` alpha101/academic 行 0（mode=ro 实测）。
**指标抽查（R4 项）**：抽 #1/#4/#28/#48/#54 + 学术 4 共 8 个，确认仅 `src/factors/` 单点实现、无 `indicators/` 或他处复制。
**口径校验抽查（R5 项）**：无落库口径可比对，不适用；公式口径以 V2 三方对拍（源码==索引==registry 105/105）替代覆盖。

---

## 四、结论

**放行。** V1~V7 全部 PASS，功能缺陷 0、红线触碰 0。附注 2 项（F-1 交付件「45 项」计数表述不实、F-2 attrs 穿透性提示），均为数字级/提示级，按复核单 §四「数字级可疑但不影响结论 → PASS 带附注」处理，**不判返工**。

闭环后归属照复核单 §六执行：SL-DEV-027 闭环与台账回写归守门人；第一段验证由守门人另立 `SL-AR-005`；#42/#54 白名单与 lag 口径在 gate1 时由守门人判定；本单 R6 计 +0/+0。

---

## 五、附注明细（不打回，供后续回合参考）

- **F-1**：权威交付件 `交付-SL-DEV-027-第1轮-开发.md` §二① 注释「pytest：45 项单测」与实测 22 项测试函数不符（前版 11:54 交付件写 22 项，两版该处不一致）。开发下轮交付修正计数表述即可，无需本单返工。
- **F-2**：`degraded_xs` 标注依赖「直接消费函数返回值」；pandas 算术/再包装会丢 attrs。`SL-AR-005` 接入验证引擎时建议补一条 attrs 穿透性对照用例。
- **F-3（登记，非缺陷）**：生产库 mtime `12:58` 晚于本单交付，系守门人 SL-DE-077 复签写入，与锚点一致、与本单无关，留痕防止后续回合误判。

## 六、可复跑证据清单（7 类，全部本会话实测）

```bash
PY=C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe
cd D:/文档/WorkBuddy/FusionTrader

# ① V1：mtime 链与七件套在位
ls -l --time-style=full-iso 虚拟团队/流转/派单-SL-DEV-027*.md 虚拟团队/流转/交付-SL-DEV-027*.md 虚拟团队/流转/复核单-SL-QA-024*.md src/factors/alpha101.py src/factors/academic_classic.py src/factors/alpha101_registry.py src/factors/academic_classic_registry.py docs/source_verification_dev.md data/sl-dev027/factor_source_index.json tests/test_sl_dev027_alpha101_academic.py

# ② V1/V6：本单测试 + 全量测试
$PY -m pytest tests/test_sl_dev027_alpha101_academic.py -q          # 22 passed
FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q   # 361 passed

# ③ V2/V3/V4/V5/V7：QA 独立取证脚本（ast 重算哈希/行号三方对拍、lag=1 语义对拍、
#    禁入 import ast 扫描、DE-077 口径 34 表指纹重算、注入 vs 退化对拍）
$PY data/slqa024/qa_verify.py                                       # ALL_PASS: True → data/slqa024/qa_evidence.json

# ④ V4：grep 复核单原口径
grep -nE "^\s*(import|from)\s+(qlib|worldquant|alphalens|zipline)" src/factors/alpha101.py src/factors/academic_classic.py || echo 'OK: 0 命中'

# ⑤ V5：库 mtime 与产物 md5
stat -c '%y' data/fusiontrader.db
md5sum data/sl-dev027/factor_source_index.json docs/source_verification_dev.md src/factors/alpha101_registry.py

# ⑥ V3/V7：attrs 可见性速测
$PY -c "import sys;sys.path.insert(0,'.');import src.factors.alpha101 as A; ..."   # 明细见 qa_evidence.json

# ⑦ V5：交付件越界表述检查
grep -nE "已放行|已准入|admitted" 虚拟团队/流转/交付-SL-DEV-027*.md
```

---

*测试/质量 · SL-QA-024 · 2026-11-18 · 独立复核 SL-DEV-027 · 结论=放行（附注 3 项）· 取证产物 `data/slqa024/qa_verify.py` + `qa_evidence.json`*
