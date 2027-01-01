```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DEV-749.2/", "虚拟团队/流转/_evidence/", "虚拟团队/流转/"]
  parallel_ok: true
```

# 派单：DS-QA-392 · R11 独立复核 DS-DEV-749（flow_append.py 快照脏值 TypeError 修复，attempt 2）· 测试质量

> **单号**：DS-QA-392（#793）
> **台账回合**：PM-1830（2027-01-02）
> **派发角色**：项目经理　**承接角色**：测试质量
> **被复核单**：DS-DEV-749（#791）｜交付 attempt 2｜粗评 **PASS（阻塞 0，3 caveat）**
> **任务性质**：R11 独立复核（只读验收，不写代码）　**立单时间**：2027-01-02 00:4x CST
> **优先级**：P1
> **R11 依据**：`虚拟团队/纲领/05-公共条款.md` §十五；被复核单改动为运行时脚本（可执行逻辑）→ R11 适用。

## §零 前置状态核实确认

- [x] 索引实行已读：#791 状态 `待复核`（PM-1830 粗评 PASS 写回）
- [x] 台账最新回合已读：PM-1830（DS-DEV-749 受理并粗评 PASS；本单派单）
- [x] 交付件 mtime/MD5 已核：交付 7,059 B / `8f5678ad888b42d620e102cd862f7088`；patch 11,446 B / `9a2e08536f01b8c973a749d060b3c4b6`（outbox `.2` 与流转根全同）
- [x] 粗评件已读：`虚拟团队/流转/粗评-DS-DEV-749-flowappend快照脏值TypeError修复-PM.md`（PASS，3 caveat）
- [x] 判据数：C1–C8 + R1–R3（R11 口径，不适用派单模板 §三-A/B/C 上限机检）
- [x] G-4 取件指纹：已登记下方 §一

## §一 取件指纹（G-4，派单时实测）

| 路径 | size（字节） | MD5 |
| --- | --- | --- |
| `虚拟团队/流转/_queue/outbox/DS-DEV-749.2/交付-DS-DEV-749-flowappend快照脏值TypeError修复-开发.md` | 7059 | `8f5678ad888b42d620e102cd862f7088` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-749.2/patch-DS-DEV-749-flowappend快照脏值TypeError修复.patch` | 11446 | `9a2e08536f01b8c973a749d060b3c4b6` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-749.2/DONE_DS-DEV-749.md` | 255 | `e0c2838c51be6042e78bbb980da15eca` |
| `scripts/flow_append.py`（工作区=HEAD+patch） | 6287 | `0db9ad34a9d65ac0987e32964b553778` |
| `orchestrator/v1/tests/test_dev749_flow_append.py`（untracked） | 6887 | `260086b1f004e33e146426ebea2eda01` |

> 复核基线：**当前 HEAD 工作区**（patch 已由 dev 落盘；PM 已实测 `git archive HEAD` + patch = 工作区逐字节一致）。若 QA 用隔离 worktree，请以 HEAD commit + patch 复现同一内容再复核。

## §二 复核判据（阻塞）

- **C1 产物与取件指纹**：outbox `DS-DEV-749.2` manifest 2/2 与本表逐一相符；`DONE_DS-DEV-749.md` 在位；`_evidence/DS-DEV-749/` 6 证据 + commands.json + env.txt 齐。
- **C2 patch 基线与范围**：`git archive HEAD scripts/flow_append.py` → `patch -p1`（dry-run 与实跑）rc=0 仅 2 文件；HEAD+patch 与工作区 `flow_append.py`/`test_dev749_flow_append.py` MD5 逐一等。
- **C3 A1/A2/A3 独立重跑**：在隔离副本/worktree 跑 `.venv/bin/python -m pytest orchestrator/v1/tests/test_dev749_flow_append.py -q -k "…"` 三组，计数与交付一致（A1 4 passed/3 deselected、A2 7 passed、A3 3 passed/4 deselected），rc=0。
- **C4 R2 独立重跑**：`-k "invalid"` 2 passed/5 deselected，rc=0。
- **C5 R1 生产三文件零改动（独立基线）**：复核前自采三文件 MD5（`.flow_snapshot.json` / `01-任务变更流水.md` / `00-任务闭环索引.md`）→ 全部复核动作后复采比对全等；并核 `git status --short` 该三文件干净、快照键 `744` 仍为 dict 脏值（未被手改）。
- **C6 R3 三断言独立复算**：`git show HEAD:scripts/flow_append.py` 与现文件比对——VALID 定义行相等、`状态变化：` 格式行相等、`parse_index` 段相等；另核 `git diff` 中 `^[-+]VALID =` 行 0。
- **C7 证据机器门槛**：`evidence_gen.py --check <交付件>` rc=0（生成器产物）；`evidence_precheck.py --delivery <交付件> --outbox-dir 虚拟团队/流转/_queue/outbox/DS-DEV-749.2 --tid DS-DEV-749` rc=0；矩阵 7 行（E1–E6+解释器 3.14.10）与 artifact MD5 逐一相符。
- **C8 零越权与零写入**：改动仅 `scripts/flow_append.py` + 新增测试文件；生产库/data/、策略线、索引/台账/纲领零改动；复核全程不写生产文件。

## §三 反例（阻塞）

- **R1**：复核不得覆写 outbox/`_evidence` 原件——重跑产物写独立目录（建议 `虚拟团队/流转/_evidence/DS-QA-392-R11/`），原件 MD5 前后不变。
- **R2**：**禁止对生产索引/快照实跑修复后的 `flow_append.py`**（会向生产流水追加新行）——A2 行为验证必须在隔离沙箱（tmp/副本）内完成。
- **R3**：不得 `git add`/`commit`；不得改动交付件/粗评件/派单件字节；发现实质缺陷按 C 判据 FAIL 并出报告，不顺手改码。

## §四 报告与证据要求

- 复核报告：`虚拟团队/流转/复核报告-DS-QA-392-R11独立复核-DS-DEV-749-flowappend快照脏值TypeError修复-测试质量.md`，首行结论用 **`结论：PASS / FAIL / BLOCK`**（`结论` 前不得加字），含三必答、覆盖范围声明、逐判据 C1–C8/R1–R3 判定与亲跑输出。
- 交付走待办盘 outbox（attempt 1），seal 前 `evidence_precheck` rc=0；证据矩阵用生成器（`evidence_gen.py`）生成。
- 隔离 worktree（若使用 `.worktrees/DS-QA-392-*`）须在报告结案前清理，否则 PM 结案硬闸阻断。

## §五 边界

- 只读复核：不改交付件/代码/生产数据；不 `git add`；不写库；不越线（不碰策略线 SL-\* 与在办单）。
- 发现范围外缺陷记入报告「发现」，不代开发修复。

*PM 派单 · PM-1830 · 2027-01-02 · DS-QA-392*
