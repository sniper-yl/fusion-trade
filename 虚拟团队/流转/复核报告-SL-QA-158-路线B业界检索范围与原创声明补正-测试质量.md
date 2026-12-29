# 复核报告：SL-QA-158 · G-7 路线 B 业界检索范围与【原创】声明补正 · 测试质量

产出会话：测试/质量（独立会话，第 2 次领票）
复核对象：SL-QA-158 ｜ 对应复核单：派单-SL-QA-158-G7路线B业界检索范围与原创声明补正-策略线.md ｜ 本报告 mtime：2026-12-29 11:33:57

> **单号**：SL-QA-158（#5084，策略线）｜**复核方**：测试/质量（QA）｜**日期**：2026-12-29（第 2 次领票）
> **复核性质**：R11 独立复核（纯只读：不写生产库、不改现役源码、不重抓源、不跑回测/OOS、不消耗 R3）
> **取件自检**：派单原文 4,333 B / `11967f1e25b3032833fb80d3adf9f84d`；交付件 19,055 B / `c2bf9d3196ed1ab263cb95efaa2b84c4`；监督结论 11,931 B / `526432bada882cdb8d9ceb0351eaefd9`；SL-QA-145 复核报告 35,314 B / `ae1d4146c03fa70ba17a94bc648ec880`；SL-AR-040 交付件 52,359 B / `4d2bc25f2b5d277b44210ca8fa69cdef` —— 全部 MD5 复算一致。引用位置：监督结论 §G-7 在行 106；QA-C6 在 SL-QA-145 复核报告行 178；路线 B 表在 SL-AR-040 交付件行 63–75。

---

## 一、结论：**PASS**（C1–C4 逐条成立；C3 结案评审时由守门人核）

| # | 判据 | 复核结果 | 证据 |
|---|---|---|---|
| C1 | 路线 B 检索范围补足三要素（检索库：OpenAlex / Crossref；检索式与日期窗；纳入/排除标准） | **成立** —— 交付件 §二 三要素齐（2.1 检索库、2.2 六条检索式+日期窗 2015-01-01～2026-12-31、2.3 纳入 I1–I4 / 排除 X1–X5） | 交付件 §二；E1/E2 原始 JSON；E4 筛选表 |
| C2 | 若认定不扩检，则写明「未做系统性检索，属工程自研口径」并标注【原创】 | **不适用** —— 已扩检（C1 已满足）；交付件 §五 给出「不标【原创】」建议，最终裁定归守门人（派单 §四） | 交付件 §五 |
| C3 | 结案前对照 `纲领/01` 受控六词，索引 #5084 状态列只准填「结案」 | **待结案评审时核** —— 当前索引 #5084 状态=「已派发」（受控六词之一，行 591）；本单未改索引（策略线索引由守门人维护） | 索引行 591 |
| C4 | 本单产出（交付件 + R11 报告）同批导出到 `虚拟团队/流转/`，不得只留会话正文 | **成立** —— 两件已同批落盘（§四 导出清单） | `虚拟团队/流转/` 两件 |

**结论判词**：C1 成立、C2 不适用（补正件已给出【原创】裁定建议）、C3 待守门人结案评审时核、C4 成立。本报告不采信交付件自述，全部计数/召回结论独立复算（E4/E5）。

## 二、红线与约束（独立复核）

| 红线 | 判定 | 依据 |
|---|---|---|
| R1 数据不得造数 | 通过 | 题录全部来自 Crossref/OpenAlex API 原始 JSON（E1/E2/E3），未手写补录；筛选表逐条带 DOI |
| R2 滑点建模 | 不适用 | 无交易执行 |
| R3 不得跳步/重复用样本外 | 不适用 | 未跑回测/OOS，未消耗 R3 试验位 |
| R4 指标双管线 | 不适用 | 无指标计算改动 |
| R5 口径对齐 | 不适用 | 未接入执行通道 |
| R6 预注册与试验次数 | 不适用 | 未新增预注册/试验 |
| R7 未提交=未交付 | 通过 | 交付件 + 本报告 + 证据同批落盘 `虚拟团队/流转/`（§四） |
| R8 计划字段开仓前写入 | 不适用 | 无开仓 |
| R9 IS 分解 | 不适用 | 无回测 |
| R10 模拟盘 | 不适用 | 无模拟盘操作 |
| R11 角色不得越权代写复核报告 | 通过 | 本报告由测试/质量独立撰写；未代写守门人的 `结案评审-SL-QA-158-…-守门人.md`（该件归守门人） |
| R11.1 批量更新索引逐行确认 | 不适用 | 本单未改索引 |
| R12 策略线编号严禁 DS 前缀 | 通过 | 单号 SL-QA-158（QA 段，SL 前缀） |

C1–C8 约束：本单纯只读、无代码/数据写操作，均不适用。

## 三、三必答

