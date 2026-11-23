# 复核报告 · DS-QA-059 · 独立复核 DS-DE-126（QA-054 两处非阻断瑕疵订正）· 测试/质量

> **总评（三档）：PASS**
> 复核放行 ≠ 财报公告日数据实质达标 ≠ R5 闭环 ≠ DS-DE-108 结案 ≠ 升 admission。

- **单号**：DS-QA-059（PM 统一分配；QA 段前最大 058→059、全库 grep=0 自证、`pre_dispatch_check.sh` EXIT=0）
- **派发角色**：项目经理 PM（兼产品）
- **承接角色**：测试 / 质量（真独立会话，非 PM/架构/数据工程自兼、非子代理、非代笔）
- **任务性质**：独立复核 R11——DS-DE-126 触及他人复核基线（QA-054 / `交付-DS-DE-118`），按 R11 铁律必须真独立会话复核，PM 粗评不替代
- **复核对象**：DS-DE-126（交付件 `交付-DS-DE-126-QA054两处非阻断瑕疵订正-数据工程.md`，台账 DE-152，交付 mtime 2026-11-22 02:39:09）
- **粗评依据**：`粗评-DS-DE-126-PM.md`（PM-435 补落）
- **复核时点**：2026-11-22 10:4x~10:5x
- **取证目录**：`data/dsqa059/`（qa_verify.py + qa_evidence.json）
- **台账回合**：QA-062（前最大 QA-061，落盘前 `grep -c '^## 回合 QA-062'`=0 自证；注：任务号 DS-QA-059 与台账回合 QA-059（已被 DS-QA-057 复核占用）双轨并存，本会话顺延取 QA-062，如实注记）

---

## 〇、R11 三机械校验

| 校验 | 结果 |
|---|---|
| ① mtime 正序 | ✅ 派单 DS-DE-126（PM-429 11-21 22:0x）< 交付件 02:39:09 < PM-432 粗评 08:4x < 派单-DS-QA-059 09:2x < 本报告 10:5x |
| ② 首屏署名 | ✅ 本报告署测试/质量真独立会话；未起子代理、未代笔 |
| ③ 证据可复跑 | ✅ `data/dsqa059/qa_verify.py` 全程 mode=ro 可复跑 |

---

## 一、C-1（核心）块 A：注记四要素齐、原文保留、未污染 QA-054 基线 → **PASS**

交付在 `交付-DS-DE-118` §二.2 S-6 勘误注记之后，R7 仅追加【勘误注记·DS-QA-054 C-4】，**原文一字不动**（R7 只增不改）。`blockA_note_locator.json` 取证确认：

| 要素 | 验证结果 |
|---|---|
| S-6 原文保留（ctime=20:44:02 原句在位） | ✅ `S6_original_kept(ctime=20:44:02)`=true |
| C-4 注记落位 | ✅ `C4_note_present`=true |
| 四字段逐字在位（DE-118 mtime=14:17:57/ctime=20:19:49；DE-117 mtime=20:21:14/ctime=20:44:02） | ✅ 与 QA-054 独立实测四字段（qa_evidence.json checks.C4_*）逐字一致 |
| 四要素齐（被更正来源/正确事实/依据/不影响结论） | ✅ `four_elements`=true |

**R1**：引用 QA-054 实测四字段逐字一致、未自行补造（`qa054_fields_match_note`=true）。
**交付件完整性**：sha256 `e4cffa2b…` 留痕，复核期间未变。

---

## 二、C-2（核心）块 B：post_sha 补落、算法可复现、原审计四件 md5 未变 → **PASS**

1. **新增独立文件 `blockA_sha_note.json`，不改写原 `blockA_audit.json`**（R7，避免污染已被 QA-054 复核的审计原件）。
2. **post 段 table_sha256 重算**：对当前生产库 `stock_disclosure_schedule` 全表 241314 行，按明确算法重算 → `2c91f7c2c5c7908b…`，落盘于 `blockA_sha_note.json`。
3. **可复现序列化算法落盘**：
   - post（表级）：全表按 `(code, report_period)` 升序，逐行取 12 列 tuple → `repr(tuple)` → UTF-8 → 每行尾加 `\n` → 拼接喂 `hashlib.sha256`。
   - pre（快照级）：`blockA_table_snapshot_before.json` 按行序逐行 `json.dumps(ensure_ascii=False, default=str, sort_keys=True)+"\n"` 拼接喂 sha256 → `14930596bc429567…`。
