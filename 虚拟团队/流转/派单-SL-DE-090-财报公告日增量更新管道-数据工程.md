# 派单 · SL-DE-090 · 财报实际公告日增量更新管道（DA-STR-21 · 数据工程）

> **派发角色**：守门人（策略线）  
> **承接角色**：数据工程（独立执行会话）  
> **编号**：SL-DE-090（策略线数据工程段，前最大 SL-DE-088）  
> **优先级**：P1（解锁 DA-CMN-14/17 持续 as-of 合规，消除历史全量已满足后的增量缺口）  
> **触发**：守门人 SL-158 重新定义 DA-STR-21（历史全量已满足，仅缺增量更新管道）+ SL-AR-008 裁定（DA-CMN-17 事实型 admitted、DA-CMN-14 加工型 pending）  
> **性质**：增量更新管道建设（**写库归数据工程六步**），**不判 gate、不触样本外**  
> **依据链**：`SL-158`（守门人重新定义 DA-STR-21 为增量管道）；`SL-AR-008`（DA-CMN-17 事实型 admitted、DA-CMN-14 加工型 pending）；`SL-156/156/157`（三件套实测：历史全量已满足、仅缺增量）；`SL-126`（守门人不写库，写库归数据工程六步）；`01-红线与约束.md` R1/R4/R11/L23。

---

## 一、任务目标（一句话）

**建立「财报实际公告日增量更新管道」**，每周自动从 CNINFO/交易所/东财抓取最新财报期公告日，**UPSERT 入 `stock_disclosure_schedule`**，消除历史全量已满足后的增量缺口，持续满足 L23 as-of 红线。

---

## 二、核心约束（红线）

| 约束 | 内容 |
|---|---|
| **唯一主表** | `stock_disclosure_schedule`（历史全量已入库 241,314 行，actual 非空 99.999%） |
| **融合策略** | 增量流仅做 **UPSERT 补丁**：仅在增量有 actual 且（主表无 actual / 日期不一致）时覆盖；来源优先级 CNINFO PDF > 交易所官网 > 东财/akshare |
| **冲突处理** | 增量有 actual 且主表无/日期不一致 → 增量胜（记 change_count+1）；仅有 scheduled 无 actual → 不覆盖 actual；冲突行落 `data/slde089/conflicts_YYYYMMDD.json` 人工复核 |
| **来源优先级** | CNINFO PDF（一手原文）> 交易所官网 > 东财/akshare（兜底） |
| **as-of 红线** | `actual_disclosure_date` 必须 ≤ `as_of`（L23 无前视）；禁止用抓取日替代 |
| **as-of 字段** | 写入 `as_of` = 取回固化时点；`source_tag` 记录来源（`cninfo`/`sse`/`szse`/`eastmoney`） |
| **零越权** | 生产库 `mode=ro` 读、仅本次 UPSERT 写、OOS ≤2026-11-06 封存、不判 gate、不改 admission、R6 +0/+0 |
| **六步不跳** | 必须完整执行 SL-DE-008 六步（备份→副本验证→主库写入→前后指纹→差异核对→状态回写） |

---

## 三、任务范围

| 项 | 内容 |
|---|---|
| **核心动作** | 周级/交易日级增量抓取 → UPSERT 入 `stock_disclosure_schedule` |
| **数据源优先级** | 1) **CNINFO 定期报告 PDF**（一手原文，解析 `actual_disclosure_date`） 2) 交易所官网（SSE/SZSE 公告） 3) 东财/akshare（仅作兜底，source_tag 标 `eastmoney`） |
| **触发频率** | **每周一/三/五盘后**（或每个交易日盘后，建议周一/三/五） |
| **抓取范围** | 近 30 个交易日内有首次预约/实际披露的报告期（`report_period`） |
| **UPSERT 规则** | 仅在增量有 `actual_disclosure_date` 且（主表无 / 日期不一致）时覆盖；`change_count+1`，冲突行落 `data/slde089/conflicts_YYYYMMDD.json` |
| **历史全量不动** | `stock_disclosure_schedule` 历史 241,314 行（已验证 99.999% 非空）作为基准底表，**仅做增量 UPSERT** |
| **输出表** | 仅更新 `stock_disclosure_schedule` 的 `actual_disclosure_date`/`first_scheduled_date`/`source`/`source_tag`/`as_of`/`change_count` |

---

## 四、数据源与解析要求

| 数据源 | 解析目标 | 关键字段 | 备注 |
|---|---|---|---|
| **CNINFO 定期报告 PDF** | `actual_disclosure_date`（实际披露日） | PDF 标题/正文中的"披露日期"/"刊登日期" | **最高优先级**，一手原文 |
| 交易所官网（SSE/SZSE） | `first_scheduled_date`/`actual_disclosure_date` | 公告栏目列表页 | 官方权威 |
| 东财/akshare | 兜底补全 | `announce_date`/`pub_date` | 仅作兜底，source_tag 标 `eastmoney` |