- **数据口径声明**：本单只读，未写库、未改 data/、未复制生产库；检索日期窗 2015-01-01～2026-12-31；208 条唯一题录按 DOI 去重。
- **指标来源声明**：Crossref REST API（api.crossref.org/works）与 OpenAlex API（api.openalex.org/works）原始 JSON，落盘 `虚拟团队/流转/_evidence/SL-QA-158/`（21 个文件）。
- **未成交·未执行记录声明**：未执行任何交易、未跑回测/OOS、未消耗 R3 试验位。

## 四、导出清单（C4）

`虚拟团队/流转/`：
- `交付-SL-QA-158-路线B业界检索范围与原创声明补正-测试质量.md`
- `复核报告-SL-QA-158-路线B业界检索范围与原创声明补正-测试质量.md`

`虚拟团队/流转/_evidence/SL-QA-158/`（21 个文件）：`openalex-Q1..Q6.json`、`crossref-Q1..Q6.json`、`openalex-search-summary.json`、`crossref-search-summary.json`、`crossref-doi-metadata.json`、`openalex-doi-metadata.json`、`pooled-records.json`、`screening-208.csv`、`included-studies.json`、`E5-cited3-check.txt`、`openalex-retry.log`。

## 五、Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `.venv/bin/python -I /tmp/qa158/search_openalex.py`（OpenAlex `works?search=` 6 式） | 6/6 HTTP 200；每式 20 条；count=25624/51858/39472/168674/30748/814；429 退避重试后成功 | `虚拟团队/流转/_evidence/SL-QA-158/openalex-search-summary.json` | 1798515061 | 1399 | cc83eb6c0638fdfe427333c49c3edad4 |
| E2 | `.venv/bin/python -I /tmp/qa158/search_crossref.py`（Crossref `works?query.bibliographic=` 6 式） | 6/6 HTTP 200；每式 20 条；total-results=1635437/1008049/898318/1444900/1286683/130008 | `虚拟团队/流转/_evidence/SL-QA-158/crossref-search-summary.json` | 1798515061 | 1452 | dddef949de70a33e14f02df187e49be0 |
| E3 | Crossref `/works/<DOI>` ×114 + OpenAlex `/works/doi:<DOI>` ×20 | 114/114 + 20/20 HTTP 200；题录/摘要/机构国别元数据留存 | `虚拟团队/流转/_evidence/SL-QA-158/crossref-doi-metadata.json` | 1798515061 | 102152 | 41cf1c2b95e55b06b856b5aa67fa077a |
| E4 | `.venv/bin/python -I /tmp/qa158/screen.py`（合并去重 + 筛选） | 208 唯一题录 → 纳入 53 / X1 81 / X2 41 / X3 21 / X4 3 / X5 9 | `虚拟团队/流转/_evidence/SL-QA-158/screening-208.csv` | 1798515061 | 37745 | a74d57fad0ca7b7fc199ef7253477899 |
| E5 | 原引 3 篇召回核验（读 `pooled-records.json`） | 3/3 FOUND；INCLUDED=53（含原引 3 篇=3）；SCREEN total=208 | `虚拟团队/流转/_evidence/SL-QA-158/E5-cited3-check.txt` | 1798515061 | 683 | 03102213bbb6f9207bea5bc9e9d30dcb |

> 说明：命令列中的 `/tmp/qa158/*.py` 为本次会话临时脚本（不进仓库）；检索式、日期窗、端点与筛选规则均见交付件 §二，输入输出原始件已全部落盘 `_evidence/SL-QA-158/`，可复现。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | Crossref / OpenAlex API 检索与本地落盘 | Crossref API 检索（Q1–Q6）原始 JSON + 检索摘要（8 件） | 虚拟团队/流转/_evidence/SL-QA-158/crossref-Q1.json | 1798515061 | 170133 | e1094d9f6293e9415f033d3a623d194e |
| E2 | Crossref / OpenAlex API 检索与本地落盘 | OpenAlex API 检索原始 JSON（9 件） | 虚拟团队/流转/_evidence/SL-QA-158/openalex-Q1.json | 1798515061 | 2153101 | f9887ce58d91340aebf33f2fea6de9d5 |
| E3 | Crossref / OpenAlex API 检索与本地落盘 | DOI 元数据与合并题录（crossref-doi-metadata 等）（1 件） | 虚拟团队/流转/_evidence/SL-QA-158/crossref-doi-metadata.json | 1798515061 | 102152 | 41cf1c2b95e55b06b856b5aa67fa077a |
| E4 | Crossref / OpenAlex API 检索与本地落盘 | 纳入/筛选清单与召回核验（included-studies / recall）（1 件） | 虚拟团队/流转/_evidence/SL-QA-158/included-studies.json | 1798515061 | 18566 | fd5313e80f9f1a547fd73c01a102e83b |
| E5 | Crossref / OpenAlex API 检索与本地落盘 | 原引 3 篇题录核验（E5-cited3-check）（1 件） | 虚拟团队/流转/_evidence/SL-QA-158/E5-cited3-check.txt | 1798515061 | 683 | 03102213bbb6f9207bea5bc9e9d30dcb |
