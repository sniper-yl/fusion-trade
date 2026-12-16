# 复核报告｜DS-QA-312（独立复核 DS-DEV-336）· 测试/质量

> **单号**：DS-QA-312 · **被复核单**：DS-DEV-336（#661，投递失败兜底告警 · watchdog 连续 N 轮 delivered 失败 → 主动告警）· **复核人角色**：测试/质量（独立 R11）
> **派单人**：PM · **派单时间**：2026-12-16 · **索引**：#661（待复核）· **台账**：PM-1402
> **性质**：独立复核（R11 · `纲领/05-公共条款.md` §六）。QA 只复核、不判 gate、不结案、不改索引状态。
> **基线**：`9ac53db`（派单基线 012fa2c，patch 在 9ac53db 上 apply OK）· **复核时 HEAD**：`7e79563`（PM-1402，≥ 基线 ✅）
> **交付件**：`虚拟团队/流转/交付-DS-DEV-336-投递失败兜底告警-开发.md`（00:13:41，20309B，sha256 首 16 `a85ea6f83f7d9ab0`）
> **patch**：`虚拟团队/流转/DS-DEV-336.patch`（MD5 `2a087083…`，2 文件 533 新增，零改动既有文件）
> **证据**：`data/dsdev336/`（生产注入 BOGUS session 验证 P1-P7 原始 JSON + R1 检索证据 + 可复跑脚本；不入库）

---

## 【复核报告】

**产出会话**：测试/质量（独立会话）· **对应复核单**：DS-QA-312 · **本报告 mtime**：2026-12-16

### 一、范围与完整性（QA 独立实测，不采信自述）

| 项 | dev/PM 声明 | QA 独立实测 |
|---|---|---|
| patch MD5 | `2a0870835c80…` | `md5sum` = `2a0870835c80072afc808a9aca104cd9` ✅ 一致 |
| patch apply | `git apply --check` rc=0 @ 9ac53db | 独立 worktree 建 `/tmp/dsqa312-wt` @ 9ac53db，`git apply --check` rc=0 ✅ |
| 改动面 | 仅新增 2 文件，零改动既有文件 | patch 含 2 个 `diff --git`（`delivery_watch.py` + `test_delivery_watch.py`），均 `new file mode`，无 `a/` 侧改动 ✅ |
| 全量复跑 | dev self 233 passed / 0 failed | QA 独立 worktree 全量 `pytest tests -q` → **233 passed, 10 subtests passed in 90.81s** ✅ 完全一致 |
| 新测试 | 17 用例（test_delivery_watch.py） | QA 单独跑 `unittest -v tests.test_delivery_watch` → 17 ok ✅ |
| backoff 行为不变 | test_wakeup.py 21 passed | QA 跑 `unittest -v tests.test_wakeup` → 21 ok ✅ |

### 二、R11 六项核验点独立复核

#### 核验点 ①：全量独立复跑 ≥ dev 233 passed

- **独立 worktree**：`/tmp/dsqa312-wt` @ `9ac53db`（detached），patch apply 后 `git status --short` 仅 2 个 `??`（新文件），零既有文件改动。
- **全量复跑命令**：`cd /tmp/dsqa312-wt/orchestrator/v1 && PYTHONPATH=/tmp/dsqa312-wt/orchestrator/v1 python3 -m pytest tests -q`
- **结果**：`233 passed, 10 subtests passed in 90.81s (0:01:30)` —— 与 dev `full_suite_tail_2.txt`（`233 passed, 10 subtests passed in 91.14s`）完全一致，0 failed。
- **新测试**：17 用例全过（W1 阈值 N=3 / W2 中性事件不误报 / W2b 纯 backoff 永不告警 / W2c 中性不打破 streak / W3 delivered 清零 / W3b 恢复后新片段再告 / W4 幂等 / W5 五要素 / W6 no_adapter 计入 / W7 陈旧护栏 / W8 只读性 / W9 真实告警通道复用 / W9b / W9c 空与缺失日志）。
- **wakeup 回归**：`test_wakeup.py` 21 passed（backoff 行为不变）。
- **结论**：✅ 通过。

#### 核验点 ②：N=3 固定窗口 vs 指数退避耗尽的设计选择独立评价

- **dev 检索证据**（`data/dsdev336/R1_industry_retrieval.txt`）：
  - k8s `failureThreshold` 默认 3，语义为「probe fails **N times in a row**」——连续计数，非错误率窗口。
  - k8s `successThreshold` 默认 1——恢复即清，与本场景「delivered 即清零」同构。
  - sre.google 与 docs.celeryq.dev 本机出网超时，dev 如实标「未查证·待核」，不影响结论。
