```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["orchestrator/v1/", "scripts/todo_stale_scan.py", "orchestrator/v1/tests/test_dev750_todo_stale.py"]
  parallel_ok: false
```

# 派单：DS-DEV-750 · state/todo R11 滞留文件治理（结案即清理 + 存量扫描清扫） · 开发

> **单号** DS-DEV-750｜**索引** #792｜**派单回合** PM-1829（2027-01-01）
> **派发角色** 项目经理｜**承接角色** 开发｜**任务性质** 缺陷修复（状态治理 + 单测 + 存量清扫）｜**立单时间** 2027-01-01 22:4x CST｜**优先级** P2
> **来源**：PM-1827 双单结案回合实测：`orchestrator/v1/state/todo/` 现存 97 个 `R11_*.md`，逐一比对任务卡状态后 **97/97 全部滞留**（对应卡已 done/archive/rejected 或卡不存在），`sign close` 从不回收对应 todo——滞留文件积压会让唤醒/值班扫描读到已死任务，且掩盖真实在办。
> **R11**：**适用**（改 orchestrator 运行时 + 单测 + 清扫动作，须独立复核）。

## 📋 派单前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `grep DS-DEV-750 虚拟团队/白名单.md` | 否（非白名单） | PM 2027-01-01 |
| 读索引实行 | `grep -n "DS-DEV-750" 虚拟团队/流转/00-任务闭环索引.md` | 新立单；无同主题在办单 | PM 2027-01-01 |
| 读台账最新回合 | `grep -oE "^## 回合 PM-[0-9]+" 虚拟团队/05-台账.md \| tail -1` | PM-1828；滞留事实源 PM-1827 | PM 2027-01-01 |
| 滞留实测（三源之一） | `ls orchestrator/v1/state/todo/R11_*.md \| wc -l` + 卡状态比对脚本 | 97 个 R11 todo，97 个滞留（卡 done/archive/rejected 或缺失），0 个 live | PM 2027-01-01 |
| 三源一致性 | 索引 ↔ 台账 ↔ 实测 | 一致 | PM 2027-01-01 |
| 冲突检查 | `./scripts/pre_dispatch_check.sh DS-DEV-750` | 见派单状态行（rc=0 才发） | PM 2027-01-01 |
| G-4 取件指纹 | `fingerprint_check.py verify-dispatch --tid DS-DEV-750` | SKIP（新派发无 outbox 取件指纹表） | PM 2027-01-01 |
| 并行性 | 本单涉 `orchestrator/v1/orchestrator.py`（热文件，并行会话在途改动多）→ **`parallel_ok: false`**，串行执行 | 串行（不可与任何在办并行） | PM 2027-01-01 |

## §零 前置状态核实确认

- [x] 白名单检查通过（非白名单）
- [x] 索引实行已读：无同主题单
- [x] 台账最新回合已读：PM-1828；滞留事实 PM-1827 留痕
- [x] 滞留实测（97/97 滞留、0 live）
- [x] 三源一致性确认：一致
- [x] 冲突检查通过（SYS-10，rc=0 才发；parallel_ok: false 串行）
- [x] hm_map 检查：不涉及
- [x] 判据数 6（A1–A3 + R1–R3，全阻塞，≤6），`dispatch_criteria_check` PASS

## §一 任务目标与接口契约

**目标**：让 R11 todo 文件生命周期与任务卡对齐——①卡进 done/archive/rejected 时对应 `state/todo/R11_<tid>.md` 自动清理；②提供只读扫描工具核对存量滞留；③经 PM 核名单后清扫存量 **DS-\*** 滞留 todo。

