# 交付：DS-DEV-752 · 未分类旧备份判定清单-开发

> **单号** DS-DEV-752｜**索引** #798｜**承接角色** dev｜**attempt** 1｜**任务性质** 只读盘点（零写入：不删任何文件、不改 `data/` 下任何 .db、不跑 `--apply`）
> **patch**：`虚拟团队/流转/patch-DS-DEV-752-未分类旧备份判定清单.patch`（15688 B / MD5 32d31c5a6c4b48d2b80a4797c44d32b3）
> 交付目录：`虚拟团队/流转/_queue/outbox/DS-DEV-752.1/`｜验收命令清单：`验收命令清单.json`（A1–A7 对应派单 §四 1–4 组）

## 一、四项全量盘点（与 backup_guard「未分类跳过 4 项」逐项对账）

对账锚点（E1 实跑）：`[backup_guard] 扫描根 /home/super/workbuddy/fusion-trade/data：保留 19 项 / 候选删除 0 项（约 0.0G）/ 未分类跳过 4 项`，4 项跳过理由一致（无时间戳，疑似任务单备份，沿用 weekly 规则跳过），且 E1 输出末行自证 `dry-run：未删除任何文件`。逐项对账如下（size 为字节，mtime 取 ls/stat 实测，证据 E2/E3/E4）：

| # | 路径 | du -sb (B) | 折算 | 内部文件（size B / mtime） | 来源单号 | 索引行 | 单号状态 |
|---|---|---|---|---|---|---|---|
| 1 | `data/backup_dsde264` | 28,135,940,278 | 26.21 GiB | 3 个整库副本 + 2 元数据：`fusiontrader_before_20261230_220017.db`（9,376,313,344 / 2026-12-30 22:05:16）、`fusiontrader_before_20261231_220017.db`（9,378,918,400 / 2026-12-31 22:04:01）、`replica_verify.db`（9,380,708,352 / 2026-12-31 22:04:58）、`BACKUP_MD5.txt`（89 / 12-31 22:04）、`BACKUP_PATH.txt`（93 / 12-31 22:04） | DS-DE-264（目录名沿用来源单号；BACKUP_PATH/Md5 指向 12-31 副本） | #548 | **结案** |
| 2 | `data/backup_milestone` | 9,378,953,781 | 8.73 GiB | `fusiontrader_before_pm1829_20270102_010723.db`（9,378,918,400 / 2027-01-02 01:11:05）、`….db.manifest.json`（2,613 / 01:14:37）、`….db-shm`（32,768 / 01:14）、`….db-wal`（0 / 01:14） | 无（**PM-1833 里程碑快照，非任务单**；manifest 记 mode=full、bytes=9,378,918,400 与实物一致，E4） | — | 非任务单 |
| 3 | `data/dsde242/main_b5213_20261231_213033` | 9,378,932,026 | 8.73 GiB | `backup_before.db`（9,378,918,400 / 2026-12-31 21:33:20） | DS-DE-242 | #502 | **结案** |
| 4 | `data/dsde242/main_b5214_20261230_223121` | 9,378,030,977 | 8.73 GiB | `backup_before.db`（9,378,017,280 / 2026-12-30 22:40:41） | DS-DE-242 | #502 | **结案** |

合计 56,271,857,062 B ≈ **52.41 GiB ≈ 52.4G**，与派单口径一致；4 项与 backup_guard 未分类 4 项逐项对应，无多无漏。
单号状态核验：`虚拟团队/流转/00-任务闭环索引.md` 系统线任务表实查——#548 DS-DE-264 = 结案、#502 DS-DE-242 = 结案、#798 本单 = 已派发；E7 `git status --porcelain` 与盘点前基线（`_evidence/DS-DEV-752/git_status_before.txt`）比对，本单未新增任何 `data/` 改动。

## 二、逐项判定建议与策略依据

依据（唯一源）：`scripts/weekly_backup_cleanup.py` 头部判定口径（顾问规格-历史备份保留策略-MUSE.md 第 4 条）——① 未结案单备份全留；② 结案单备份保留 7 天回滚窗口（`--keep-days` 默认 7），超期才进入候选；③ 同任务多份备份结案超期整单进候选（不按「每单留最后一份」剔除）；辅以 `scripts/backup_guard.py` 口径（带时间戳备份每类留最新 1 份、超 7 天删）。**窗口锚点 = 备份文件自身 mtime**（回滚窗口自备份落地起算）。

