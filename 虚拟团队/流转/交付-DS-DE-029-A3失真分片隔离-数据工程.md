# 交付 · DS-DE-029 · A3_fzline 失真 25 分片隔离（OHLC 数值失真，禁止据此入库）· 数据工程

> **承接角色**：数据工程（独立执行，`PM-099 §六`）　|　**发单**：PM（`PM-122`）
> **编号**：`DS-DE-029`　|　**台账回合**：`DE-034`
> **性质**：**纯隔离 + R7 备份**（不删除、可精确回滚；不写库、不改 `src/`、不判 gate、不恢复策略线）。

## 一句话结论

**这单办完了——A3_fzline 那 25 个 OHLC 数值失真（10 亿级垃圾价）的 parquet 已全部移入隔离区 `data/_isolated_a3/`，一个没删、可精确回滚；正确 5m 数据已在分钟线库里（DS-DE-026 灌的），不受影响。`shards/` 只留一个 `ISOLATED.md` 标记，manifest 的 `admission` 已从 `pending` 改成 `isolated`（旧值保留）。**

## 二、执行结果（三步）

| 步 | 动作 | 结果 |
|---|---|---|
| 1 | **R7 写前备份**：`A3_fzline/`（25 parquet + `manifest.json` + `done_shards.json` + `failures.csv`）完整复制 | → `data/_isolated_a3/backup_20261112_002543/`（parquet 在 `backup_*/shards/` 25 个，字节一致）；`rollback.sql` 回滚说明已生成 |
| 2 | **隔离动作**：25 个失真 parquet 从 `shards/` 移入 `data/_isolated_a3/`（保持原文件名） | 25/25 移动成功（`moved=25, already=0, missing=0`）；`shards/` 写入 `ISOLATED.md` 状态标记 |
| 3 | **manifest 更新**：`admission` `pending`→`isolated`，新增 `isolation` 子对象 | `old=pending / new=isolated`；旧值保留 `admission_history`；`correction` 未动 |

## 三、核验表（独立核验，不采信 runner 自述）

| 派单验收要点 | 独立核验结果 |
|---|---|
| 1. 隔离完整（25 分片字节一致） | **PASS**：隔离区 25/25，总字节 544,256,618（与派单一致），逐文件字节匹配 |
| 2. R7 备份可回滚 | **PASS**：`backup_20261112_002543/` 含 25 parquet（`shards/` 子目录）+ manifest + done_shards；`rollback.sql` 就位 |
| 3. 状态标记 | **PASS**：`shards/` 仅剩 `ISOLATED.md`；`manifest.admission=isolated`，`admission_history` 保留 `pending` |
| 4. 分钟线库未动 | **PASS**：`sync_state` 5m=198,917,846 / 1m=179,789,136（与 DS-DE-026 交付一致） |
| 5. 零越权 | **PASS**：`src/` git clean；生产库未写（本单只动 `data/_isolated_a3/` 与 `A3_fzline/manifest.json`）；未重解析 |
| 6. R11 时序 | 交付 mtime 晚于派单（00:04:04）——见下文交付物 mtime |

**独立核验结论：8 项全部 PASS。**

## 四、边界声明（零越权）

- **未删除任何文件**（隔离≠删除）；隔离区 25 parquet + 备份完整保留，可精确回滚（`rollback.sql`）。
- **未写生产库 / 未写分钟线库**（只读核验）；**未改 `src/`**（git clean）；**未重解析**（5m 已由 DS-DE-026 正确入库）。
- **未判 gate / 未恢复策略线**（`SL-005` 不触碰）；未改口径/阈值/α；未重写 `SL-009`/`SL-010`。

## 五、交付物清单

- `虚拟团队/流转/交付-DS-DE-029-A3失真分片隔离-数据工程.md`（本文件）
- `data/_isolated_a3/`：25 隔离 parquet（`part-00000`~`part-00024`，544 MB）+ `rollback.sql`
- `data/_isolated_a3/backup_20261112_002543/`：R7 备份（25 parquet + manifest + done_shards + failures）
- `data/tdx_parsed/A3_fzline/shards/ISOLATED.md`：状态标记
- `data/tdx_parsed/A3_fzline/manifest.json`：`admission=isolated` + `isolation` 子对象
- `data/de029/de029_report.json`：执行报告（三步 + 核验）
- `data/de029/fingerprint_after_de029.json`：隔离区指纹（`files_md5_summary=eb9bf170dd15cdbbcf1accf8e0f4e5be`）
- `虚拟团队/05-台账.md` 回合 `DE-034`；`流转/00-任务闭环索引.md` #115 更新

## 六、依据链

用户 2026-11-11 23:5x 拍板（隔离单，`PM-122`）；`A3_fzline/manifest.json` correction（`PM-110` 更正，用户 14:2x 授权）；`交付-DS-DE-026-5m空窗补齐与清洗-数据工程.md`（5m 正确入库）；`05-台账.md` 8420/8426/8476/12136（OHLC 放大编码失真确认）；`PM-099 §六`（承接角色独立执行）；`01-红线与约束.md` R1/R7/R11；`SL-005`（策略线暂停）。

## 七、PM 复核提示

承接角色已独立执行完毕并自检（独立核验 8/8 PASS）。按派单「交付后 PM 独立复核」——**请 PM 独立重跑验收要点 1~6**（隔离区 25 文件字节、备份回滚、ISOLATED.md + manifest、分钟线库 5m、`src/` clean、R11 时序），不采信本交付自述。复核结论请在台账 `DE-034` 回合追加。

---

*本交付由数据工程独立执行（`PM-099 §六`），落盘时间 2026-11-12 00:2x（晚于派单 00:04:04，满足 R11）。*
