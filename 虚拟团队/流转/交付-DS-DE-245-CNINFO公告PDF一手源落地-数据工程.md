# 交付：DS-DE-245 · CNINFO 公告 PDF 一手源落地（数据工程）

> **单号**：DS-DE-245　**索引**：#513　**派单回合**：PM-840　**角色**：数据工程　**线别**：系统线
> **性质**：执行（单源登记 + 单表落库 + 对拍；**禁全量爬取**、限速 ≥1 req/s）
> **执行时间**：2026-12-02 00:08~00:10（Asia/Shanghai）
> **状态**：✅ 已交付（新表 `announcement_raw` 已建，落 15 行实测样本，0 造数）
> **口径依据**：`纲领/07-数据字典.md` §9.1（公告原文与实际披露日＝事实型第一手源，免双源）/ §9.2（「已登记未落地」是合规状态；落库 ≠ 验证层准入）

---

## §零 两处必须先报的事实差异（如实登记，未擅改）

### 0.1 `announcement_posted` 表不存在 → R-3 对拍改用 `stock_disclosure_schedule`

派单 §二 R-3 要求「与现有 `announcement_posted.published_date` 逐条对拍」，实测：
- `data/` 下全部 7 个 `.db` 逐一检索，**`announcement_posted` 0 命中**（`sqlite_master` 无此表）；
- 代码/文档全仓 grep，仅本派单自身提到该表名；
- 库内唯一「实际披露日」事实表是 **`stock_disclosure_schedule`**（241,615 行，字段 `code / report_period / actual_disclosure_date / source / source_tag`）。

**处置**：R-3 以 `stock_disclosure_schedule.actual_disclosure_date` 为代用对拍对象，**只读比对、零 UPDATE**；代用事实在 §二 R-3 与 `data/dsde245/checks.txt` 留痕。若 PM 认为必须等 `announcement_posted` 建表后再对拍，本单 R-3 可降级为「未完成」，其余部分不受影响。

### 0.2 台账取号：DE-247 已被占用 → 本回合取 DE-250

派单写「DE-247 起、`grep -c '^## 回合 DE-247'`=0 自证」；实测 DE-247（SL-DE-134 更正注记）、DE-248（DS-DE-242）、DE-249（DS-DE-246）均已被占用。落盘前 `grep -c '^## 回合 DE-250' 05-台账.md` = **0**，本回合取 **DE-250**（DE 段最大 +1，只增不复用）。

---

## §一 覆盖范围

### 本单覆盖（R-1~R-5 全做）

| 项 | 覆盖内容 |
|---|---|
| R-1 | `hisAnnouncement/query` 源可达实测：curl 命令 + HTTP 状态 + 原始返回体 + 时间戳 |
| R-2 | 新建 `announcement_raw`（15 字段）+ 落 15 行实测样本 + 3 份 PDF 原件取证 |
| R-3 | 与 `stock_disclosure_schedule.actual_disclosure_date` 逐条对拍（代用，见 §零） |
| R-4 | `source_tag='cninfo_pdf'` 由 `CHECK` 约束强制；全文无「双源校验通过」类结论表述 |
| R-5 | 取证 `data/dsde245/`（不入 git） |

### 本单不覆盖（按派单 §二「不做」）

- 不做全量爬取（仅 1 次查询请求，2026-04-20~04-30 窗口第 1 页 30 条，筛出原始年报 15 条）；
- 不改 `stock_disclosure_schedule` 既有行；不写 gate / admission / OOS / R3 / R6；
- 不碰 `stock_l4_fund_flow_eastmoney`、`stock_daily`、分钟线库；
- 未把 15 行之外的公告落库；未下载全部 PDF（仅 3 份抽样取证）。

---

## §二 执行结果

### R-1 源可达实测（E1）

```
$ date -Iseconds
2026-12-02T00:08:44+08:00
$ curl -sS -o data/dsde245/raw/query_ndbg_2026-04-20_30_p1.json \
    -w "HTTP=%{http_code} time=%{time_total}s bytes=%{size_download}" \
    -X POST "http://www.cninfo.com.cn/new/hisAnnouncement/query" \
    -H "User-Agent: Mozilla/5.0" -H "Referer: http://www.cninfo.com.cn/" \
    -H "Content-Type: application/x-www-form-urlencoded; charset=UTF-8" \
    --data "pageNum=1&pageSize=30&column=szse&tabName=fulltext&plate=&stock=&searchkey=&secid=
            &category=category_ndbg_szsh&trade=&seDate=2026-04-20~2026-04-30&sortName=&sortType=&isHLtitle=true"
HTTP=200 time=0.604201s bytes=19036
```

返回体：`totalAnnouncement=6880`、`returned=30`、`hasMore=true`；首行样例：
`secCode=002808 / secName=*ST恒久 / 2025年年度报告摘要 / announcementTime=1777563098000 / adjunctUrl=finalpage/2026-04-30/1225275126.PDF`
（原始 JSON：`data/dsde245/raw/query_ndbg_2026-04-20_30_p1.json`）

