# 交付：DS-DEV-359 · 自流转维护小单（切片：M1/F-5 PM 签字段零 spawn）· 开发

> **单号** DS-DEV-359　**索引** #701　**台账回合** DEV-114（原预取 DEV-111 已被 SL-DEV-062 交付回合占用，顺延；见 §三必答 3.3）
> **承接角色** 开发（系统线）　**派发角色** PM（PM-1584 立单 / PM-1587 重投 / PM-1591 切片 / PM-1593 重投硬要求）
> **基线** `14b2350`（**更正**：派单 §四 写 `126e9bc`，但该基线已过时——`126e9bc..HEAD` 之间有 DS-DEV-357 R7 的 D3 修复 `e633b9f` 已入仓；若按 `126e9bc` 出 patch，应用后会**静默回滚** D3 的 `_epoch_or_iso_threshold` 3 处。故本 patch 以当前 HEAD `14b2350` 为基线，4/4 解出物 MD5 与工作区逐字节一致。见 §四 附注）
> **改动范围** 仅 M1（M2–M6 已移出至 #704）

---

## 结论

**M1/F-5 已实现并验证通过：`wakeup` 在 `role=pm` 且 `stage ∈ {pm-review, test-review}` 时零 adapter 投递，改写 `state/pm_inbox/<单号>.md` 待人工签摘要 + `state/wakeup.jsonl` 事件 `manual_sign_required`（`reason=pm_sign_not_automatable`），不记 `delivered`、不计 `backoff/max_wakes`。**

- 判据 E1 四例全过；幂等（同拍重复不重复写）全过。
- 回归：`orchestrator/v1` 全量 `481 passed, 89 subtests passed`（含本单新增 6 例）；M1 落地前有 3 处旧断言断言「pm+pm-review 会 spawn」，与本单规格冲突，已按新契约改写（见 §五 改动说明 2）。
- 生产实据吻合：沙箱复现产物 `state/pm_inbox/DS-QA-342.md` 与 12:20 真实落盘的 `orchestrator/v1/state/pm_inbox/DS-QA-342.md` 同尺寸（654B）、同字段。
- **M2–M6 已移出至 #704（DS-DEV-360）**，本交付件不覆盖。

**未成交/未执行**：本单不触发任何实盘/下单行为；`wakeup` 改动仅影响派单投递侧（PM 签字段改人工签），不改判定逻辑、不改卡片/索引。

---

## 三必答

### 数据口径声明

- 本单为**骨架代码维护单**，不产生任何行情/因子/收益数据。
- 交付物口径：代码 diff（`git diff HEAD`）+ pytest 输出 + 沙箱运行时产物（`pm_inbox/*.md`、`wakeup.jsonl`、`escalations.jsonl`）。
- 沙箱环境：`tempfile.mkdtemp` 隔离目录，`safeio.V1_ROOT` rebind；真实 `tasks/`、`state/`、`虚拟团队/流转/` **零写入**（本单唯一真实写入是仓库内源码与测试文件）。

### 指标来源声明

- 测试结果来源：`orchestrator/v1` 目录下 `pytest`（pytest.ini 为 `addopts = --basetemp=.pytest_tmp`）；命令与输出见 Evidence Matrix E2/E3。
- 运行时行为来源：直调 `wakeup.run()`（真实 `resolve_role` / `read_card` / `parse_hold` / `_append_jsonl` 路径），假适配器仅替换 adapter 实现。
- 生产实据来源：`orchestrator/v1/state/pm_inbox/DS-QA-342.md`（2026-12-24 12:20 落盘，654B）——由 12:20 的既有 M1 实现产出，本单复核其字段与本单实现一致。

### 未成交·未执行记录声明

- **未成交**：本单无任何交易、委托、下单行为；无回测收益、无实盘准入含义。
- **未执行**：本单未执行 M2（`data_copy_sweep.py`）、M3（v1bridge 阶段映射）、M4（K-1 禁改路径体检）、M5（`cmd_expire` 租约校验）、M6（`timed_out` 流水行）——均已按 PM-1591 切片移出至 **#704（DS-DEV-360）**。
- 未越权：未改 `scripts/`、未改 `v1bridge`/`orchestrator`/`state_map`、未改纲领正文、未判 gate、未写复核报告、未改索引/台账既有结论。

---

## 一、M1 实现内容（只改投递侧，不改判定逻辑）

落点：`orchestrator/v1/wakeup.py`

1. 常量 `PM_SIGN_STAGES = ("pm-review", "test-review")` 与 `PM_SIGN_ACTIONS`（待签动作映射：`pm-review`→`accept/review（受理检查 + 粗评放行）`、`test-review`→`close（结案评审 + 签字 close）`）。
2. 函数 `pm_manual_sign_request(hold, stage, hp, card, now, warnings)`：
   - 写 `state/pm_inbox/<单号>.md`（同单号同阶段幂等：文件已存在且含 `stage: <stage>` 则直接返回，不重复写）；
   - 记 `state/wakeup.jsonl` 一条 `{"event":"manual_sign_required","reason":"pm_sign_not_automatable", ...}`（经 `_append_jsonl`，走唯一写入口）。
