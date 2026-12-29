# 复核报告：DS-QA-364 · R11 独立复核 DS-DEV-726 SYS-10 派单冲突标注 · 测试质量（第 4 次）

> 结论：**PASS_WITH_CAVEAT**（C1–C9 全部 PASS；caveat 均为派单元数据与入库顺序风险，非交付件缺陷，见 §10）
> 被复核单：DS-DEV-726（#741）· 交付件 `DS-DEV-726.3`｜施工 commit `e0e3594`
> 复核基线：`master@971ce98e` + `patch-DS-DEV-726-sys10.patch`（20,026 B / `c82c43a1633c6288cc08c8feaf3c4f41`）
> 复核人：测试质量（R11 独立复核，只读）｜日期 2026-12-29
> 证据：`_queue/outbox/DS-QA-364.4/logs/E*.log`（全部独立重跑，不采信开发/PM 自述；PM 实算值仅作对照）

## 0. 结论

| 判据 | 结论 | 一句话依据 |
|---|---|---|
| C1 四件齐 + 指纹 | **PASS** | patch 对 971ce98e `apply --check`/`apply` 均 rc=0；四件 size+MD5 与 §十三 4/4 逐行一致 |
| C2 新单缺块 fail-closed | **PASS** | 沙箱新派单缺块 → rc=1 且【SYS-10】段禁止派单；补合法块 → rc=0 |
| C3 格式非法可读报错 | **PASS** | 5 类非法样本全部 rc=2 且给出可读原因；合法对照 rc=0 |
| C4 六类判定 | **PASS** | 写写/写读/读写/读读/同源/路径重叠/parallel_ok=false/空标注 8 组全符合预期 |
| C5 存量豁免 + scan 不误报 | **PASS** | 已提交历史单 EXEMPT rc=0；未提交缺块 rc=2；scan 877 件 0 非法 rc=0 |
| C6 真实回放 150/151/152 | **PASS** | 150∥151 rc=0；150/152、151/152 均 rc=1（标注按规格 §四 重建，见 §6 说明） |
| C7 G-4 段未回退 | **PASS** | G-4 段计数 3=基线 3；主仓 `verify-dispatch DS-DEV-722` 9/9 PASS rc=0 |
| C8 全量回归 + bash -n | **PASS** | bash -n rc=0；inline 口径基线 3F/700P/3S、打补丁 3F/709P/3S，失败集完全相同，净增 9 passed |
| C9 零越权 | **PASS** | patch 仅 4 件（conflict_check/pre_dispatch_check/dispatch_template/test_sys10），无 `data/`、`src/` 写入 |

