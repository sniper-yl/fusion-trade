# 复核报告 · DS-QA-324 · DS-DEV-346 m6_e2e_drill explode--keep rc=1 历史 flaky 修复 · R11 独立复核

**产出会话**：测试/质量（独立会话；不判 gate / 不改索引·台账·流水·派单·粗评 / 不代签）
**复核对象**：DS-DEV-346（索引 #673）——`orchestrator/v1/drill/m6_e2e_drill.py` 工作区版（+47/−7，3 hunks）+ `orchestrator/v1/tests/test_m6_346.py`（新增 4 例/21 subtests，untracked）
**复核单**：`虚拟团队/流转/派单-DS-QA-324-独立复核-DS-DEV-346-m6-flaky修复-测试质量.md`（mtime 2026-12-20 18:05）
**报告 mtime**：2026-12-20（晚于复核单，满足 R11.1）
**取证目录**：`data/dsqa324/`（探针/抓包/全量轮次留痕，结案同批删）

## 独立性声明

本报告全部数字与结论由复核方独立重跑得到：`env -i` 净环境全量 pytest 多轮、并发双进程全量、`--repeat 1/2/3` 三口径、test_m6_346 4 例逐例 + 断言强度直读、patch 反向/正向 `--check` + MD5、diff hunk 边界、**以及为定性残存 flaky 自行构造的 cron 竞态探针与 25 次进程内重放抓捕**。不采信 PM/dev 自述。

## 一、Evidence Matrix（命令 + 实测，非自述）

| # | 判据 | 命令 | 实测 | 派单声称 | 判定 |
|---|---|---|---|---|---|
| 1 | env -i 全量 ≥2 轮 | `env -i PATH=/usr/bin:/bin HOME=$HOME PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q` | 5 轮：4×`365 passed/35 subtests rc=0`，1×`364+1 failed`（第 2 轮，`test_diagnostic_missing_fields_tolerated`）；补强 3 轮全绿（365/35×3） | 365/35，5 轮全绿 | **PASS_WITH_CAVEAT·D-1** |
| 2 | 并发 2 进程全量（决定性） | 两进程同时 `pytest orchestrator/v1/tests -q` | **A/B 双 365 passed/35 subtests，双 rc=0** | 双 rc=0/365 | **PASS（核心判据达成）** |
| 3 | repeat 口径（PM 修正） | `m6_e2e_drill.py --mode explode --keep --repeat {1,2,3}` | repeat=3 → **rc=0，13/13 门全 PASS**；repeat=1/2 → **rc=1，唯一 FAIL=E8**（12/13 门） | 同左（修正口径） | **PASS** |
| 4 | 新测试有效性（防放宽） | `pytest test_m6_346.py -v` + 断言直读 | 4 例全过（21 subtests）；T1 白名单 14 路径全 `assertTrue`；**T2 真泄漏 5 路径全 `assertFalse`**；T3 沙箱双向（活写入放行+泄漏必拒）；T4 repeat<3 逐 n 必 FAIL | 4 例/防放宽 | **PASS** |
| 5 | patch==工作区 + MD5 | `git apply --reverse --check` + worktree 1975d81 正向 + `md5sum` | 反向 rc=0；正向 rc=0；MD5 `7ed99246bec6a9c05e7092159b61aa5c` 与派单**逐字吻合** | rc=0/MD5 吻合 | **PASS** |
| 6 | 范围边界 | `git diff HEAD` 3 hunks 清单 | hunk1=:277 起 `_external_hb` 新增；hunk2/3=:621/:636 E4 对拍逻辑引用白名单；**13 门判定逻辑/eval rc 聚合/E8 门槛/keep 分支（:413）零改动**；`wakeup.py/orchestrator.py/safeio.py/writeback.py/test_m6_e2e_drill.py` diff 为空 | 仅 E4 白名单面 | **PASS** |
| 7 | --keep 语义 | `:413 if not self.args.keep` 直读 | keep→保留临时根；无 keep→清理。语义未动 | 未动 | **PASS** |
| 8 | 红线 | §二 逐条 | R11/R11.1 过；其余不适用 | — | **PASS** |

## 二、关键发现：残存 flaky 根因实锤（D-1，本报告核心增量）

派单判据 1 要求 ≥2 轮全绿，复核第 2 轮即现 `1 failed`。复核方未止步于复跑，追捕定性：

### 2.1 现象与频次

| 场景 | 轮次 | 结果 |
|---|---|---|
| `env -i` 全量 pytest | 5 | 4 绿 1 红（红=`test_diagnostic_missing_fields_tolerated`，同文件兄弟例） |
| 纯 drill 单文件连跑 | 8 | 7 绿 1 红 |
| **cron 竞态探针**（0.3s 间隔向真实 `history.jsonl` 追加写入，模拟原缺陷场景）下 pytest 包裹 | 10 | **9 绿 1 红**（复现率显著升高） |
| direct drill（无 pytest 包裹） | 12 | 全 rc=0 |
| 进程内重放（`drill.main()` 直调，stdout 全量捕获） | 25 | **第 5 次捕获 rc=1**，完整门表在手 |