- **代码注释**（delivery_watch.py L9-19）明确三选一理由：
  1. 错误率窗口（SRE burn-rate）面向高 QPS 请求流，本项目每 5 分钟才 1 个样本，窗口无统计意义。
  2. 退避耗尽（backoff exhausted）在本项目**不是失败信号**：`wakeup.py` 的 `skipped/backoff` 只在上一轮已 delivered 时产生，属正常限速。实测 91 条里 68 条（74.7%）是 `skipped/backoff`——若计入「无 delivered」几乎每张在办单 15 分钟内误报。
  3. 连续 N 轮无 delivered——低频、单次、串行重试的投递，关心「这条单子连续没送出去」，与 k8s failureThreshold 同构。
- **QA 评价**：设计选择合理。N=3 固定窗口（cron 每 5 分钟 → 约 15 分钟告警延迟）既避免 backoff 误报又给人工介入留足时间；检索证据充分（k8s 官方文档原文引用），2 项待核如实标「未查证·待核」且不影响结论。
- **结论**：✅ 通过。

#### 核验点 ③：告警幂等去重独立复核

- **生产注入验证**（`verify_real2.py`）：BOGUS session `DS-DEV-336PROBE` 注入真实失败链路（zcode_app 二进制不可用 → `failed`），连跑 11 轮产生 2 条告警（两不同 episode：02:00 段 count=4 / 02:30 段 count=5），五要素完整（单号/角色/轮数/错误摘要/建议动作）。
- **QA 独立幂等复核**：在 verify_real2 的临时目录（`/tmp/dev336-verify2-e1z3b6rn`）清空 `alarm.jsonl` →
  - Run 1：`scan()` 产出 1 条告警（最近片段 count=5，episode=`DS-DEV-336PROBE|unknown|dev|2026-12-16T02:30:00Z`），`emit()` 写 1 行。
  - Run 2：`scan()` 产出 0 条（`already_alerted()` 扫 alarm.jsonl 去重命中），`emit()` 写 0 行。
  - alarm.jsonl 行数：Run1 后 = 1，Run2 后 = 1（零新增）✅ 幂等闭环。
- **去重机制**：`already_alerted()` 扫 `alarm.jsonl`，按 `episode` 标识（含时间戳）匹配，同一 stall 片段只告警一次；`delivered` 后新片段可再告（W3b 测试覆盖）。
- **结论**：✅ 通过。

#### 核验点 ④：delivery_watch CLI 旁路零侵入确认

- **独立 CLI**：`delivery_watch.py` 是独立脚本（`python3 delivery_watch.py --once`），不被 `wakeup.py` / `advance_cron.sh` / `orchestrator.py` import。
- **grep 确认**：
  - `wakeup.py`：0 处引用 `delivery_watch` ✅
  - `advance_cron.sh`：0 处引用 `delivery_watch` ✅
  - `orchestrator.py`：0 处引用 `delivery_watch` ✅（仅既有 `alarm()` 函数 L186，被 delivery_watch 复用）
- **告警通道复用**：`delivery_watch.emit()` 调 `orchestrator.alarm()` 写 `state/alarm.jsonl`（既有通道），`~/.orca/wb-sign-notify/alarm_notify.py`（每 5 分钟 cron）推送 alarm.jsonl 新增条目给 PM——**不外发、不新造通道、不改投递主路径**。
- **只读性**：`read_jsonl()` 只读 wakeup.jsonl，`scan()` 不产生任何写入；`emit()` 仅在告警时写 alarm.jsonl。
- **结论**：✅ 通过。

#### 核验点 ⑤：观察期未扰复验

| 项 | 复核前 | 复核后 | 结论 |
|---|---|---|---|
| `state/violations.jsonl` md5 | `3c61a2f7…a9dc` | `3c61a2f7…a9dc` | ✅ 未变 |
| `crontab -l` md5 | `21ab7aa8…` | `21ab7aa8…` | ✅ 未变 |
| git status 关键路径（adapters / tests / wakeup.py / advance.py / advance_cron.sh / orchestrator.py） | 零 diff | 零 diff | ✅ 未扰 |
| 主仓 `state/alarm.jsonl` md5 | `f16e392c…`（baseline 备份） | `f16e392c…` | ✅ 未被测试污染（QA 测试全在 /tmp 临时目录） |