**实现要求**：
1. **结案即清理（机制）**：任务卡进入 `done`（`sign close` 成功路径）或 `archive`/`rejected` 时，若存在 `orchestrator/v1/state/todo/R11_<tid>.md`（含 `R11_<tid>R.md` 变体）则移入 `orchestrator/v1/state/todo/_done/`（目录不存在则创建），不直接删除；实现位置自定（orchestrator.py 收尾钩子或等价函数），但必须被单测真实调用验证。
2. **只读扫描工具**：新增 `scripts/todo_stale_scan.py`：默认报告模式——逐个 `R11_*.md` 比对任务卡状态（tasks/ 七目录 + done/archive/rejected），输出三段：`STALE_DS`（卡已终态或缺失且 tid 以 DS- 开头）、`STALE_SL`（同判据但 SL- 开头，**只列出不动**，留策略线守门人）、`LIVE`（卡在活态）；末行汇总 `total=<N> stale_ds=<n1> stale_sl=<n2> live=<n3>`；`--apply` 模式只移动 `STALE_DS` 中的文件到 `_done/`，写 manifest（`orchestrator/v1/state/todo/_done/sweep_manifest_<ts>.json`，含原文件名/卡状态/mtime/MD5），缺 `--yes` 时 dry-run 只打印不移动。
3. **存量清扫**：本单内跑一次报告模式核对 97/97 判定，然后 **`--apply --yes` 清扫 STALE_DS**（当前全量 97 个均为 DS-\* 或 SL-\*？以扫描输出为准——SL 文件不动）；清扫结果与 manifest 进交付证据。
4. **测试** `orchestrator/v1/tests/test_dev750_todo_stale.py`（沙箱 tmp 目录，不碰生产 state/）。

## §二 范围与实现边界

- **只改**：`orchestrator/v1/orchestrator.py`（或其新 helper 模块）+ 新增 `scripts/todo_stale_scan.py` + 新增 `orchestrator/v1/tests/test_dev750_todo_stale.py`；清扫动作移动 `state/todo/R11_DS-*.md` → `state/todo/_done/`。
- **不得改**：`state/todo/R11_SL-*.md`（策略线，只列出）；`R11_*` 之外的 todo 文件（PENDING 等）；索引/台账/纲领；`queue_ticket.py`/`queue_monitor.py` 等其他运行时。
- **禁写**生产库 / `data/`；**禁动**在办单 outbox/worktree。
- **回退**：`_done/` 内文件按 manifest 原名移回即完全回退；机制部分单文件 revert。

## §三 验收门槛

### §三-A 正向门槛

- **A1（阻塞）**：结案即清理——沙箱内构造卡 + todo，走 close（或直接调用被 hook 的函数）后 `R11_<tid>.md` 移入 `_done/` 且内容字节不变；对 archive/rejected 同样生效。
- **A2（阻塞）**：扫描报告模式——`scripts/todo_stale_scan.py` 对生产 `state/todo` 跑出 `total=97`（或清扫后实测数）、三段分类正确、rc=0；判定与 PM-1827 实测一致（0 live）。
- **A3（阻塞）**：清扫落盘——`--apply --yes` 后 `STALE_DS` 文件全部在 `_done/`、原位无残留、manifest 记录数与移动数一致且含 MD5。

### §三-B 反例门槛（必填，≥3 条）

- **R1（阻塞，反例）**：不误杀活 todo——沙箱构造 1 个卡在活态（如 test）的 `R11_X.md` + 1 个已 done 的：`--apply` 只移动 done 的，活态原位不动。
- **R2（阻塞，反例）**：不越线——生产 `state/todo/R11_SL-*.md` 零移动（`--apply` 后 `ls state/todo/R11_SL-*` 数量与清扫前一致，且扫描输出中归 `STALE_SL` 只列出）；非 `R11_` 前缀 todo 文件零触碰。
- **R3（阻塞，反例）**：fail-closed——`--apply` 缺 `--yes` 时零移动 rc≠0（或 rc=0 但输出明确 dry-run 且移动数=0，二者取其一并在交付件写明）；manifest 写失败时不留半移动状态（先写 manifest 再移动，或移动后补写并自检）。

### §三-C 判据上限、验收命令清单、预算与澄清（05 §十五）

**判据上限**：阻塞判据 **6 条**（A1–A3 + R1–R3，反例计入，=6 未超限；机制+扫描+清扫同一功能链，不拆单）。

**判据分级与验收命令清单（逐条可执行原文，PM 亲跑用）**：

