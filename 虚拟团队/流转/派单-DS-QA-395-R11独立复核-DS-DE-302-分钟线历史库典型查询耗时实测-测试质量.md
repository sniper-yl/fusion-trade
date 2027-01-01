```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DE-302.1/", "虚拟团队/流转/_queue/outbox/DS-QA-395.1/", "虚拟团队/流转/_evidence/DS-QA-395-R11/", "虚拟团队/流转/交付-DS-DE-302-", "虚拟团队/流转/实测报告-DS-DE-302-", "虚拟团队/流转/粗评-DS-DE-302-", "虚拟团队/流转/复核报告-DS-QA-395-"]
  parallel_ok: true
```

# 派单：DS-QA-395 · R11 独立复核 DS-DE-302（分钟线历史库典型查询耗时实测，attempt 1）· 测试质量

> **单号**：DS-QA-395（#800）
> **台账回合**：PM-1837（2027-01-02）
> **派发角色**：项目经理　**承接角色**：测试质量
> **被复核单**：DS-DE-302（#796）｜交付 attempt 1｜粗评 **PASS（阻塞 0，5 caveat）**
> **任务性质**：R11 独立复核（只读验收；分钟线库只读实测单，**零代码/零写库改动**）　**立单时间**：2027-01-02 02:4x CST
> **优先级**：P1
> **R11 依据**：`虚拟团队/纲领/05-公共条款.md` §十五；被复核单为数据工程只读实测基线单，结果将作为分钟线查询与拆库判据基线，须独立复核。

## §零 前置状态核实确认

- [x] 索引实行已读：#796 状态 `待复核`（PM-1837 粗评通过，R11 在派）。
- [x] 被复核单派单 `虚拟团队/流转/派单-DS-DE-302-分钟线历史库典型查询耗时实测-数据工程.md` 与粗评 `虚拟团队/流转/粗评-DS-DE-302-分钟线历史库典型查询耗时实测-PM.md` 已读。
- [x] 三源一致：索引 #796 `待复核` ↔ 卡 `pm-review`（next=r11）↔ outbox `DS-DE-302.1` 已 seal。
- [x] 冲突块：本派单与同批在途单（DS-DEV-751/752、DS-QA-394）workspace_paths 无重叠，`parallel_ok: true`。

## §一 G-4 在库交付物指纹（复核起点）

| 路径 | size（字节） | MD5 |
| --- | --- | --- |
| `虚拟团队/流转/_queue/outbox/DS-DE-302.1/交付-DS-DE-302-分钟线历史库典型查询耗时实测-数据工程.md` | 10751 | `a338a5c3b62e3626bce9d08fab380ba3` |
| `虚拟团队/流转/_queue/outbox/DS-DE-302.1/patch-DS-DE-302-分钟线历史库典型查询耗时实测.patch` | 11247 | `fb472d3d1070920ee52e554e0f2190f1` |
| `虚拟团队/流转/_queue/outbox/DS-DE-302.1/DONE_DS-DE-302.md` | 251 | `97d91175a2674be1302c54c3aa0b0c98` |
| `虚拟团队/流转/交付-DS-DE-302-分钟线历史库典型查询耗时实测-数据工程.md` | 10905 | `8cea4226c75bc6372723feea27a5544f` |
| `虚拟团队/流转/实测报告-DS-DE-302-分钟线历史库典型查询耗时-数据工程.md` | 10752 | `b716ed12c47197349e6d9e7749120380` |
| `虚拟团队/流转/patch-DS-DE-302-分钟线历史库典型查询耗时实测.patch` | 11247 | `fb472d3d1070920ee52e554e0f2190f1` |
| `虚拟团队/流转/粗评-DS-DE-302-分钟线历史库典型查询耗时实测-PM.md`（只读参照） | 4319 | `f4da917b83c6170b5a5bf36600bad708` |
| `虚拟团队/流转/_queue/outbox/DS-DE-302.1/bench_minute_query.py` | 16928 | `86928474ff73d6b710d63323bdee1e2d` |
| `虚拟团队/流转/_queue/outbox/DS-DE-302.1/_evidence/DS-DE-302/probe/run_probe.py` | 6800 | `c7c520bcb2ee0e5bc0babbe710f66b31` |

