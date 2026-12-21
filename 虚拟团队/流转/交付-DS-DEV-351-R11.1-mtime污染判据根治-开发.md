# 交付：DS-DEV-351 · R11.1 mtime 污染型表观倒挂判据根治 · 开发

> **产出会话**：开发（本会话）　**线别**：系统线　**索引**：#678（DS-DEV-351，已派发）
> **派单文件**：`虚拟团队/流转/派单-DS-DEV-351-R11.1-mtime污染判据根治-开发.md`（台账 PM-1502）
> **基线 commit**：`2db9167`（patch 生成时 HEAD；派单时 56bb000 之后 PM-1499/1500/1501/1502/1504 均已推进，均未触本单两文件）
> **R11**：必派，预取 **DS-QA-331**（dev 不代判、不代签、不写复核报告）
> **台账回合**：DEV-100（顺延 DEV-099）
> **上游**：PM-1502（用户「读文档内容，评估并派发任务单」→ 转开发单；前单 DS-DEV-350 已由 PM-1500 撤销）

---

## §零 影响面声明（05 §十.1）

| 项 | 内容 |
|---|---|
| 修改 | `orchestrator/v1/three_read.py`（+151/−5）：R11.1 分支追加污染识别 + 证据采集辅助函数 + 文件头 docstring |
| 新增 | `orchestrator/v1/tests/test_r11_mtime_pollution_DS-DEV-351.py`（232 行 / 8 例，临时 git 仓 fixture） |
| 未动 | `justified_exceptions.json` 及其 `_依据`（名单一字未动、DS-QA-297 未登记）、`load_exceptions()`、`read_ledger`/`read_index`/`r11_exempt`/`_is_genuine_rollback`、索引/台账既有回合/流水/`state_map.py`；**未 touch / 未改任何 mtime、未手删 hold** |
| 语义 | `epoch`/`mtime` 原字段语义不动；新增键仅为 `snapshot.artifacts.reports[*].mtime_pollution`（附加键，board/wakeup/supervise 消费者由全量 pytest 396 项覆盖验证） |

---

## §一 三必答之一：改了什么

### 1. 证据采集 `_mtime_pollution(report_path, order_path)`

只对 `order_timing == "inverted"` 的报告采证（正常序零额外 git 开销），结果写进 `snapshot.artifacts` 附加键。判据全部来自 git 本地事实 + 数值比较（无网络、无语义推理）：

| 判据 | 采集方式 |
|---|---|
| 报告已入库 + 首次入库 epoch | `git log --diff-filter=A --format='%H %ct' -1 -- <report>` |
| 报告内容自入库未变（sha256 匹配） | 工作区文件 sha256 vs `git show <首入库commit>:<report>` blob sha256 |
| 复核单 mtime 写入时未跟踪 | `mtime < 复核单首次入库 epoch`（无入库记录亦成立）——mtime 早于首次提交，即该时刻不可能来自提交 |
| mtime 落在 reset 邻域 | `git reflog --date=unix` 取全部 `reset: moving to` 时刻，存在 `0 <= mtime - reset <= 300s`（取最近一条） |

三条同时成立 → `polluted=True`；任一证据缺失/命令失败/超时/解析异常/sha 不匹配/无 reset 吻合 → `polluted=False + error`，一律回退原判据（从严，不抛未捕获异常）。

### 2. `check()` 的 R11.1 分支改为三向（原两向逐字保留）

```
polluted=True          → warnings（「元数据污染 / 非真实倒挂 / 报 PM 追核」），不进 reasons
elif QA 在 exceptions  → warnings（原「既判豁免（名单内）」文案逐字保留）
else                   → reasons（原「时序倒挂未在豁免名单 … 停单 hold」文案逐字保留）
```

### 3. 范围声明（覆盖 / 未覆盖）

- **覆盖**：倒挂报告的污染识别、三向判定、证据缺失回退、快照附加键、docstring。
- **未覆盖**：`justified_exceptions.json` 内容（禁改）；`git reset --hard` 之外的污染机制（如文件系统级还原/复制无 reflog 痕迹，按 A3 从严回退 hold）；跨仓库/子模块场景（同一 `git rev-parse --show-toplevel` 内才采证）。

---

## §二 三必答之二：怎么验的

### §三-A 正向门槛

