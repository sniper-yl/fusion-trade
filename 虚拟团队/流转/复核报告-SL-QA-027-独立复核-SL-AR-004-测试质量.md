# 复核报告 · SL-QA-027 · 独立复核 SL-AR-004（GTJA191 公式源补源 · 架构层）· 测试质量

> **产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）**
> 本报告严格按 R11 独立复核要求：取证逻辑全部由 QA 会话自写并执行，未采信守门人粗评（台账 `SL-134`）与架构自述（交付件 §零/§三）。全程只读（生产库 `mode=ro`；产物目录只读）。取证产物隔离在 `data/slqa027/`（脚本 `qa_verify.py` + 证据 `qa_evidence.json`），不覆盖架构产物、不改 `src/`、不触样本外。

## 独立重跑命令清单（R11 三机械校验之一）

```bash
# 1. QA 取证主脚本（全部 V1~V8 独立重跑）
"C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe" data/slqa027/qa_verify.py
# 2. 注册表自检
"C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe" -c "from src.factors.gtja191_registry import verify_registry_integrity; print(verify_registry_integrity())"
# 3. source_map 完整性
"C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe" -c "import json; d=json.load(open('src/factors/gtja191_source_map.json',encoding='utf-8')); print(len(d),'entries, formula_ok:',all(v['formula'].strip() for v in d.values()))"
# 4. 纯日内剔除清单
"C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe" -c "import json; d=json.load(open('src/factors/gtja191_pure_intraday_exclusion.json',encoding='utf-8')); print('rejected:',d['rejected'],'kept:',d['kept_with_caveat'])"
# 5. 指纹对拍（mode=ro 原口径重算 vs DE-077 锚点）
"C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe" -c "import sqlite3,hashlib; c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True); rows=c.execute('SELECT name,kind,cover_start,cover_end,frequency,quality_status,notes FROM data_source_registry ORDER BY name').fetchall(); print(hashlib.md5(chr(10).join('|'.join(str(x or '') for x in r) for r in rows).encode()).hexdigest())"
```

---

## 一、复核对象与边界

| 项 | 内容 |
|---|---|
| 复核对象 | `流转/交付-SL-AR-004-GTJA191_Alpha101补源-架构.md`（mtime 19:56:08） |
| 产物 | `src/factors/gtja191_registry.py`、`gtja191_source_map.json`、`gtja191_pure_intraday_exclusion.json`、`docs/source_verification_arch.md` |
| 前置 | 派单 SL-AR-004（含 R7 更正注记 6 项，守门人 15:2x 追加）；台账 SL-132/SL-123/SL-131 |
| 性质 | 源核验/规范设计单，**不判 gate、不触样本外、不写生产库**（暂存区 `admission: pending`） |

---

## 二、V1~V8 逐项取证结果（全部 PASS）

### V1 · 产物全落地 ✅
- 四件产物全部在位（sizes：registry 33,659 B / source_map 222,669 B / exclusion 439 B / 核验报告 8,530 B）。
- **`verify_registry_integrity()` 独立调用**返回：`count=191, expected=191, unique=True, all_present=True, all_have_formula=True, all_have_inputs=True, all_have_source_url=True`——六项机械校验全过。

### V2 · 因子数 191 ✅
- `gtja191_source_map.json` 键数实测 **191**；`ids_exact_match=True`（`gtja191_001`~`gtja191_191` 全序、无跳号、无重复）。
- `all_have_formula_nonempty=True`；`formula_empty_count=0`。

### V3 · 来源溯源完整 ✅
- **全量 191 条**（非抽样）对 9 个溯源字段逐一检查，缺失计数均 **0**：`source_url`/`source_file`/`source_protocol`/`pdf_source`/`pdf_sha256`/`dolphindb_script`/`dolphindb_sha256`/`formula_sha256_12`/`input_fields`。
- 抽 32 因子（首 8 + 中 16 + 尾 8，覆盖 `001`~`191`）逐字段实测全部非空。
- **来源唯一性**：`source_protocol` 全量 191 条单一取值 `DolphinDB gtja191Alpha module (MIT-compatible, verified 2026-07-11)`；`library` 单一取值 `GTJA191`——单一可信源，符合照搬口径。
- **无 `适配/原创` 关键词**（全量 source_protocol/library/source_entry 三字段扫描 0 命中）。

