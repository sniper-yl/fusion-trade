# 交付：DS-DEV-728 · 写库备份改表级快照 + 派单模板与粗评核查同步 · 开发

> **单号**：DS-DEV-728（#745，系统线）｜**台账回合**：PM-1715｜**承接角色**：开发（本会话）｜**attempt**：1
> **派单**：`虚拟团队/流转/派单-DS-DEV-728-写库备份改表级快照与派单模板-开发.md`
> **基线**：`971ce98e`；基线指纹 `db_snapshot.py` 4fb48af0… / `dispatch_template.md` afe3cb4c… / `data_copy_sweep.py` 9867999902…（三件一致，PM-1715 §零）
> **性质**：工具/模板改造单（不写生产库、不改 `data/`、不放松红线库保护）；**R11 适用**，待 PM 派独立复核

## 三必答声明

- **数据口径声明**：本轮全部操作在沙箱临时库（`/tmp` 下自建测试库）进行，只读引用生产库元数据（`sqlite_master` 表名/DDL，只读 URI），未对任何生产库执行写操作、未生成生产库快照；不涉及复权口径（`adj_factor` / `level_tag`）改动。
- **指标来源声明**：本报告所有行数/体积/耗时数据来自本机实测命令输出（见证据矩阵），未引用任何外部指标或未验证数据；测试库为合成数据（非真实行情）。
- **未成交·未执行记录声明**：本轮无交易、无下单、无实盘动作；未修改生产库、未删除任何数据文件、未执行 `git add .` / `git add -A`。

## 一、交付物清单

| 交付物 | 路径 | 说明 |
|---|---|---|
| 代码 | `scripts/db_snapshot.py` | 增表级模式 + `--full-db-reason` 必填 + manifest 字段 + 原子占名 |
| 代码 | `scripts/backup_scope_check.py` | 新增粗评只读工具（PASS/WARN/FAIL） |
| 模板 | `scripts/dispatch_template.md` | 增「§二-B 备份范围」必填段 + §三-B 反例 R4 |
| 建议条文 | `建议条文-03-开发规范§六-写库备份改表级快照.md` | 供 PM 并入 `纲领/03-开发规范.md` §六（不直接改纲领） |
| patch | `patch-DS-DEV-728-table-snapshot-scope-check.patch` | 正向 diff（默认 3 行上下文），已验 `git apply --check` 通过 |
| 证据 | `evidence/` | C1–C5 + selftest + 反例 + 红线 |

## 二、实现说明

### 2.1 `scripts/db_snapshot.py`

1. **表级模式 `snapshot_tables(db_path, tables, ...)`**：只备份指定表，产出单库文件。
   - 先建全部目标表 DDL，再灌数据（避免外键建表顺序问题）；随后复制显式索引（`sql IS NOT NULL`）、触发器、`sqlite_sequence`。
   - 源库以只读 URI 打开；目标库 `ATTACH` 源库后 `INSERT INTO main.t SELECT * FROM src.t`，保证 WAL 一致性。
   - **缺表/虚拟表拒绝**：目标表不存在或无 DDL（`CREATE VIRTUAL TABLE`）即 `ValueError`，不产快照。
   - **`sqlite_sequence` 去重**：灌数据时 AUTOINCREMENT 已把 seq 抬到 `max(rowid)`，再显式覆盖前先 `DELETE`，避免重复行（初版 bug，已修）。
2. **整库模式强制理由**：`snapshot(..., full_db_reason=...)` 为空即 `ValueError`，**不产快照**；CLI 层 `--full-db-reason` 缺省返回 `rc=2`。
3. **manifest**：每次快照在同目录写 `{快照名}.manifest.json`，字段 `mode`（`table`/`full`）、`tables`、`bytes`、`rows`（各表行数）、`full_db_reason`、`source_db`、`created_at`、`table_count`、`total_rows`；整库模式超大库（>10 GiB）跳过逐表 `count(*)` 并标 `rows_skipped`，防误扫 82G 分钟线库。
4. **轮转不放松**：`_rotate` 保留同族最新 `keep`（默认 2）份，删除旧快照时连带删 `.manifest.json`；`_claim_dest` 用 `O_CREAT|O_EXCL` 原子占名，修跨进程同秒文件名碰撞。
5. **红线库保护不变**：`data_copy_sweep.py --selftest` 顶层假主库仍在；`weekly_backup_cleanup.py --list` 红线三库 0 命中候选（见 C4 证据）。

### 2.2 `scripts/backup_scope_check.py`（新增）

- 读 `{快照}.manifest.json` + 派单声明表清单，输出 `VERDICT: PASS|WARN|FAIL`。
- `table` + 表清单一致 → PASS；缺表/多表 → FAIL；`full` 无 `full_db_reason` → FAIL；`full` 有理由但 `bytes >` 阈值（默认 1 GiB）→ WARN；无 manifest / 缺 `mode` 字段（旧格式）→ FAIL，提示升级快照工具（不默认按 full 处理）。
- 退出码：PASS=0，WARN=0（`--strict-warn` 时为 1），FAIL=2；`--json` 供机器读。