**解析要求**：
- PDF 解析复用既有 `scripts/data_completion_f1_disclosure.py` 的 CNINFO 探测逻辑（已验证可行），改为生产级增量
- 必须提取：`code`、`report_period`、`actual_disclosure_date`、`first_scheduled_date`、`source`、`as_of`（取回固化时点）
- PDF 下载用 `requests` + `pdfplumber`/`PyMuPDF`，带重试、限频、超时

---

## 四、写库六步（SL-DE-008，硬约束）

| 步 | 动作 | 产物 |
|---|---|---|
| 1 | **写前备份** | `data/backup_slde089_YYYYMMDD_HHMMSS.db` |
| 2 | **副本验证**（`mode=ro` 连备份库） | 确认目标表结构、现有行数、预期增量范围 |
| 3 | **主库写入**（UPSERT） | 仅更新 `actual_disclosure_date`/`first_scheduled_date`/`source`/`source_tag`/`as_of`/`change_count` |
| 4 | **前后指纹** | `data/fingerprint_after_slde089_YYYYMMDD_HHMMSS.json` |
| 5 | **差异核对** | 仅 `stock_disclosure_schedule` 变化；冲突行落 `data/slde089/conflicts_YYYYMMDD.json` |
| 5 | **状态回写**（24h 内） | 回写本单/台账/SL-009 总表/registry（仅 `source_tag`/`as_of` 等元数据） |

---

## 五、验收清单（R11 + 结案三问）

- [ ] **① mtime 正序**：派单 < 交付 < 复核单 < 复核报告
- [ ] **② 首屏署名**：「产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）」
- [ ] **③ 可复跑证据** ≥5 类命令
- [ ] V1 增量跑通：周一/三/五跑完，输出变更行数、新增行数、冲突行数
- [ ] V2 UPSERT 正确：仅在增量有 actual 且（主表无/日期不一致）时覆盖；历史行未被误改
- [ ] V3 冲突行落盘：`conflicts_YYYYMMDD.json` 含冲突详情（主表值 vs 增量值、来源）
- [ ] V4 来源优先级：CNINFO PDF 胜过东财；冲突行 source_tag 记录冲突来源
- [ ] V5 as-of 红线：`actual_disclosure_date` ≤ `as_of` 100% 满足
- [ ] V5 零越权：mode=ro 读、仅本次 UPSERT 写、OOS ≤2026-11-06、不判 gate、不改 admission、R6 +0/+0
- [ ] V6 六步留痕齐全：备份/副本/指纹 before+after+diff/新锚点全在位

---

## 五、后续流程

| 项 | 归属 |
|---|---|
| 交付粗评 + 立独立复核单 | 守门人（SL-QA-xx） |
| 独立复核报告 | 测试/质量会话（R11） |
| 管道上线/定时调度 | 守门人另单（SL-DE-XXX） |

---

## 六、边界

- **不判 gate、不触样本外**（OOS ≤2026-11-06 封存）
- **不改 admission 状态**
- **不改 `stock_disclosure_schedule` 历史行**（仅增量 UPSERT）
- **不创建/修改任何 `复核报告-*.md`（R11）、不起子代理**
- 产物与六步留痕落 `data/slde089/`

---

## 七、依据链

- `SL-158`（守门人重新定义 DA-STR-21 为增量管道，历史全量已满足）
- `SL-AR-008`（DA-CMN-17 事实型 admitted、DA-CMN-14 加工型 pending）
- `SL-156/157`（三件套实测：历史全量已满足、仅缺增量）
- `SL-126`（守门人不写库，写库归数据工程六步）
- `01-红线与约束.md` R1/R4/R11/L23

---

*守门人派单 · 2026-11-19 10:2x · SL-DE-090 DA-STR-21 财报公告日增量管道 · 数据工程独立执行、六步不跳、零越权、增量 UPSERT、历史不动、冲突可审计*

---

📌 **提示词（给数据工程，SL-DE-089）**：你是 FusionTrader 的**数据工程**会话。请读 `D:\文档\WorkBuddy\FusionTrader\虚拟团队\流转\派单-SL-DE-089-财报公告日增量更新管道-数据工程.md`，**正文 §一 核心约束、§三 UPSERT 规则、§四 数据源优先级、§四 写库六步**——历史全量 241,314 行已满足，本单只做增量：周一/三/五抓取 CNINFO PDF/交易所/东财 → UPSERT 入 `stock_disclosure_schedule`（仅增量有 actual 且主表无/日期不一致时覆盖、冲突行落审计表）。按 §四 写库六步执行。交付落 `流转/交付-SL-DE-089-财报公告日增量更新管道-数据工程.md`，台账取数据工程段（SL-DE 段）最大号+1。**不判 gate、不触样本外、历史不动、冲突可审计**。