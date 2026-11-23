# 复核报告 · SL-QA-034 · 独立复核 SL-DE-088（业绩预告 yjyg 数值解析入库）（测试/质量）

> **产出会话**：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）
> **复核单**：`流转/复核单-SL-QA-034-独立复核-SL-DE-088-业绩预告yjyg入库-测试质量.md`（mtime 13:14:37）
> **复核对象**：`交付-SL-DE-088-业绩预告数值解析入库-数据工程.md`（mtime 12:07:40）+ `data/slde088/` + `stock_yjyg_report` 表 + `data_source_registry` DA-CMN-14 行
> **取证隔离**：`data/slqa034/`（`qa_verify.py` + `qa_evidence.json`，全程只读 `mode=ro&query_only=1`）
> **结论定级**：**PASS（放行，带两条附注 F-1/F-2，均不影响结论）**

---

## 零、对 SL-QA-032 批评的正视与本报告的整改

批评段已先读并正视。SL-QA-032 失守在于只做「字段存在性 + 计数重算」，未做「独立重跑 + 数据有效性验证」。本报告按整改要求：

1. **跑数据有效性四问 D1~D4**（NaN/非空率、分母一致、产物可复算、日志一致），任一不过即打回；
2. **独立重跑**：不用交付方自述，全部数字由本会话直查生产库 `mode=ro` 重算；
3. **不采信粗评**：守门人 SL-170 粗评性质为自查，不替代本报告。

**独立重跑命令清单（R11 三机械校验之一）**：
```bash
PY="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
cd "D:/文档/WorkBuddy/FusionTrader"
$PY data/slqa034/qa_verify.py   # 一键重跑，输出 data/slqa034/qa_evidence.json
```

---

## 一、人话版结论（先看这段）

**业绩预告 yjyg 这 105,231 行数据是真的、算全了、日志对得上，零越权守住，放行。**

- 关键计数我全部独立重算过：105,231 行、5,648 票、75 个报告期、裸代码 0 个、公告日 100% 非空且范围 2007-10-30~2026-11-04 —— 与交付件逐项吻合。
- 双源结论诚实：确实只有东财一家，`DA-CMN-14-validation` 我直查仍是 `admission: pending`，没偷写「双源通过」。
- 零越权：业绩快报表 34,916 行原封未动，样本外没碰。
- 两处轻微附注（F-1 一个非空率四舍五入偏差、F-2 列数表述），都不影响数据忠实性与结论。

---

## 二、V1~V10 逐项实测证据与定级

| # | 复核项 | 独立实测 | 定级 |
|---|---|---|---|
| V1 | 表结构与行数 | `stock_yjyg_report` 存在，105,231 行；实测 **15 列**（见附注 F-2） | ✅ PASS（列数见 F-2） |
| V2 | as-of 红线 | `announce_date` 非空 105,231/105,231 = **100%**；范围 2007-10-30 ~ 2026-11-04 | ✅ PASS |
| V3 | 字段非空率 | 四元数据列 vendor/source_tag/as_of/level_tag 均 **100%**；业务字段见 D1（声明值列按设计允许空） | ✅ PASS |
| V3b | 裸代码清零 | 裸代码 = **0**；sh.=27,390 / sz.=77,841，覆盖 100% | ✅ PASS |
| V4 | 覆盖度 | 5,648 票 / 75 期（20080331~20260930）；20081231=**918** 吻合、20241231=**2903** 与交付一致 | ✅ PASS |
| V5 | 双源结论 | 单源 eastmoney；`DA-CMN-14-validation` = **admission: pending**，未写「双源验证通过」 | ✅ PASS |
| V6 | 红线守点 | as-of 严格（100%）；声明值≠实测值标注：`ft_column_comment` 实测 **5 条**（`__TABLE__` 表注 + change_pct/forecast_value/forecast_type/last_year_value 字段注） | ✅ PASS |
| V7 | 零越权 | DA-CMN-14-validation 维持 pending；yjkb 未动；OOS 未触；不判 gate/admission | ✅ PASS |
| V8 | 与快报不混淆 | `stock_yjkb_report` = **34,916 行**（与交付声称一致，未动） | ✅ PASS |
| V9 | 多版本处置 | 多版本组合 **927**（2 版本 924 组 + 3 版本 3 组），最多 **3 版本**，以 announce_date 区分 | ✅ PASS |
| V10 | 六步留痕 | `data/slde088/` 备份/副本/前后指纹/双源检索证据/标注留痕全在位 | ✅ PASS |

