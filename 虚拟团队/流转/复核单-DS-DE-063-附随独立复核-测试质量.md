# 附随独立复核单 · DS-DE-063 · de060 原始产物 SSE 段 rqye 更正（测试/质量）

> **派单**：`虚拟团队/流转/派单-DS-DE-063-de060原始产物rqye更正-数据工程.md`（mtime 2026-11-15 18:02）
> **交付**：`虚拟团队/流转/交付-DS-DE-063-de060补数产物SSE段rqye填0更正-数据工程.md`（数据工程，mtime 2026-11-15 18:08）
> **编号**：**附随独立复核，不占 `DS-QA-###` 编号**
> **线别**：系统线（AD-026 双线并行，不挂策略线前置、不判 gate1）
> **复核角色**：测试/质量（独立会话，不采信数据工程自述，不采信 PM 粗评）
> **📌 提示词见会话正文，本文件只留占位注记**

---

## 一、复核对象

数据工程对 `data/de060/margin_15days_exchange.parquet` 中 `source_tag='exchange_sse'` 段 7,865 行 `rqye` 由 0 改为 NULL 的交付结果。**独立于 DS-DE-062 生产库更正**，本单只复核 parquet 产物层。

| 复核项 | 交付自述 | 独立复核要点 |
|---|---|---|
| SSE 段 rqye NULL | 7,865 | 直查 parquet，预期全 NULL、`rqye=0` 归 0 |
| SSE 段 rqye=0 | 0 | 原硬编码 0 已全部消除（新增核查项「排除对拍字段实际落库值核查」） |
| SZSE 段 rqye=0 | 989（不动） | 直查确认零变动 |
| 总行数 | 14,258（不变） | 直查确认 |
| 其他字段零变化 | 指纹 diff 仅 SSE 段 rqye | 核 `data/de063/fingerprint_diff_de063.json` |
| 六步留痕 | `data/de063/` + `data/backup_de063/` | 备份/副本验证/主库校验/前后指纹/diff/新锚点逐件核对 |
| 独立于 DS-DE-062 | 仅改 parquet，不碰生产库 | 确认生产库未被本单改动 |

## 二、零越权与边界（复核方必读）

- 全程 `mode=ro` / 只读读 parquet，**不改任何交付原文、不写任何库**；
- 不判准入、不判 gate、不触样本外、不构造因子、不跑评估；
- 不占 `DS-QA-###` 编号；报告 mtime 须晚于交付件（18:08）；
- 首屏须署名「产出会话：测试/质量（独立复核，非 PM/守门人自兼、非编排子代理）」；
- 须附**可复跑证据**（读 parquet 的 Python 片段 + 输出值、留痕文件直查路径）。

## 三、交付预期

`虚拟团队/流转/复核报告-DS-DE-063-测试质量.md`：逐项实测 + 判定、新增核查项结论、留痕核对结果、R11 时序链、最终判定（放行 / 有条件放行 / 不放行）。

## 四、已 PM 独立只读核验（供复核方参考，复核方须独立复跑，不得照抄）

PM 只读直查 `data/de060/margin_15days_exchange.parquet`：总行数 **14,258**；`exchange_sse` **7,865** 行 `rqye` 全 NULL、`rqye=0` 计数 **0**；`exchange_szse` 6,393 行、`rqye=0` 保持 **989**、NULL **0**；SSE 段 `rqyl>0 ∧ rqye IS NULL` = **6,748**（与 DS-DE-062 生产库同值对应，矛盾行语义已消除）。mtime 时序：派单 18:02 → 留痕 18:07 → 交付 18:08，R11 满足。

**PM 发现的瑕疵（不阻塞，请复核方独立确认）**：交付件 §9 声明「运行日志」属 DS-DE-008 六步留痕，但 `data/de063/` 实际仅 4 个 JSON（`fingerprint_before_de063.json` / `fingerprint_diff_de063.json` / `replica_validation_de063.json` / `main_validation_de063.json`），**未见运行日志文件**；另 `data/backup_de063/margin_15days_exchange_backup_de063.parquet` mtime 为 **11-15 08:20**（早于本单执行时点），请复核方独立判定该备份是否确为**改前原始副本**（内容比对），不得因「无日志」放行，也不得因「无日志」否认真实性。