3. `run()` 内短路：`resolve_role` 之后、取链投递之前判定 `role=="pm" and stage in PM_SIGN_STAGES` → 调 `pm_manual_sign_request` 后 `continue`（**不取链、不投递、不 probe、不记 delivered、不计 backoff/max_wakes**）。
4. 写入口收敛：`_v1_write()` 为唯一 `safeio.v1_write` 调用点，`_append_jsonl()`（jsonl 追加）与 `_write_text()`（pm_inbox 摘要）均经它 → R3「wakeup.py 内 `safeio.v1_write(` 只出现一次」不变式保持。

**关键设计选择（交付件 §二 要求写理由）**：派单允许「改投递侧」或「改 pm.adapters 增加 `{type: manual}`」二选一。本单选**改投递侧**：
- `pm.adapters` 是**配置**（`agents.yaml`），改配置会让「PM 签字段零 spawn」成为可被人改回去的软约束；写在代码里是硬约束。
- 且 M1 的语义是「PM 判定权不外包」，属**策略**而非**通道**；放配置层会把策略与通道混在一起。
- 不引入新 adapter 依赖（派单 §二-2 红线）。

---

## 二、判据逐项验证（E1 四例 + 幂等）

### E1 四例（派单 §二 验收 E1）

| 例 | 条件 | 期望 | 实测 | 判定 |
|---|---|---|---|---|
| E1-1 | `role=pm` + `stage=test-review` | 零 spawn + `manual_sign_required` + `pm_inbox` 有摘要 | 投递调用 0 次；`state/pm_inbox/DS-QA-342.md` 654B；事件 `manual_sign_required`（reason=`pm_sign_not_automatable`）；无 `delivered` | ✔ |
| E1-2 | `role=pm` + `stage=pm-review` | 同 E1-1 | 投递调用 0 次；`pm_inbox` 1 份；事件含 `manual_sign_required`；无 `delivered` | ✔ |
| E1-3 | `role=pm` + `stage=test`（R11 派发阶段） | 正常 spawn（不误伤） | 适配器调用 ≥1；`pm_inbox` 为空；无 `manual_sign_required` | ✔ |
| E1-4 | 非 pm 角色（`qa` + `test`） | 不受影响 | 适配器调用 ≥1；`pm_inbox` 为空；无 `manual_sign_required` | ✔ |

测试文件：`orchestrator/v1/tests/test_dev359_fixes.py`（6 用例，全过）。

### 幂等（同拍重复不重复写）

`test_D2_idempotent_manual_sign`：同 `(tid, stage)` 连跑两次 → `pm_inbox` 仍 1 份、`manual_sign_required` 仍 1 条（`pm_manual_sign_request` 的 `stage: <stage>` 存在性检查生效）。✔

### D3 对照（非 pm 审阅轮仍正常）

`test_D3_qa_review_delivers`：`qa` + `test` → `delivered` 正常记录、无 `manual_sign_required`。✔

---

## 三、运行时实证（沙箱，非断言自述）

命令与完整输出见 Evidence Matrix E4（`data/dev359/m1_runtime_proof.txt`）。关键输出：

```
=== [1] 适配器投递调用次数（应 0）===
deliver calls = 0
=== [2] pm_inbox 落盘 ===
[DS-QA-342.md] 654B
task_id: DS-QA-342 / stage: test-review / role: pm
event: manual_sign_required / reason: pm_sign_not_automatable
=== [3] wakeup.jsonl 事件 ===
{"event":"manual_sign_required","reason":"pm_sign_not_automatable","role":"pm","stage":"test-review", ...}
=== [4] escalations.jsonl（应无）===
(不存在 = 未升级，正确)
```

**与生产实据对拍**：`orchestrator/v1/state/pm_inbox/DS-QA-342.md`（12:20 真实落盘，654B）与本沙箱产物**同尺寸同字段** → 既有 M1 实现与本单保留的实现行为一致，未回滚、未重写。

---

## 四、改动清单（4 文件，均在 `orchestrator/v1/` 内）

| 文件 | 改动 | 说明 |
|---|---|---|
| `orchestrator/v1/wakeup.py` | +101/−2 | M1 实现（常量 + `pm_manual_sign_request` + `run()` 短路 + `_v1_write` 写入口收敛） |
| `orchestrator/v1/tests/test_dev359_fixes.py` | 新增（10,491B） | M1 定向回归 6 用例（E1 四例 + 幂等 + D3 对照） |
| `orchestrator/v1/tests/test_wakeup.py` | 2 处断言改写 | 旧断言「pm+pm-review 会 spawn / 会升级」→ 新契约（零 spawn / 走人工签）；`needs_attention` 升级路径改在非 pm 阶段验证 |
| `orchestrator/v1/tests/test_done_stage_352.py` | 1 处断言改写 | A5 三段独立性：pm-review 段由「spawn + delivered」改为「零 spawn + manual_sign_required」 |