**综合：交付件按 §十三 口径通过 R11。** 4 条 caveat（§10）均为派单侧记录/协作问题，建议 PM 在受理与入库时一并处置，不要求开发返工。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `git apply --check …; git apply …; md5sum/stat 四件` | apply rc=0；四件 MD5 ff9e986d/68404b0d/a19b7aca/163e20a1，与 §十三 4/4 一致 | `_queue/outbox/DS-QA-364.4/logs/E1-C1-fingerprint.log` | 1798536188 | 1046 | e5cf0b5074e97a88b0b8b4ce328b6350 |
| E2 | `bash scripts/pre_dispatch_check.sh DS-TEST-999`（交互确认输入 y，沙箱临时 worktree） | 缺块 rc=1「SYS-10 派单缺 conflict 块或格式非法，禁止派单」；合法块 rc=0 | `_queue/outbox/DS-QA-364.4/logs/E2-C2-fail-closed.log` | 1798536207 | 7637 | b7ef3402db5ae5d60bbb4528adb95eb3 |
| E3 | `conflict_check.py check <5 非法样本+1 合法>` | 缺块/坏 YAML/顶层类型/列表类型/parallel_ok 类型 5 类全 rc=2 可读报错；合法 rc=0 | `_queue/outbox/DS-QA-364.4/logs/E3-C3-bad-samples.log` | 1798536220 | 1079 | aecce4b0330fbe713c7db873b26baa4f |
| E4 | `conflict_check.py pair <A> <B>` ×8 | 写写/写读/读写 → rc=1；读读/空标注 → rc=0；同源/路径重叠/parallel_ok=false → rc=1 | `_queue/outbox/DS-QA-364.4/logs/E4-C4-six-categories.log` | 1798536227 | 1378 | c19da7b3aea3ee54bb912c1c5af0392f |
| E5 | `conflict_check.py exempt` / `scan 虚拟团队/流转` | 已提交历史单 EXEMPT rc=0；未提交缺块 FAIL rc=2；scan 877 件（合法 7/非法 0/豁免 870）rc=0 | `_queue/outbox/DS-QA-364.4/logs/E5-C5-exempt-scan.log` | 1798536235 | 901 | a43f97ba902013a11942c594b018430f |
| E6 | `conflict_check.py pair` 150/151/152 | 150∥151 rc=0；150/152 rc=1（B 写 stock_st_history）；151/152 rc=1（B 写 stock_tradability） | `_queue/outbox/DS-QA-364.4/logs/E6-C6-replay.log` | 1798536249 | 804 | af7c0addfdcfb8149bba9ced0a93cc84 |
| E7 | `fingerprint_check.py verify-dispatch --tid DS-DEV-722`；G-4 段计数 | 主仓 9/9 PASS rc=0；worktree 9/9 MISSING（未跟踪 outbox 不在 worktree，环境性）；G-4 计数 3=基线 3 | `_queue/outbox/DS-QA-364.4/logs/E7-C7-g4.log` | 1798536253 | 2582 | 7571b8592f10ef8582176cc6f1d2a99f |
| E8 | `bash -n scripts/pre_dispatch_check.sh` + pytest（inline，打补丁） | bash_n rc=0；3 failed / 709 passed / 3 skipped，失败集与基线逐条相同 | `_queue/outbox/DS-QA-364.4/logs/E8b-C8-regression-patched-inline.log` | 1798536854 | 1158 | 04cd8c8d4e0598411d45c1b2ee9e3c13 |
| E8b | pytest（inline，基线 971ce98e 未打补丁） | 3 failed / 700 passed / 3 skipped（同 3 项 G-4 环境性） | `_queue/outbox/DS-QA-364.4/logs/E8c-C8-regression-baseline-inline.log` | 1798536962 | 956 | 321aa832c3f73c42df3a86f6f861ff2a |
| E8c | pytest（host 口径，基线 971ce98e） | 10 failed / 693 passed / 3 skipped（3 G-4 + 7 zcode host） | `_queue/outbox/DS-QA-364.4/logs/E8-C8-regression-baseline.log` | 1798536473 | 3816 | 5b0683f7fbe0e56652e6b296d8520174 |
| E8d | pytest（host 口径，打补丁） | 10 failed / 702 passed / 3 skipped，失败集与基线 diff 为空 | `_queue/outbox/DS-QA-364.4/logs/E8-C8-regression-patched.log` | 1798536699 | 2831 | 6b663753e814332bb848aa7832d995bc |
| E9 | `git show e0e3594 --stat` + patch `diff --git` 清单 | patch 仅 4 件，无 `data/`/`src/`；e0e3594 为 13 件混合 PM 提交（见 O-2） | `_queue/outbox/DS-QA-364.4/logs/E9-C9-overreach.log` | 1798536705 | 2434 | 15079bd99605a670fbaa92eb2931fa61 |

## 1. C1 四件齐 + 指纹（PASS）

- 复核环境：`git worktree add --detach <tmp> 971ce98e`（干净基线，不触碰主仓工作区）。
- `patch-DS-DEV-726-sys10.patch` 20,026 B / MD5 `c82c43a1633c6288cc08c8feaf3c4f41`，与派单声明一致。
- `git apply --check` rc=0；`git apply` rc=0；`git status --porcelain` 仅 4 件改动。

| 件 | size(B) | MD5（实算） | §十三 声明 | 一致 |
|---|---|---|---|---|
| `scripts/conflict_check.py` | 14680 | `ff9e986d9ba8b7de41db805b70ddd145` | 14680 / ff9e986d… | ✅ |
| `scripts/pre_dispatch_check.sh` | 7021 | `68404b0d4f6e4ac9c5b4445c3673fb18` | 7021 / 68404b0d… | ✅ |
| `scripts/dispatch_template.md` | 15290 | `a19b7aca3224645a85b6359a891df64c` | 15290 / a19b7aca… | ✅ |
| `orchestrator/v1/tests/test_sys10_conflict.py` | 16114 | `163e20a18c1d5c2523be5595d544f180` | 16114 / 163e20a1… | ✅ |

> 口径说明：§一 是「取件（基线）」指纹，§十三 才是「交付（打 patch 后）」指纹；按 §十三 明令「不得把基线版当交付版判」，本项以 §十三 为准。§一 的 `dispatch_template.md` 行（16059 B / 477907fa…）是主仓**工作区脏值**（DS-DEV-728 在改，见 §10/O-1），与 HEAD 基线 14651 B / afe3cb4c… 不同，不参与 C1 判定。

## 2. C2 新单缺块 fail-closed（PASS）