| 判据 | 级别 | 验收命令（可执行原文） | 期望 rc/输出 |
|---|---|---|---|
| A1 | 阻塞 | `.venv/bin/python -m pytest orchestrator/v1/tests/test_dev750_todo_stale.py -q -k "close or cleanup or archive"` | rc=0；≥2 passed |
| A2 | 阻塞 | `.venv/bin/python scripts/todo_stale_scan.py` | rc=0；末行 `total=<N> stale_ds=<n> stale_sl=<n> live=0`（N 以交付时实测为准，清扫前应=97） |
| A3 | 阻塞 | `.venv/bin/python scripts/todo_stale_scan.py --apply --yes` + `ls orchestrator/v1/state/todo/R11_DS-* 2>/dev/null \| wc -l` | apply rc=0；清扫后 DS 滞留数=0；manifest 条目数=移动数 |
| R1 | 阻塞（反例） | `.venv/bin/python -m pytest orchestrator/v1/tests/test_dev750_todo_stale.py -q -k "live or keep"` | rc=0；≥1 passed（活态 todo 不动） |
| R2 | 阻塞（反例） | `ls orchestrator/v1/state/todo/R11_SL-* 2>/dev/null \| wc -l`（清扫前后各跑一次，数进交付件） | 前后相等（SL 零移动） |
| R3 | 阻塞（反例） | `.venv/bin/python scripts/todo_stale_scan.py --apply`（沙箱或加 `--root <tmp>` 指向副本） | 无 `--yes`：零移动（rc≠0 或明确 dry-run），交付件写明采用口径 |

**证据生成器（硬要求）**：交付件 `## Evidence Matrix` 由 `scripts/evidence_gen.py` 实跑生成（命令清单 JSON + artifact + `解释器` 行 `3.14.10`），禁手写矩阵；seal 前 `evidence_precheck.py` rc=0。

**预算**：≤150 万 token / 墙钟 ≤3h；打回上限 2 次。**澄清**：实现位置/口径含糊按 05 §十五.5 提问，保守口径（只加不改既有路径）先行。

## §四 结论分档

- **PASS**：A1–A3 + R1–R3 全过、测试全绿、patch 仅含列明文件、Evidence Matrix 机检通过。
- **PASS_WITH_CAVEAT**：实质全过，仅形式/描述类瑕疵（受理人就地补齐）。
- **FAIL**：任一阻塞判据未过、动到 `R11_SL-*`/非 R11 todo、误删活 todo、改范围外文件。

## §五 执行约束

- 🐍 Python 一律 `.venv/bin/python`，禁裸 `python3`/`python`。
- **`parallel_ok: false`**：执行前确认无其他在办单同改 `orchestrator/v1/orchestrator.py`；有则等/报派单人。
- 测试全程 tempfile 沙箱；不 `git add`/`commit`；patch 用 `git diff` 产出（仅列明文件）。
- 交付件含三必答、覆盖范围声明。

## §六 交付物与取证

- 交付件 `虚拟团队/流转/交付-DS-DEV-750-todoR11滞留治理-开发.md`（Evidence Matrix 生成器生成、三必答、亲跑命令+输出+rc、清扫前后计数对照）。
- `patch-DS-DEV-750-todoR11滞留治理.patch`（orchestrator 改动 + 2 新文件）。
- 证据目录 `虚拟团队/流转/_evidence/DS-DEV-750/`（命令清单 JSON、判据产物、matrix.md、清扫 manifest 副本）。

## §七 零越权边界

- 不碰生产库/`data/`/索引/台账/纲领；不动 `R11_SL-*`（只列出）；不动非 `R11_` todo；不在 `parallel_ok: false` 下并行施工。
- 范围外缺陷记交付件 `## 发现`，不顺手修。

## §八 依据

- 滞留事实：PM-1827 回合实测（97/97 滞留、0 live；样例 `R11_DS-AR-071.md`…`R11_DS-DEV-748.md`，卡均 done/archive/缺失）。
- `orchestrator/v1/orchestrator.py`（sign close 路径）；`scripts/dispatch_template.md` §三/§十/§十三；`虚拟团队/纲领/05-公共条款.md` §十五。

## §十 Git 结案提交锁定

- **归属线**：系统线（结案人 = PM）。
- **预取编号**：本线当前最大 PM-1828；本单派单回合 **PM-1829**；结案回合计入结案时回合。
- **结案提交锁定四字段**：单号 `DS-DEV-750`｜索引 `#792`｜派单回合 `PM-1829`｜结案回合以实际为准。
- 开发只交付不提交；PM 逐文件点名提交（禁 `git add .`/`-A`）。

*PM 派单 · 2027-01-01 · PM-1829 · DS-DEV-750*
