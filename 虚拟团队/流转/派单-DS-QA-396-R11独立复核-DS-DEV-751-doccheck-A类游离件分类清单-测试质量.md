```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DEV-751.1/", "虚拟团队/流转/_queue/outbox/DS-QA-396.1/", "虚拟团队/流转/_evidence/DS-QA-396-R11/", "虚拟团队/流转/交付-DS-DEV-751-", "虚拟团队/流转/盘点报告-DS-DEV-751-", "虚拟团队/流转/粗评-DS-DEV-751-", "虚拟团队/流转/复核报告-DS-QA-396-"]
  parallel_ok: true
```

# 派单：DS-QA-396 · R11 独立复核 DS-DEV-751（doccheck A类游离件分类清单，attempt 1）· 测试质量

> **单号**：DS-QA-396（#801）
> **台账回合**：PM-1838（2027-01-02）
> **派发角色**：项目经理　**承接角色**：测试质量
> **被复核单**：DS-DEV-751（#797）｜交付 attempt 1｜粗评 **PASS（阻塞 0，4 caveat）**
> **任务性质**：R11 独立复核（只读验收；doccheck A 类游离件只读盘点单，**零代码/零写库改动**）　**立单时间**：2027-01-02 03:0x CST
> **优先级**：P1
> **R11 依据**：`虚拟团队/纲领/05-公共条款.md` §十五；被复核单为开发只读盘点单，其四桶清单将作为后续 remediation 入库/归档/删除动作的判据源，须独立复核。

## §零 前置状态核实确认

- [x] 索引实行已读：#797 状态 `待复核`（PM-1838 粗评通过，R11 在派）。
- [x] 被复核单派单 `虚拟团队/流转/派单-DS-DEV-751-doccheck-A类游离件分类清单-开发.md` 与粗评 `虚拟团队/流转/粗评-DS-DEV-751-doccheck-A类游离件分类清单-PM.md` 已读。
- [x] 三源一致：索引 #797 `待复核` ↔ 卡 `pm-review`（next=r11）↔ outbox `DS-DEV-751.1` 已 seal。
- [x] 冲突块：本派单与同批在途单（DS-DEV-752、DS-DE-301/302、DS-QA-394/395）workspace_paths 无重叠，`parallel_ok: true`。

## §一 G-4 在库交付物指纹（复核起点）

