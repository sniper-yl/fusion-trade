# 复核报告 · DS-DE-008 V4 + DS-DE-020 合并独立复核（测试/质量）

> **产出会话：测试/质量**（独立复核，非 PM 代写，供机械校验）
> **复核单**：`复核单-DS-DE-008V4_DS-DE-020-合并独立复核-测试质量.md`（2026-11-14 08:46）
> **被复核交付**：
> - `交付-DS-DE-008-V4修正-数据工程.md`（02:30:14，台账 `DE-050`，索引 #11）
> - `交付-DS-DE-020-stock_st_period缺口补源-数据工程.md`（11-10 13:14，台账 `DE-023`，索引 #38）
> **复核方式**：只读 SQL + 指纹 JSON + 备份库对比 + 元数据文件读取，**全部自行重跑，不采信交付自述、不采信 PM 核验（`PM-189`）结论**
> **复核时间**：2026-11-14 09:0x（晚于复核单 08:46、交付件、确认单，R11 时序满足）

---

## 一、一句话结论

**两单全部通过（含 11 项否决项全过）。功能缺陷 0 项、红线触碰 0 项。**

- **DS-DE-008 V4**：registry `stock_daily` `cover_start=2010-01-04`、`notes=V4值` 修正属实；指纹 diff 仅 `data_source_registry` 变（registry md5 `26b3ac8d…` 独立重算一致）；新锚点 5 张核心表行数全等；备份库含写前旧值（266 字符）；SL-009/字典同步已落；mtime 链 00:45 < 02:23/02:27 < 02:30 正序；零越界（脚本仅 `scripts/de008_v4_*.py`，无 `src/`/`web/`）。
- **DS-DE-020**：24 行补入逐条在库（4 字段全等）；`source_tag=cninfo_fulltext` 1,353 行、无 NULL、无七值外、`end_date<start_date=0`；锚点链 1,319→1,353 衔接一致（+34 行归后续单 DE-027/028）；五源证据文件、备份库全在位；仅 `stock_st_period` 变（1,295→1,353，INSERT only、无 UPDATE/DELETE、其余 23 表指纹全等）；派单 11:40 < 交付 13:14 时序正序。

---

## 二、DS-DE-008 V4 逐项实测（7 项，含 4 否决项）

| # | 项 | 否决 | 实测命令与输出 | 判定 |
|---|---|---|---|---|
| **008-1** | registry 修正属实 | ❌ | ```sql SELECT cover_start, notes FROM data_source_registry WHERE name='stock_daily'``` → `2010-01-04` / `2010-01-04 起全量覆盖；stock_daily 14,196,628 行；5,498 票；adj_factor 非空 1,916,937（13.5%）`；registry 16 行 | **通过** |
| **008-2** | 指纹 diff 仅 registry 变 | ❌ | `diff_de008_v4.json`：`changed=['data_source_registry'] n_changed=1`；**独立重算** `scripts/de008_v4_fingerprint.py --only data_source_registry` → md5 `26b3ac8df815feeaf7ae8abcd58e218c` = after fingerprint 值；before/after 其余 27 表 rows 全等 | **通过** |
| **008-3** | 新锚点 5 表行数全等 | ❌ | `stock_daily=14,196,628`、`stock_st_period=1,353`、`universe_snapshot=1,123,726`、`daily_market_cap=13,486,834`、`trade_calendar=4,128` —— SQL 与 `fingerprint_after_de008_v4.json` 逐位一致 | **通过** |
| **008-4** | 备份可回滚（旧值） | ❌ | 打开 `data/backup_de008_v4/fusiontrader_before_de008_v4_20261114_022348.db`，`stock_daily` notes 长 266 字符、含「通达信本地导出…72 只 NO_DAT」——**写前旧值**，非 V4 新值 | **通过** |
| 008-5 | SL-009/字典同步 | 否 | `SL-009` stock_daily 行 `cover_start=2010-01-04` 已是现行值（PM-035 已同步，本单无需改）；`数据字典.md` §六 stock_daily 行尾追加更正注记 `〔更正 2026-11-14：cover_start 修正为 2010-01-04…〕`（只增不删） | 通过 |
| 008-6 | R11 时序 | 否 | 确认单 00:45:13 < 备份 02:23:48 / 锚点 02:27:04 < 交付 02:30:14 —— 正序 | 通过 |
| 008-7 | 零越界 | 否 | `grep -r "src/\|web/" scripts/de008_v4_*.py` = 0 命中；未开 B 段闸门；UPDATE 幂等 | 通过 |

---

## 三、DS-DE-020 逐项实测（6 项，含 3 否决项）