### V4 · 纯日内处置 ✅
- `gtja191_pure_intraday_exclusion.json`：`rejected=[]`、`kept_with_caveat=[]`、note/last_verified 完整。
- `source_map` 逐因子 `intraday_status` 分布实测 **`{'DAY_FREQ_OK': 191}`**（全量无第三种）。
- 口径与 Alpha101 先例（二选一）一致——本单为「全量 DAY_FREQ_OK」分支，无 rejected/kept 条目。

### V5 · 零越权边界 ✅
- **生产库 mtime `2026-11-18 12:58:21`**——与 DE-077 锚点基线一致，本单无写入。
- **registry md5 原口径重算**（QA 自写：七列 `name/kind/cover_start/cover_end/frequency/quality_status/notes`、`|` 拼接、`\n` 行间、`ORDER BY name`）＝ `d7335738c92353e6c7d384971833d76e`，**与 DE-077 锚点逐字一致**。
- **34 表行数零偏离**（重算与锚点逐表行数全等）；`gtja_registry_rows=[]`（GTJA191 未进 registry，本单不写库）；`alpha101_registry_rows=[]`。
- **OOS 封存线 `2026-11-06` 未引入代码**（三个 GTJA191 产物 grep 0 命中）。
- **零第三方框架 import**（qlib/worldquant/dolphindb/alphalens/zipline/backtrader/empyrical 全部 0 命中）。
- **alpha101 产物未被本单覆盖**：`alpha101.py` mtime 11:48:14、`alpha101_registry.py` mtime 12:45:53，**均早于本单交付 19:56:08**——R7 注记 2（Alpha101 已闭环、架构不得重复创建/覆盖）执行成立。

### V6 · 诚实表述 ✅
- 越界表述 grep **全 0 命中**：`已放行=0`、`已通过 gate=0`、`已准入=0`、`存活比例=0`、`admitted=1=0`。
- 核验报告 §五 高风险清单在位（7 类：拼写/括号歧义/回归/递归状态/市场基准/极值累计/参考实现需审计，逐项列出涉及因子与处置）。
- 交付件 §十一 明确「**不为出成果放宽口径、不隐瞒风险点**」；`admission: pending` 全文在位。

### V7 · R7 注记执行 ✅
- **范围收缩**：交付件仅 GTJA191 一段；Alpha101 标注「❌ 作废执行」+「已闭环」；无新 alpha101 产物（见 V5）。
- **纯日内二选一对齐 Alpha101 先例**：rejected/kept 双空（V4）+ source_map 逐因子 `intraday_reason` 引用 Alpha101 先例处置路径。
- **后续链 SL-AR-006**（非 005）：交付件 §七 明确由守门人另立 `SL-AR-006`（263+191→454）；§十 注记 4 写明「GTJA191 不并入 005」。
- **命名空间隔离**：仅 `gtja191_*` + `source_verification_arch.md`；`docs/source_verification_dev.md` 完好在位未被同名覆盖。

### V8 · mtime 正序 ✅
| 文件 | mtime |
|---|---|
| 派单-SL-AR-004 | 15:26:34 |
| 交付-SL-AR-004 | 19:56:08 |
| 复核单-SL-QA-027 | 20:18:24 |
| 本复核报告（落盘时校验） | **落盘时间** |

`order_ok_pre=True`（派单<交付<复核单），`self_is_latest_among_inputs=True`；本报告落盘时将晚于复核单 20:18:24。

---

## 三、红线与约束逐条

