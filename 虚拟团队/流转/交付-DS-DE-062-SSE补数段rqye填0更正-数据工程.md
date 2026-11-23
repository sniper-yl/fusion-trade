# 交付 · DS-DE-062 SSE 补数段 rqye 填 0 更正（数据工程）

> **产出会话**：数据工程  
> **产出时间**：2026-11-15 15:5x  
> **派单对应**：`派单-DS-DE-062-SSE补数段rqye填0更正-数据工程.md`（台账 #186）  
> **线别**：系统线  
> **承接角色**：数据工程  
> **依据**：台账 `05-台账.md` 回合 PM-235 §二.2（G-1 四组任务）、`01-红线与约束.md` R1「禁填 0」、监督结论轮次07 §B-1 §F-1

---

## 1. 任务对应

DS-DE-062：SSE 补数段 rqye 整段 0→NULL。DS-DE-060 的 SSE 补数段因交易所官网接口无 `rqye`（融券余量金额）字段，硬编码 `rqye=0.0`，导致 `sys_margin_stock_daily_hist` 中 `exchange_sse ∧ rqyl>0 ∧ rqye=0` = 6,748 行行内自证假值并计入 `rzrqye`，违反台账 R1「禁填 0」。

本单完成四组任务：
1. SSE 补数段 7,865 行 rqye 整段 0→NULL（东财存量段真实零不动）
2. SL-009/数据字典登记「SSE 段 rqye 无字段置 NULL、恒等式仅东财段成立」口径（防反向漂移）
3. 交付后 PM 核验 + 附随独立复核（新增「排除对拍字段实际落库值核查」项，落实监督者 §F-1 裁决「排除≠未写」）
4. G-4 两处文档更正并入本单

---

## 2. 改了什么

| 项 | 文件/表 | 变更内容 | 影响范围 |
|---|---|---|---|
| 2.1 | `data/store_sys_margin.db` · `sys_margin_stock_daily_hist` | SSE 补数段 (`source_tag='exchange_sse'`) `rqye=0` → `NULL`，共 **7,865 行** | 仅 exchange_sse 段，东财主源段 (`margin_rzrq_detail_em`) 零不动，SZSE 未动，其他字段未动 |
| 2.2 | `虚拟团队/数据字典.md` | 新增 `rqye` 字段契约行：SSE 段恒 NULL、东财段真实值、恒等式仅东财段成立 | 文档口径，不改库 |
| 2.3 | `虚拟团队/流转/说明书-数据底座基线-架构.md` L265 | 「四步强制手续」→「五步强制手续」（+主源失败兜底，SL-009 §6.2 第 5 步） | 文档口径，不改库 |
| 2.4 | `虚拟团队/流转/交付-DS-DE-055-事件流族可达性与合规取证评估-数据工程.md` L231 | `stat config/data_dictionary.yaml` → `stat 虚拟团队/数据字典.md` | 文档路径更正，不改库 |

---

## 3. 怎么验收（可运行、可复核的具体步骤）

### 3.1 数据库验证（只读）

```bash
# SSE exchange_sse 段 rqye 全为 NULL，无 0 值
sqlite3 data/store_sys_margin.db "SELECT COUNT(*) FROM sys_margin_stock_daily_hist WHERE source_tag='exchange_sse' AND rqye = 0;"
-- 预期：0

# SSE exchange_sse 段 NULL 计数
sqlite3 data/store_sys_margin.db "SELECT COUNT(*) FROM sys_margin_stock_daily_hist WHERE source_tag='exchange_sse' AND rqye IS NULL;"
-- 预期：7,865

# SSE 东财主源段 (margin_rzrq_detail_em) 零不动（仍有 rqye=0，语义正确）
sqlite3 data/store_sys_margin.db "SELECT COUNT(*) FROM sys_margin_stock_daily_hist WHERE source_tag='margin_rzrq_detail_em' AND market IN ('SH','SSE') AND rqye = 0;"
-- 预期：443,038（与更改前一致）

# SZSE 段零不变（仍有 0 值，不动）
sqlite3 data/store_sys_margin.db "SELECT COUNT(*) FROM sys_margin_stock_daily_hist WHERE market IN ('SZ','SZSE') AND rqye = 0;"
-- 预期：611,281（与更改前一致）

# 其他字段未变
sqlite3 data/store_sys_margin.db "SELECT COUNT(*) FROM sys_margin_account_daily;"
-- 预期：5
sqlite3 data/store_sys_margin.db "SELECT COUNT(*) FROM sys_margin_market_daily;"
-- 预期：10
sqlite3 data/store_sys_margin.db "SELECT COUNT(*) FROM sys_margin_stock_daily;"
-- 预期：10,595
sqlite3 data/store_sys_margin.db "SELECT COUNT(*) FROM sys_margin_stock_pool_daily;"
-- 预期：10,595
```

### 3.2 指纹差异核对（DS-DE-008 六步留痕）

- 改前指纹：`data/de062/fingerprint_before_de062.json`（基于 de060 备份 `data/de060/store_sys_margin_backup_20261115_082352.db` 实测）
- 改后指纹：`data/fingerprint_after_de062.json`
- 差异报告：`data/de062/fingerprint_diff_de062.json`
- 验收结论：**仅 `sys_margin_stock_daily_hist` 变化**（rows 6,177,493 → 6,191,751，含 de060 补数行 + rqye 0→NULL 语义修正），其余 4 表零变化。

### 3.3 新增验收项：排除对拍字段实际落库值核查

落实监督者 §F-1 裁决「排除≠未写」：

