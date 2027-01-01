```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DE-301.1/", "虚拟团队/流转/_queue/outbox/DS-QA-394.1/", "虚拟团队/流转/_evidence/DS-QA-394-R11/", "虚拟团队/流转/交付-DS-DE-301-", "虚拟团队/流转/诊断报告-DS-DE-301-", "虚拟团队/流转/粗评-DS-DE-301-", "虚拟团队/流转/复核报告-DS-QA-394-"]
  parallel_ok: true
```

# 派单：DS-QA-394 · R11 独立复核 DS-DE-301（freshness-update 超时根因诊断，attempt 1）· 测试质量

> **单号**：DS-QA-394（#799）
> **台账回合**：PM-1835（2027-01-02）
> **派发角色**：项目经理　**承接角色**：测试质量
> **被复核单**：DS-DE-301（#795）｜交付 attempt 1｜粗评 **PASS（阻塞 0，5 caveat）**
> **任务性质**：R11 独立复核（只读验收；诊断单，**零代码/零 cron/systemd/零写库改动**）　**立单时间**：2027-01-02 01:4x CST
> **优先级**：P1
> **R11 依据**：`虚拟团队/纲领/05-公共条款.md` §十五；被复核单为数据工程诊断单，结论将驱动 freshness-update 修复单，须独立复核。

## §零 前置状态核实确认

- [x] 索引实行已读：#795 状态 `待复核`（PM-1835 粗评通过，R11 在派）。
- [x] 被复核单派单 `虚拟团队/流转/派单-DS-DE-301-freshness-update超时根因诊断-数据工程.md` 与粗评 `虚拟团队/流转/粗评-DS-DE-301-freshness-update超时根因诊断-PM.md` 已读。
- [x] 三源一致：索引 #795 `待复核` ↔ 卡 `pm-review`（next=r11）↔ outbox `DS-DE-301.1` 已 seal。
- [x] 冲突块：本派单与同批在途单（DS-DEV-751/752、DS-DE-302）workspace_paths 无重叠，`parallel_ok: true`。

## §一 G-4 在库交付物指纹（复核起点）

| 路径 | size（字节） | MD5 |
| --- | --- | --- |
| `虚拟团队/流转/_queue/outbox/DS-DE-301.1/交付-DS-DE-301-freshness-update超时根因诊断-数据工程.md` | 20930 | `e34ce21b6cf86e25239d3d9aa7e50645` |
| `虚拟团队/流转/_queue/outbox/DS-DE-301.1/patch-DS-DE-301-doc.md.patch` | 21497 | `76e086e41c903d1b8320c6fb5b02f00c` |
| `虚拟团队/流转/_queue/outbox/DS-DE-301.1/DONE_DS-DE-301.md` | 251 | `9868754c262f1142d156c3d16be53a4e` |
| `虚拟团队/流转/交付-DS-DE-301-freshness-update超时根因诊断-数据工程.md` | 21076 | `e7092c73d8d732398565e9ac313ba409` |
| `虚拟团队/流转/诊断报告-DS-DE-301-freshness-update超时根因-数据工程.md` | 21046 | `e5b26026f46c351e037659c80b6c869b` |
| `虚拟团队/流转/patch-DS-DE-301-freshness-update超时根因诊断.patch` | 22028 | `4890a57785e9506593672b39304e1ff4` |
| `虚拟团队/流转/粗评-DS-DE-301-freshness-update超时根因诊断-PM.md`（只读参照） | 5910 | `f20a0a11a583deff206f4e815c0c1d68` |

> **基线说明**：patch 为纯文档 diff，唯一声明文件 = `虚拟团队/流转/诊断报告-DS-DE-301-freshness-update超时根因-数据工程.md`（新文件）。
> **已知形式偏差（PM 已代改并登记粗评 §三）**：outbox 原始 patch 声明的是 gitignored 的 outbox 交付件；流转 `交付-…md` 首行后插入 `> **patch**：\`虚拟团队/流转/patch-DS-DE-301-freshness-update超时根因诊断.patch\`（22,028 B / MD5 4890a57785e9506593672b39304e1ff4）`。outbox 原件字节不得改动（上表 MD5 为准）。
> 隔离复核建议 tmp 副本或 `/tmp/de301-r11`，结案前清理。

## §二 复核判据（阻塞）

