# 复核单 · SL-QA-024 · 独立复核 SL-DEV-027（Alpha101/学术经典4 因子公式逐字移植）· 测试质量

> **产出会话要求（R11 硬条）**：本复核对应的《复核报告-SL-QA-024-*.md》**只能由测试/质量会话独立重跑产出**。守门人/PM/开发一律不得代写、代签或「先写再签名」。报告未到账前，SL-DEV-027 状态＝「已交付·待独立复核」。
> **独立性声明**：守门人粗评（台账 `SL-127 §二`）性质＝自查，不构成独立复核，不得替代本报告。

- 复核单编号：SL-QA-024
- 立单角色：策略线守门人 · 2026-11-18 14:5x
- 复核对象：`流转/交付-SL-DEV-027-第1轮-开发.md`（mtime 11-18 12:48:28，权威版）+ `流转/交付-SL-DEV-027-Alpha101_学术4补源-开发.md`（mtime 11:54:20，同单前版）+ `src/factors/alpha101.py` / `academic_classic.py` / 两注册表 + `docs/source_verification_dev.md` + `data/sl-dev027/` 全部产物 + `tests/test_sl_dev027_alpha101_academic.py`
- 对应派单：`流转/派单-SL-DEV-027-Alpha101_学术4补源-开发.md`（11:23:10）
- 前置裁定：台账 `SL-123`（AD-045 逐字移植 + 补源后追加第一段验证）、`SL-124`（SL-DE-076 作废重拆为 SL-AR-004/SL-DEV-027）
- 性质：工程补源单（`admission=pending`），**不判 gate、不触样本外**——本复核核的是「移植忠实性与零越权」，不是因子有效性

---

## 一、零越权取证（复核前置）

本复核**只读**：未改交付件、未改 `data/sl-dev027/`、未改 `src/`、未改注册表/索引/gate 标记、未触样本外。QA 取证脚本与产物隔离至 `data/slqa024/`，不覆盖开发产物。

## 二、V1~V7 逐项复核（独立取证，非采信自述）

| # | 复核项 | 判定 | 独立取证要求 |
|---|---|---|---|
| V1 | 交付物全落地 | ☐ | `src/factors/alpha101.py`、`academic_classic.py`、`alpha101_registry.py`、`academic_classic_registry.py`、`docs/source_verification_dev.md`、`data/sl-dev027/factor_source_index.json`、`tests/test_sl_dev027_alpha101_academic.py` 全在位；独立重跑 `$PY -m pytest tests/test_sl_dev027_alpha101_academic.py -q` 须 **22 passed / 0 failed**（守门人实测 1.21s 通过） |
| V2 | 因子数与逐字溯源 | ☐ | 独立重跑因子数核对：`len(A.FACTOR_FUNCS)=101`、`len(C.FACTOR_FUNCS)=4`；`factor_source_index.json` 逐条 `formula_sha256_12` 唯一（105/105）；抽 ≥10 条（须含 #1/#42/#54/#101 与学术 4 条）核对索引 `lineno` 与 `src/factors/alpha101.py` 实际 `def` 行一致；学术 4 因子登记文献/DOI 在 `academic_classic_registry.py` 可查 |
| V3 | 纯日内 #42/#54 处置 | ☐ | 核 `alpha101_042` / `alpha101_054` 签名含 `lag: int = 0` 参数、`lag=1` 路径可运行（守门人实测输出 Series、`attrs["degraded_xs"]="rank"`）；KEPT_WITH_CAVEAT 标注在注册表与 docstring 双处在位；**不剔除口径与派单 §三「剔除或延迟一日标注」二选一相符** |
| V4 | 零第三方框架 | ☐ | 独立 grep `^\s*(import|from)\s+(qlib|worldquant|alphalens|zipline)` 于两实现文件须 0 命中（守门人实测 OK）；仅 numpy+pandas 依赖 |
| V5 | 零越权 | ☐ | 生产库按 DE-077 锚点 `data/fingerprint_after_de077_20261118_125725.json` 口径独立重算：34 表行数零偏离、`data_source_registry` md5=`d7335738c92353e6c7d384971833d76e` 与锚点一致（守门人按 `scripts/de077_registry_admission_update.py::table_fingerprint` 原口径实测一致；**注意口径**＝`ORDER BY name` 七列 `x or ""` 拼接 md5，`select *` 口径会假阳性）；registry 内 `alpha101`/`academic` 行=0；OOS（≤2026-11-06）未触碰；未判任何 admitted；交付件无「已放行/已准入」越界表述（守门人实测 0 命中） |
| V6 | 全量单测不降 | ☐ | 独立跑 `FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q`：须 **≥361 passed / 0 failed**（开发自述 361=285 基线+48 L2+6 bridge+22 新增；基线零回退为硬条件）；排查无 skip/xfail/删除/断言弱化 |
| V7 | 截面退化口径铁律 | ☐ | 核 `xs=None` 默认路径输出 `attrs["degraded_xs"]` 标注在位；`docs/source_verification_dev.md` §四 与交付件 §三 均明示「退化结果不得用于 gate1 准入」、`SL-AR-005` 接验证引擎必须注入 `CrossSection`；抽 1 因子（建议 #1，含 rank/correlation 截面算子最多）对拍注入版与退化版输出确有差异 |

## 三、双交付件注记（须留痕）

同单存在两份交付件：`交付-SL-DEV-027-Alpha101_学术4补源-开发.md`（11:54，170 行）与 `交付-SL-DEV-027-第1轮-开发.md`（12:48，101 行，权威版）。两版口径一致（101+4、pending、#42/#54 KEPT_WITH_CAVEAT、零越权），无互相矛盾结论。报告中如实登记双版本并存事实即可，不判返工；若发现两版有实质矛盾 → 判「不闭环·返工」并要求开发合并。

## 四、返工判定标准

任一 V 项 FAIL、或发现公式体被改动（哈希对不上索引）、生产库/注册表有任何本单写入、判了任何 admitted、有 skip/xfail/断言弱化、退化口径铁律缺失、或出现越界放行表述 → 报告写明定位并判「不闭环·返工」。仅数字级可疑但不影响结论 → 可 PASS 带附注（参照 QA-020/021 先例）。

## 五、报告落盘要求

- 文件名：`流转/复核报告-SL-QA-024-独立复核-SL-DEV-027-测试质量.md`；
- 首屏必含「产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）」+ 独立重跑命令清单（R11 三机械校验之一）；
- mtime 必须晚于本复核单。

## 六、闭环后预留（归属明确，不越界代决）

| 项 | 归属 |
|---|---|
| SL-DEV-027 闭环校验与台账回写 | 守门人 |
| 追加第一段验证（105 因子 gate1+BH-FDR，产出《基准因子成绩单》刷新及格线） | 守门人另立 `SL-AR-005`（派单权在守门人；执行归架构/验证引擎） |
| Alpha#42/#54 是否纳入白名单、lag=0/1 口径选择 | 守门人结合第一段验证结果与实盘可得性判定（gate1 时） |
| 本单 R6 试验计数 | +0/+0（工程移植单，非检验单；第一段验证启动时才计入） |

**依据**：派单 `SL-DEV-027` 验收清单 V1~V5 + 本单扩展 V6/V7；`04-协议格式.md` §5；`01-红线与约束.md` R1/R5/R11；`流转/00-说明.md` 附四写入纪律；台账 `SL-127`（守门人粗评）。