- 沙箱：临时 worktree 索引追加 `DS-TEST-999` 行（仅临时副本，跑完 `git checkout` 还原，未污染主仓）。
- 场景 A（新派单无 `conflict:` 块）：`pre_dispatch_check.sh DS-TEST-999` → **rc=1**，【SYS-10】段输出「❌ SYS-10 派单缺 conflict 块或格式非法，禁止派单（按 dispatch_template §十三 补写后重试）」。
- 场景 B（同单补合法 `conflict:` 块）：**rc=0**，正常走完人工确认。
- 结论：新单缺块 fail-closed 成立，票不得发出；合法块不误拦。

## 3. C3 格式非法可读报错（PASS）

5 类非法样本经 `conflict_check.py check` 全部 rc=2，且报错可读：

| 样本 | 报错要点 |
|---|---|
| 缺块 | `FAIL：派单缺少机读 conflict 块` |
| 坏 YAML（未闭合 `[`） | `FAIL：YAML 解析失败：… expected ',' or ']'` |
| 顶层类型错（`conflict: 5`） | `FAIL：conflict 块必须是映射` |
| 列表类型错（`writes_tables: "…"`） | `FAIL：writes_tables 必须是列表` |
| `parallel_ok: "abc"` | `FAIL：parallel_ok 必须是 true/false` |
| 合法对照 | `PASS：conflict 块存在且格式合法`，rc=0 |

## 4. C4 六类判定（PASS）

8 组独立构造（覆盖规格 §四 要求的六类 + 两条对称/空标注）：

| 组 | 场景 | 实测 | 期望 |
|---|---|---|---|
| ① | 写-写同表 | rc=1 CONFLICT | ✅ |
| ② | 写-读同表（A 写 B 读） | rc=1 CONFLICT | ✅ |
| ③ | 读-写同表（A 读 B 写） | rc=1 CONFLICT | ✅ |
| ④ | 读-读同表 | rc=0 OK | ✅ |
| ⑤ | 同源外部源 | rc=1 CONFLICT | ✅ |
| ⑥ | 工作区前缀重叠（`scripts/slde145` vs `scripts`） | rc=1 CONFLICT | ✅ |
| ⑦ | `parallel_ok: false` | rc=1 CONFLICT | ✅ |
| ⑧ | 空标注（双只读） | rc=0 OK | ✅ |

> 观察 O-4（非缺陷）：写-写会同时给出「A 写…」「B 写…」两条原因，信息冗余但不影响判定。

## 5. C5 存量单豁免 + scan 不误报（PASS）

- 已提交历史派单（worktree 内 971ce98e 已跟踪、无 conflict 块）：`exempt` → `EXEMPT：…存量依据=git HEAD 已提交`，rc=0。
- 未提交新单（无块、无历史依据）：`exempt` → `FAIL：无 conflict 块且无存量依据（身份不明，新单缺块 fail-closed）`，rc=2。
- `scan 虚拟团队/流转`（主仓真实 877 件）：合法 7 / 非法 0 / 存量豁免 870，rc=0，**零误报**。
- `scan` 临时 worktree（873 件）：合法 4 / 非法 0 / 豁免 869，rc=0。

## 6. C6 真实回放 150/151/152（PASS）

三份派单件（SL-DE-150/151/152）本身**无** `conflict:` 块（SYS-10 之前的历史单），因此「真实回放」只能按顾问规格 §四 L98 的语义标注构造：152 写 `stock_st_history`/`stock_tradability`，150/151 只读对应表。

| 对 | 实测 | 规格期望 |
|---|---|---|
| 150 vs 151 | rc=0 OK（可并行） | ✅ |
| 150 vs 152 | rc=1（B 写 stock_st_history，A 读同表） | ✅ |
| 151 vs 152 | rc=1（B 写 stock_tradability，A 读同表） | ✅ |

> 观察 O-5：回放为「标注级」而非「文件级」——历史单无块，无法直接读文件得到标注；判定函数本身已按规格口径工作。建议后续给在飞单补块时以本回放为回归基线。

## 7. C7 G-4 段未回退（PASS）

- `git show 62afb4e:scripts/pre_dispatch_check.sh | grep -c G-4` = 3；打补丁后 = 3，段未回退。
- 主仓 `fingerprint_check.py verify-dispatch --tid DS-DEV-722` → `PASS：9 行全部一致`，rc=0。
- 临时 worktree 内同命令报 9/9 MISSING，原因是 `_queue/outbox/` 未跟踪、不在 worktree 中——环境性，非本单引入。

## 8. C8 全量回归 + bash -n（PASS，含 CAVEAT 1 独立复算）

