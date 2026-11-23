# 复核报告 · DS-DE-062 SSE 补数段 rqye 填 0 更正 · 独立只读复核（测试/质量）

> **产出会话**：测试/质量（独立复核，非 PM/守门人自兼、非编排子代理）
> **对应交付件**：`虚拟团队/流转/交付-DS-DE-062-SSE补数段rqye填0更正-数据工程.md`（数据工程，mtime 2026-11-15 15:52）
> **对应派单**：`虚拟团队/流转/派单-DS-DE-062-SSE补数段rqye填0更正-数据工程.md`（台账 #186，mtime 2026-11-15 14:11）
> **报告时点**：2026-11-15 18:0x
> **性质**：独立只读复核，不改任何交付原文，不写任何库，不判准入/ gate，不触样本外，不占 DS-QA-### 编号
> **边界**：不改 `src/`、不改注册表、不触样本外；仅 `mode=ro` 直查 `data/store_sys_margin.db` 与留痕文件

---

## 一、零越权取证（复核前置）

本复核**只读**：未改交付件、未改数据字典/说明书原文、未写任何库、未构造因子、未判准入/ gate、未触样本外。复核脚本 `data/slqa062/qa_sl062_readonly.py` 以 `file:...?mode=ro` 连接生产库，产物仅落 `data/slqa062/`，不覆盖开发产物。

---

## 二、逐项直查复核（mode=ro，对交付件 §3 预期）

| # | 复核项 | 预期 | 独立实测 | 判定 |
|---|---|---|---|---|
| 1 | SSE `exchange_sse` 段 `rqye` 全为 NULL | 7,865 | 7,865 | ✅ |
| 2 | SSE `exchange_sse` 段 `rqye = 0` 行数（自证假值消除，新增核查项） | 0 | 0 | ✅ |
| 3 | 原 `rqyl>0 ∧ rqye=0` 矛盾行消除（排除对拍字段实际落库值核查） | 0 | 0 | ✅ |
| 4 | `sys_margin_stock_daily_hist` 行数不变（语义修正，非增量） | 6,191,751 | 6,191,751 | ✅ |
| 5 | 东财主源段 SSE `rqye=0` 零不动 | 443,038 | 443,038 | ✅ |
| 6 | SZSE 段 `rqye=0` 零不动 | 611,281 | 611,281 | ✅ |
| 7 | 其余 4 表零污染 | 全 match | 全 match | ✅ |

**小结**：7/7 全通过。

---

## 三、新增核查项：排除对拍字段实际落库值核查

落实监督者 §F-1 裁决「排除≠未写」。交付中被排除对拍的字段 `SSE 段 rqye`，已补查其实际落库值：

| 检查项 | 独立实测 | 预期 | 说明 |
|---|---|---|---|
| `exchange_sse` 段 `rqye IS NULL` | 7,865 | 7,865 | SSE 段 rqye 全为缺失，非填 0 |
| `exchange_sse` 段 `rqye = 0` | 0 | 0 | 原硬编码 0 已全部置 NULL，不存在「排除对拍却仍留 0」盲区 |
| `exchange_sse` 段 `rqyl>0 ∧ rqye=0` | 0 | 0 | 原 6,748 行行内自证假值全部消除 |
| `exchange_sse` 段 `rqye` 非 NULL 且非 0 | 0 | — | SSE 段 rqye 不存在真实非零值，落库语义干净 |

**结论**：排除对拍字段 `rqye` 的实际落库值与「SSE 段恒 NULL」口径一致，**不存在「排除≠未写」盲区**。

---

## 四、六步留痕与口径登记核对

| 留痕项 | 路径 | 独立核对结果 | 判定 |
|---|---|---|---|
| 改前指纹 | `data/de062/fingerprint_before_de062.json` | 5 表，hist 77f70a61…/6,191,751 行，as_of 16:00:58 | ✅ 存在 |
| 改后指纹 | `data/fingerprint_after_de062.json` | 5 表，hist a9bbb545…/6,191,751 行，as_of 16:01:07，db_md5=`3c42451d…`（与当前主库一致） | ✅ 存在 |
| 差异报告 | `data/de062/fingerprint_diff_de062.json` | 仅 `sys_margin_stock_daily_hist` 变化（md5 变、行数不变），其余 4 表 unchanged | ✅ 与主库直查一致 |
| 副本验证 | `data/de062/replica_validation_de062.json` | all_pass=true，改后 NULL=7865/rqye=0=0/东财段 443,038 | ✅ 与主库直查一致 |
| 主库校验 | `data/de062/main_validation_de062.json` | 同上，直接主库验证 | ✅ 与主库直查一致 |
| 备份清单 | `data/backup_de062/backup_manifest_de062.json` | clean=true，src/dst md5 相等（`3c42451d…`），与更改前主库 md5 一致 | ✅ |

