```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DEV-753.1/", "虚拟团队/流转/_queue/outbox/DS-QA-398.1/", "虚拟团队/流转/_evidence/DS-QA-398-R11/", "虚拟团队/流转/交付-DS-DEV-753-", "虚拟团队/流转/patch-DS-DEV-753-", "虚拟团队/流转/粗评-DS-DEV-753-", "虚拟团队/流转/复核报告-DS-QA-398-"]
  parallel_ok: true
```

# 派单：DS-QA-398 · R11 独立复核 DS-DEV-753（自流转自愈 1/2：死 claimant 回收，attempt 1）· 测试质量

> **单号**：DS-QA-398（#804）
> **台账回合**：PM-1844（2027-01-02）
> **派发角色**：项目经理　**承接角色**：测试质量
> **被复核单**：DS-DEV-753（#803）｜交付 attempt 1｜粗评 **PASS（阻塞 0，4 caveat）**
> **任务性质**：R11 独立复核（只读验收；代码修复单，改 `scripts/queue_monitor.py` + 新增回归测试）　**立单时间**：2027-01-02 CST
> **优先级**：P1
> **R11 依据**：`虚拟团队/纲领/05-公共条款.md` §十五；有代码改动（自愈机制判活路径），修复错误会误回收在飞票据或漏回收死票据，须独立复核。

## §零 前置状态核实确认

- [x] 索引实行已读：#803 状态 `待复核`（PM-1844 粗评通过，R11 在派）。
- [x] 被复核单派单 `虚拟团队/流转/派单-DS-DEV-753-自流转自愈-死claimant回收-开发.md` 与粗评 `虚拟团队/流转/粗评-DS-DEV-753-自流转自愈-死claimant回收-PM.md` 已读。
- [x] 三源一致：索引 #803 `待复核` ↔ 卡 `test`（等 QA 报告）↔ outbox `DS-DEV-753.1` 已 seal。
- [x] 冲突块：本派单与同批在途单 workspace_paths 无重叠，`parallel_ok: true`。

## §一 G-4 在库交付物指纹（复核起点）

| 路径 | size（字节） | MD5 |
| --- | --- | --- |
| `虚拟团队/流转/_queue/outbox/DS-DEV-753.1/交付-DS-DEV-753-自流转自愈-死claimant回收-开发.md` | 11626 | `60efed0d87d1ef4991dc117399f1de53` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-753.1/patch-DS-DEV-753-自流转自愈-死claimant回收.patch` | 15435 | `ad6f9b2d466da5aa0b0f32e91aaca025` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-753.1/DONE_DS-DEV-753.md` | —（以实物 stat 为准） | `deec43ff45a710dd7ba7fb4b831bcda0` |
| `虚拟团队/流转/交付-DS-DEV-753-自流转自愈-死claimant回收-开发.md` | 11921 | `bbb7a7d3cc28f71c6564b2b78bfd413c` |
| `虚拟团队/流转/patch-DS-DEV-753-自流转自愈-死claimant回收.patch` | 15435 | `ad6f9b2d466da5aa0b0f32e91aaca025` |
| `虚拟团队/流转/粗评-DS-DEV-753-自流转自愈-死claimant回收-PM.md`（只读参照） | 3528 | `66da752fe562c02135e9f860db9617ee` |

> **基线说明**：patch 以 HEAD（派单时点）为干净基线，仅含 2 文件：`scripts/queue_monitor.py`（识别侧修复）+ `orchestrator/v1/tests/test_dev753_resident_claimant_reclaim.py`（新增）。
> **已知 caveat（粗评 §四）**：①工作区 `scripts/queue_monitor.py` 混有他单未提交 hunk（`_batch_content` 批唤醒扩围等），不在本 patch 内——复核 diff 取 patch 全文为改动面，勿把工作区整文件 diff 当本单改动；②既有测试 1 例环境既败（`C3SingleFlight::test_c3_live_claim_blocks_second_wakeup`，并行灰度所致，开工前即败）；③修复选识别侧 (a)；④`de-main-*` 一并覆盖。复核须按此口径判定。

