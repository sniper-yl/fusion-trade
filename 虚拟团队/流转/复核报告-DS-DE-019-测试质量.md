# 复核报告 · `DS-DE-019` 附随独立复核（测试/质量，2026-11-10）

> **性质**：附随已编号 `DS-DE-019` 的独立复核，**不占 `DS-QA-###` 编号**（复核单头部明述 + 常态约束「附随单不占 QA 号」；本回合无用户 override）。复核回执追加写入既有 `## 回合 DE-021`。
> **复核对象**：`流转/交付-DS-DE-019-stock_st_period建表与灌库-数据工程.md`（mtime 10:48:22）+ 台账 `DE-021`。
> **复核单**：`复核单-DS-DE-019-附随独立复核-测试质量.md`（mtime 10:58:39）。
> **纪律**：只报不改；独立复跑**不采信自述**；生产库只读（`mode=ro` + `PRAGMA query_only=1`）；未写库/未改码/未改交付原文/未代签/未判放行。
> **R11 时序**：交付 10:48:22 > 派单 10:14:56 ✅；本报告 mtime 晚于复核单 10:58:39 ✅。
> **方法特点**：C2 采用**全表 md5 复算**与指纹锚点 `fingerprint_after_de019.json` 逐一比对（非仅读交付自述）；before→after 指纹 diff 确认变化边界。

---

## 一、复核对象与独立复跑

- 对象：`交付-DS-DE-019-stock_st_period建表与灌库-数据工程.md`（自述台账 `DE-021`）。
- 独立复跑（生产库只读，未写一行）：
  - **A 组**：交付/派单/复核单 mtime 比对；`grep -c "^## 回合 DE-021"`=1（落盘合规）；4 脚本 `py_compile` 全部通过；`--check`/`--dry-run` flag 存在于 `create_stock_st_period_table.py` / `build_stock_st_period.py`。
  - **B 组**（SQL 直查生产库）：B1 行数/票数/起止/未闭合；B2 status 分布；B3 枚举越界；B4 `source_tag` 空值；B5 前视防护（`start_date==ann_date` 计数 + 抽样 8 行核验 `start_date`=下一交易日）；B6 `*ST红阳` 必测样例（DB 行 + 原始 `classification_log.json` 双核）。
  - **C 组**：C1 表数（用户表 24 vs sqlite_master 25 含内部 `sqlite_sequence`）；C2 **24 张用户表逐表 md5 复算**比对指纹锚点；C3 `src/`/`web/` 10:14 后改动；C4 验证层/因子/`st_at` 触碰；C5 备份库（建表前）表数与可回滚性。
  - **D 组**：D1 `continuity_report.json` breaks=193 + 抽样库内 GAP 查验；D2 `pending_queue.json` len=229；D3 `classification_log.json` UNMAPPED=127；D4 `st_unknown` 入库 0 行；D5 禁语核查（否定语境）。

---

## 二、结论（必答四问，唯一答案）

### ① 交付物与落盘是否成立？
**成立（A1~A4 全通过）。**
- A1：交付 mtime 10:48:22 > 派单 10:14:56，R11 时序成立。
- A2：`grep -c "^## 回合 DE-021"`=1；DE 段实查最大 `DE-020` → +1=`DE-021`，无撞号。
- A3：4 脚本（`fetch_cninfo_st.py` / `create_stock_st_period_table.py` / `build_stock_st_period.py` / `validate_st_period_sources.py`）均存在且 `py_compile` 通过。
- A4：`create --check`（只打印结构、不建表）、`build --dry-run`（不传 `--db` 即不写库）flag 齐备，可复跑性成立。

### ② 数据事实是否与自述一致？
**一致（B1~B6 逐项贴实测值）。**

| 项 | 自述 | 独立实测 | 判定 |
|---|---|---|---|
| B1 行数/票数/起止/未闭合 | 1295 / 773 / 2010-02-08~2026-11-04 / 203 | 1295 / 773 / 2010-02-08 / 2026-11-04 / 203 | ✅ |
| B2 status 分布 | *ST=900 / ST=395 | *ST=900 / ST=395 | ✅ |
| B3 七值外行数 | 0 | 0 | ✅ |
| B4 `source_tag` 空值 | 0 | 0 | ✅ |
| B5 前视防护 | `start_date==ann_date`=0；生效日=公告日+1 交易日 | 该计数=0；抽样 8 行 `start_date` 均为 `ann_date` 下一交易日（含跨周末/节假日，如 2023-04-28→2023-05-04） | ✅ L23 成立 |
| B6 `*ST红阳` | 2024-12-17 公告 → 行 `start=2024-12-18`/`status=ST`/`ann=2024-12-17`/`basis=cninfo_announcement`/`source_tag=cninfo_fulltext`；`delist=REVOKE_FULL`/`other=KEEP`；Q1 迁移 `*ST→ST` | DB 行完全一致；原始 `classification_log.json` 2024-12-17 记录 `kind=EFFECTIVE`/`actions={"delist":"REVOKE_FULL","other":"KEEP"}`/`admitted=true` 逐字吻合 | ✅ |

> 注：B6 在先段（2022-05-05~2024-12-17）库内记为 `ST` 而非 `*ST`，交付已透明登记为 C-4 缺口（无在先戴帽公告证据，未伪造）——属如实登记，非缺陷。

### ③ 是否零越权 / 零污染？
**是（C1~C5 全通过，最强证据为全表指纹比对）。**

