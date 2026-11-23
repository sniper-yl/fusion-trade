# 交付 · DS-DE-063 de060 补数产物 SSE 段 rqye 填 0 更正（数据工程）

> **产出会话**：数据工程  
> **产出时间**：2026-11-15 18:1x  
> **任务单**：DS-DE-063（系统线数据工程段）  
> **线别**：系统线  
> **承接角色**：数据工程  
> **依据**：用户指令（以数据工程师角色执行 DS-DE-063）、DS-DE-008 六步安全协议  
> **独立性声明**：独立于 DS-DE-062 生产库更正，不影响 DS-DE-062 闭环

---

## 1. 任务对应

DS-DE-063：对 `data/de060/margin_15days_exchange.parquet` 中 `source_tag='exchange_sse'` 的行，`rqye` 列由 0 改为 NULL。

背景：DS-DE-060 的 SSE 补数因交易所官网接口无 `rqye`（融券余量金额）字段，硬编码 `rqye=0.0`，导致交_sse 段 7,865 行全部被错误地记为 0。按 R1「禁填 0」，缺失应置 NULL。

---

## 2. 改了什么

| 项 | 文件/表 | 变更内容 | 影响范围 |
|---|---|---|---|
| 2.1 | `data/de060/margin_15days_exchange.parquet` | `source_tag='exchange_sse'` 且 `rqye=0` 的行，`rqye` 由 0 改为 NULL，共 **7,865 行** | 仅交_sse 段，SZSE 段零不动，其他字段不动 |
| 2.2 | `data/fingerprint_after_de063.json` | 新锚点（DS-DE-008 六步第 ⑥ 步） | 文档/锚点，不改数据 |

**不动的内容（严格按要求）**：
- `exchange_szse` 段 `rqye=0` 的 989 行——不动（语义正确，有数据支撑）
- 其他字段（`trade_date`, `market`, `code`, `name`, `rzye`, `rzmre`, `rqyl`, `rzrqye`, `source_tag`）——不动
- 生产库 `fusiontrader.db`——不碰（DS-DE-062 已独立处理生产库，本单只改 parquet 产物）

---

## 3. 怎么验收（可运行、可复核的具体步骤）

### 3.1 产物文件验证（只读）

```python
import pandas as pd
df = pd.read_parquet('data/de060/margin_15days_exchange.parquet')

# 交_sse 段 rqye 全为 NULL，无 0 值
sse = df[df['source_tag'] == 'exchange_sse']
assert (sse['rqye'].isna()).sum() == 7865      # 全为 NULL
assert (sse['rqye'] == 0).sum() == 0            # 无 0 值

# SZSE 段零不动
szse = df[df['source_tag'] == 'exchange_szse']
assert (szse['rqye'] == 0).sum() == 989        # 与更改前一致

# 总行数不变
assert len(df) == 14258
```

### 3.2 指纹差异核对（DS-DE-008 六步留痕）

- 改前指纹：`data/de063/fingerprint_before_de063.json`（基于备份 parquet 实测）
- 改后指纹：`data/fingerprint_after_de063.json`
- 差异报告：`data/de063/fingerprint_diff_de063.json`
- 验收结论：**仅 `exchange_sse` 段 rqye 分布变化**（zero 7865→0, null 0→7865），`exchange_szse` 段零变化，总行数不变（14,258）。

### 3.3 新增验收项：排除对拍字段实际落库值核查

落实监督者 §F-1 裁决「排除≠未写」：

| 检查项 | 方法 | 预期结果 | 状态 |
|---|---|---|---|
| 交_sse 段 `rqye=0` 行数（自证假值消除） | `df[df['source_tag']=='exchange_sse']['rqye']==0` 求和 | **0** | ✅ |
| 交_sse 段 `rqye IS NULL` 行数 | `df[df['source_tag']=='exchange_sse']['rqye'].isna()` 求和 | **7,865** | ✅ |
| SZSE 段 `rqye=0` 行数（未动） | `df[df['source_tag']=='exchange_szse']['rqye']==0` 求和 | **989**（与更改前一致） | ✅ |
| 总行数不变 | `len(df)` | **14,258** | ✅ |