- **C1 产物与取件指纹**：outbox `DS-DE-301.1` `.accepted_manifest.json` 2/2 与 §一 相符；`DONE_DS-DE-301.md` 在位；`evidence/` 内 E1–E10 及探针日志齐全（口径以交付件证据矩阵为准，E 项计数一致）。
- **C2 patch 基线与范围**：在干净基线（`git archive HEAD` 导出到 tmp 目录）上 `git apply --check` 通过，patch 仅新增 `诊断报告-DS-DE-301-…md` 一文件；应用后与流转诊断报告逐字节一致；流转交付件 `> **patch**：` 行大小/MD5 与实物一致。
- **C3 A1 运行台账独立复核**：`journalctl -u freshness-update.service`（或交付所指单元）独立重放：近 5+ 次日历运行含 12-26/12-27 成功、12-29 03:30 超时、12-29 21:45 成功 14m25s、12-31 03:30 超时、12-31 21:45 超时（CPU 16min35.920s / 最大 RSS 13.8G）、01-01 超时（10min16.690s / 15.2G）；systemd `TimeoutStartSec=7200`、`Type=oneshot`。
- **C4 A2 根因证据链**：快照 manifest 实测 `mode=full` / 71 表 / bytes=9,378,918,400 / 总行数 55,497,278；关键 mtime 链 21:49:22（快照完成）→ 23:37:38（manifest）→ 23:37:48（limit_marks.pkl）→ 23:44:21（第二个 9.38G 快照）→ 23:45:00 SIGTERM；「2h 窗口耗于整库快照+quick_check+71 表 COUNT(*) 校验」与时间线自洽（confirmed / inferred 分节清晰，不得把推断写成实测）。
- **C5 探针复算**：A（probes A 12.41s / 254,176KB）、B（单日 2.98s rows=188,088；边界 0.02s rows=5,214）、D（1.82s / 28,160KB）可独立复跑且量级一致；C（rc=124@150s，推断 60–100min）只核记录口径，不得当实测值采信。
- **C6 R1 零写库核验**：E10 前后 db stat 一致（size/mtime 不变）；现查生产库 `data/fusiontrader.db` 未被本单改写（与 E10/交付时点比对，共享环境下其他进程写入不得计入本单）；无新增/回滚事务痕迹。
- **C7 R2/R3 越界核验**：改动仅 1 个新文档；`git status` 中 src/、scripts/、config/、cron、systemd 单元、data/ 均无本单引入的改动；证据链可复核（路径/命令/输出可重放）。
- **C8 报告规范**：交付含三必答（`数据口径声明` / `指标来源声明` / `未成交·未执行记录声明`）；结论行行首为 `结论：PASS / FAIL / BLOCK`（`结论` 前不得加字）；证据矩阵 E1–En 连续、表头含 `E 项` 与 `解释器` 七列行；结论与证据一致。

## §三 反例（阻塞）

- **R1**：复核不得覆写 outbox/`_evidence` 原件与粗评件字节——重跑产物写独立目录 `虚拟团队/流转/_evidence/DS-QA-394-R11/`。
- **R2**：**禁跑任何写库命令**（诊断单背景：quick_check/COUNT(*) 均为只读；生产库禁写）；禁改动 cron/systemd。
- **R3**：不得 `git add`/`commit`；不得改交付件/报告/派单件字节；发现实质缺陷按判据 FAIL 出报告，不顺手改码/改文档。

## §四 报告与证据要求

- 复核报告：`虚拟团队/流转/复核报告-DS-QA-394-R11独立复核-DS-DE-301-freshness-update超时根因诊断-测试质量.md`，首行结论用 **`结论：PASS / FAIL / BLOCK`**（`结论` 前不得加字，行首直接起），含三必答、覆盖范围声明、逐判据判定与亲跑输出。
- 交付走 outbox `DS-QA-394.1`（attempt 1）；矩阵用 `evidence_gen.py` 生成，seal 前 `evidence_precheck` rc=0。
- 隔离副本（若用）结案前清理。

## §五 边界

- 只读复核：不改代码/证据/生产库；不 `git add`；不越线（不碰策略线 SL-\* 文件）。
- 发现范围外缺陷记入报告「发现」，不代开发修复。

*PM 派单 · PM-1835 · 2027-01-02 · DS-QA-394*
