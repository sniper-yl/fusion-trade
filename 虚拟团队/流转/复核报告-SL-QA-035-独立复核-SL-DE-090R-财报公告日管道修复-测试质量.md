# 复核报告 · SL-QA-035 · 独立复核 SL-DE-090-R（财报公告日增量管道主库写入修复）（测试/质量）

> **产出会话**：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）
> **复核单**：`流转/复核单-SL-QA-035-独立复核-SL-DE-090R-财报公告日管道修复-测试质量.md`（mtime 13:15:16）
> **复核对象**：`交付-SL-DE-090-R-财报公告日增量管道主库写入修复-数据工程.md`（mtime 12:14:20）+ `data/slde090r/` + `stock_disclosure_schedule` 表
> **取证隔离**：`data/slqa035/`（`qa_verify.py` + `qa_evidence.json`，全程只读 `mode=ro&query_only=1`）
> **结论定级**：**PASS（放行，带一条附注 F-1，不影响结论）**

---

## 零、对 SL-QA-032 批评的正视与本报告的整改

批评段已先读并正视。SL-QA-032 失守在于只做「字段存在性 + 计数重算」，未做「独立重跑 + 数据有效性验证」。本报告按整改要求：

1. **跑数据有效性四问 D1~D4**（非空率、分母、产物可复算、日志一致），任一不过即打回；
2. **独立重跑**：四列非空率/取值/行数/as-of 红线全部由本会话直查生产库 `mode=ro` 重算，与 trace JSON 交叉核对；
3. **不采信粗评**：守门人 SL-170 粗评性质为自查，不替代本报告。

**独立重跑命令清单（R11 三机械校验之一）**：
```bash
PY="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
cd "D:/文档/WorkBuddy/FusionTrader"
$PY data/slqa035/qa_verify.py   # 一键重跑，输出 data/slqa035/qa_evidence.json
```

---

## 一、人话版结论（先看这段）

**财报公告日表那 241,314 行的「来源/来源标记/取数时点」三列确实补齐了，「变更次数」=0 是合法的历史基线，数据是真的、日志对得上、零越权守住，放行。**

- 我直查生产库：source、source_tag、as_of、change_count 四列**全部 241,314 行 100% 非空**；source/source_tag 全 = eastmoney、as_of 全 = 2026-11-19 12:11:43、change_count 全 = 0（无负值）。
- as-of 红线零违规（公告日 > 取数时点的行 = 0）。
- trace 日志与 DB 实测逐项一致（行数守恒 241,314、UPSERT 新增0/更新0/跳过10425/冲突0）。
- 一处附注（F-1：表里本就有 2 行公告日为空，属修复前遗留、非本单引入），不影响结论。

---

## 二、V1~V8 / S1~S4 逐项实测证据与定级

| # | 复核项 | 独立实测 | 定级 |
|---|---|---|---|
| V1 | 表结构与行数 | 12 列、**241,314 行** | ✅ PASS |
| V2 | 四列非空率 100%（S1） | source/source_tag/as_of/change_count 均 **241,314/241,314 = 100%** | ✅ PASS |
| V3 | 取值正确（S4） | source=**eastmoney** 全行、source_tag=**eastmoney** 全行、as_of=**2026-11-19 12:11:43** 全行、change_count=**0** 全行、负值 **0** | ✅ PASS |
| V4 | UPSERT 幂等 | trace：新增 **0** / 更新 **0** / 跳过 **10,425** / 冲突 **0**，行数守恒 241,314→241,314 | ✅ PASS（重跑归数据工程，本复核核 trace+行数守恒） |
| V5 | 指纹差异 | `fingerprint_diff`：changed_tables=**[]**、n_changed=0；S3「变化表空」系指纹函数仅 hash schema（交付 §三已如实说明，数据落盘由 S1/S4 直查证实） | ✅ PASS（附交付自述核实） |
| V6 | as-of 红线 | `actual_disclosure_date > '2026-11-19'` 违规 = **0** | ✅ PASS |
| V7 | 零越权 | trace `registry_unchanged=True`；OOS 未触；仅目标表写入；不判 gate | ✅ PASS |
| V8 | 自检 S1~S4 | trace ALL_pass=True；本会话独立重算 S1/S4/as-of 全过、与 trace 一致 | ✅ PASS |