- `bash -n scripts/pre_dispatch_check.sh` rc=0。
- 为复现 PM-1715 口径，显式 `FT_ZCODE_MODE=inline`（本机 shell 默认 `host`，会以「无常驻宿主」方式令 7 个 zcode 用例失败——与记忆中的环境性失败一致）：

| 口径 | 基线 971ce98e | 打补丁 | 差 |
|---|---|---|---|
| inline（复现 PM） | 3 failed / 700 passed / 3 skipped | 3 failed / **709** passed / 3 skipped | **+9 passed**，失败集逐条相同 |
| host（本机默认，对照） | 10 failed / 693 passed / 3 skipped | 10 failed / 702 passed / 3 skipped | 失败集 diff 为空，+9 passed |

- 两侧 3 项失败均为 `test_g4_fingerprint_check.py` 的 `test_dump_existing_tid` / `test_verify_pass` / `test_verify_size_mismatch`，属 worktree 无 outbox 的环境性失败（主仓同命令 PASS，见 §7），基线同样失败，**非本单引入**。
- **CAVEAT 1 结论**：PM-1715 的「基线 3F/700P、打补丁 3F/709P」**独立复算一致**（inline 口径）；本机 host 口径的 10F 只是同一环境性失败集合多出 7 个 zcode 用例，不影响判定。
- 新增 9 项 SYS-10 用例（`test_sys10_conflict.py` 33 项全过）为净增，未引入新失败。

## 9. C9 零越权（PASS）

- patch `diff --git` 仅 4 件：`orchestrator/v1/tests/test_sys10_conflict.py`、`scripts/conflict_check.py`、`scripts/dispatch_template.md`、`scripts/pre_dispatch_check.sh`；无 `data/`、`src/` 写入，无写库动作。
- 主仓四件工作区状态：仅 `scripts/dispatch_template.md` 有未提交改动，来源为 **DS-DEV-728**（见 §10/O-1），与本单 patch 无关。

## 10. Caveats / 观察项（均不要求开发返工）

- **O-1（§十三 与工作区现状不符，需 PM 知悉）**：DS-DEV-728 已在主仓工作区修改 `scripts/dispatch_template.md`（16059 B / `477907fa…`，28+/5-，区域为 §二-B 与 §五），而 §十三 写「截至 PM-1716 未改，基线 afe3cb4c」。该文件 mtime 16:56:05 早于本派单 16:58。本单 patch 的 §十三 hunk 位于 `@@ -254`，与 728 的改动区域不重叠，patch 仍可 apply；但若 728 先入库，同文件双改需 PM 协调入库顺序，避免 §十三 与 728 新章节冲突。
- **O-2（派单 §一 施工 commit 描述不准）**：`git show e0e3594 --stat` 为 13 件混合提交（含 SYS-9 `model_health.py`/`test_sys9`/queue_monitor 接线等），并非「4 件施工 + 文档」。本单权威施工件是 patch 的 4 件；建议 PM 修正 §一 表述或在受理时注明 e0e3594 为混合提交。
- **O-3（fail-closed 仅覆盖「文件已存在」）**：`pre_dispatch_check.sh` 的 SYS-10 段在找不到 `派单-<单号>-*.md` 时走 SKIP（并提示「生成后须复跑本段」）。这是脚本注释里写明的设计，但若 PM 在「先跑检查、后写文件」的顺序下操作，首次派单不会被本段拦截。建议在 dispatch_template §十三 流程里把「写完派单件后复跑 pre_dispatch_check」写成硬步骤。
- **O-4（§一 指纹行混合口径）**：§一 前三行为 HEAD 基线值、第四行 `dispatch_template.md` 为主仓脏值；§十三 已覆盖，但同一表内两种口径易误读，建议后续派单统一为「基线 + 交付」两列。

## 三必答

- **数据口径声明**：本轮为 SYS-10 派单冲突标注的代码/脚本行为复核，不涉及行情、复权、因子或交易数据口径；所有实测对象为 `scripts/conflict_check.py`、`scripts/pre_dispatch_check.sh`、`scripts/dispatch_template.md` 与单测，未读写任何生产库。
- **指标来源声明**：全部指标来自本轮独立实跑（`git apply`/`md5sum`/`stat`/脚本 rc/pytest 输出），基线为 `971ce98e`，补丁为 `patch-DS-DEV-726-sys10.patch`（`c82c43a1…`）；PM 声明值仅用于对照，未作为判定依据。
- **未成交·未执行记录声明**：本轮为只读复核，未下任何委托、未触发任何交易、未写任何数据库；未执行生产库写入、未修改主仓受控文件、未触碰 `data/`（128G 数据与证据）。