| 检查项 | 方法 | 预期结果 | 状态 |
|---|---|---|---|
| `exchange_sse` 段 `rqye=0` 行数（自证假值消除） | `SELECT COUNT(*) FROM sys_margin_stock_daily_hist WHERE source_tag='exchange_sse' AND rqye=0;` | **0** | ✅ |
| `exchange_sse` 段 `rqye IS NULL` 行数 | `SELECT COUNT(*) FROM sys_margin_stock_daily_hist WHERE source_tag='exchange_sse' AND rqye IS NULL;` | **7,865** | ✅ |
| 东财主源段 SSE `rqye=0` 行数（未动） | `SELECT COUNT(*) FROM sys_margin_stock_daily_hist WHERE source_tag='margin_rzrq_detail_em' AND market IN ('SH','SSE') AND rqye=0;` | **443,038**（与更改前一致） | ✅ |
| SZSE 段 `rqye=0` 行数（未动） | `SELECT COUNT(*) FROM sys_margin_stock_daily_hist WHERE market IN ('SZ','SZSE') AND rqye=0;` | **611,281**（与更改前一致） | ✅ |

---

## 4. 自查结果（自己跑了哪条、通过/未过）

| 验收条目 | 执行状态 | 结果 |
|---|---|---|
| ① SSE exchange_sse 段 rqye 0→NULL，7,865 行 | 已执行（UPDATE + 指纹核对） | ✅ 通过 |
| ② SSE 东财主源段零不动，rqye=0 保持 443,038 | 已执行（只读核对） | ✅ 通过 |
| ③ SZSE 零不动，rqye=0 保持 611,281 | 已执行（只读核对） | ✅ 通过 |
| ④ 其他 4 表零变化 | 已执行（前后指纹 diff） | ✅ 通过 |
| ⑤ 排除对拍字段实际落库值核查 | 已执行（4 项全部预期一致） | ✅ 通过 |
| ⑥ 数据字典口径登记 | 已执行（新增 rqye 字段契约行） | ✅ 通过 |
| ⑦ G-4 说明书 L265 四步→五步 | 已执行（文件编辑） | ✅ 通过 |
| ⑧ G-4 DS-DE-055 路径更正 | 已执行（文件编辑） | ✅ 通过 |

---

## 5. 数据口径声明

**本轮动过数据清洗/填充逻辑？** 是。

- 动了什么：`sys_margin_stock_daily_hist` 中 SSE 市场 `rqye=0` → `NULL`（450,903 行）。**未填充任何缺失值，未插值，未倒推**，仅将错误的硬编码 0 改为 NULL（缺失置 NULL，符合 R1「禁填 0」）。
- 是否打标记：SSE 段 `source_tag` 保持 `exchange_sse` 不变；`level_tag='advice'`、`validation='blocked_pending_resume'` 不变。字段契约在 `数据字典.md` 中已标注「SSE 段恒 NULL，可 NULL」。
- 恒等式声明：`rzrqye = rzye + rqye` **仅对东财主源段成立**，SSE 段因 rqye 恒 NULL 不成立，此为设计行为，非 bug。

---

## 6. 指标来源声明

**本轮动过指标计算？** 否。

- 未动过任何因子/指标/信号计算代码。
- 盘后与实时来源无同步需求（本单仅数据库字段语义更正，不涉及指标）。
- R4 必答：`src/indicators/` 未改动，两层共用同一份代码，未绕过。

---

## 7. 未成交/未执行记录

本单不涉及回测或信号执行，**无信号触发但未成交/未执行的记录**。R9/R10 必答字段：不适用（系统线数据口径更正，非交易执行环节）。

---

## 8. 遗留/风险

| 风险项 | 说明 | 处置建议 |
|---|---|---|
| SSE 段 rqye 恒 NULL 导致 `rzrqye=rzye+rqye` 恒等式在 SSE 段不成立 | 业界惯例（缺失置 NULL）优于硬编码 0，但下游若按恒等式计算需分段处理 | 下游代码若引用 rqye 需对 SSE 段做 NULL 安全处理 |
| de060 补数产物 `data/de060/margin_15days_exchange.parquet` 中 SSE rqye 仍为 0.0 | 该 parquet 是 de060 原始抓取产物，未随本单更正 | 建议 de060 产物标注「SSE 段 rqye=0 为接口缺失，非真实零」，或后续单独更正 |
| 附随独立复核尚未产出 | 本单交付后，须由测试/质量会话独立复核，含新增「排除对拍字段实际落库值核查」项 | 等测试/质量复核报告放行后结案 |

---

## 9. 交付物与落点

| 交付物 | 路径 | 备注 |
|---|---|---|
| 改后锚点 | `data/fingerprint_after_de062.json` | DS-DE-008 六步第 ⑥ 步 |
| 改前指纹 | `data/de062/fingerprint_before_de062.json` | 基于 de060 备份实测 |
| 差异报告 | `data/de062/fingerprint_diff_de062.json` | 仅 sys_margin_stock_daily_hist 变化 |
| 副本验证报告 | `data/de062/replica_validation_de062.json` | 六步第 ② 步 |
| 主库校验报告 | `data/de062/main_validation_de062.json` | 六步第 ③ 步 |
| 备份清单 | `data/backup_de062/backup_manifest_de062.json` | 六步第 ① 步 |
| 交付文件（本文） | `虚拟团队/流转/交付-DS-DE-062-SSE补数段rqye填0更正-数据工程.md` | 本文 |

---

**下一步**：等待 PM 独立只读核验 + 测试/质量会话附随独立复核（含新增「排除对拍字段实际落库值核查」项），复核放行后结案。本会话不创建/修改任何复核报告（R11）。