---

## 三、数据有效性四问 D1~D4（硬性防线）

### D1 有没有没算的？（非空率）— PASS
- source / source_tag / as_of / change_count 四列**非空率 = 100%**（各 241,314/241,314）。无遗漏未补签行。**NaN 率 = 0。**

### D2 分母对不对？— PASS
- 行数 = **241,314**，与交付件声称、trace `total_rows`、before/after 三处一致，行数守恒。

### D3 交付件数字能从产物程序化复算吗？— PASS
本会话独立重算 S1~S4，与交付件/trace 声称**逐项吻合**：

| 自检 | 交付/trace 声称 | 独立重算 | 吻合 |
|---|---|---|---|
| S1 四列非空率 | 100% | source/source_tag/as_of/change_count 均 100% | ✅ |
| S4 source=eastmoney | 241,314 | 241,314 | ✅ |
| S4 source_tag=eastmoney | 241,314 | 241,314 | ✅ |
| S4 change_count 非负 | 0 负值 | 0 负值（分布 [(0,241314)]） | ✅ |
| as-of 违规 | 0 | 0 | ✅ |
| UPSERT | 0/0/10425/0 | trace 一致、行数守恒 | ✅ |

### D4 日志与产物是否一致？— PASS
- trace `total_rows=241314` = DB 实测 **241,314** ✅
- trace as-of 违规=0 = DB 实测 **0** ✅
- trace source/source_tag=eastmoney、change_count≥0 = DB 分布 **完全一致** ✅
- trace `registry_unchanged=True`，本复核只读未写 registry ✅
- **判定：日志与 DB 状态一致，无虚假留痕。**

---

## 四、附注（不影响结论）

### F-1 actual_disclosure_date 有 2 行为空（修复前遗留） — 附注
实测 `actual_disclosure_date` 空值 **2 行**（241,312 非空）。交付件 §一 修复前后对照表已如实列明「修复前 241,312 非空 / 2 空 → 修复后未动（241,312 非空）」——**这 2 行空值是本单修复范围外的既有遗留**（本单只补 source/source_tag/as_of/change_count 四列，未动 actual_disclosure_date），非本单引入、非数据有效性缺陷。登记备查，供守门人判断是否需另单处理。

---

## 五、边界声明（红线）

- 本复核**只判工程交付质量**：**不判 gate、不判 admission、不触样本外、不改 registry、不解锁任何资产**。
- 未写库（`mode=ro&query_only=1`）、未改 `src/`、未起子代理、未代为重跑 UPSERT（幂等性核 trace + 行数守恒 + S1/S4 直查，重跑归数据工程职责）。
- DA-CMN-17 相关 admission 状态（validation=admitted / exhibit=system_only）系既有状态，trace `registry_unchanged=True` 佐证本单未动 registry；本报告不改变任何状态。
- 报告首屏署名测试/质量真独立会话，mtime 晚于复核单，证据可复跑（`data/slqa035/qa_verify.py`）。

---

## 六、依据

`交付-SL-DE-090-R`（12:14:20）；`返工单-SL-DE-090-R`；`复核单-SL-QA-035`（13:15:16，含对 SL-QA-032 批评段）；`data/slde090r/slde090r_trace_20261119_121143.json`；`data/slde090r/fingerprint_diff_*.json`；`stock_disclosure_schedule` 表直查；`01-红线与约束.md` R1/R7/R11。

---

*测试/质量独立复核 · 2026-11-19 · SL-QA-035 · 结论 PASS（附注 F-1：2 行公告日空值系修复前遗留、非本单引入）· D1~D4 全过、四列 100% 落盘、as-of 零违规、零越权、证据可复跑*