## §二 复核判据（阻塞）

- **C1 产物与取件指纹**：outbox `DS-DEV-753.1` manifest 2/2 与 §一 相符；DONE 在位；`_evidence/DS-DEV-753/`（E1–E7 + e1_root_cause.py、replay_dead_reclaim.py、e7_patch_apply_check.py）在位。
- **C2 patch 基线与范围**：干净 HEAD 导出上 `git apply --check` 通过；patch 仅 2 文件；应用后与工作区对应 hunk 一致（注意工作区混有他单 hunk，逐 hunk 比对）。
- **C3 根因取证**：resident claimant 形态（`dev-resident-*`/`de-main-*`）与 `probe_claimant` 兜底分支（None→保留）复现可查（E1；confirmed/inferred 分节诚实）。
- **C4 修复正确与契约不变**：死 claimant（心跳缺失/过期或租约过期）→ False 可回收；活会话（role 心跳新鲜）→ True 不误回收；`hand@*`→None、`sid-*/codebuddy-*` 心跳+租约、`pid-*` cmdline、空→None 既有语义逐条不变（回归断言覆盖）；`lease_renew_round` 行为与 `sid-*` 一致。
- **C5 测试与亲跑**：新增测试 ≥1 条「模拟死会话被回收」且全过（PM 亲跑 15 passed）；`test_codebuddy_wakeup_hardening.py` 26 passed（排除既败例）或含既败例说明；QA 独立重放 `replay_dead_reclaim.py`（沙箱）死回收/活保留双向成立。
- **C6 只读零触碰与越界核验**：测试/复现全沙箱（`FT_CODEBUDDY_STATE_DIR`/tmp），生产 `_queue/`、`state/`、`data/` 零写入；改动仅 2 文件；未动 `orchestrator/v1/orchestrator.py`（第 2 单范围）、台账/索引/policy、SL-*；证据链可重放。
- **C7 报告规范**：交付含三必答；结论行行首 `结论：…`；矩阵 `evidence_gen` 生成七列 E1–E7 + `解释器` 行；`evidence_gen --check` rc=0；结论与证据一致。
- **C8 caveat 核对**：粗评 §四 4 条 caveat 均成立且不影响实质结论。

## §三 反例（阻塞）

- **R1**：复核不得覆写 outbox/`_evidence` 原件与粗评件字节——重跑产物写独立目录 `虚拟团队/流转/_evidence/DS-QA-398-R11/`。
- **R2**：测试/复现全沙箱（`FT_CODEBUDDY_STATE_DIR`/tmp），禁触碰生产 `_queue/`、`state/`、`data/`；禁改 `orchestrator/v1/orchestrator.py`（第 2 单范围）与 cron/systemd。
- **R3**：不得 `git add`/`commit`；不得改交付件/报告/派单件字节；发现实质缺陷按判据 FAIL 出报告，不顺手改码/改文档。

## §四 报告与证据要求

- 复核报告：`虚拟团队/流转/复核报告-DS-QA-398-R11独立复核-DS-DEV-753-自流转自愈-死claimant回收-测试质量.md`，首行结论用 **`结论：PASS / FAIL / BLOCK`**（`结论` 前不得加字），含三必答、覆盖范围声明、逐判据判定与亲跑输出。
- 交付走 outbox `DS-QA-398.1`（attempt 1）；矩阵用 `evidence_gen.py` 生成，seal 前 `evidence_precheck` rc=0。
- 隔离副本（若用）结案前清理。

## §五 边界

- 只读复核：不改代码/证据/生产库/生产队列；不 `git add`；不越线（不碰策略线 SL-\* 文件）。
- 发现范围外缺陷记入报告「发现」，不代开发修复。

*PM 派单 · PM-1844 · 2027-01-02 · DS-QA-398*