> **为何要改两个旧测试文件**：`test_wakeup.py` / `test_done_stage_352.py` 里有 3 处断言**直接断言 pm+pm-review 会 spawn/delivered/升级**——这正是 M1/F-5 要消除的行为（实证：DS-QA-340 于 08:00 被自动起的 PM 会话代签结案评审并 commit `6f59ac5`；DS-QA-341 于 09:40 空转 45min 被 kill）。保留旧断言则 E7「回归全绿」不可能成立；改成新契约后 481 全绿。**这是规格变更的必然连带，不是放宽测试**（断言强度未降：新增了对 `manual_sign_required` 字段 role/stage 与「无 delivered/无 escalate」的正向断言）。

**附注：基线更正（`126e9bc` → `14b2350`）**

派单 §四 指定基线 `126e9bc`，但该基线**已过时**：

- `git diff --stat 126e9bc HEAD -- orchestrator/v1/wakeup.py` = `35 insertions(+), 2 deletions(-)`，来自 `e633b9f`（DS-DEV-357 R7 的 D3 修复 `_epoch_or_iso_threshold`，已入仓）。
- 实测：在 `126e9bc` 上 `git apply` 本 patch 后，`wakeup.py` 里 `_epoch_or_iso_threshold` 出现 **0 次**（工作区/HEAD 为 **3 次**）→ 即按旧基线出 patch 会**静默回滚一个已结案交付的修复**。
- 故本 patch 改以 **HEAD `14b2350`** 为基线（`git diff HEAD -- <4 文件>`）。验证：`/tmp/base359`（detached `14b2350`）`git apply --check` rc=0 → `git apply` rc=0 → 4 文件解出物 MD5 与工作区**逐字节一致** → 在该 worktree 跑全量 `481 passed`。
- 交付件/回执/台账均已按此更正口径登记，请 PM 复核时知悉（非无令扩围：patch 内容仍是 M1 的 4 文件，不含任何其它域）。

---

## 五、回归与验收汇总

| 项 | 命令 | 结果 |
|---|---|---|
| E1 M1 四例 | `pytest tests/test_dev359_fixes.py -v` | 6 passed |
| E7 回归 | `pytest tests/ -q`（`orchestrator/v1`） | **481 passed, 89 subtests passed**（0 failed） |
| E7 指定 | `pytest tests/test_dev357_fixes.py -q` | 16 passed（在 481 内） |
| R3 不变式 | `grep -c "safeio.v1_write(" wakeup.py` | 1（唯一写入口） |

> 基线对照：M1 落地前该套件为 `477 passed / 3 failed`（3 处旧断言）；本次修复后 `481 passed / 0 failed`。

---

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `git diff HEAD --stat -- orchestrator/v1/wakeup.py` | +101/−2（M1 实现） | orchestrator/v1/wakeup.py | 2026-12-24 16:09:27 | 56241 | 5f36c60a5dcd0897516c3bad114a7b39 |
| E2 | `pytest tests/test_dev359_fixes.py -v` | 6 passed（E1 四例 + 幂等 + D3） | data/dev359/pytest_dev359.txt | 2026-12-24 16:17:46 | 976 | 96d1022eec57b678ca9b8541d76e796f |
| E3 | `pytest tests/ -q` | 481 passed, 89 subtests passed | data/dev359/pytest_full_v1.txt | 2026-12-24 16:19:07 | 602 | 2867e5d875563caa21199e400f347b65 |
| E4 | 直调 `wakeup.run()` 沙箱复现 | 投递 0 次 / pm_inbox 654B / manual_sign_required / 无 escalate | data/dev359/m1_runtime_proof.txt | 2026-12-24 16:19:16 | 1153 | 478d801b77becff72e93f5151adf5934 |
| E5 | `git diff HEAD --stat`（4 文件）+ `git apply --check`（基线 `14b2350`，rc=0） | 4 文件改动（wakeup + 3 测试）；解出物 MD5 与工作区逐字节一致 | 虚拟团队/流转/patch-DS-DEV-359-M1-F5-PM签字段零spawn-开发.patch | 2026-12-24 16:24:04 | 24458 | a13ed5eb83f6eeb6bc7e77aac1b66fae |

---

## 附：本单不做的事

- 不改 `scripts/`（属 #704）。
- 不改 `v1bridge`/`orchestrator`/`state_map`/`safeio`。
- 不判 gate、不写复核报告、不改索引/台账既有结论。
- 不提交、不 push（按 PM 流程由 PM 取 patch 入主仓）。