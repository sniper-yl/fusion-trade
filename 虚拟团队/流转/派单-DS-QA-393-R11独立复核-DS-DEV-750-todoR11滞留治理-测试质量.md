```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DEV-750.2/", "虚拟团队/流转/_evidence/", "orchestrator/v1/state/todo/", "虚拟团队/流转/"]
  parallel_ok: true
```

# 派单：DS-QA-393 · R11 独立复核 DS-DEV-750（state/todo R11 滞留治理，attempt 2）· 测试质量

> **单号**：DS-QA-393（#794）
> **台账回合**：PM-1831（2027-01-02）
> **派发角色**：项目经理　**承接角色**：测试质量
> **被复核单**：DS-DEV-750（#792）｜交付 attempt 2｜粗评 **PASS（阻塞 0，2 caveat）**
> **任务性质**：R11 独立复核（只读验收；**涉及 state/todo 只读核验，禁写**）　**立单时间**：2027-01-02 01:0x CST
> **优先级**：P1
> **R11 依据**：`虚拟团队/纲领/05-公共条款.md` §十五；被复核单改 orchestrator 运行时 + 存量清扫动作 → R11 适用。

## §零 前置状态核实确认

- [x] 索引实行已读：#792 状态 `待复核`（PM-1831 粗评 PASS 写回）
- [x] 台账最新回合已读：PM-1831（DS-DEV-750 受理并粗评 PASS；本单派单）
- [x] 交付件 MD5 已核：交付 9,382 B / `6d917097135dc3be40eeb18792034f81`；patch 20,987 B / `04ff082086fa6727cf5ac8efabf4c0f8`（outbox `.2` 与流转根全同）
- [x] 粗评件已读：`虚拟团队/流转/粗评-DS-DEV-750-todoR11滞留治理-PM.md`（PASS，2 caveat）
- [x] G-4 取件指纹：已登记下方 §一

## §一 取件指纹（G-4，派单时实测）

| 路径 | size（字节） | MD5 |
| --- | --- | --- |
| `虚拟团队/流转/_queue/outbox/DS-DEV-750.2/交付-DS-DEV-750-todoR11滞留治理-开发.md` | 9382 | `6d917097135dc3be40eeb18792034f81` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-750.2/patch-DS-DEV-750-todoR11滞留治理.patch` | 20987 | `04ff082086fa6727cf5ac8efabf4c0f8` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-750.2/DONE_DS-DEV-750.md` | 255 | `64378e40ff4890158f246d79d21c5b9d` |
| `orchestrator/v1/orchestrator.py`（工作区=HEAD+patch） | 85557 | 见 C2 复算 |
| `scripts/todo_stale_scan.py`（新文件） | 7245 | 见 C2 复算 |
| `orchestrator/v1/tests/test_dev750_todo_stale.py`（新文件） | 10742 | 见 C2 复算 |

> 复核基线：**当前 HEAD 工作区**（patch 已由 dev 落盘；PM 实测 `git archive HEAD orchestrator.py` + patch = 工作区逐字节一致）。隔离复核建议 `.worktrees/DS-QA-393-R11`（detached HEAD）或 tmp 副本，结案前清理。

## §二 复核判据（阻塞）

- **C1 产物与取件指纹**：outbox `DS-DEV-750.2` manifest 2/2 与 §一 相符；`DONE_DS-DEV-750.md` 在位；`_evidence/DS-DEV-750/` 9 件齐。
- **C2 patch 基线与范围**：`git archive HEAD orchestrator/v1/orchestrator.py` → `patch -p1` rc=0；HEAD+patch 与工作区 `orchestrator.py` MD5 全等；patch 仅 3 文件（orchestrator.py + 2 新文件）；两新文件与工作区逐字节一致。
- **C3 A1/R1 独立重跑**：`-k "close or cleanup or archive"` = 5 passed/5 deselected；`-k "live or keep"` = 3 passed/7 deselected；rc=0。
- **C4 A2 扫描报告**：`scripts/todo_stale_scan.py`（只读）rc=0；末行 `total=17 stale_ds=0 stale_sl=16 live=1`；`live` 那 1 项须为 `R11_DS-DEV-736.md`（对应卡 `user_pause` 受保护 HOLD），报告中须点名；其余 R11 文件全部落 `STALE_SL`。
- **C5 A3 清扫全链**：`_done/sweep_manifest_*.json` 唯一份：`total=81 moved=81 verified=true`；逐条 `md5` 与 `_done` 实物一致、原路径已不存在、`card_state/mtime` 有效；`_done` 内 `R11_*.md` 恰 81；`_done` 内 manifest 副本与交付证据副本一致性。
- **C6 R2 SL 零移动**：复核前后 `state/todo/R11_SL-*` 文件集合、mtime、MD5 全等（16 个）；`--apply --yes` 在 `stale_ds=0` 时零新增 manifest、零移动。
- **C7 R3 fail-closed**：`-k "without_yes or manifest_writ"` = 2 passed/8 deselected；核对 `--apply` 无 `--yes` 行为（dry-run 或 rc≠0，以交付件声明口径为准）；manifest 写失败不留半移动。
- **C8 零越权**：改动仅 3 文件；`state/todo/` 非 `R11_` 文件零触碰；`R11_SL-*` 16 个零移动；生产库/data/、策略线、索引/台账零改动（索引仅 PM 职责内行）。

## §三 反例（阻塞）

- **R1**：复核不得覆写 outbox/`_evidence` 原件与 `state/todo/_done/` 内容——重跑产物写独立目录（建议 `虚拟团队/流转/_evidence/DS-QA-393-R11/`）。
- **R2**：**禁止真跑 `--apply --yes`**（生产清扫已完成，重复 apply 无收益且有风险）——重跑仅用报告模式 + 沙箱 `--root` 副本验证。
- **R3**：不得 `git add`/`commit`；不得改交付件/报告/派单件字节；发现实质缺陷按判据 FAIL 出报告，不顺手改码。

## §四 报告与证据要求

- 复核报告：`虚拟团队/流转/复核报告-DS-QA-393-R11独立复核-DS-DEV-750-todoR11滞留治理-测试质量.md`，首行结论用 **`结论：PASS / FAIL / BLOCK`**（`结论` 前不得加字），含三必答、覆盖范围声明、逐判据判定与亲跑输出。
- 交付走 outbox（attempt 1），seal 前 `evidence_precheck` rc=0；矩阵用 `evidence_gen.py` 生成。
- 隔离 worktree（若用）结案前清理。

## §五 边界

- 只读复核：不改代码/证据/生产 state；不 `git add`；不写库；不越线（不碰策略线 SL-\* 文件，仅以 C4/C6 只读核验）。
- 发现范围外缺陷记入报告「发现」，不代开发修复。

*PM 派单 · PM-1831 · 2027-01-02 · DS-QA-393*