| # | 判定 | 依据与到期判断 |
|---|---|---|
| 1 `backup_dsde264` | **保留（窗口内）；2027-01-06/07 到期后整目录进候选** | 来源单 DS-DE-264/#548 已结案 → 适用第 ② 条 7 天窗口。3 副本 mtime 均 2026-12-30/31，截至盘点日 2027-01-02 均 <7 天：12-30 副本到期 2027-01-06；12-31 副本与 replica_verify.db 到期 2027-01-07。到期后按第 ③ 条整目录进候选；其中 12-31 副本与里程碑快照逐字节相同（见 §三），届时与 #2 二选一保留。 |
| 2 `backup_milestone` | **待 PM**（建议去重：删本快照、保 `backup_dsde264` 同值副本；若 PM 认定里程碑快照需独立命名留存则全留） | 非任务单备份，不适用 weekly 口径 ①②；属 PM-1833 自建里程碑快照，处置权在 PM。内容与 `backup_dsde264/fusiontrader_before_20261231_220017.db` **逐字节相同**（全量 MD5 `cf04045bb9b029969adee61affca4a11`，E5 实测复现）→ 去重净释放 8.73G、零信息损失。 |
| 3 `dsde242/main_b5213…/backup_before.db` | **保留（窗口内）；2027-01-07 到期后可删** | 来源单 DS-DE-242/#502 已结案 → 7 天窗口；mtime 2026-12-31 21:33 → 到期 2027-01-07。与 12-31 副本 size 相同但 tail32 异（`f0f97874…` ≠ `b4cc0f6e…`，E6）→ 非重复副本，独立计数。 |
| 4 `dsde242/main_b5214…/backup_before.db` | **保留（窗口内）；2027-01-06 到期后可删** | 同上；mtime 2026-12-30 22:40 → 到期 2027-01-06。size/head32/tail32 与其余各副本均不同（E2/E6）→ 非重复。 |

小结：**当前 0 项可立即删**（全部处于 7 天窗口内或待 PM）；两项来源单均已结案，不存在未结案项。

## 三、预计释放量计算（去重、净释放）

体积底数（E3 du -sb 实测）：四项合计 56,271,857,062 B = 52.41 GiB。

**重复内容识别**：
- 唯一确认的逐字节重复对：`backup_milestone/fusiontrader_before_pm1829_20270102_010723.db`（9,378,918,400 B）≡ `backup_dsde264/fusiontrader_before_20261231_220017.db`。证据链三重：① `backup_dsde264/BACKUP_MD5.txt` 自记 `cf04045bb9b029969adee61affca4a11`（E4）；② E5 对里程碑快照全量 MD5 实测同值（8.73G，26.5s，先例 PM-1833）；③ 两者 size 相同且 head32/tail32 同值（E6）。
- 其余 9.4G 级副本按抽样比对（head/tail 各 32MB MD5，方法 = E6；遵守派单「禁对 9.4G 文件全量 MD5 扫描、未批全量预算」）：`b5213/backup_before.db` 与 12-31 副本 size 相同、head32 同值但 tail32 异 → 非重复；`fusiontrader_before_20261230_220017.db`（9,376,313,344）、`replica_verify.db`（9,380,708,352）、`b5214/backup_before.db`（9,378,017,280）size 互不相同 → 非重复。除上述一对，四项内无其他重复嫌疑。
- **dsde264 三副本与 milestone 的关系**：12-31 副本与 milestone 为同一内容的两个命名落盘（MD5 同值）；12-30 副本与 replica_verify.db 均与之不同（size、head32、tail32 三重差异，E2/E6），目录内 3 副本互不为重复。

**净释放（不重复计数，以保留一份 12-31 副本为基准）**：
- 情形 A（PM 同意里程碑去重）：可释放 = 52.41 − 8.73（保留 12-31 副本）= **43.68 GiB**（56,271,857,062 − 9,378,918,400 = 46,892,938,662 B）。节奏：立即 0（窗口未满 / 待 PM）；2027-01-06 起 +8.73（b5214）+8.73（12-30 副本）；2027-01-07 起 +8.73（b5213）+8.73（replica_verify）+8.73（milestone 去重，待 PM）。
- 情形 B（PM 认定里程碑快照独立保留）：可释放 = 52.41 − 8.73 − 8.73 = **34.94 GiB**（37,513,984,881 B）。
- 释放执行一律走 `weekly_backup_cleanup.py` 清单→PM 确认→删除→台账流程，本单只出建议、不执行。

## 发现