### 2.2 失败门与根因（`data/dsqa324/catch_full_out.txt` 全量 stdout）

```
E4 状态隔离  FAIL  实盘文件内容变化：新增/删除=[] 哈希变化=['orchestrator/v1/state/bridge/heartbeat.json']
```

- **失败门 = E4 状态隔离**；变化文件 = `state/bridge/heartbeat.json`。
- **根因 = 本单白名单又一处遗漏**：`_external_hb` 的 `z_root` 只排除 `state/zcode_app/` 整树与 `state/advance_cron.log` 前缀，而真实生产侧常驻桥接进程写 `state/bridge/heartbeat.json`（心跳，秒级更新），不在任何排除分支内 → 演练窗口内撞上心跳写入即 E4 FAIL。**与本单所修「E4 白名单漏活写文件」同根因，属修复不完整而非修复方向错误。**
- 与原缺陷的差异：原缺陷触发面为多类高频写（req/resp/events/host.log/done 归档等，已全部修复），残存缺口仅 `bridge/heartbeat.json` 一类低频碰撞源——故全量 pytest 通过率从「必现」升至约 80%（5 轮 4 绿），并发双进程（判据 2 场景，无桥接心跳碰撞窗口）双绿。

### 2.3 判据 2 为什么仍算通过

判据 2 的场景是「两进程同跑 pytest」——pytest 内的 drill 由 `--root` 沙箱 + REPO_ROOT mock 隔离，碰撞源是 E4 对拍真实树的**生产侧写**；双进程 pytest 不引入新生产写方，故双绿是修复后该场景的真实稳态。**判定：核心判据（flaky 主根因消除）成立；判据 1 的「≥2 轮全绿」在桥接心跳活跃窗口不恒成立。**

## 三、观察项登记

| # | 事项 | 定性 |
|---|---|---|
| D-1 | **残存 flaky（本报告核心发现）**：E4 白名单漏 `orchestrator/v1/state/bridge/heartbeat.json`，实测 25 次重放捕获 1 次、cron 竞态下 10 连跑 1 次。修复不完整（同根因残面），非回归 | **建议回边补一）：白名单补 `state/bridge/`（或并入 z_root 同型前缀排除），补后重跑判据 1 ≥5 轮 + cron 竞态探针 ≥10 轮全绿** |
| D-2 | 判据 1 口径冲突：派单「≥2 轮全绿」与 D-1 实测（桥接心跳活跃时非确定全绿）不符；PM 粗评 5 轮全绿时点恰未碰撞（低频事件，约 20% 触发率） | 登记·随 D-1 处置 |
| D-3 | 复核探针曾向真实 `history.jsonl` 注入 X-CRON 测试行（cron 竞态探针副作用），**已即时清污**：行数恢复、`X-CRON` 计数 0；残 diff +2470 行为真实 cron `hold_resolved` 历史事件（12-16 时间戳，非本轮产生）。探针行为与 E4 红线「测试不污染权威日志」冲突，本报告如实登记为复核方操作瑕疵 | 登记·已闭环 |
| D-4 | 残留物：`/tmp/m6drill_explode_*` 沙箱根（--keep 保留态）多枚 + `data/dsqa324/` 取证件；按派单 §四「不清理残留物」保留待 PM 处置 | 登记·不处置 |

## 四、总裁定

**PASS_WITH_CAVEAT** — 判据 2（决定性：并发双绿）、3（repeat 修正口径逐项吻合）、4（防放宽断言完备）、5（patch 三证）、6/7（边界零越）、8（红线零 FAIL）全部通过；判据 1 未达「≥2 轮全绿」字面（5 轮 4 绿 + 补强 3 轮全绿），根因已实锤为 E4 白名单残面（`state/bridge/heartbeat.json`），**与本单修复同根因、属不完整而非方向错误，且不触及 13 门逻辑/E8/keep 语义**。

**推进建议（供 PM 裁断，不代判 gate）**：
- 选项甲（回边补一）：按 D-1 建议补 `state/bridge/` 排除 → 重跑判据 1/竞态探针全绿 → 结案。证据链最干净，工作量约一 hunk + 一轮验证。
- 选项乙（带 caveats 结案）：确认 `bridge/heartbeat.json` 属生产侧活写、无本单泄漏语义（E5/E6 实测已证 DONE/薄壳纯净），D-1 登记为已知观察面转入阶段 2 或运维单。风险：后续 CI/演练仍偶发 rc=1。
- 复核方倾向**选项甲**：缺口明确（一行前缀）、验证路径已备好（本报告 §二探针可直接复用）。

*测试/质量 · 2026-12-20 · DS-QA-324 · DS-DEV-346 m6_e2e_drill explode--keep rc=1 历史 flaky 修复 R11 独立复核*