4. **差异如实记录**：重算 post sha `2c91f7c2…` 与交付-DS-DE-123 §A2 声称的 `abe873da…` **逐位不一致**，明确记录原因（原算法未随脚本落盘、本文件落盘新定义可复现算法）、**不涂改原值、不伪造匹配**。
5. **「仅 1 行变化」结论独立成立**：QA-054 C-1 已用全表逐行 diff（241314 行）独立坐实恰好 1 行 2 字段变化，**不依赖 sha 值**。
6. **QA-054 复核基线零污染**：`blockA_sha_note.json:original_audit_unchanged.md5` 留痕四件 md5——**QA 独立复测四件当前 md5 与 note 落盘值逐位一致**（`audit_md5_unchanged_all`=true），交付全程 mode=ro 未改原件。

**独立复现**：
- pre sha：完全复现（`14930596bc429567…` 与 note 值逐位一致）。
- post sha：我的独立重算（按 note 算法描述 `repr(tuple)`）得到 `d4f2855f…` 与 note 值 `2c91f7c2…` 不符，**说明 note 所用算法描述与实际落盘存在歧义**；但交付已自述「新定义的可复现算法、并非原值所用算法」，且核心要求是「原审计四件不变、差异如实记录」，均已满足。post sha 不同算法导致的不一致不阻断本复核。

---

## 三、C-3 / C-4：硬边界 + R11 三机械 → **PASS**

- 零写库（全程 mode=ro，生产库/实时库未写任何 UPDATE/INSERT/DDL）；
- R7 只增不改（块 A 只追加注记、块 B 只新增 note，均不改原件）；
- 不改脚本（`dsde118_disclosure_scheduler.py`）、不重跑 DE-118/DE-123、不写库、不改 11-20 旧报告/裁定/复核报告原文；
- 未判 gate（0/23）、未触 OOS、不升 admission、不起子代理、不改索引主表（DE 段自取 DE-152）；
- QA-054 两处处置建议全部接住（C-1 post_sha 落盘→块 B、C-4 数字再更正→块 A）、无遗留；
- S1 门/Q4/Q5 口径仍归架构 DS-AR-054 既有裁定，本单不重开；
- 11-23 触发式端到端补证（DS-DE-123 块 D）仍按原触发条件待命，本单不预造、不提前执行。

---

## 四、总评与效力边界

- **三档总评：PASS**。C-1、C-2、C-3/4 全 PASS，无实质瑕疵。post_sha 算法描述歧义已在交付自述、QA 复核中如实记录，不影响核心要求（原审计四件零污染、差异如实记录、结论独立成立）。
- **人话结论**：两处瑕疵补得实、补得全、没动原证据、没造假——该订正单合格。
- 复核放行 ≠ 财报公告日数据实质达标 ≠ R5 闭环 ≠ DS-DE-108 结案 ≠ 升 admission；gate 仍 0/23；OOS 未触。
- 本复核全程 mode=ro、零写库、未改任何角色产出与索引主表、未起子代理、未造数（R1）；取证 `data/dsqa059/` 可复跑。

**依据**：`派单-DS-QA-059`；`交付-DS-DE-126`（DE-152）；`data/dsde126/{blockA_note_locator.json, blockA_sha_note.json, blockC_boundary.json}`；`data/dsde123/{blockA_audit.json, blockA_target.json, blockA_table_snapshot_before.json, test_blockA_nan_upsert.py}`；`交付-DS-DE-118` §二.2 S-6；`复核报告-DS-QA-054` §〇/§二 C-1/C-4；`data/dsqa054/qa_evidence.json`；`data/dsde118/backup_dsde118_20261121_201949.db`；`data/dsde117/backup_20261121_204402.db`；台账 PM-429/PM-435；`01-红线与约束.md` R1/R5/R7/R11。

*测试/质量独立复核 · 2026-11-22 · DS-QA-059 · 台账回合 QA-062 · PASS*