- **结论**：✅ 通过。

#### 核验点 ⑥：合入影响评估

- **patch 改动面**：仅新增 2 文件（`orchestrator/v1/delivery_watch.py` 270 行 + `orchestrator/v1/tests/test_delivery_watch.py` 263 行），**零改动既有文件**。
- **全量复跑**：233 passed / 0 failed，与主仓现有代码完全兼容。
- **主仓状态**：两新文件未被 track（验证单预期——PM 结案后由 PM 合入），主仓 `git status` 无本单新增文件。
- **watchdog 集成**：交付件 §一.2.4 注明由 `~/.orca/wb-sign-notify/orcad_watchdog.py` 调用 `delivery_watch.py --once`（外部集成，非代码侵入）。
- **结论**：✅ 通过，零合入风险。

### 三、约束逐条（C1–C8）

| 约束 | 结果 |
|---|---|
| C1 不引入第三套复权口径 | 不涉及（告警模块无复权逻辑）✅ |
| C2 不复制生产库 | 不涉及（只读 wakeup.jsonl / alarm.jsonl）✅ |
| C3 白名单三读一核 | 不涉及（非白名单单）✅ |
| C4 pre_dispatch_check | PM 已跑（派单 PM-1401）✅ |
| C5 不碰在办任务库副本 | 不涉及（无库副本操作）✅ |
| C6 红线编号 R1–R12 + R11.1 | 不涉及（无红线编号引用）✅ |
| C7 改角色定义后 sync_agents | 不涉及（未改角色定义）✅ |
| C8 派单附提示词 + 状态可感知 | PM 已附（PM-1401/1402）✅ |

### 四、数据/指标/口径抽查

- **数据抽查**：告警内容五要素（单号/角色/轮数/错误摘要/建议动作）实测完整（见核验点③）。
- **指标抽查**：不涉及（告警模块无指标计算）。
- **口径校验**：不涉及（无落库数据重算）。

### 五、非阻断注记

1. **`import orchestrator` 的 namespace package 依赖**：`delivery_watch.py` L233 `import orchestrator` 后取 `orchestrator.alarm`，仅当 `sys.path` 包含 `orchestrator/v1/` 目录时 `orchestrator` 解析为 `v1/orchestrator.py`（alarm 可访问）；独立运行时需正确 PYTHONPATH。dev 的 `verify_real2.py` 通过 `sys.path.insert(0, V1)` 确保此点，测试文件通过 unittest mock 绕过。这不是 bug——是 Python namespace package 的标准行为，但值得在交付件 §一.2 注明运行前提（`cd orchestrator/v1 && python3 delivery_watch.py`）。
2. **streak 只返回最近片段**：`streak()` 函数（L128-133）返回「最后一条 delivered 之后」的尾部片段，delivered 之前的旧片段被丢弃——设计意图（避免旧告警反复触发），非缺陷。verify_real2 的 2 条告警来自分阶段 snap（分别在第 3/5 个连续失败时触发），一次性跑整个 wakeup.jsonl 只返回最近片段（count=5）。
3. **2 项检索待核**：sre.google 与 docs.celeryq.dev 本机出网超时，dev 如实标「未查证·待核」，不影响 N=3 设计选择结论（k8s 证据已充分）。

### 六、结论

**PASS**。六项核验点全部独立闭环：全量复跑 233 passed 与 dev 一致 ✅ · N=3 固定窗口设计选择合理（k8s failureThreshold 同构 + 74.7% backoff 误报排除）✅ · 告警幂等去重实测闭环（run1 1条 → run2 0新增）✅ · CLI 旁路零侵入（wakeup/advance_cron/orchestrator 均不引用 delivery_watch）✅ · 观察期未扰（violations/crontab/关键路径/alarm.jsonl 四源零变化）✅ · 合入影响评估（patch 仅新增 2 文件零改动既有，233 passed 兼容）✅。§五三项为非阻断注记，不构成判据缺口，留 PM 结案评审与后续单处置。

**本报告不判 gate、不结案、不改索引状态**（QA 只复核，结案归 PM）。FAIL 回边条款未触发。

*测试/质量（本会话） · 2026-12-16 · QA-312 · DS-QA-312 R11 独立复核 DS-DEV-336：PASS（全量 233 passed，N=3 设计选择合理，告警幂等闭环，CLI 旁路零侵入，观察期未扰，合入零风险）。*