1. `backup_milestone` 内有 `-shm`（32,768 B）与 `-wal`（0 B）残留文件随快照落盘——该副本不是干净的单文件快照；若 PM 同意去重，删除须整目录处理（manifest mode=full、bytes 与实物一致，E4）。
2. 抽样证据的边界：`b5213/backup_before.db` 与 12-31 副本 size 完全相同且 head32 同值，抽样（head/tail 32MB）只能证伪重复、不能证明相同；本单未对 b5213 做全量 MD5（派单未批预算），「非重复」结论依据 tail32 差异，属抽样级证据。若需字节级结论，须批全量 MD5 预算（约 4 分钟/份，参照 E5）。
3. backup_guard 对 4 项跳过理由一致（「无时间戳，疑似任务单备份，沿用 weekly 规则跳过」），属命名分类盲区而非策略漏洞：`backup_dsde264` 目录内实际是 12-30/12-31 的 before 快照（晚于 DS-DE-264 结案），目录名沿用了来源单号。如需长期可分类，可另行立项给 backup_guard 增加「目录名含已结案单号 → 归类为该单备份」的规则（本单不改代码，仅记录发现）。
4. `replica_verify.db`（9,380,708,352 B，三份 9.38G 级副本中 size 最大）无 BACKUP_* 元数据佐证用途，从命名推断为 DS-DE-264/#548 replica 验证副本，随目录按第 ② 条窗口统一判定；建议 PM 在拍板删除时一并确认该文件可随目录处置。

数据口径声明：本单全部数据来自实测——体积与文件清单用 `du -sb`/`du -sh`/`ls -la`（E3）、mtime 与 size 用 `stat`（E2）；MD5 仅两处：`BACKUP_MD5.txt` 自记值（E4）与 E5 对 milestone 快照的全量 `md5sum` 实测；其余 9.4G 级副本为 head/tail 各 32MB 抽样 MD5（E6，非全量）；未跑任何写库/删除命令（E1 backup_guard 为 dry-run，输出自证「未删除任何文件」）。单号状态以 `00-任务闭环索引.md` 系统线任务表为准，不以派单/台账转述为准。
指标来源声明：52.4G 合计与逐项 size 来自 E3 `du -sb`（56,271,857,062 B = 52.41 GiB）；单号与状态来自 `虚拟团队/流转/00-任务闭环索引.md` 系统线任务表实查（#548、#502 结案，#798 本单已派发）；保留/窗口口径唯一源 = `scripts/weekly_backup_cleanup.py` 头部判定条文（顾问规格-MUSE.md 第 4 条）+ `scripts/backup_guard.py` 保留规则；MD5 来自 E5 实测与 `BACKUP_MD5.txt` 元数据，抽样 MD5 来自 E6。
未成交·未执行记录声明：本单为只读盘点，未成交/未执行事项如下——① 未删除任何文件（4 项全部保留在位，判定仅为建议，执行须 PM 确认后走 `weekly_backup_cleanup.py` 清单→确认→删除→台账流程）；② 未跑 `backup_guard --apply`、未写库、未改 `data/` 下任何 .db（E1 dry-run 自证）；③ 未对 b5213/backup_before.db 做全量 MD5（全量扫描预算未批，见 发现2）；④ 释放量为预测值，未执行任何释放动作。

## Evidence Matrix