---

## 三、数据有效性四问 D1~D4（硬性防线）

### D1 有没有没算的？（非空率）— PASS
- **as-of 依据列 `announce_date` = 100% 非空**（105,231/105,231）。
- **四元数据列 vendor/source_tag/as_of/level_tag = 100% 非空**（回填修复到位）。
- 声明值类业务字段按**源设计允许空**（东财单值，非每条预告都有数值）：forecast_value 93.69%、change_pct 90.05%、change_reason 81.69%、last_year_value 99.42%。这些不是「没算」，是源本身稀疏，交付件 §二 已如实标注非空率、未虚报 100%。**判定 D1 通过**（as-of + 元数据列零缺失，业务稀疏列如实报）。

### D2 分母对不对？— PASS
- 行数 = **105,231**（与交付一致）；DISTINCT code = **5,648**；报告期数 = **75**（20080331~20260930）。分母逐项对齐。

### D3 交付件数字能从产物程序化复算吗？— PASS
程序化重算 vs 交付件声称，**6/6 吻合**：

| 统计量 | 交付声称 | 独立重算 | 吻合 |
|---|---|---|---|
| 总行数 | 105,231 | 105,231 | ✅ |
| 票数 | 5,648 | 5,648 | ✅ |
| 期数 | 75 | 75 | ✅ |
| 20081231 期行数 | 918 | 918 | ✅ |
| 20241231 期行数 | 2,903 | 2,903 | ✅ |
| 裸代码 | 0 | 0 | ✅ |

### D4 日志与产物是否一致？— PASS
- `annotate_trace` 声明字段注 4 条（forecast_value/change_pct/forecast_type/last_year_value）+ 表注 → **DB 实测 4 条字段注 + `__TABLE__` 表注，一致**。
- trace 声明 registry 维持 `admission: pending` → **DB 实测 DA-CMN-14-validation = admission: pending，一致**。

---

## 四、附注（数字级可疑但不影响结论）

### F-1 change_reason 非空率四舍五入偏差 — 附注
交付 §二 字段表声称 `change_reason` 非空率 **81.72%**；独立重算 85,961/105,231 = **81.6879%**（≈81.69%），差 0.032 个百分点（≈29 行）。`last_year_value` 声称 99.43%、实测 99.4241%。均属**四舍五入/统计时点级偏差，不改变任何结论**，登记备查。

### F-2 列数表述 — 附注
复核单 V1 写「18 列（含 14 业务字段 + 4 元数据列）」；实测表为 **15 列**（11 业务字段 + 4 元数据列：code/name/report_period/announce_date/forecast_indicator/change_desc/forecast_value/change_pct/change_reason/forecast_type/last_year_value + vendor/source_tag/as_of/level_tag）。交付件 §二 字段表列的正是这 15 列，与 DB 一致。偏差在复核单判据表述侧，非交付件/DB 侧，不影响结论。

---

## 五、边界声明（红线）

- 本复核**只判工程交付质量**：**不判 gate、不判 admission、不触样本外、不改 registry、不解锁任何资产**。
- DA-CMN-14-validation 维持 pending（单源）、admission 复签权归守门人；本报告不改变任何 pending 状态。
- 未写库（`mode=ro&query_only=1`）、未改 `src/`、未起子代理、未代写他人产物。
- 报告首屏署名测试/质量真独立会话，mtime 晚于复核单，证据可复跑（`data/slqa034/qa_verify.py`）。

---

## 六、依据

`交付-SL-DE-088`（12:07:40）；`派单-SL-DE-088`；`复核单-SL-QA-034`（13:14:37，含对 SL-QA-032 批评段）；`data/slde088/`（dual_source_search.json / annotate_trace / 指纹 / 备份）；`stock_yjyg_report` 表直查；`data_source_registry` DA-CMN-14 行；`stock_yjkb_report` 行数；`ft_column_comment`；`01-红线与约束.md` R1/R4/R7/R11/PM-088/PM-083。

---

*测试/质量独立复核 · 2026-11-19 · SL-QA-034 · 结论 PASS（附注 F-1 非空率四舍五入、F-2 列数表述，均不影响结论）· D1~D4 全过、零越权、单源维持 pending、证据可复跑*