### 2.3 `scripts/dispatch_template.md`

- 新增「§二-B 备份范围（写库/快照单必填）」：模式（表级/整库+理由）、表清单、预估体积、轮转 keep 四栏 + 粗评核查命令。
- §三-B 反例门槛新增 R4（示例·写库单）：仅改 1 张表却整库快照 → 必须拒绝/告警/打回。

### 2.4 建议条文（不改纲领）

- `建议条文-03-开发规范§六-写库备份改表级快照.md`：给出条文原文 + 插入位置（AGENTS.md §三 所指 §六「提交单位」块；并注明与现文件「## 六、节奏安排」的编号漂移，供 PM 落笔时确认锚点）。

## Evidence Matrix（证据矩阵）

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `.venv/bin/python -I /tmp/dsdev728_test.py` | 表级快照 3 表（orders/fills/positions）COUNT+md5 与源一致；仅含目标表+sqlite_sequence；索引/触发器/seq 延续 | `虚拟团队/流转/_queue/outbox/DS-DEV-728.1/evidence/C1_table_snapshot_equivalence.txt` | 1798534619 | 982 | e55fa84d24f533b7e40e9d424de3be83 |
| E2 | `.venv/bin/python -I /tmp/dsdev728_test.py` | 表级快照 294,912 B ≤ 源库×5%；≤ 目标表+索引页占用×1.5；报实测比 | `虚拟团队/流转/_queue/outbox/DS-DEV-728.1/evidence/C2_size_ratio.txt` | 1798534619 | 460 | 7b77fd6ee098934b670998f19a3f51cc |
| E3 | `.venv/bin/python -I /tmp/dsdev728_test.py` | 整库缺 `--full-db-reason` → rc=2 且不产快照；有理由 → rc=0 且 manifest mode=full 含理由 | `虚拟团队/流转/_queue/outbox/DS-DEV-728.1/evidence/C3_full_db_reason.txt` | 1798534619 | 510 | a7b52c07af3effc23d602584894b1bc2 |
| E4 | `.venv/bin/python -I /tmp/dsdev728_test.py`；`data_copy_sweep.py --selftest`；`weekly_backup_cleanup.py --list` | 表级连跑 3 次同族留 2 份且 manifest 同步轮转；红线三库 0 命中候选、顶层假主库仍在 | `虚拟团队/流转/_queue/outbox/DS-DEV-728.1/evidence/C4_rotation_redline.txt` | 1798534698 | 1769 | 25a3d1b9c2eae5b303ad4ac150dcb8cd |
| E5 | `.venv/bin/python -I /tmp/dsdev728_test.py`；`backup_scope_check.py --json` | table 一致 PASS；table 缺表 FAIL；full 无理由 FAIL；full 有理由 >1G WARN | `虚拟团队/流转/_queue/outbox/DS-DEV-728.1/evidence/C5_backup_scope_check.txt` | 1798534619 | 1132 | 471a7e7491eb4dfad72bb1dbfc5fa7e9 |

## 四、补充证据

| 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| S1 | `.venv/bin/python scripts/db_snapshot.py --selftest` | R1 轮转/R2 quick_check+restore/R3 缺理由拒绝/R4 表级仅含目标表/R5 缺表拒绝 全过 | `虚拟团队/流转/_queue/outbox/DS-DEV-728.1/evidence/selftest.txt` | 1798534624 | 2359 | d41cded95cc315740da15335fcd5c145 |
| S2 | `.venv/bin/python -I /tmp/dsdev728_test.py` | R1 空表清单拒绝/R2 不存在表报错/R3 manifest 缺 mode FAIL/R4 无 manifest FAIL | `虚拟团队/流转/_queue/outbox/DS-DEV-728.1/evidence/counterexamples.txt` | 1798534625 | 608 | 729222a58b170d49838a0a50920178fe |

## 五、覆盖范围声明

**已覆盖**：
- 表级快照正确性（数据等价、索引/触发器/序列、不含非目标表）、体积比、整库理由强制、轮转 keep=2、红线库保护、粗评四态与反例。
- 三条红线/硬规矩未破：未 `git add .`/`-A`（仅 `git add -N` 单文件生成 patch 后即 `git reset`）；未改 `data/`；未写生产库。

**未覆盖 / 风险（如实报）**：
1. **未在真实生产库上跑表级快照**：仅沙箱合成库验证；生产库（尤其含 FTS/虚拟表）未实测，虚拟表已显式拒绝而非静默。
2. **外键数据顺序**：`INSERT INTO main.t SELECT * FROM src.t` 在目标库默认 `foreign_keys=OFF` 下不校验；若源库启用外键且表间有依赖，快照内数据仍与源一致，但未做级联校验。已按「先建表后灌数据」规避建表顺序问题。
3. **`--dest` 固定名整库模式**：仍沿用旧「固定名覆盖」语义（跨 stage 契约备份），未改；manifest 同步覆盖。
4. **建议条文未生效**：仅文本建议，需 PM 落笔并登记 `纲领/VERSION.md`；开发未改纲领。
5. **R11 独立复核未做**：本单待 PM 派独立复核人；本交付仅自粗评。