**限速实证**：本单全部外发请求时刻为 00:08:15（探针）、00:08:44（正式查询）、00:09:07 / 00:09:09 / 00:09:11（3 份 PDF）、00:09:41（C3 失败路径），相邻间隔均 ≥1.2s。

### R-2 建表与落库（E2 / E3）

**新表 `announcement_raw`（15 字段，`PRAGMA table_info` 全输出见 `checks.txt`）**：

```sql
CREATE TABLE announcement_raw (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  announcement_id TEXT NOT NULL UNIQUE,      -- CNINFO announcementId
  stock_code TEXT NOT NULL,                  -- sh./sz./bj. 前缀
  stock_name TEXT,
  announcement_title TEXT NOT NULL,
  announcement_url TEXT NOT NULL,            -- static.cninfo.com.cn PDF 直链
  report_period TEXT,                        -- 本批 20251231
  published_date TEXT NOT NULL,              -- 实际披露日（CNINFO announcementTime，Asia/Shanghai）
  category TEXT,                             -- category_ndbg_szsh
  source_tag TEXT NOT NULL DEFAULT 'cninfo_pdf' CHECK (source_tag='cninfo_pdf'),
  pdf_path TEXT, pdf_sha256 TEXT, pdf_bytes INTEGER,   -- 已下载原件的 3 行
  fetch_ts TEXT NOT NULL, fetch_query TEXT NOT NULL
);
```

**写入规则**（可复核）：单次查询 `pageSize=30`，标题含「2025年年度报告」且排除「摘要/英文/更正/修订/取消」→ **15 条**，全部落库。

| 项 | 实测 |
|---|---|
| 首次写入 | **15 行** |
| 同批重跑（INSERT OR IGNORE） | **0 行新增**（幂等） |
| `SELECT COUNT(*)` | **15** |
| `source_tag` 分布 | `cninfo_pdf` 15 / 其他 0 |

**PDF 一手原件取证（3 份，`data/dsde245/pdf/`）**：

| announcement_id | 文件 | 字节 | HTTP | 头 |
|---|---|---:|---|---|
| 1225274378（300572 安车检测） | `1225274378.pdf` | 1,298,440 | 200 | `%PDF-1.7` |
| 1225273091（000858 五粮液） | `1225273091.pdf` | 3,085,658 | 200 | `%PDF-1.7` |
| 1225269023（603843 *ST正平） | `1225269023.pdf` | 1,723,795 | 200 | `%PDF-1.7` |

sha256 与 URL 见 `data/dsde245/pdf_manifest.json`；未下载的 12 行只存 PDF 直链（`announcement_url`），不伪造本地文件。

### R-3 对拍（E4）

对拍键：`stock_code + report_period('20251231')`；CNINFO 侧 `published_date` vs 库内 `actual_disclosure_date`。

| 结果 | 条数 | 说明 |
|---|---:|---|
| 一致 | **10** | 如 000858 五粮液、002310 东方新能、300716 ST泉为、688033 天宜新材 |
| **不一致** | **1** | `sz.300572 安车检测`：CNINFO **2026-04-30** vs 库 **2026-04-25**（source=eastmoney） |
| 库无对应行 | **4** | 002808 *ST恒久、002898 *ST赛隆、300029 *ST天龙、600608 *ST沪科——`stock_meta.status=0`（已退市），披露表无该期行，**登记为未对拍，不判不一致** |

不一致清单落 `data/dsde245/compare.csv`（15 行逐条）；**未对原表执行任何 UPDATE**。

### R-4 来源标记与禁词（E5 / C4）

- `source_tag` 唯一取值 `cninfo_pdf`；非 CNINFO 来源由 `CHECK` 约束硬拒（见 C2）。
- 本交付件与 `data/dsde245/` 全文 grep 禁词（双源校验通过类表述）= **0 命中**。
- 依据 §9.2：单源可入 ≠ 双源校验通过；本单只声明「单源登记 + 已对拍」，不声明双源。

### R-5 取证（E6 / C5）

- `data/dsde245/` 在位：原始响应、样本 JSON、对拍 CSV、落库结果、PDF 3 份 + manifest、`checks.txt`。
- `git status --porcelain | grep '^.. data/'` = **0**；`git check-ignore` 命中 `.gitignore:4:/data/`；`git ls-files data/dsde245` = **0**。

---

## §三 三必答