| # | 判据 | 实测 | 结论 |
|---|---|---|---|
| A1 | 污染识别：报告已入库+sha 匹配+复核单 mtime 早于首次入库+mtime≈reset → 警告不 hold | **真实对象** `DS-DEV-318`（DS-QA-297 案）：`ok=True`、`reasons=[]`、warning=`R11.1 元数据污染（非真实倒挂）…（落在 reflog reset 时刻 1797743742 的 2s 邻域；报告首次入库 1797201986 且 sha256 与入库 blob 一致）→ 警告不 hold，报 PM 追核`；单测 E1 同形态通过 | ✅ |
| A2 | 真倒挂不削弱：无 reset 吻合 / 报告未入库 / sha 不匹配 / 复核单 mtime 不早于首次入库 → 原判据 hold | 单测 E2a（reset 前 600s，无吻合）→ `ok=False` + 原 hold 文案；E2b（报告未入库）→ hold；E4b（sha 不匹配）→ hold；E4c（复核单 mtime 晚于首次入库）→ hold | ✅ |
| A3 | 证据缺失从严回退：git 失败/超时/解析异常/reflog 空 → 原判据，不抛异常 | E4a（目录非 git 仓）→ `polluted=False`、`error=报告不在 git 仓库内`、`ok=False`；所有 git 调用 `timeout=10s` + `except Exception` 兜底 | ✅ |
| A4 | 确定性：仅 git 本地命令 + 数值比较，无网络/无语义推理 | 代码仅 `subprocess git`（rev-parse/log/show/reflog）+ `hashlib` + 整数比较；无任何模型/启发式分支 | ✅ |
| A5 | 零回归：`env -i` 全量 pytest | **396 passed / 89 subtests / rc=0**（基线 388 + 本单新增 8；见 §三.2 说明） | ✅ |
| A6 | 实机收敛：真实对象 ok=true + warning；活动 hold 下一轮 advance 自动 resolve；alarm 停刷 | `three_read.py` 写入 **10:35:44Z**；DS-DEV-318 的 hold 序列 10:20/10:25/10:30/10:35 → **10:40:27Z hold_resolved**（修复后首个 tick）；10:45 tick 无新 hold；`alarm.jsonl` 最后一条 **10:35:25Z**，10:40/10:45 两 tick 无新增 → 停刷（≥2 tick） | ✅ |

### §三-B 反例门槛（单测 E1–E5 全过，E6=全量）

```
$ env -i PATH=/usr/bin:/bin HOME=$HOME PYTHONPATH=orchestrator/v1 \
  .venv/bin/python -m pytest "orchestrator/v1/tests/test_r11_mtime_pollution_DS-DEV-351.py" -v
TestE1PollutionDetected::test_e1_report_in_git_order_untracked_reset_neighbour PASSED
TestE2TrueInversionHeld::test_e2a_no_reset_neighbour_still_inverted PASSED
TestE2TrueInversionHeld::test_e2b_report_not_in_git_still_inverted PASSED
TestE3ExceptionsUnchanged::test_e3_in_exception_list_warns_not_holds PASSED
TestE4EvidenceMissingFallsBack::test_e4a_not_a_git_repo PASSED
TestE4EvidenceMissingFallsBack::test_e4b_sha_mismatch PASSED
TestE4EvidenceMissingFallsBack::test_e4c_order_tracked_before_mtime_still_held PASSED
TestE5NormalOrder::test_e5_report_later_than_order PASSED
============================== 8 passed in 1.23s ===============================
```

- **E1 → ok=true + 污染 warning**（`report_sha_matches_git=True`、`order_at_mtime_untracked=True`、`reset_match.delta_seconds=2`）
- **E2 → 仍 inverted → 名单外 hold**（E2a/E2b 两条，P1 未削弱；§四「E2 被误放行立即停手」未触发）
- **E3 → 名单内仍 warning 不 hold**（`load_exceptions` 口径未改）
- **E4 → 回退 hold**（非 git 仓 / sha 不匹配 / 复核单已入库三条）
- **E5 → 正常序 ok=true，无新增 warning，且不采证**（`mtime_pollution` 键不出现）
- **E6 → 396 passed / 89 subtests / rc=0**（`data/dsdev351/e6_full_pytest.txt`）

### 其他核验