| 项 | 判定 | 依据 |
|---|---|---|
| R1 前视偏差 | ✅ | 公式只用 t 日及之前数据；OOS 线未引入代码 |
| R5 零越权 | ✅ | mode=ro；DB mtime 不变；registry md5==锚点；34 表零偏离；GTJA191 未进 registry |
| R7 追加不删原文 | ✅ | 交付件 R7 注记为追加式（§十） |
| R11 真独立 | ✅ | 本报告由测试/质量会话独立重跑产出；取证脚本 `data/slqa027/qa_verify.py` 与架构产物隔离 |
| C1 不触样本外 | ✅ | OOS 2026-11-06 未引入代码 |
| C8 功能点不留尾巴 | ✅ | 高风险清单、纯日内处置、后续链 SL-AR-006 全部闭环 |

**红线触碰 0、约束违反 0、功能缺陷 0。**

---

## 四、返工判定

**无。** V1~V8 全部 PASS，无任何机械判据触发返工条件（复核单 §三）。

---

## 五、附注（数字级/提示级，不判返工）

### F-1 · 复核单 V3 预期字段名 `source_tier` 与实际字段名不一致
- 复核单 §二 V3 写「`source_tier` 无 `适配/原创`」，但实际 `source_map` **无 `source_tier` 字段**——溯源分类用 `source_protocol`/`library`/`source_entry` 三字段承载（见取证脚本 V3 段：`source_tier_field_exists=False`）。
- **影响**：仅字段命名口径差异；QA 按 `source_protocol/library/source_entry` 三字段扫描「适配/原创」关键词，0 命中，判定成立。**建议**后续 QA 单模板将 `source_tier` 更正为 `source_protocol + library`（不打回本单）。

### F-2 · PIE note 文字为「均为日频可算」非字面「全量 DAY_FREQ_OK」
- 复核单 §二 V4 判据写「note 含『全量 DAY_FREQ_OK』」，实际 `pure_intraday_exclusion.json` 的 `note` 字段文字为「**191 因子均为日频可算**」（无字面 `DAY_FREQ_OK`）。
- **影响**：语义完全等价（「均为日频可算」＝「全量 DAY_FREQ_OK」）；且 `DAY_FREQ_OK` 字面在全量 `source_map.intraday_status` 中出现 191/191、在核验报告 §六 表格中出现——三处覆盖，判定成立。**建议**后续复核单判据措辞统一（不打回本单）。

### F-3 · 高风险公式清单为**识别级**非**验证级**
- 核验报告 §五 列 7 类高风险（拼写/括号歧义/回归/递归状态/市场基准/极值累计/参考实现需审计），每项状态均为「✅ 已识别」+ 处置路径（如 Alpha143 需 `accumulate`/状态机）。
- **性质说明**：本单为架构层源核验/规范设计，**不要求**在架构层完成实现级回归验证——QA 确认清单完整、逐项已列处置路径、留待开发移植时配合合成样例回归（交付件 §十一「诚实留白」段落亦如实披露）。符合派单性质，不构成缺陷。

---

## 六、结论

**SL-QA-027 独立复核结论＝放行。**

- V1~V8 全部 PASS（8 项机械判据、独立重跑全部取证脚本，未采信守门人粗评与架构自述）。
- 191 因子源核验完整、溯源零缺失、纯日内全量 `DAY_FREQ_OK`、零越权（registry md5==DE-077 锚点、34 表零偏离、OOS/第三方/alpha101 全部未触）、诚实表述、R7 注记全执行、mtime 正序。
- 附注 3 项（F-1 字段名口径/F-2 note 措辞/F-3 高风险识别级性质），均不构成返工条件。

---

## 七、闭环后归属（不越界代决）

| 项 | 归属 |
|---|---|
| SL-AR-004 闭环校验与台账回写 | 守门人 |
| 开发层移植（`gtja191_registry.py` → `src/factors/gtja191.py`） | 开发会话（另立开发单） |
| 高风险公式实现级回归（合成样例） | 开发移植时回写 + 守门人确认 |
| 454 合并池及格线刷新 | 守门人另立 `SL-AR-006` |
| R6 试验台账 | +0/+0（源核验/规范设计单，非检验） |

---

*测试/质量 · SL-QA-027 · 2026-11-18 · 独立复核 SL-AR-004 · 结论=放行（附注 3 项，均不返工）· 取证产物 `data/slqa027/qa_verify.py` + `qa_evidence.json`（与架构产物隔离）*
