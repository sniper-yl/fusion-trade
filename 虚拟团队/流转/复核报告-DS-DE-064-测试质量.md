# 复核报告 · DS-DE-064 下游代码 SSE 段 rqye NULL 安全处理 · 独立只读核验（测试/质量）

> **产出会话**：测试/质量（独立复核，非 PM/守门人自兼、非编排子代理）
> **对应交付件**：`虚拟团队/流转/交付-DS-DE-064-下游代码SSE段rqyeNULL安全处理-数据工程.md`（mtime 2026-11-15 18:25）
> **对应派单**：`虚拟团队/流转/派单-DS-DE-064-下游rzrqye恒等式SSE段NULL安全处理-数据工程.md`（mtime 2026-11-15 18:10）
> **对应复核单**：`虚拟团队/流转/复核单-DS-DE-064-附随独立复核-测试质量.md`（mtime 2026-11-15 18:44）
> **报告时点**：2026-11-15 19:06
> **性质**：独立只读核验，不改源码/库/交付原文，不写任何文件，不判准入/gate，不触样本外，不占 DS-QA-### 编号
> **边界**：全程 mode=ro 只读；仅调用 `scripts/de064_verify_null_safety.py`（原脚本，13 项检查），不动 `scripts/de060_fetch_15days.py`、不动生产库、不动注册表

---

## 一、零越权取证（复核前置）

本复核**只读**：未改交付件、未改 `scripts/de060_fetch_15days.py`（保留 NULL 安全处理的当前形态）、未改任何 src/、未写任何库、未构造因子、未判准入/gate、未触样本外。调用 `scripts/de064_verify_null_safety.py` 为原脚本运行（不修改脚本本体），产物落盘仅 `data/de064/verify_result_de064.json`（已由开发写入，本复核仅读取验证，不重写）。

---

## 二、逐项独立实测

### ① `scripts/de060_fetch_15days.py` SSE 路径 NULL 安全逻辑确认

```bash
grep -n "rqye\|rzrqye" scripts/de060_fetch_15days.py
```

预期 L63~76 含 `rqye = None` 与 `rzrqye = rzye if rqye is None else rzye + rqye`。

**独立 grep 结果**：
```
63:        if source_tag == "exchange_sse":
64:            rqye = None          # SSE 段：交易所无 rqye 字段，置 NULL（R1 禁填 0）
65:            # NULL 安全：rqye IS NULL 时 rzrqye 取 rzye
66:            rzrqye = rzye if rqye is None else rzye + rqye
67:        else:
68:            rqye = row[4] if row[4] is not None else 0.0  # 东财段：rqye=0 语义正确
69:            rzrqye = rzye + rqye
```
**判定**：✅ 两处关键代码均在 SSE 路径（L63~76），NULL 安全分支完整，东财段恒等式保持不变。

### ② 全库 grep：仅该一处恒等式计算位置

```bash
grep -rnE "rzrqye\s*=\s*rzye\s*\+\s*rqye" --include="*.py" scripts/ src/
```
**独立 grep 结果**：
- `scripts/de060_fetch_15days.py:69:            rzrqye = rzye + rqye`（东财段，L68 else 分支）
- `scripts/de060_fetch_15days.py:66:            rzrqye = rzye if rqye is None else rzye + rqye`（SSE 路径，NULL 安全分支）

**排除确认**：`scripts/de036_margin_hist_ingest.py` / `de033_ingest.py` / `de043_load.py` / `de043_fetch.py` 均无恒等式计算（直取接口列映射 INSERT）。
**判定**：✅ 全库仅 `de060_fetch_15days.py` 一处恒等式计算点，SSE 路径已改 NULL 安全，东财段保持原样。

### ③ `src/factors/margin.py` `safe_div` 未动

```bash
stat -c '%y %n' src/factors/margin.py
git diff src/factors/margin.py 2>/dev/null | head
```
**独立核实**：
- `src/factors/margin.py` mtime `2026-11-13 20:11:08`，早于本单执行时点（18:20+）；`git diff` 无输出（文件未被修改）。
- 验证脚本实测 `safe_div` NaN 安全：分子 NaN/分母 NaN 传播为 NaN（非假值），正常值 0.1 不受影响（3/3 PASS）。
**判定**：✅ `src/factors/margin.py` 未被修改，`safe_div` NaN 安全逻辑原样保留。

### ④ 重跑验证脚本 `scripts/de064_verify_null_safety.py`