- **patch 双向**：`git apply --check --cached`（index=HEAD，staged 0 文件）rc=0；工作区反向 `git apply -R --check` rc=0。
- 取证 `data/dsdev351/`：`a6_convergence.txt`(2703B)、`a6_real_check.txt`(994B)、`e1_e5_tests.txt`(1557B)、`e6_full_pytest.txt`(531B)，均非零。
- 未改 `.gitignore`/`justified_exceptions.json`/索引/台账既有回合/流水；`git diff --cached` = 0 文件。

---

## §三 三必答之三：没做到 / 需 PM 裁决

1. **派单 A1「复核单未跟踪（`order_tracked == false`）」与现状不符（如实登记）**：派单 §一.2 写「复核单现 mtime 晚于它（未跟踪，12-20 窗口被刷新）」，但实查 `git ls-files` 该复核单**已跟踪**——由 PM-1498 的 `226c5dd`（**2026-12-21 14:15:30**）全量入库；该入库晚于其被污染的 mtime（**2026-12-20 13:15:44**）。因此「当前跟踪态」已不能作为判据，我改用**确定性等价判据**：`复核单 mtime < 其首次入库 epoch` —— 该 mtime 早于首次提交，即写入该 mtime 的时刻它**不可能来自提交**（当时必未跟踪），语义与派单意图一致且仍可机械判定。真实对象实测该值 = `1797743744 < 1797833730`（成立），delta 到 reflog reset `1797743742` = **2s**。**判据强度未削弱**（E2/E4c 证明已入库且 mtime 不早于入库的复核单仍 hold）。此条请 PM 在 §二/§三-A 口径中确认或更正。
2. **A5 基线数**：派单写「388 passed / 89 subtests」，本单新增 8 例后全量实测 **396 passed / 89 subtests / rc=0**；388 为不含本单新例的基线，无回归。
3. **证据采集范围**：只对 `order_timing == "inverted"` 的报告跑 git 采证（正常序零额外开销）；若未来出现大量倒挂（异常态），每例多 4 条本地 git 命令，单条 10s 超时上限、失败即回退，不影响 advance 中断安全性。
4. **未覆盖（如实声明）**：无 reflog 痕迹的污染机制（文件系统级还原/复制/手工重写）仍按 A3 从严 hold；`justified_exceptions.json` 保持 DS-QA-297 未登记（派单禁止登记，未动）。
5. **校验方式说明**：本会话沙箱/工作区在仓库外写入受限，patch 正向校验采用 `git apply --check --cached`（index 与 HEAD 一致、staged 恒 0），反向校验在工作区 `-R --check`，双向均 rc=0。
6. **无其他偏离**：未 `git add`/`commit`；未改索引状态；未判 gate；未写/代签复核报告（DS-QA-331 独立承担）。

---

## §四 开发模板三必答

- **数据口径声明**：不涉及（未动数据清洗/填充/复权，未写库）。
- **指标来源声明**：不涉及（未动指标计算，未触 `indicators/`）。
- **未成交/未执行记录**：不涉及（非回测/信号链路）。

---

## §五 终稿实测 MD5 与交付清单

| 文件 | MD5 / 说明 |
|---|---|
| `orchestrator/v1/three_read.py` | `23b1e3b5a1f07ea005c82344331d0a72`（+151/−5） |
| `orchestrator/v1/tests/test_r11_mtime_pollution_DS-DEV-351.py` | `76ad9de13e71d09ae3dd88331469fa3a`（232 行 / 8 例） |
| `patch-DS-DEV-351-R11.1-mtime污染判据根治-开发.patch` | `470b19c4d299b1c3c0e790082e8c84b8`（434 行） |
| 交付件（本件） | `虚拟团队/流转/交付-DS-DEV-351-R11.1-mtime污染判据根治-开发.md` |
| DONE | `orchestrator/v1/sessions/dev/DONE_DS-DEV-351.md` |
| 证据 | `data/dsdev351/{a6_convergence,a6_real_check,e1_e5_tests,e6_full_pytest}.txt` |

**承诺**：未 `git add`/`commit`；未改索引状态/行号；未判 gate；未代签 R11。代码入库待粗评成立 + DS-QA-331 PASS 后由 PM 执行。

---

*开发（本会话） · 2026-12-21 · DEV-100 · DS-DEV-351 交付 · 转 PM 受理 + DS-QA-331 独立复核（R11）*