- **C1 表数变化**：生产库用户表 **23 → 24**，唯一新增 = `stock_st_period`；`sqlite_master` 裸数 25 含 1 张内部表 `sqlite_sequence`（AUTOINCREMENT 自动产生，非用户表，交付「24」指用户表，口径正确）。
- **C2 逐表指纹零变化（决定性）**：复算全部 24 张用户表 md5，与 `fingerprint_after_de019.json` **100% 吻合**；before→after diff 显示**仅 `stock_st_period` 新增 + `data_source_registry` 15→16 行**，其余 22 表行数+md5 全等（`stock_daily` 14,196,628/`6ee29237…`、`stock_st_history` 2,496,693/`907817725bfd…`、`trade_calendar` 4,128 等均一致）。
- **C3**：10:14 后 `src/` 无 `.py`、`web/` 无 `.ts`/`.js` 被改（空）。
- **C4**：脚本未写验证层 / `level_tag=validation` / `st_at` / 因子路径；唯一命中 `validation=blocked_pending_resume` 是写入 `data_source_registry.notes` 的标记文本（设计内）。
- **C5 备份可回滚**：`data/backup_de019/fusiontrader_before_de019_20261110_102232.db`（3.24GB，10:22:38）只读打开，**23 用户表、无 `stock_st_period`**，确为建表前状态，可回滚。

### ④ 总判定（唯一答案）
**可采信。**

无「基本可信」等模糊表述。依据：A/B/C/D 四组 22 项核验全部通过；零红线触碰；核心安全断言（零越权写库、零污染、前视防护 L23、必测样例正确、`st_unknown` 0 入库）均经独立只读实测证实。仅 2 项非阻塞备注（§三），不影响可信度。

---

## 三、缺陷清单

- **红线触碰（R1/R5/R7/R11）**：**0**。
  - R1 造数：无（未插值/推测，193 断点/229 无起点如实登记）。
  - R5 口径：无（严格按 `DS-AR-013` Q5 十四项，冲突项 C-1~C-5 均保守收口）。
  - R7 越权：无（仅新增 1 表 + registry 1 行，未动其余）。
  - R11 时序：交付晚于派单、本报告晚于复核单，均成立。
- **功能/登记缺陷（F-n）**：**F-0**（无功能缺陷阻塞采信）。
- **裁定层缺陷（G-n）**：**G-0**。
- **备注 / 观察（非缺陷，不阻塞，供 PM/数据工程参考）**：
  1. **`表数` 计数口径**：交付「表数: 24」指用户表，若按 `sqlite_master` 裸数会得 25（含内部 `sqlite_sequence`）。建议交付补一句「不含内部 `sqlite_sequence`」以免跨角色核对时误判。
  2. **D4 派生计数 814 未精确复现**：其绑定硬断言「`st_unknown`/`unknown` 入库 0 行」已实测证实（=0，安全结论成立）；但「814 条全撤且无其他类型」为代理统计，本次以多口径复现得 482~1063 不等（如 `delist=REVOKE_FULL-only`=482、`含撤销&EFFECTIVE&无实施类`=756），均未精确等于 814。建议交付补充该 814 的统计口径定义以便复现（属计数说明问题，不影响表正确性）。

---

## 四、边界（明确不做）

- 未写库 / 未改码 / 未改交付原文 / 未代签 / 未判放行 / 未恢复策略线 / 未派单。
- 不裁定缺口口径：C-1 枚举冲突、193 断点、229 无起点、127 未覆盖措辞、79 非 A 股码清洗、814 待裁定公告、11-02~11-06 日度缓存升级 —— 归架构/PM 裁定，本复核仅核「是否如实登记、数量是否属实」。
- 三标记（`level_tag=advice` / `admission: system_only` / `validation: blocked_pending_resume`）经核验齐全：`quality_status='admission: system_only'`（真实列）、另两项以文本写入 `data_source_registry.notes`；两标记非结构化列（交付已自陈），提醒后续系统线引用时须解析 notes 文本。
- 策略线暂停令 `SL-005` 一字未动；S9 仍不可派（`src/indicators` 未建）；零族解锁维持不变。
- 本表 `admission: system_only`、**未上用户页面、未进验证层、不当因子**；入库不等于「数据可用/已就绪」，覆盖完整性缺口（193/229/127）仍待补源或裁定。

---

## 五、台账落盘说明

- 本复核**不占 `DS-QA-###` 编号**（复核单头部明述 + 常态约束）。复核单「纪律」段虽写「台账回执按 QA 段正文最大 +1 自取」，与头部「不占 `DS-QA-###` 编号」存在内部张力；本次以**显式头部声明 + 无用户 override** 为准，将回执追加写入既有 `## 回合 DE-021`，未新建 `QA-004`。若 PM 采「纪律」解读，可将其改写为独立 `QA-004` 回合，本复核内容不变。
- 复核报告：`流转/复核报告-DS-DE-019-测试质量.md`（mtime 晚于复核单 10:58:39）。
- 提请 PM 办理（QA 不自行改）：① 更新闭环索引 #36；② 裁定 C-1 与 814 条待裁定公告；③ 裁定 193 断点 / 229 无起点 / 127 未覆盖措辞是否另立补源单；④ 知悉 `data/FusionTrader.db` 大小写笔误（实际生产库 `data/fusiontrader.db`）。

**依据链**：`复核单-DS-DE-019` / `派单-DS-DE-019` / `交付-DS-DE-019` / `05-台账.md` `PM-043`/`PM-047`/`DE-021` / `DS-AR-013` §五 / `SL-009` §6.2/§6.4 / `01-红线与约束.md` L23/R1/R5/R7/R11 / `data/fingerprint_before_de019.json`·`_after_create_`·`_after_de019.json` / `data/cninfo_st/*.json` / `data/backup_de019/*`。