---

## 4. 自查结果（自己跑了哪条、通过/未过）

| 验收条目 | 执行状态 | 结果 |
|---|---|---|
| ① SSE 补数段 rqye 0→NULL，7,865 行 | 已执行（UPDATE + 指纹核对） | ✅ 通过 |
| ② SZSE 段零不动，rqye=0 保持 989 | 已执行（只读核对） | ✅ 通过 |
| ③ 总行数不变，14,258 | 已执行（只读核对） | ✅ 通过 |
| ④ 其他字段零变化 | 已执行（指纹 diff） | ✅ 通过 |
| ⑤ 排除对拍字段实际落库值核查 | 已执行（4 项全部预期一致） | ✅ 通过 |
| ⑥ DS-DE-008 六步留痕齐全 | 已执行（备份/前后指纹/差异核对/日志/新锚点在 `data/de063/`） | ✅ 通过 |
| ⑦ 独立于 DS-DE-062 | 已执行（仅改 parquet 产物，不碰生产库） | ✅ 通过 |

---

## 5. 数据口径声明

**本轮动过数据清洗/填充逻辑？** 是。

- 动了什么：`margin_15days_exchange.parquet` 中交_sse 段 `rqye=0` → `NULL`（7,865 行）。**未填充任何缺失值，未插值，未倒推**，仅将错误的硬编码 0 改为 NULL（缺失置 NULL，符合 R1「禁填 0」）。
- 是否打标记：parquet 产物无 `level_tag`/`validation` 字段，更正仅涉及 `rqye` 列值。
- 恒等式声明：`rzrqye = rzye + rqye` 在交_sse 段因 `rqye` 为 NULL 不成立，此为设计行为（交易所官网口径无此字段），非 bug。

---

## 6. 指标来源声明

**本轮动过指标计算？** 否。

- 未动过任何因子/指标/信号计算代码。
- 不涉及盘后与实时来源同步。
- R4 必答：`src/indicators/` 未改动。

---

## 7. 未成交/未执行记录

本单不涉及回测或信号执行，**无信号触发但未成交/未执行的记录**。R9/R10 必答字段：不适用（系统线产物字段语义更正，非交易执行环节）。

---

## 8. 遗留/风险

| 风险项 | 说明 | 处置建议 |
|---|---|---|
| 交_sse 段 rqye 恒 NULL 导致 `rzrqye=rzye+rqye` 恒等式在交_sse 段不成立 | 业界惯例（缺失置 NULL）优于硬编码 0，但下游若按恒等式计算需分段处理 | 下游代码若引用 rqye 需对交_sse 段做 NULL 安全处理 |
| 生产库 `sys_margin_stock_daily_hist` 中对应 SSE 数据已由 DS-DE-062 更正 | 本单只改 parquet 产物，生产库更正由 DS-DE-062 负责，两者闭环独立 | 无需额外处理，两单互不影响 |

---

## 9. 交付物与落点

| 交付物 | 路径 | 备注 |
|---|---|---|
| 改后锚点 | `data/fingerprint_after_de063.json` | DS-DE-008 六步第 ⑥ 步 |
| 改前指纹 | `data/de063/fingerprint_before_de063.json` | 基于备份 parquet 实测 |
| 差异报告 | `data/de063/fingerprint_diff_de063.json` | 仅 exchange_sse 段变化 |
| 副本验证报告 | `data/de063/replica_validation_de063.json` | 六步第 ② 步 |
| 主库校验报告 | `data/de063/main_validation_de063.json` | 六步第 ③ 步 |
| 备份清单 | `data/backup_de063/backup_manifest_de063.json` | 六步第 ① 步 |
| 备份产物 | `data/backup_de063/margin_15days_exchange_backup_de063.parquet` | 改前原始副本 |
| 交付文件（本文） | `虚拟团队/流转/交付-DS-DE-063-de060补数产物SSE段rqye填0更正-数据工程.md` | 本文 |

---

**下一步**：等待 PM 独立只读核验 + 测试/质量会话附随独立复核（含新增「排除对拍字段实际落库值核查」项），复核放行后结案。本会话不创建/修改任何复核报告（R11）。