- **数据口径**：本轮只新增一张事实登记表，**未动任何既有表、未改任何清洗/填充逻辑**。`published_date` 来源＝CNINFO `announcementTime`（毫秒，Asia/Shanghai 取日）；`report_period` 由标题「2025年年度报告」推导为 `20251231`；`stock_code` 由 secCode 补交易所前缀派生。不一致只登记、不覆盖；未声明双源。
- **指标来源**：本轮**未动**任何指标计算，未涉及盘后/实时双管线，`stock_daily.adj_factor`、因子、市值等零改动。
- **未成交/未执行记录**：不涉及回测/信号/成交，无未成交记录。未执行项：①全量公告爬取（按派单禁止）；②`announcement_posted` 对拍（该表不存在，已改代用并登记）；③12 行未下载 PDF 原件（只存直链，非失败）。

---

## §四 边界声明

- 未全量爬取：仅 1 次查询、1 页 30 条、筛 15 条；未并发、未高频（相邻请求 ≥1.2s）。
- 未判 gate / admission / OOS / R3 / R6；落库 ≠ 验证层准入（§9.2）。
- 未写双源校验通过类结论；未写 `复核报告-*.md`；未 git add/commit/push。
- 未改 `stock_disclosure_schedule` 既有行；未碰 #510/#514/#515 在办文件与取证。
- 写库范围仅：`CREATE TABLE announcement_raw` + 15 行 INSERT（单事务）；主库文件大小前后均为 **4,057,227,264 B**（WAL 模式，`-wal` 144,232 B 为正常增量日志，非整库复制）。

---

## §五 改动文件清单

**代码/数据（不入 git）**
- `data/fusiontrader.db`：新增表 `announcement_raw` + 索引 `idx_announcement_raw_code_date` + 15 行
- `data/dsde245/raw/query_ndbg_2026-04-20_30_p1.json`（原始响应）
- `data/dsde245/sample_rows.json`（15 条样本）
- `data/dsde245/compare.csv`（15 条对拍）
- `data/dsde245/insert_result.json`（建表/写入/幂等/C2/快照签名）
- `data/dsde245/pdf_manifest.json` + `data/dsde245/pdf/{1225274378,1225273091,1225269023}.pdf`
- `data/dsde245/checks.txt`（E1~E6 / C1~C5 命令输出）

**文档（结案时入批）**
- `虚拟团队/流转/交付-DS-DE-245-CNINFO公告PDF一手源落地-数据工程.md`（本件）
- `虚拟团队/05-台账.md`（追加回合 DE-250）

**未改动**：`stock_disclosure_schedule` / `stock_daily` / `selection_results` / 任何脚本代码。

---

## §六 反例 C1~C5（命令与输出见 `data/dsde245/checks.txt`）

| # | 反例 | 实测结果 |
|---|---|---|
| **C1** | 不一致记录是否被覆盖 | `sz.300572` CNINFO 2026-04-30 vs 库 2026-04-25 → **只登记 `compare.csv`**；`stock_disclosure_schedule` 相关行快照 sha256 **前=后**（`schedule_unchanged=true`），零 UPDATE |
| **C2** | 非 CNINFO 来源混入 | 插入 `source_tag='ths'` → **`sqlite3.IntegrityError: CHECK constraint failed: source_tag='cninfo_pdf'`**，被硬拒，表内仍只有 `cninfo_pdf` 15 行 |
| **C3** | 接口失败时是否造数 | 请求 `.../query_INVALID` → **HTTP 404**；写入前后 `COUNT(*)` 均 15，**新增 0 行** |
| **C4** | 禁词 | `grep -rl` 双源校验通过类表述于本单交付件 + 取证目录 = **0** |
| **C5** | `data/` 是否入库 | `git status` 中 `data/` 路径 **0 行**；`data/` 被 `.gitignore` 覆盖；`data/dsde245` 跟踪文件 0 |

---

## §七 遗留与风险

1. **`announcement_posted` 不存在**：R-3 为代用对拍（`stock_disclosure_schedule`）。若后续要按派单原文对拍，需先立单建表；本单不擅自造该表。
2. **300572 安车检测日期不一致**（CNINFO 04-30 / 东财 04-25）：已登记不覆盖，建议 PM 决定是否另立数据质量单核查（可能为东财口径或 CNINFO 更新时点差异）。
3. 4 只退市票无披露表行：属覆盖缺口，不是对拍不一致；已在 `compare.csv` 标 `db_missing`。
4. 15 行只是单页样本，**不构成全量覆盖**；后续扩量须另单并继续限速。
5. 台账取号：派单写 DE-247，实际已占用，本回合取 **DE-250**（grep 自证 0）。

---

**依据**：`派单-DS-DE-245-CNINFO公告PDF一手源落地-数据工程.md` §二/§三/§四/§五；`纲领/07-数据字典.md` §9.1/§9.2；`纲领/05-公共条款.md` §二/§三；`流转/00-任务闭环索引.md` #513；`data/dsde245/` 全部取证。

*数据工程 · 2026-12-02 · DE-250 · DS-DE-245 · announcement_raw 建表 + 15 行单源落库 · 对拍 10 一致/1 不一致/4 缺行 · C1~C5 全过 · 未判 gate · 待 PM 粗评*
