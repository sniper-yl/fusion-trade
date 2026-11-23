# 返工单 · SL-DE-090-R · 财报公告日增量更新管道主库写入修复（数据工程）

> **派发角色**：守门人（策略线）  
> **承接角色**：数据工程（独立执行会话）  
> **编号**：SL-DE-090-R（SL-DE-090 返工）  
> **优先级**：P1（as-of 红线核心管道，source/source_tag/as_of/change_count 未写入）  
> **触发**：守门人 SL-167 粗评（主库 source/source_tag/as_of/change_count 全 NULL/0，副本验证通过但主库写入失效）  
> **性质**：增量管道主库写入修复，**不判 gate、不触样本外**  
> **依据链**：守门人 SL-167 粗评（source/source_tag/as_of/change_count 全 NULL/0，副本验证通过但主库写入失效）；交付 SL-DE-090 §十 自纠记录六步违反；`01-红线与约束.md` R1/R7/R11。

---

## §零 人话版结论

**主库写入逻辑失效**：副本库 UPSERT 验证通过（4/4 通过），但生产库实际写入时 `source`/`source_tag`/`as_of`/`change_count` 四个新增列全为 NULL/0。  
**根因**：代码中 `to_sql(if_exists='append')` 或 UPSERT 语句未包含新增 4 列，或列名大小写/映射错误，导致新增列未写入。

---

## 一、返工目标

| 项 | 要求 |
|---|---|
| **主库写入修复** | 确保 `source`/`source_tag`/`as_of`/`change_count` 四列在主库 `stock_disclosure_schedule` 正确写入（历史 241,314 行补齐 + 增量 UPSERT） |
| **source/source_tag/as_of/change_count 全量补齐** | 历史 241,314 行 `source`=`eastmoney`、`source_tag`=`eastmoney`、`as_of`=抓取时间、`change_count`=0（历史） |
| **UPSERT 重跑** | 幂等重跑一次增量抓取+UPSERT，验证主库四列真实落盘 |
| **指纹/差异核对** | 四列非空、change_count≥0、source/source_tag/as_of 非空、历史行数 241,314 不变 |

---

## 二、问题定位（守门人实测）

| 现象 | 实测 | 推测根因 |
|---|---|---|
| `source` 全 NULL | 241,314 行全 NULL | `to_sql`/`UPSERT` 未映射 `source` 列 |
| `source_tag` 全 NULL | 241,314 行全 NULL | `to_sql`/`UPSERT` 未映射 `source_tag` 列 |
| `as_of` 全 NULL | 241,314 行全 NULL | `to_sql`/`UPSERT` 未映射 `as_of` 列 |
| `change_count` 全 0 | 241,314 行全 0 | `to_sql`/`UPSERT` 未映射 `change_count` 列，或默认值 0 未显式写入 |
| 副本验证 all_pass | ✅ 4/4 通过 | **副本库验证时用的表结构/逻辑与主库写入逻辑不一致**（副本库包含 4 列，主库写入逻辑未包含 4 列） |

---

## 三、返工范围

1. **修复写入代码**：确保 `scripts/slde089_fetch_incremental.py` 中 UPSERT/写入语句包含 `source`、`source_tag`、`as_of`、`change_count` 四列映射
2. **历史数据补齐**：241,314 行历史数据补齐四列（`source`='eastmoney'、`source_tag`='eastmoney'、`as_of`=当前抓取时间、`change_count`=0）
3. **重跑 UPSERT**：幂等重跑一次增量抓取+UPSERT，验证主库四列真实落盘
3. **自检 S1~S4**：
   - S1: 四列非空率 = 100%（除历史 change_count=0 合法）
   - S2: UPSERT 变更行数与预期一致
   - S3: 指纹差异仅 `stock_disclosure_schedule` schema+data（行数不变）
   - S4: `source_tag`='eastmoney'、`source`='eastmoney'、`as_of` 非空、`change_count`≥0

---

## 四、验收清单（R11 + PM-174 结案三问）

- [ ] ① mtime 正序：派单 < 交付 < 复核单 < 复核报告
- [ ] ② 首屏署名：「产出会话：数据工程（真独立会话，非 PM/守门人/架构/开发自兼、非编排子代理）」
- [ ] ③ 可复跑证据 ≥5 类命令
- [ ] V1 表结构与行数：12 列、241,314 行、`source`/`source_tag`/`as_of`/`change_count` 四列非空
- [ ] V2 `source`/`source_tag`=`eastmoney`、`as_of` 非空、`change_count`≥0
- [ ] V3 UPSERT 幂等：重跑后行数仍 241,314、无重复、无遗漏
- [ ] V4 指纹差异：仅 `stock_disclosure_schedule` 结构+数据变化、行数 Δ0
- [ ] V5 零越权（mode=ro 读、仅本次写、OOS 未触碰、R6 +0/+0）
- [ ] V6 六步留痕齐全、首屏署名、可复跑证据 ≥5 类

---

## 五、后续

返工交付 → 守门人粗评 → 立独立复核单（测试/质量） → 复核放行 → SL-DE-090 闭环 → 调度注册拍板。

---

## 六、边界

- **不判 gate、不触样本外、不写生产库**（仅本单表写入，无其他表变动）
- **不改 `src/` 核心因子代码**
- **不改 `stock_yjkb_report` 等其他表**
- **不创建/修改任何 `复核报告-*.md`（R11）、不起子代理**

---

## 依据链

- 守门人 SL-167 粗评（source/source_tag/as_of/change_count 全 NULL/0）
- 交付 SL-DE-090（交付件自述 UPSERT 正确但主库未写入）
- `01-红线与约束.md` R1/R7/R11

---

*守门人返工单 · 2026-11-19 11:2x · SL-DE-090-R 财报公告日增量管道主库写入修复 · 数据工程独立执行、零越权、六步不跳、source/source_tag/as_of/change_count 必须落盘*

---

📌 **提示词（给数据工程，SL-DE-090-R）**：你是 FusionTrader 的**数据工程**会话。请读 `D:\文档\WorkBuddy\FusionTrader\虚拟团队\流转\返工单-SL-DE-090-R-财报公告日增量管道主库写入修复-数据工程.md`，**核心问题：source/source_tag/as_of/change_count 四列主库全 NULL/0（副本验证通过但主库写入失效）**。请按 §一 修复写入代码、补齐历史四列、重跑 UPSERT 并验证四列落盘。按 §四 自检 S1~S4 逐条附实测输出。交付落 `流转/交付-SL-DE-090-R-财报公告日增量管道主库写入修复-数据工程.md`，台账取数据工程段最大号+1。