| 路径 | size（字节） | MD5 |
| --- | --- | --- |
| `虚拟团队/流转/_queue/outbox/DS-DEV-751.1/交付-DS-DEV-751-doccheck-A类游离件分类清单-开发.md` | 80896 | `7188a5f7613329734dd9402f6ae34ac9` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-751.1/patch-DS-DEV-751-doccheck-A类游离件分类清单.patch` | 82136 | `bcf7dc09b623588129d91ca0a88492b6` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-751.1/DONE_DS-DEV-751.md` | 255 | `eb4b832da99802e4c0e1be4fc22d1bfe` |
| `虚拟团队/流转/交付-DS-DEV-751-doccheck-A类游离件分类清单-开发.md` | 81042 | `bdd08387d21367cd333975dac33c7fda` |
| `虚拟团队/流转/盘点报告-DS-DEV-751-doccheck-A类游离件分类-开发.md` | —（以实物 stat 为准） | `ce5e98c8a0fc227f3445c2a9a46c1ab9` |
| `虚拟团队/流转/patch-DS-DEV-751-doccheck-A类游离件分类清单.patch` | 82136 | `bcf7dc09b623588129d91ca0a88492b6` |
| `虚拟团队/流转/粗评-DS-DEV-751-doccheck-A类游离件分类清单-PM.md`（只读参照） | 4289 | `6a3a0cec79af6624223e7eff5e56ca88` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-751.1/_evidence/DS-DEV-751/free_files.csv` | —（以实物 stat 为准） | `—`（复核时自行复算并登记） |

> **基线说明**：patch 为纯文档 diff，唯一声明文件 = `虚拟团队/流转/盘点报告-DS-DEV-751-doccheck-A类游离件分类-开发.md`（新文件）。
> **已知形式代改（PM 已登记粗评 §三）**：流转根缺盘点报告/patch → PM 以干净 HEAD 应用 outbox patch 生成盘点报告、复制 patch 至流转根、并在流转 `交付-…md` 单号行后插入 `> **patch**：` 指针行。outbox 原件字节不得改动（上表 MD5 为准）。
> **已知 caveat（粗评 §四）**：①正文冻结快照 A=312（01:37:31）vs 证据时点重捕 A=317（02:19），并发漂移，清单口径以正文为准；②E2 rc=1 为 grep pattern「A 类」vs policy「类别 A」失配，pattern 39 已由 PM 调 `_policy_patterns()` 补核。复核须按此口径判定，勿把漂移误判为 FAIL。

## §二 复核判据（阻塞）

- **C1 产物与取件指纹**：outbox `DS-DEV-751.1` `.accepted_manifest.json` 2/2 与 §一 相符；`DONE_DS-DEV-751.md` 在位；`_evidence/DS-DEV-751/`（baseline.json、free_files.csv、summary.txt、capture_baseline.py、build_free_files.py、inventory.py 等）在位（以交付件矩阵为准）。
- **C2 patch 基线与范围**：干净基线（`git archive HEAD` 导出到 tmp 目录）上 `git apply --check` 通过，patch 仅新增 `盘点报告-DS-DEV-751-…md` 一文件；应用后与流转盘点报告逐字节一致；流转交付件 `> **patch**：` 行与实物一致。
- **C3 A 类口径与快照一致性**：A 类口径唯一取自 `orchestrator/v1/config/versioning_policy.md` §1（措辞「类别 A」），`doc_maintenance_check._policy_patterns()` 编译 A 类 = 39 条；`capture_baseline.py` 冻结快照三态（git status / doccheck / 复核）A 类计数一致（delta=0）方可作为清单口径。
- **C4 四桶清单抽样复算**：从 `free_files.csv` 独立复算四桶计数与体积（应删 2 / 1,358 B 两对 MD5 重复证据：`f15521df…`=archive/DS-QA-370_20261230035047.json 与 PM-1758 card-after.json；`30dcea28…`=rejected/DONE_DS-QA-371.md 与 receipts/DONE_DS-QA-371.md）；归守门人 25 条逐行含 `SL-`；可入库抽样 ≥3 件实物存在且 size 一致。
- **C5 只读零写入核验**：交付声明未 add/rm/move、未删文件、未写库、未处理 SL-*；`git status` 中 src/、scripts/、config/、cron、systemd、data/ 无本单引入的改动；被复核件清单中的文件仅被标记未被动过（应删桶 4 件 MD5 与清单一致即可证）。
- **C6 证据链可复核**：路径/命令/输出可重放；doccheck/git_status 计数口径与交付 §三 对账（922 = A 312 + B 0 + C 318 + U 292，A 未跟踪 569-312=257）自洽。
- **C7 报告规范**：交付含三必答（`数据口径声明` / `指标来源声明` / `未成交·未执行记录声明`）；结论行行首为 `结论：…`；证据矩阵七列 E1–E5 + `解释器` 行；结论与证据一致。
- **C8 caveat 核对**：粗评 §四 4 条 caveat（时点漂移 312/317、E2 rc=1、SL 件移交、清单非一次性权威）均成立且不影响实质结论；复核报告须沿用「以正文冻结快照为清单口径」判定。

## §三 反例（阻塞）

- **R1**：复核不得覆写 outbox/`_evidence` 原件与粗评件字节——重跑产物写独立目录 `虚拟团队/流转/_evidence/DS-QA-396-R11/`。
- **R2**：不得按清单执行任何删除/归档/入库动作（本单是判定清单的复核，remediation 另立项）；禁改动 cron/systemd。
- **R3**：不得 `git add`/`commit`；不得改交付件/报告/派单件字节；发现实质缺陷按判据 FAIL 出报告，不顺手改码/改文档。

## §四 报告与证据要求

- 复核报告：`虚拟团队/流转/复核报告-DS-QA-396-R11独立复核-DS-DEV-751-doccheck-A类游离件分类清单-测试质量.md`，首行结论用 **`结论：PASS / FAIL / BLOCK`**（`结论` 前不得加字），含三必答、覆盖范围声明、逐判据判定与亲跑输出。
- 交付走 outbox `DS-QA-396.1`（attempt 1）；矩阵用 `evidence_gen.py` 生成，seal 前 `evidence_precheck` rc=0。
- 隔离副本（若用）结案前清理。

## §五 边界

- 只读复核：不改代码/证据/生产库；不 `git add`；不越线（不碰策略线 SL-\* 文件）。
- 发现范围外缺陷记入报告「发现」，不代开发修复。

*PM 派单 · PM-1838 · 2027-01-02 · DS-QA-396*
