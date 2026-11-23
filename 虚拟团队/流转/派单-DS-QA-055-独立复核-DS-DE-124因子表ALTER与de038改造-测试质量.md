# 派单 · DS-QA-055 · 独立复核 DS-DE-124（因子表 ALTER + de038 双条件过滤改造）· 测试/质量

> **单号**：DS-QA-055（PM 统一分配；落盘前全库 grep=0 自证；QA 段前最大 DS-QA-054）
> **派发角色**：项目经理 PM（兼产品）
> **承接角色**：测试/质量（真独立会话，非 PM/架构/数据工程自兼、非子代理、非代笔）
> **任务性质**：独立复核 R11——DS-DE-124 涉及**实时库表结构 ALTER + 改两个脚本**（`dsde115_post_close_factors.py`、`de038_parity_check.py`），按 R11 铁律必须真独立会话复核，PM 粗评不替代
> **派发时点**：2026-11-22 00:0x
> **前置核查**：`pre_dispatch_check.sh DS-QA-055` EXIT=0（编号 grep=0、索引未占用，人工确认三源一致）
> **复核对象**：DS-DE-124（交付件 `交付-DS-DE-124-AR053澄清落地ALTER与de038改造-数据工程.md`，台账 DE-148，交付 mtime 2026-11-21 23:53:12）

---

## 〇、一句话说清要干什么

数据工程按架构澄清（AR-053/AR-054）把 `post_close_daily_factors` 表结构改了（加 `caliber_version` + 两列改名 + 唯一索引）、同步改了写入管道列名、把 de038 第 2 项过滤扩成双条件。你要独立核实这些改动**真的落地、没写坏库、没放宽判定口径**，并给三档总评。

---

## 一、前置状态核实表（派单模板强制）

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `grep DS-DE-124 WHITELIST_RULES.md` | 否（非白名单任务） | PM / 11-22 00:0x |
| 读索引实行 | `grep -n "DS-DE-124" 00-任务闭环索引.md` | #327 已派单·待交付→本单后改粗评待R11 | PM / 11-22 00:0x |
| 读台账最新回合 | `grep -A 20 "DE-148" 05-台账.md` | DE-148 交付到账（表ALTER+de038改造） | PM / 11-22 00:0x |
| 读交付件 mtime | `stat 交付-DS-DE-124*.md` | 2026-11-21 23:53:12 | PM / 11-22 00:0x |
| 三源一致性 | 索引=台账=交付件 | ✅ 一致（均"已交付待粗评") | PM / 11-22 00:0x |

---

## 二、复核范围与关注点（逐项定级：达标 / 有缺口 / 造假）

### C-1（核心）块 A 表结构 ALTER 真落地、零数据丢失、可回滚
- 实时库 `data/store_sys_realtime.db` 的 `post_close_daily_factors`：**10 列**（`code/trade_date/factor_json/price_caliber/factor_source/hist_rows/as_of/ingested_at/audit_note/caliber_version`）、**旧列名 `source_tag`/`note` 已不存在**、`caliber_version` 全 1（2728 行）、`factor_source` 值随 RENAME 保留（`post_close_pipeline_raw`）、唯一索引 `ux_post_close_daily_factors_pk(code,trade_date,caliber_version)` 在位。
- 六步留痕：备份 `data/dsde124/backup_dsde124_20261121_234918.db`（旧 9 列 2728 行可回滚）、前后指纹 pre `8a6813c2…`→post `fb7dcad8…`、行数恒 2728。`blockA_audit.json`/`blockA_fp.json` 核对。
- **R1 禁造假**：确认生产库 `data/fusiontrader.db` 全程 `mode=ro` 未被写（本单硬边界只动实时库）。

### C-2（核心）写入管道列名连带改造（上轮 PM 实质把关补入的坑，必查）
- `scripts/dsde115_post_close_factors.py`（md5 `7910ee0c…`）：L41~55 DDL、L138~170 INSERT/UPSERT 的列名/VALUES/`excluded.*` 是否全部从 `source_tag`/`note` 同步为 `factor_source`/`audit_note`、加 `caliber_version`；L188 run log 键同步 choice（交付选"同步改名+加 caliber_version 键"）。
- **写入断言** `assert "raw"=="raw" and CALIBER_VERSION==1` 在位。
- `blockA_dryrun.json`：新行 INSERT + 同键 upsert 双路径均无 `no such column`、影响行数各 1、事务回滚后实时库仍 2728 行零改动。
- **若只改表不改写入方，一跑就报 `no such column`**——这是本单成败关键，必须独立复跑 dry-run 或等价验证。