**SL-009/数据字典口径**：`虚拟团队/数据字典.md` L26 已新增 `rqye` 字段契约行——「SSE 市场：交易所官网接口不返回融券余量金额，rqye 恒 NULL（缺失置 NULL，禁填 0）；东财主源段：真实数值或 NULL，与 rzye/rqyl 独立；恒等式 `rzrqye = rzye + rqye` 仅对东财段成立」。口径在文，且上文未改（仅新增登记，未覆盖原有内容）。`虚拟团队/流转/说明书-数据底座基线-架构.md` L265 已改「五步强制手续」（SL-067 追加主源失败兜底），与交付件 §2.3 一致。

---

## 五、R11 时序与纪律

| 项 | 时点 | 判定 |
|---|---|---|
| 派单 | 2026-11-15 14:11 | — |
| 交付件 | 2026-11-15 15:52 | — |
| 本复核报告 | 2026-11-15 18:0x | ✅ 报告 mtime 晚于交付件 |

---

## 六、最终判定

### ✅ 放行

**理由**：
1. 7 项直查复核全达成（SSE 段 rqye 全 NULL 7,865 行、rqye=0 归 0、行数不变、东财段零不动、SZSE 零不动、4 表零污染）；
2. 新增核查项「排除对拍字段实际落库值核查」通过——SSE 段 rqye 实际落库值为 NULL，不存在「排除对拍却仍留 0」盲区；
3. 六步留痕（前后指纹、差异报告、副本验证、主库校验、新锚点、备份清单）齐全且与主库直查逐项一致；
4. SL-009/数据字典口径登记在文且上文未改；
5. 零越权（mode=ro 只读、不改任何交付原文、不写库、不判准入/ gate、不触样本外）；
6. R11 时序链完整（派单 14:11 → 交付 15:52 → 报告 18:0x）。

**DS-DE-062 通过独立只读复核，可交 PM 做结案前三问机械校验后回写索引 #186 闭环。**

---

## 七、移交项（边界外，归属明确）

| 移交项 | 归属 | 说明 |
|---|---|---|
| 结案前三问机械校验 + 索引 #186 回写 | PM | R11 机械校验：mtime 正序 / 独立署名 / 可复跑证据 |
| 下游对 `rzrqye = rzye + rqye` 恒等式的 SSE 段 NULL 安全处理 | 数据工程（后续单） | 交付件 §8 遗留风险，本单不改下游代码 |

> 以上移交项均**边界外**，本复核不越界代决。本单不判准入、不判 gate、不触样本外、不改 R6 计数。

---

## 八、可复跑证据（供第三方独立复核）

| 证据 | 复跑命令/方法 |
|---|---|
| 只读 SQL 直查 | `sqlite3 "file:D:/文档/WorkBuddy/FusionTrader/data/store_sys_margin.db?mode=ro"` 执行交付件 §3.1 的 7 条 SQL（预期值见本报告 §二） |
| 独立复核脚本输出 | `C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe data/slqa062/qa_sl062_readonly.py` → `data/slqa062/qa_report.json`（all_pass=true，7 项 check 全 true） |
| 六步留痕直查 | 读 `data/de062/fingerprint_before_de062.json`、`fingerprint_diff_de062.json`、`replica_validation_de062.json`、`main_validation_de062.json`、`fingerprint_after_de062.json`、`backup_de062/backup_manifest_de062.json` |
| 数据字典口径 | 读 `虚拟团队/数据字典.md` L26 `rqye` 字段契约行 |
| 说明书五步 | 读 `虚拟团队/流转/说明书-数据底座基线-架构.md` L265 |

---

*测试/质量独立复核会话出具 · 2026-11-15 18:0x · DS-DE-062 SSE 补数段 rqye 填 0 更正独立只读复核 · 只读零越权、不判准入、不判 gate、不触样本外、不占 DS-QA-### 编号*