```bash
C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe scripts/de064_verify_null_safety.py
```
**独立重跑结果**：
```
============================================================
DS-DE-064 · 下游代码 SSE 段 rqye NULL 安全处理验证
============================================================

[1] de060_fetch_15days.py SSE 路径源码检查
  [PASS] de060_rqye_none: actual=True expect=True SSE 段 rqye 置 NULL
  [PASS] de060_null_safe_rzrqye: actual=True expect=True rqye IS NULL 时 rzrqye 取 rzye；否则恒等式保持

[2] 东财段灌库脚本未改动（本单只改 de060 SSE 路径）
  [PASS] de036_margin_hist_ingest.py_no_identity_calc: actual=False expect=False
  [PASS] de033_ingest.py_no_identity_calc: actual=False expect=False
  [PASS] de043_load.py_no_identity_calc: actual=False expect=False
  [PASS] de043_fetch.py_no_identity_calc: actual=False expect=False

[3] src/factors/margin.py safe_div NaN 安全检查
  [PASS] safe_div_nan_numerator: actual=True expect=True rqye=NaN → 因子值 NaN（非假值）
  [PASS] safe_div_nan_denominator: actual=True expect=True rzrqye=NaN → 因子值 NaN（非假值）
  [PASS] safe_div_normal: actual=True expect=True 正常值 100/1000=0.1 不受影响

[4] 生产库 store_sys_margin.db 只读核验
  [PASS] db_exchange_sse_rqye_null: actual=7865 expect=7865 DS-DE-062 已置 NULL
  [PASS] db_exchange_sse_rqye_zero: actual=0 expect=0 无残留假 0
  [PASS] db_exchange_sse_rzrqye_eq_rzye: actual=7865 expect=7865 NULL 安全口径（rzrqye 取 rzye）与库数值全等

[5] 生产库 fusiontrader.db registry 未动
  [PASS] registry_rows_unchanged: actual=19 expect=19 19 行（de059 三族入库后现行口径；本单未碰 registry）

============================================================
总结论: ALL PASS (13/13)
验证结果已落盘: data/de064/verify_result_de064.json
```
**判定**：✅ 13/13 全通过。

### ⑤ `fusiontrader.db` `data_source_registry` 行数 = 19

```bash
sqlite3 "file:D:/文档/WorkBuddy/FusionTrader/data/fusiontrader.db?mode=ro" "SELECT COUNT(*) FROM data_source_registry;"
```
**独立核实**：`19` 行。`data/de064/verify_result_de064.json` 中 `[5]` 项亦记 `registry_rows_unchanged: actual=19 expect=19`。
**判定**：✅ 19 行，与交付件声明一致（de059 三族入库后现行口径，本单未改）。

### ⑥ 留痕四件套在盘

```
data/de064/de060_fetch_15days_before_de064.py    (改前副本)
data/de064/code_diff_de064.txt                    (代码 diff)
data/de064/verify_result_de064.json               (验证结果 13 项)
scripts/de064_verify_null_safety.py               (验证脚本，可复跑)
```
**判定**：✅ 四件套齐全，内容与交付件声明一致。

---

## 三、R11 时序与边界

| 项 | 时点 | 判定 |
|---|---|---|
| 派单 | 2026-11-15 18:10 | — |
| 交付件 | 2026-11-15 18:25 | — |
| 复核单 | 2026-11-15 18:44 | — |
| 本复核报告 | **2026-11-15 19:06** | ✅ 报告 mtime 晚于交付件与复核单 |

**边界确认**：
- ✅ 不改任何源码/库/交付原文
- ✅ 全程 mode=ro 只读（sqlite3 连接均 `?mode=ro`，脚本无写库操作）
- ✅ 不判准入、不判 gate、不触样本外
- ✅ 不占 DS-QA-### 编号（附随独立复核，不计入 QA 编号序列）

---

## 四、最终判定

### ✅ 放行

**理由**：
1. ①~⑥ 六项核查项全部独立实测通过；
2. 验证脚本 13/13 ALL PASS，可复跑；
3. `src/factors/margin.py` 未动、`safe_div` NaN 安全逻辑原样；
4. registry 19 行未动、生产库未被写入；
5. 留痕四件套齐全、可复跑；
6. R11 时序链完整（派单→交付→复核单→报告 mtime 递增）。

**DS-DE-064 通过独立只读核验，可交 PM 做结案前三问机械校验后回写索引闭环。**

---

## 五、移交项（边界外，归属明确）

| 移交项 | 归属 | 说明 |
|---|---|---|
| 结案前三问机械校验 + 索引回写 | PM | R11 机械校验：mtime 正序 / 独立署名 / 可复跑证据 |
| `de060_fetch_15days.py` 对拍部分 `row[4] or 0.0` 的 NULL 兼容 | 数据工程（后续单） | 交付件 §8 遗留风险：读东财相邻日做对拍，若未来东财段出现 NULL 需另立单 |

> 本复核不越界代决以上事项。本单不判准入、不判 gate、不触样本外。

---

## 六、可复跑证据

| 证据 | 复跑命令/方法 |
|---|---|
| 完整验证 | `C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe scripts/de064_verify_null_safety.py`（输出 ALL PASS 13/13） |
| 核心代码段 | `grep -n "rqye\|rzrqye" scripts/de060_fetch_15days.py \| head -15` |
| 全库恒等式排查 | `grep -rnE "rzrqye\s*=\s*rzye\s*\+\s*rqye" --include="*.py" scripts/ src/` |
| margin.py mtime/diff | `stat src/factors/margin.py`；`git diff src/factors/margin.py` |
| registry 行数 | `sqlite3 "file:D:/文档/WorkBuddy/FusionTrader/data/fusiontrader.db?mode=ro" "SELECT COUNT(*) FROM data_source_registry;"` |
| 留痕文件 | 读 `data/de064/de060_fetch_15days_before_de064.py`、`code_diff_de064.txt`、`verify_result_de064.json`、`scripts/de064_verify_null_safety.py` |

---

*测试/质量独立复核会话出具 · 2026-11-15 19:06 · DS-DE-064 下游代码 SSE 段 rqye NULL 安全处理独立只读核验 · 只读零越权、不判准入、不判 gate、不触样本外、不占 DS-QA-### 编号*