> **基线说明**：patch 为纯文档 diff，唯一声明文件 = `虚拟团队/流转/实测报告-DS-DE-302-分钟线历史库典型查询耗时-数据工程.md`（新文件）。
> **已知形式代改（PM 已登记粗评 §三）**：流转根缺实测报告/patch → PM 以干净 HEAD 应用 outbox patch 生成实测报告、复制 patch 至流转根、并在流转 `交付-…md` 单号行后插入 `> **patch**：\`虚拟团队/流转/patch-DS-DE-302-分钟线历史库典型查询耗时实测.patch\`（11,247 B / MD5 fb472d3d1070920ee52e554e0f2190f1）`。outbox 原件字节不得改动（上表 MD5 为准）。
> 隔离复核建议 tmp 副本（`/tmp/de302-r11`），结案前清理；**禁**在分钟线库上做任何写操作。

## §二 复核判据（阻塞）

- **C1 产物与取件指纹**：outbox `DS-DE-302.1` `.accepted_manifest.json` 2/2 与 §一 相符；`DONE_DS-DE-302.md` 在位；`_evidence/DS-DE-302/probe/` E1–E7.log + commands.json + run_probe.py 在位（以交付件矩阵为准）。
- **C2 patch 基线与范围**：干净基线（`git archive HEAD` 导出到 tmp 目录）上 `git apply --check` 通过，patch 仅新增 `实测报告-DS-DE-302-…md` 一文件；应用后与流转实测报告逐字节一致；流转交付件 `> **patch**：` 行大小/MD5 与实物一致。
- **C3 库规模与只读事实**：`data/store_str_minute_history.db` = 104,071,122,944 B（96.92 GiB）/ mtime 1798708015；`sqlite_autoindex_min_bar_1` UNIQUE `(code, freq, trade_date, bar_time)` + `idx_min_bar_trade_date(trade_date)`；`sync_state` 1m=49,569,688 / 5m=9,914,299，`last_synced_date`=2026-12-30；`trade_date` 跨度 2024-11-12..2026-12-30（只读内省）。
- **C4 四类查询实测复算**：Q1a 单股 5 日（≈1.9 ms / 5 行）、Q1b 单股 3 月（≈24.3 ms）、Q2 全市场单日聚合（≈2266.0 ms / 5,590 code）、Q3 `sync_state`（≈0.4 ms / 2 行）可独立复跑，同量级（允许 IO 波动，秒级/毫秒级不得数量级偏离）；复跑只用 `mode=ro` + `PRAGMA query_only=1`。
- **C5 索引与执行计划**：Q1a 走 `sqlite_autoindex_min_bar_1`（code,freq,trade_date 前缀命中）；Q2 走 `idx_min_bar_trade_date` + TEMP B-TREE 分组；无「非前缀回退/全表扫描」误判。
- **C6 R1 零写库核验**：E1（BEFORE）= E7（AFTER）size/mtime 一致；QA 现查 DB stat 与交付时点一致（未被本单改写）；连接只读（`mode=ro`+`query_only`）。
- **C7 R2/R3 越界核验**：改动仅 1 个新文档；`git status` 中 src/、scripts/、config/、cron、systemd、data/ 无本单引入的改动；证据链可复核（路径/命令/输出可重放）。
- **C8 报告规范**：交付含三必答（`数据口径声明` / `指标来源声明` / `未成交·未执行记录声明`）；结论行行首为 `结论：…`；证据矩阵七列 E1–E7 + `解释器` 行；结论与证据一致。

## §三 反例（阻塞）

- **R1**：复核不得覆写 outbox/`_evidence` 原件与粗评件字节——重跑产物写独立目录 `虚拟团队/流转/_evidence/DS-QA-395-R11/`。
- **R2**：**禁跑任何写库命令**（分钟线库全球唯一、禁改动/清理/压缩/全表重建；只准 `file:...?mode=ro&immutable=1` 只读 URI 按日期范围查；禁 `integrity_check`/全表 `count(*)`）；禁改动 cron/systemd。
- **R3**：不得 `git add`/`commit`；不得改交付件/报告/派单件字节；发现实质缺陷按判据 FAIL 出报告，不顺手改码/改文档。

## §四 报告与证据要求

- 复核报告：`虚拟团队/流转/复核报告-DS-QA-395-R11独立复核-DS-DE-302-分钟线历史库典型查询耗时实测-测试质量.md`，首行结论用 **`结论：PASS / FAIL / BLOCK`**（`结论` 前不得加字），含三必答、覆盖范围声明、逐判据判定与亲跑输出。
- 交付走 outbox `DS-QA-395.1`（attempt 1）；矩阵用 `evidence_gen.py` 生成，seal 前 `evidence_precheck` rc=0。
- 隔离副本（若用）结案前清理。

## §五 边界

- 只读复核：不改代码/证据/生产库；不 `git add`；不越线（不碰策略线 SL-\* 文件）。
- 发现范围外缺陷记入报告「发现」，不代开发修复。

*PM 派单 · PM-1837 · 2027-01-02 · DS-QA-395*
