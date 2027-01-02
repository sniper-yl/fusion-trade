```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DEV-754.1/", "虚拟团队/流转/_queue/outbox/DS-QA-399.1/", "虚拟团队/流转/_evidence/DS-QA-399-R11/", "虚拟团队/流转/交付-DS-DEV-754-", "虚拟团队/流转/patch-DS-DEV-754-", "虚拟团队/流转/粗评-DS-DEV-754-", "虚拟团队/流转/复核报告-DS-QA-399-"]
  parallel_ok: true
```

# 派单：DS-QA-399 · R11 独立复核 DS-DEV-754（自流转自愈 2/2：advance 读台账 UnicodeDecodeError 容错，attempt 1）· 测试质量

> **单号**：DS-QA-399（#806）
> **台账回合**：PM-1847（2027-01-02）
> **派发角色**：项目经理　**承接角色**：测试质量
> **被复核单**：DS-DEV-754（#805）｜交付 attempt 1｜粗评 **PASS（阻塞 0，5 caveat）**
> **任务性质**：R11 独立复核（只读验收；代码容错修复单，改 `orchestrator/v1/three_read.py` 读台账路径 + 新增回归测试）　**立单时间**：2027-01-02 CST
> **优先级**：P1
> **R11 依据**：`虚拟团队/纲领/05-公共条款.md` §十五；有代码改动（三读判据的台账/索引读路径），容错语义错误会误判结案/误放行在办单，须独立复核。

## §零 前置状态核实确认

- [x] 索引实行已读：#805 状态 `待复核`（PM-1847 粗评通过，R11 在派）。
- [x] 被复核单派单 `虚拟团队/流转/派单-DS-DEV-754-自流转自愈-advance读台账容错-开发.md` 与粗评 `虚拟团队/流转/粗评-DS-DEV-754-自流转自愈-advance读台账容错-PM.md` 已读。
- [x] 三源一致：索引 #805 `待复核` ↔ 卡 `test`（等 QA 报告）↔ outbox `DS-DEV-754.1` 已 seal。
- [x] 冲突块：本派单与同批在途单 workspace_paths 无重叠，`parallel_ok: true`。

## §一 G-4 在库交付物指纹（复核起点）

| 路径 | size（字节） | MD5 |
| --- | --- | --- |
| `虚拟团队/流转/_queue/outbox/DS-DEV-754.1/交付-DS-DEV-754-自流转自愈-advance读台账容错-开发.md` | 12505 | `b38e8e7a5a153b2be338954354e4028b` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-754.1/patch-DS-DEV-754-自流转自愈-advance读台账容错.patch` | 19601 | `b6cd0f1eb1735b9e830396e0d324a803` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-754.1/DONE_DS-DEV-754.md` | —（以实物 stat 为准） | `3dc06751d29902d00455f63ab0a62425` |
| `虚拟团队/流转/交付-DS-DEV-754-自流转自愈-advance读台账容错-开发.md` | 12805 | `a25c57d26d3a6eb2e66d6131d27599b7` |
| `虚拟团队/流转/patch-DS-DEV-754-自流转自愈-advance读台账容错.patch` | 19601 | `b6cd0f1eb1735b9e830396e0d324a803` |
| `虚拟团队/流转/粗评-DS-DEV-754-自流转自愈-advance读台账容错-PM.md`（只读参照） | —（以实物 stat 为准） | —（复核时自行复算并登记） |

> **基线说明**：patch 以 HEAD（派单时点）为干净基线，仅含 2 文件：`orchestrator/v1/three_read.py`（容错修复）+ `orchestrator/v1/tests/test_dev754_ledger_read_tolerant.py`（新增）。
> **已知 caveat（粗评 §四）**：①关键区损坏走保守语义（排除判级 + fail-safe hold + WARN）；②全量 pytest 未跑（120s 超时 + test_080 导入环境性问题，非本单）；③重试窗口 0.30s 上限；④工作区混他单 hunk（结案 `git apply --cached` 只入本单）；⑤形式代改：流转交付/patch 副本由 PM 补齐。复核须按此口径判定。

## §二 复核判据（阻塞）

- **C1 产物与取件指纹**：outbox `DS-DEV-754.1` manifest 2/2 与 §一 相符；DONE 在位；`_evidence/DS-DEV-754/`（E1–E7 + e1_crash_stack.py / e5_ledger_md5.py / e7_patch_apply_check.py）在位。
- **C2 patch 基线与范围**：干净 HEAD 导出上 `git apply --check` 通过；patch 仅 2 文件；应用后与工作区对应 hunk 一致（工作区混他单 hunk，逐 hunk 比对）。
- **C3 根因取证**：三次崩溃堆栈（01:31:01/02:01:33/06:01:26）→ `three_read.read_ledger` 读点定位复现可查；confirmed/inferred 分节诚实。
- **C4 容错语义与 fail-safe**：截断/半字符 → 重试或降级 + WARN，不炸穿；坏字节在回合头/签署行/索引目标行 → 排除判级 + fail-safe hold + WARN 明示（不静默、不误判放行）；正常台账/索引严格读取行为不变；`read_index` 同型覆盖（`row_corrupted`）。
- **C5 测试与亲跑**：新增回归测试（四类样例）全过；`test_three_read*.py` 既有全绿；QA 独立复跑（PM 亲跑 6 passed / 61 passed, 4 subtests passed 可对照）。
- **C6 只读零触碰与越界核验**：测试全走 `ledger_override`/`index_override`/临时文件；生产 `虚拟团队/05-台账.md` MD5 前后一致（PM 实测 `df3773eb…`）；改动仅 2 文件；未动 `scripts/queue_monitor.py`（第 1 单范围）、`orchestrator.py` 调用层、台账/索引/policy、SL-*；证据链可重放。
- **C7 报告规范**：交付含三必答；结论行行首 `结论：…`；矩阵 `evidence_gen` 生成七列 E1–E7 + `解释器` 行；`evidence_gen --check` rc=0；结论与证据一致。
- **C8 caveat 核对**：粗评 §四 5 条 caveat 均成立且不影响实质结论。

## §三 反例（阻塞）

- **R1**：复核不得覆写 outbox/`_evidence` 原件与粗评件字节——重跑产物写独立目录 `虚拟团队/流转/_evidence/DS-QA-399-R11/`。
- **R2**：测试/复现全走 override/临时文件，**禁触碰生产台账/索引/队列/状态/data**；禁改 `scripts/queue_monitor.py` 与 cron/systemd。
- **R3**：不得 `git add`/`commit`；不得改交付件/报告/派单件字节；发现实质缺陷按判据 FAIL 出报告，不顺手改码/改文档。

## §四 报告与证据要求

- 复核报告：`虚拟团队/流转/复核报告-DS-QA-399-R11独立复核-DS-DEV-754-自流转自愈-advance读台账容错-测试质量.md`，首行结论用 **`结论：PASS / FAIL / BLOCK`**（`结论` 前不得加字），含三必答、覆盖范围声明、逐判据判定与亲跑输出。
- 交付走 outbox `DS-QA-399.1`（attempt 1）；矩阵用 `evidence_gen.py` 生成，seal 前 `evidence_precheck` rc=0。
- 隔离副本（若用）结案前清理。

## §五 边界

- 只读复核：不改代码/证据/生产库/生产台账；不 `git add`；不越线（不碰策略线 SL-\* 文件）。
- 发现范围外缺陷记入报告「发现」，不代开发修复。

*PM 派单 · PM-1847 · 2027-01-02 · DS-QA-399*