### C-3（核心）块 B de038 判定口径未放宽（上轮 PM 发现的第二个坑，必查）
- `scripts/de038_parity_check.py`（md5 `6df45d69…`）：第 2 项 `b_factors()`（L230~250）SQL 双条件 `WHERE trade_date=? AND price_caliber='raw' AND caliber_version=1`、保留 `if cal!="raw" or cv!=1: continue` 防御。
- **阈值 `THRESH["indicator_rel_parity"]=0.001` 逐字未改**、**未引入 A2 绝对差 0.02**、**分母算法 L119 `den = abs(avf) if abs(avf) > 1e-12 else (abs(bvf) if abs(bvf) > 1e-12 else 0.0)` 逐字未改**、**未引入架构 Q2-3 声称的 1e-6 单边下限**（该表述 PM 已核实不实，本单正确未采纳）。
- 结果字典 L286 `factor_source=post_close_pipeline_raw`（原 source_tag）描述同步。

### C-4 单测 9/9 与数据路径跑通（可复跑性）
- `data/dsde124/test_blockB_double_filter.py` 9 项：V1 cv=2 排除 / V1b cv=1 保留 / V2 hfq 排除 / V3 raw v1 进对拍 / V4a-d 阈值+分母+未引入1e-6+双条件SQL / V5 无 cv 列优雅降级。PM 已复跑 9/9 PASS，你独立复跑确认。
- 第 2 项双条件 SQL 在 2026-11-19 命中 2728 行、factor_json 可解析。

### C-5 新上报既有缺陷的定级建议（非本单范围，但要给判断）
- 交付件 §四上报：de038 `main` 全量跑在**第 4 项 L360** 查 `signals.direction`，但生产库 `signals` 表实列 `signal_type`（无 `direction`）→ `no such column: direction`。PM 已核实属实（signals 表 8 列、14 行，无 direction）。
- 请判断：①是否确属既有缺陷、与本单第 2 项改造无关；②交付方"不擅修、如实上报"是否符合硬边界；③是否建议 PM 另立单修第 4 项（修法/影响面给一句结论即可，**本单不要求你修**）。

### C-6 硬边界与 R11 三机械校验
- 未写生产业务库、未跑 de038 真实补跑、未改 `data/de038/` 11-20 旧报告原文（R7）、未改 AR-052/053 裁定原文、未改抽查源四常量/PM-088/gate/计划任务/admission/OOS、未判 gate（0/23）、未触 OOS、未升 admission、未起子代理。
- **三机械校验**：①mtime 正序（派单 22:11 < 备份 23:49 < 交付 23:53 < 本 QA 派单 00:0x < 你的报告）；②首屏署名测试/质量真独立会话；③证据 `data/dsde124/` 可复跑。
- **复跑纪律**：若你跑脚本会重写证据 JSON，先 `cp -p` 备份原件、复跑另存 `*.pm4xx-rerun.json`、恢复原件 md5/mtime（R7，参考 PM-421/423 踩坑）。

---

## 三、硬边界（复核方）

- 只出复核报告 + `data/dsqa055/` 取证，**不改任何原文**（交付件/脚本/裁定/报告/规范/清单）、**不写任何库**（生产库与实时库全程 `mode=ro`）、不跑 de038 真实补跑、不判 gate、不触 OOS、不升 admission、不起子代理、不改索引主表（QA 段回合自取）。
- **复核放行 ≠ 数据实质达标 ≠ R5 闭环 ≠ de038 出实测 ≠ DS-DE-108 结案 ≠ 升 admission**。

---

## 四、交付物与落点

- `虚拟团队/流转/复核报告-DS-QA-055-独立复核-DS-DE-124因子表ALTER与de038改造-测试质量.md`：首屏三档总评（达标档 / 有缺口档 / 造假档），C-1~C-6 逐项定级 + 证据引用。
- `data/dsqa055/`：复跑取证（表结构快照、md5、单测结果、mtime 清单等）。
- 台账 QA 段回合号自取、落盘前 `grep '^## 回合 QA-'` 自检、不改索引主表（变更记录可追加）。

## 五、依据链

用户 11-22 00:0x「DS-DE-124（DE-148）已交付，请确认结果，粗评，派发测试复核」；派单 DS-DE-124；交付 DS-DE-124（DE-148）；台账 PM-424/428、AR-054；`裁定-DS-AR-053` §三；`01-红线与约束.md` R1/R5/R7/R11；`系统线任务派单编号规则.md` §五.2。

> 📌 可直接复制转发的提示词见 PM 会话正文，本文件只留占位注记。