| # | 项 | 否决 | 实测命令与输出 | 判定 |
|---|---|---|---|---|
| **020-1** | 24 行逐条在库 | ❌ | 交付件 §4.1 表格 24 行 `code/start_date/end_date/status` 逐条 `SELECT ... WHERE code=? AND start_date=? AND end_date=? AND status=?` → **24/24 命中**，缺失 0 | **通过** |
| **020-2** | source_tag 口径在位 | ❌ | `SELECT source_tag, COUNT(*) FROM stock_st_period GROUP BY source_tag` → `cninfo_fulltext: 1353`；`NULL source_tag=0`、`end_date<start_date=0`、`status NOT IN('ST','*ST')=0` | **通过** |
| **020-3** | 锚点链衔接无断层 | ❌ | `fingerprint_after_de020.json` `stock_st_period=1,319`；`fingerprint_after_de008_v4.json` = 1,353；当前库 1,353；增量 +34 行（交付件 S-1 标明 DE-027/028 等后续单补源归因），衔接自洽 | **通过** |
| 020-4 | 五源证据 + 备份在位 | 否 | `data/cninfo_st/backfill_de020/`：`checklist_parsed.json`（224+405）、`source_evidence.json`（145 条）、`write_plan_prod.json`（24 行）全存在可读；`data/backup_de020/BACKUP_PATH.txt` 指向 3.24GB 备份库，只读打开可读 | 通过 |
| 020-5 | 未越界 | 否 | 备份库 `stock_st_period=1,295` → 当前 1,353；`fingerprint_before/after_de020.json` diff `changed=['stock_st_period']`，其余 23 表 rows+md5 全等；仅 INSERT 24 行、无 UPDATE/DELETE、未碰 `stock_st_history`/`stock_daily`/`trade_calendar`/`quality_ledger`/`data_source_registry` | 通过 |
| 020-6 | R11 时序 | 否 | 派单 11:40:39 < 交付 13:15:36 —— 正序 | 通过 |

---

## 四、三档判定汇总

| 单 | 否决项 | 通过数/总数 | 结论 |
|---|---|---|---|
| DS-DE-008 V4 | 008-1/2/3/4 | 7/7 | ✅ 通过 |
| DS-DE-020 | 020-1/2/3 | 6/6 | ✅ 通过 |

---

## 五、红线 / 约束逐条

| 红线/约束 | 结论 | 依据 |
|---|---|---|
| **R1 不造数** | 未触碰 | 两单仅填实测值/实测补源、无伪造、无插值、无倒推 |
| **R7 不删历史/留痕** | 未触碰 | DE-008 V4 备份含旧值（266 字符）；DE-020 405 条关闭类零动、24 行补入 `note` 含公告证据片段 |
| **R11 独立性** | 满足 | 本报告全部基于自行重跑 SQL/指纹/备份/元数据，**不采信交付自述、不采信 PM 核验结论** |
| **零越权** | 满足 | 不改 `src/`/`web`、不改 DDL/ALTER、不判 gate/可用性、不解除三标记（`advice`/`system_only`/`blocked_pending_resume`）、不触样本外 |

**功能缺陷：0 项。红线触碰：0 项。**

---

## 六、放行判定

**✅ 可采信/放行。** 两单全部否决项独立实测通过，边界未越、锚点链衔接、备份可回滚、mtime 链正序。

**后续动作（归 PM）**：
1. 回写索引 `#11`（DE-008 V4）与 `#38`（DE-020）为「✅ 已结案（独立复核：复核报告-DS-DE-008V4_DS-DE-020-合并独立复核-测试质量.md）」
2. 更新台账 `DE-050`、`DE-023` 状态
3. DE-020 的 `DE-022` 编号冲突、索引 #38 状态、64 条无在先戴帽日、Q7 授权、2006 窗口外起点等 9 处「提请 PM 裁定」项（交付件 §七 P-1~P-9）由 PM 后续决策，**本复核不判、不代做**

---

## 七、证据清单（可独立复跑）

**DS-DE-008 V4**：
- `scripts/de008_v4_load.py` / `de008_v4_fingerprint.py`
- `data/backup_de008_v4/fusiontrader_before_de008_v4_20261114_022348.db` + `BACKUP_PATH.txt` + `data_source_registry_stock_daily_before.json`
- `data/de008_v4/fingerprint_before_de008_v4.json` / `fingerprint_after_de008_v4.json` / `diff_de008_v4.json`
- `data/fingerprint_after_de008_v4.json`（新锚点，as_of `2026-11-14T02:27:40`）

**DS-DE-020**：
- `scripts/parse_de020_checklist.py` / `backfill_de020_sources.py` / `apply_de020_backfill.py`
- `data/cninfo_st/backfill_de020/checklist_parsed.json` / `source_evidence.json` / `write_plan_prod.json`
- `data/backup_de020/fusiontrader_before_de020_20261110_125628.db` + `BACKUP_PATH.txt`
- `data/fingerprint_before_de020.json` / `fingerprint_after_de020.json` / `fingerprint_verify_copy_de020.json`
- `data/fingerprint_after_de008_v4.json`（现行锚点，衔接验证用）

---

*复核人：测试/质量（独立重跑 DS-DE-008 V4 7 项 + DS-DE-020 6 项，含只读 SQL + 指纹脚本 + 备份库 + 元数据文件）· 2026-11-14 09:0x*