<!-- evidence_gen:v1 rows=7 fp=04b45d75112883feb7213e30cbb61c6a -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | .venv/bin/python scripts/backup_guard.py cleanup | [A1] rc=0，0.3s，首行：[backup_guard] 扫描根 /home/super/workbuddy/fusion-trade/data：保留 19 项 / 候选删除 0 项（约 0.0G）/ 未分类跳过 4 项 | 虚拟团队/流转/_queue/outbox/DS-DEV-752.1/_evidence/DS-DEV-752/backup_guard.txt | 1798827897 | 3909 | 509cc9c23f7498af5c4c5270bafc7ed9 |
| E2 | stat -c '%n %s %Y' data/backup_dsde264/* data/backup_milestone/* data/dsde242/main_b5213_20261231_213033/backup_before.db data/dsde242/main_b5214_20261230_223121/backup_before.db | [A2] rc=0，0.0s，首行：data/backup_dsde264/BACKUP_MD5.txt 89 1798725860 | 虚拟团队/流转/_queue/outbox/DS-DEV-752.1/_evidence/DS-DEV-752/stat.txt | 1798827897 | 1057 | d70638d7a91f375c392537b745703bd5 |
| E3 | for d in data/backup_dsde264 data/backup_milestone data/dsde242/main_b5213_20261231_213033 data/dsde242/main_b5214_20261230_223121; do echo "=== $d ==="; du -sb "$d"; du -sh "$d"; ls -la "$d"; done | [A3] rc=0，0.1s，首行：=== data/backup_dsde264 === | 虚拟团队/流转/_queue/outbox/DS-DEV-752.1/_evidence/DS-DEV-752/du.txt | 1798827897 | 2268 | 8c28b61864df78f9272c86d914b67cfc |
| E4 | echo '=== backup_dsde264/BACKUP_PATH.txt ==='; cat data/backup_dsde264/BACKUP_PATH.txt; echo '=== backup_dsde264/BACKUP_MD5.txt ==='; cat data/backup_dsde264/BACKUP_MD5.txt; echo '=== milestone manifest.json ==='; cat data/backup_milestone/*.manifest.json | [A4] rc=0，0.0s，首行：=== backup_dsde264/BACKUP_PATH.txt === | 虚拟团队/流转/_queue/outbox/DS-DEV-752.1/_evidence/DS-DEV-752/meta.txt | 1798827897 | 3197 | 50c4a691f364f7ec10a23a213685d19a |
| E5 | md5sum data/backup_milestone/*.db | [A5] rc=0，26.5s，首行：cf04045bb9b029969adee61affca4a11 data/backup_milestone/fusiontrader_before_pm1829_20270102_010723.db | 虚拟团队/流转/_queue/outbox/DS-DEV-752.1/_evidence/DS-DEV-752/milestone_md5.txt | 1798827923 | 173 | de8ed8b5ea702279918033bef48f4ca6 |
| E6 | for f in data/backup_dsde264/*.db data/backup_milestone/*.db data/dsde242/main_b5213_20261231_213033/backup_before.db data/dsde242/main_b5214_20261230_223121/backup_before.db; do echo "$f │ size=$(stat -c %s "$f") │ head32=$(head -c 33554432 "$f" │ md5sum │ cut -d' ' -f1) │ tail32=$(tail -c 33554432 "$f" │ md5sum │ cut -d' ' -f1)"; done | [A6] rc=0，3.9s，首行：data/backup_dsde264/fusiontrader_before_20261230_220017.db │ size=9376313344 │ head32=d659cf3f568b4786cb3b800e95582b77 │ | 虚拟团队/流转/_queue/outbox/DS-DEV-752.1/_evidence/DS-DEV-752/sample_headtail.txt | 1798827927 | 1326 | f9d07a84dbeb5b75f1e0459953abff56 |
| E7 | git status --porcelain | [A7] rc=0，0.1s，首行：M .zcode/config.json | 虚拟团队/流转/_queue/outbox/DS-DEV-752.1/_evidence/DS-DEV-752/git_status.txt | 1798827927 | 43960 | c73cba58d25d1b645e4b65c91848ddba |
| 解释器 | .venv/bin/python -V | Python 3.14.10（rc=0） | 虚拟团队/流转/_queue/outbox/DS-DEV-752.1/_evidence/DS-DEV-752/env.txt | 1798827942 | 15 | b701ed1bd823fffa52594f323a9e488e |

## 四、自检结论（对照派单 §三）

- **A1** ✓ 四项清单完整（路径/size/mtime/内部文件/来源单号/单号状态），与 E1 backup_guard「未分类跳过 4 项」逐项对账，合计 52.41 GiB ≈ 52.4G（E1–E4）。
- **A2** ✓ 每项判定建议 + 策略条款依据；两项来源单均结案，按 7 天窗口口径给出到期日（2027-01-06/07）；无未结案项，milestone 待 PM（§二）。
- **A3** ✓ 释放量计算含去重与净释放（情形 A 43.68 GiB / 情形 B 34.94 GiB）；dsde264 三副本与 milestone 的 MD5 同值关系三重证据说明清楚（§三，E4/E5/E6）。
- **R1** ✓ 零写入：E1 dry-run 自证未删除；E7 git status 与盘点前基线比对无 `data/` 改动；未跑 `--apply`、未写库。
- **R2** ✓ 未越界：仅读 `data/` 与本单 outbox，未改 backup_guard/weekly_backup_cleanup/保留策略文件/台账/索引，未触碰其他在办单 outbox。
- **R3** ✓ 证据可复核：backup_guard 输出原文在案（E1 产物），清单与 stat/du 对得上（E2/E3），Evidence Matrix 由 evidence_gen 生成（rows=7 fp=04b45d75112883feb7213e30cbb61c6a），E1–E7 七列齐全。
- 解释器：Python 3.14.10（`.venv/bin/python -V`，rc=0，env.txt 在案）。

结论：A1–A3 全过、R1–R3 无违反，交付待粗评。
