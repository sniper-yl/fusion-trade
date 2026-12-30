## PM 系统线最新接棒 · 2026-12-29 · PM-1713（新增 SYS-11 前件 DS-DEV-727）

- 目标：CodeBuddy 唤醒通道 qa 单角色灰度（规格 `流转/顾问规格-CodeBuddy唤醒通道灰度-qa先行-MUSE.md`）：新增 `adapters/codebuddy_oneshot.py`、qa 链首插入、`CODEBUDDY_BIN` 注入、回滚演练；验收 C1–C5，qa 连续 3 张真实单观察期后再报扩围。改动面 `orchestrator/v1/adapters/` + `config/agents.yaml` qa 段，与 SYS-9/10 无路径重叠，已验证可并行。
- 已做：#744 DS-DEV-727 派单落盘、建卡、出票并被开发认领（`claimed/dev/DS-DEV-727.1.md`，stage=check）。三检全过：`pre_dispatch_check` rc=0、G-4 四件 PASS、conflict 块 PASS、与 725/726 逐对 OK。台账 PM-1713、索引、流水、快照已留痕。本机 `codebuddy` 在 nvm bin，`CODEBUDDY_BIN` 未注入。
- 下一步：等开发交付（适配器+yaml+patch+C1–C5 证据+回执），PM 受理→非实施方粗评→独立 R11→用户裁定扩围。SYS-9/10 顺序不变（#740/#741 仍在办、#742/#743 暂缓），SYS-11 仍未启动。注意：本单未派 QA，qa 观察期三张真实单是后续动作，勿把派 dev 单当作灰度已完成。

---

# 任务交接单（HANDOFF）

## PM 系统线最新接棒 · 2026-12-29 · PM-1712（#740–743）

- 目标：SYS-9/10 由开发整改重交 → 受理 → 非实施方 PM 粗评 → 独立 R11。以下旧回合不作当前状态依据。以 `虚拟团队/流转/00-任务闭环索引.md` 两表、任务卡与最新票据复核，台账仅按号或 tail 查。
- 已做：725.3 已封存，五件证据实核相符，`git apply --check --cached` 通过，未应用。开发日志专项 30 通过，全量 8 失败。主仓根缺交付与补丁，C-6 拒收；交付自述工作区越界，G-4 仍有一项不符。保留主仓 `scripts/model_health.py` 未受理改动，不访问仓外、不代交或重投。
- 726 原派单末尾 PM-1712 已加 C2/C5 误选 QA 单反例；四件指纹、开发原单冲突块已核，已发 `DS-DEV-726.3`（P1、check）。开发只准在仓内 `.worktrees/DS-DEV-726.3` 以 `bfa37576` 隔离施工。勿重复出票。
- 下一步：核 `虚拟团队/流转/_queue/` 票据和流转根同稿交付、patch、实际回执；725 须原开发说明隔离、补仓内复现及基线对照。两单独立受理，未过粗评不得恢复 QA-363/364，未结案不得派 SYS-11。PM 不改业务代码、不代签、不动策略线。

---

> 生成：2026-12-26（交接触发：HANDOFF 关键词）｜基线：master `197ca8c`｜PM 回合水位：PM-1627
> 口径：本文件只交接「已发生的事实 + 下一步动作」，不替代台账/索引/派单件。
> **接棒导航（2026-12-26 补）**：本文件是**多会话累积**交接单——PM 会话看 §1–§5、§7–§10；策略线守门人看 §6；**测试/质量会话只看 §11**（SL-QA-145 #5059 已派发，待执行）。角色不符的会话不要照着他节的「下一步」执行。

## 1. 任务目标与验收口径

- **总目标**：任务单自流转闭环（派单 → 自动出票 → 值班员唤醒 → 角色领票 → 执行 → 交付 → PM 粗评 → R11 独立复核 → 结案），全程不靠人手工转发/催办。
- **当前在办**：
  - **#5056（SL-DEV-064）**：执行中（R7 返工重评 PASS_WITH_CAVEAT）。
  - **#5058（SL-AR-040）**：待复核（由 #5059 承接）。
  - **#5059（SL-QA-145）**：已派发，待执行（R11 独立复核，测试/质量）。
- **结案标准**：交付四件齐（交付件/patch/回执/台账回合）+ PM 粗评 + R11 PASS/接受 + 结案评审 + 索引/台账/流水/卡片一致 + git 提交。

## 2. 已完成改动

- **#706 DS-DEV-361 已结案**（R11 DS-QA-347 PASS_WITH_CAVEAT，C1–C11 全过）；patch 7 文件入主仓（`agents.yaml` + 4 测试 + `queue_monitor.py` + `test_dev361_unit.py`），clean HEAD 归档 apply rc=0；定向 131 passed；主仓全量 617 passed / 0 failed；X6 0 命中；oneshot 唤醒→领票成功。
- **#710 DS-DEV-363 已交付 + 粗评 PASS_WITH_CAVEAT**；交付 `b1109633…`（6,323 B）+ patch `ed4a4e3e…`（40,668 B，**仅 2 文件**：`scripts/task_progress.py`（671+）、`scripts/test_dev363_unit.py`（287+））；单测 14 passed；矩阵 (True, [])；C-2 seal 修复在真交付首次生效（`scripts/queue_ticket.py` clean HEAD 归档校验）。
- **#711 DS-QA-347 已结案**（卡片 check→done）；**#712 DS-QA-348 已结案**（QA-348.1，poll_sent role=qa channel=zcode_oneshot，QA 领票 pid-204645 13:24:27）。
- **#707 DS-QA-345 R7 消号**（编号已被 #711/#712 承担，禁重做）。
- **#5056（SL-DEV-064）执行中**（R7 返工重评 PASS_WITH_CAVEAT）。
- **夜间异常（2026-12-26 00:26）**：占位符假交付判假（留证 `_evidence/` 或删除）；**01:48–09:07 的 host_unavailable 为早期临时状态**（恢复后 oneshot 唤醒→领票成功）。

## 3. 已验证状态

| 项 | 状态 |
|---|---|
| 362 patch 可应用 / 15 新测 / 526 全量 | 通过（0 新增失败） |
| 362 R11 报告 `validate_evidence_matrix` | `(True, [])` |
| 361/363 clean HEAD 归档 patch apply | rc=0（C-2 seal 假阴性修复后有效） |
| 361/363 DONE 回执 | 存在（361、363 已交付） |
| 自动唤醒 | **已恢复**（host_unavailable 为早期临时，01:48–09:07）；oneshot poll_sent → 领票成功 |
| 文档自检 | 4 项 OK / 1 项 WARN（预存在未提交 churn） |

## 4. 下一步立即执行

1. **#5059（SL-QA-145）R11 独立复核**（测试/质量，被复核单 #5058）：启动模板第 1~8 步 → 取件自检五要素（被复核交付件最终版 19,266 B / MD5 `960f9329…`；被复核单 #5058；判据 11 条；产物前缀 `/tmp/opencode/slar040/`；报告名见派单第 7 行；任一不符即停）→ 独立重算落 `/tmp/slqa145r/`（全表 PIT/覆盖率、五张补充表、全量去重含 SL-DEV-059 六候选名；主库/两融库只读 `mode=ro`；路线 B 三篇 DOI 自查 Crossref/OpenAlex）→ 写报告 → 机检（首行模式、首屏字面、`validate_evidence_matrix`=(True, [])）→ 回执（台账 QA-356 回合）。
2. **#5056（SL-DEV-064）执行中**（R7 返工重评 PASS_WITH_CAVEAT）。
3. **#5058（SL-AR-040）待复核**（由 #5059 承接；被复核交付件 MD5 = `960f9329…`、粗评 MD5 = `6d74ced1…`）。
4. 每步按 `纲领/08` 更新索引/台账/流水，卡片状态同步；台账回合标题务必「单号 + 结论级词同子句」，否则 `three_read` 报 drift（已踩过两次：PM-1614/1616）。

## 5. 关键约束与已排雷事项

- **禁**：`git add .` / `git add -A`；改 `data/`；改 SL-*；动 R3；在 PM 主仓直接构建前端。
- **同文件冲突**：361 在办，`queue_monitor.py` / `orchestrator.py` / `agents.yaml` 只允许 361 改；363 只新增 `scripts/task_progress.py` + `scripts/test_dev363_unit.py`。
- **假交付识别**：占位符 MD5/size、mtime 为 epoch 浮点、E5 串单、文件名 generic → 判假；`seal` 的机械检查只验表头/列数，不验占位符，不能只看「六项全过」。
- **台账归属**：单号与「派单/交付/结案/执行中」等结论级词必须同子句；用 `read_ledger` 验证 evidence_level 与索引一致。
- **环境**：本机无 `python`，一律 `.venv/bin/python`；`python3 -I` 忽略 PYTHONPATH；跑 v1 测试需 `cd orchestrator/v1` 且不带 `-I`；手动 poll 需 source cron 同款 env 文件。
- **票盘路径**：`虚拟团队/流转/_queue/`；`_queue/_log/YYYY-MM-DD.jsonl` 是事件流，`poll-<role>-*.log` 是 worker 会话日志（可用于判断是否仍在活动）。
- **回执 stage**：必须写卡片当前阶段实值（dev/check/test），写 `done` 会被 v1bridge 判 `stage_mismatch` 拒收。
- **本单范围**：不改纲领、不写库、不判 gate、不代替 QA/守门人。
- **已排雷**：env 红线（`orchestrator/v1/tests/test_zcode_adapters.py` 5 例在无运行时注册表的 worktree 恒红，两侧同属环境事实）；台账标题陷阱（「独立复核」等括号外判 3 级）；host_unavailable 为早期临时状态（已恢复）。

*PM · 2026-12-26 · 交接*

---

## 6. 自动唤醒通道根因诊断（2026-12-26 09:40 追加）

**现象**：`queue_monitor` 每分钟 `poll_failed role=dev detail=host_unavailable`，两张票停在 inbox。

**根因（三件事叠加）**：

1. **HEAD 的 host 通道必然失败**：`scripts/queue_monitor.py` 的 `poll_role` 构造 `ZcodeAppAdapter(binary=..., cwd=...)` **不传 session**（HEAD `4a0e948`）；而 `orchestrator/v1/adapters/zcode_app.py::_deliver_via_host` 首行 `if not self._session: return None`。cron env `FT_ZCODE_MODE=host`（`/home/super/.orca/wb-sign-notify/wakeup_env.sh`），`_ensure_host` 失败时 mode=host 直接返回 `host_unavailable`，**无 inline/oneshot 降级**。当前文件 `grep attempts` = 0（无链式回退）。
2. **唯一可用的 oneshot 优先链版本只在工作区、未入库**：DEV-119 的 M2 返工 patch（`虚拟团队/流转/patch-DS-DEV-361-自流转v2实施-常驻轮询唤醒-开发.patch`，27,661 B，含 `ZcodeAppAdapter(session=session, ...)` 与 `attempts` 链）在 PM-1611 被退回 M3，未合入 HEAD。23:27:01 日志 `channel=zcode_oneshot` 证明当时工作区里是链版本。
3. **夜间 worker 把工作区覆盖回 HEAD 坏版本**：`scripts/queue_monitor.py` mtime = **2026-12-26 00:23:24**，且现与 HEAD `4a0e948` 逐字节相同（0 `attempts`）——正是 23:27 领了 361 票的 dev worker 会话（poll-dev-20261225T232701.log，结束 00:27）在跑 M3 时覆盖/回滚了该文件；同一会话 00:26 产出两份占位符假交付。另：dev 的 per-role host 自 2026-12-21 20:11 `idle_exit` 后未再起（`state/zcode_app/dev/status.json`）。

**修复方向**：
- 让 361 M3 把 oneshot 优先链 + `session` 传参 + MSG_POLL 角色占位符**提交入库**（别再留工作区）。
- 立即可用临时手段：把 DEV-119 patch 的 `scripts/queue_monitor.py` hunk 重新应用到工作区（或 `git apply` 该 patch）→ 恢复 `poll_role` 的 oneshot 链，再 `source wakeup_env.sh` 重唤；之后仍需正式合入。
- 加防回归：worker 开工前不得 `git checkout -- scripts/queue_monitor.py`；台账/交付核验时检查该文件与 HEAD 的关系（工作区修复必须入库）。

---

## 6. 策略线守门人追加（2026-12-26 09:40）

### 6.1 本轮目标与验收
- 目标：处理 SL-DEV-064 R7 返工后的 R11 结果同步，并给出策略线下一步。
- 验收：SL-QA-144 报告已验真（文件/首屏/证据矩阵/台账 QA-354）；索引 #5056/#5057 状态与实际一致；下一步方向明确且不越 R3/红线。

### 6.2 已完成（本轮）
- 验真 SL-QA-144 R11：`虚拟团队/流转/复核报告-SL-QA-144-事件轴P0七构造IS六门诊断-测试质量.md`（31,236 B，MD5 `5c465f32d773d8f1401f96da188914d4`，mtime 2026-12-26 08:39:00），首屏含“产出会话：测试/质量”，`validate_evidence_matrix`=(True,[])；台账 QA-354 已记（FAIL 局部：判据 2 之 A-4 跨日量未同尺度；10/11 判据成立，结论方向不变“7 构造全灭→C/D 不跑”）。
- 状态同步（SL-341 更正）：`虚拟团队/流转/00-任务闭环索引.md` 中 #5056 SL-DEV-064 = **执行中**（R11 FAIL 打回，仅 A-4 一行 R7 同件更正，其余 6 构造无需重跑），#5057 SL-QA-144 = **暂缓**（待 #5056 返工重过粗评后同号复测）；`01-任务变更流水.md` 已追加两条对应记录。此前误标「结案」已撤回。

### 6.3 已验证状态
- 只读核查：报告文件/台账 QA-354/索引两行/流水两行现已一致；无效未派发草稿 `派单-SL-AR-077-因子候选清单与PIT审计-开发.md` 已删除（严禁复用 077 号）；未运行脚本、未写库、未提交 git。

### 6.4 下一步立刻执行（策略线）
1. **C/D 不跑（纪律锁死）**：063 预注册判定树 + QA-144 结论方向不变；A-4 尺度缺陷不推翻“全灭”。
2. **SL-AR-040（#5058）已交付并经两轮返工，现待复核（放行 R11）**：初稿 13,861B/`73bd6fb5…`（AR-147）被守门人粗评 FAIL（SL-342，F-1~F-6：E5 缺失/E2 误标/LIMIT 截断/158<60/族名误/路线 B 无检索）；架构 R7 返工二版 **19,266B / `960f9329c5d5361c1c40e3feb5af9916` / 13:42:11**（AR-148+AR-149），F-1~F-6 全消（E1~E6，机检 `(True,[])`，六件证据 MD5 实算一致）、补审 `board_history` 等五表无一新轴；粗评重评 **PASS_WITH_CAVEAT**（C-1 首部台账回合仍写 AR-147；C-2 五表定性交 R11；C-3 路线 B 仅 3 篇标待核；C-4 前版清）。结论「无新轴可试，建议停止新增因子试验」。**已放行 R11 SL-QA-145（#5059，QA-356）并投递测试/质量会话**；索引 #5058=待复核、#5059=已派发；粗评件 12,333B、R11 派单件已落。
3. **已派数据补充探测 SL-DE-144（#5060 → 数据工程，SL-343）**：因用户授权「需要补充数据可派单」，按 `SL-DE-142` 需回补项派只读探测（T1 龙虎榜席位/画像历史可补性；T2 `seat_alias` 空表映射；T3 两融 11-07~12-21 约 70k 行缺口与 Windows 源料；T4 北向/一致预期/公告文本等新源盘点）；新会话 `sess_c5bf7f6c…` 已创建启动；**只读不写库**，可补项另立回补单；预取 R11 SL-QA-146（#5061，暂缓）。
4. **路线 A/B 内容边界**：A=未试过新数据轴的 PIT 可得时点/覆盖率/去重只读实测；B=业界真实出处检索（已实查三篇：DOI `10.1002/for.3197`、`10.1080/00036846.2024.2387365`、`10.1080/13504851.2022.2115445`，窗口错配须降级）；已淘汰因子（057–060 六因子、061/062、063/064、#409、内置23）不得复活；若审计结论为「无新轴」则据实停止新增试验、不降 G1–G7。
5. **不擅自降标准**：10-15%/2-5d、G1-G7、R3 若要放宽必须用户拍板；守门人只列选项与证据。
6. **SL-DEV-064 返工（后续，非当前优先）**：由原交付方仅更正 A-4 一行（R7 同件更正 + 新 patch + 新 DEV 回合），守门人重过粗评后同号 SL-QA-144 复测；C-1~C-5 文档笔误同批 R7 处置。禁 `git add .`/`-A`，逐文件点名，`data/` 不入 git。

### 6.5 关键约束
- SL-* 守门人负责；DS-* 归 PM；不代立 DS 单。
- R3：同段 OOS 不重置；#409 已消耗 alpha101/gtja191 OOS。
- 分钟库只读 URI + 按 code 分块，禁全表扫/`COUNT(*)`/`integrity_check`。
- 零写库、禁 `--official`、禁改 061/062/063 已结案口径、不引入第三套复权。
- 本轮未改 data/、未运行脚本/测试。

---

## 7. 自流转通道热修复（2026-12-26 10:12–10:17 · PM-1619）

**目标**：修复「夜间自动唤醒失败」，恢复自流转端到端可用。

### 已落地（工作区，未提交）

| 文件 | 改动 | 验证 |
|---|---|---|
| `scripts/queue_monitor.py` | 应用 DEV-119 M2 patch：恢复 `_oneshot_spawn`/`_poll_via_app`/`POLL_CHANNELS` 链式降级（oneshot 主 → zcode_app 兜底）；`MSG_POLL` 的 `<你的角色>` 改为 `{role}` 占位 + `msg_poll(role)` 按角色生成（§十五 R7） | `py_compile` OK；`grep '<你的角色>'` = 0；单测 **25/25 passed** |
| `scripts/test_dev361_unit.py` | 同步 `msg_poll(role)` 断言 + 新增 `test_message_has_no_role_placeholder`（X6） | 同上 |
| `orchestrator/v1/config/agents.yaml` | ar 链首 oneshot（DEV-119 M2，已在工作区） | — |
| `虚拟团队/流转/00-任务闭环索引.md` | **#706 暂缓 → 执行中**（修复 PM-1617 未落索引的漂移；PM-1617 台账已记「索引 #706 暂缓 → 执行中」） | 行 421 状态单元格 = `执行中` |

### 端到端实证（10:15–10:16）

1. `advance --only DS-DEV-361` → 清漂移 hold，重建 `await_done` hold，票桥**自动重发票**：`_queue/inbox/DS-DEV-361.2.md`（attempt=2，10:15:03）。
2. `queue_monitor --poll-cooldown-s 1800` → `poll_sent role=dev channel=zcode_oneshot`（10:15:54）；日志含具体 `claim --role dev`（无占位符）。
3. dev worker 领票：`_queue/claimed/dev/DS-DEV-361.2.md`（claimant pid-181535，10:16:12，lease 至 12:16:12）。
4. worker 会话运行中：`timeout 3600 zcode --prompt …`（pid 181301/181302/181316，12.4% CPU）。

### 热修复备份（防 worker 覆盖）

`/tmp/pm1619_hotfix/`：queue_monitor.py（`03564e25…`）、test_dev361_unit.py（`1b063792…`）、agents.yaml（`489e78b1…`）。

### 未完成 / 下一步

1. **监控 361 worker 交付**：等 `_queue/outbox/DS-DEV-361.2/` 出现交付件 + patch + DONE；随后 PM 粗评。
2. **363（#710）索引行漏落**：索引无 #710 行（PM-1618 派单只落台账未落索引），卡片在 `check` 被票桥 `off_state:check` 作废。需补录 #710 行（执行中）再重发票。
3. **热修复正式入库**：361 M3 交付后随单合入（勿只合 agents.yaml）；加防回归：worker 开工前禁 `git checkout -- scripts/queue_monitor.py`。
4. **363 补录后**再放行；#707（DS-QA-345）继续暂缓至 361 交付。

*PM · 2026-12-26 · PM-1619*

---

## 8. 361 交付 → 粗评 → R11 派单（2026-12-26 10:50–12:19 · PM-1619/1620/1621）

**361（#706）dev 交付**（`_queue/outbox/DS-DEV-361.2/`）：
- `交付-DS-DEV-361-M3-自流转v2实施-常驻轮询唤醒-开发.md`（11,162 B / `c8d59506c6e3f215067740f308fe042f`）
- `patch-DS-DEV-361-DEV-361-v2-M3.patch`（34,270 B / `44c3854aa811e1e0d522d433a5f5b13a`，7 文件 +439 −27）
- `DONE_DS-DEV-361.md`（`stage: dev`）
- **seal 假阴性**：seal 在脏工作区跑 `git apply --check`（工作区已含 PM 热修复）→ 判 `patch 可应用` 失败 → 移入 `bad/`。PM 在 clean HEAD worktree `/tmp/dev361_verify` 独立 `git apply --check` **rc=0**，应用后 3 文件与主仓逐字节相同 → 交付有效。

**粗评（PM-1620）**：`粗评-DS-DEV-361-M3-自流转v2实施-常驻轮询唤醒-PM.md`（4,815 B）→ **PASS_WITH_CAVEAT**：
- 亲核：patch MD5/apply/逐字节、Evidence Matrix `(True, [])`、E2–E8 6 日志 MD5 一致、定向 131 passed、主仓全量 **617 passed / 91 subtests / 0 failed**（交付副本 526 / 89，均 0 failed）、X6 占位符 0、端到端真跑通。
- CAVEAT：C-1 W7 路径文档笔误（在 `scripts/` 非 `orchestrator/v1/tests/`）；C-2 seal 脏工作区假阴性（转机制单）；C-3 交付 526 系自建副本数字，主仓 617，均 0 failed。

**R11 派单（PM-1621）**：`派单-DS-QA-347-独立复核-DS-DEV-361-M3-自流转v2实施-测试质量.md`（#711，C1–C11）；索引 #710（363，暂缓）+ #711（R11，已派发）补录。
- advance：DS-QA-347 inbox→check，自动出票 `inbox/DS-QA-347.1.md`。
- queue_monitor：`poll_sent role=qa channel=zcode_oneshot`（12:18:45）→ QA 领票 `claimed/qa/DS-QA-347.1.md`（pid-192713，12:18:58）。
- **当前**：QA-347 R11 执行中。

**索引/台账**：PM-1619（热修复）、PM-1620（粗评）、PM-1621（R11 派单）三回合已落；#706 待复核；#710 暂缓；#711 已派发。

*PM · 2026-12-26 · PM-1621*

---

## 9. 遗留问题处置 + 下一次全链路验证启动（2026-12-26 12:27–12:35 · PM-1622/1623）

### 遗留问题已解决

- **C-2 seal 假阴性（PM-1622）**：`scripts/queue_ticket.py::_check_patch` 原在脏工作区跑 `git apply --check`，工作区已含同批改动即假阴性。已改为 `git archive HEAD | tar -x` 到临时目录后 `git apply --check`（clean HEAD 归档），patch 路径 `.resolve()`。实证：361 真 patch → `(True, rc=0)`；自造坏 patch 负对照 → `(False, rc=1)`；`py_compile` OK；`test_dev362_auto_issue.py + test_dev360_fixes.py` **45 passed**。
- **#710 索引漂移 / 漏落行**：补录 #710 后触发「索引暂缓(0) ≠ 台账派单级(1)」drift hold（PM-1623 已消解：暂缓 → 已派发）。

### 下一次全链路验证已启动（DS-DEV-363 / #710）

- `advance --only DS-DEV-363` → 自动出票 `inbox/DS-DEV-363.2.md`（check/dev，attempt=2）。
- `queue_monitor` → `poll_sent role=dev channel=zcode_oneshot`（12:34:08）→ dev 领票 `claimed/dev/DS-DEV-363.2.md`（pid-196417，12:34:27）。
- **本轮验证重点**：oneshot 唤醒→领票→交付 + **C-2 seal 修复在真交付上的首次生效**（不再假阴性）。
- 与 QA-347（只读复核）文件域不相交，无双 dev 并发。

### 在途

- **QA-347（#711）**：R11 骨架已落盘（12:20），worker 独立复核中（18 处「待填」待完成）。
- **363（#710）**：dev worker 执行中。
- **361（#706）**：待复核，等 QA-347 报告 → 结案评审 → patch 入主仓。

*PM · 2026-12-26 · PM-1623*

---

## 10. 361 结案 + 363 交付粗评/R11（2026-12-26 12:56–13:24 · PM-1624/1625/1626/1627）

### 已结案

- **#706 DS-DEV-361 结案**（PM-1624）：R11 DS-QA-347 **PASS_WITH_CAVEAT**（C1–C11 全过，报告 12,991 B / `0dea79c2…`）。PM 亲核：clean HEAD 归档 `git apply --check`/`git apply` 均 rc=0；应用后定向 **131 passed**；主仓全量 **617 passed / 0 failed**；X6 0 命中；两次真单 oneshot 唤醒→领票均成功。patch 7 文件已入主仓（`agents.yaml` + 4 测试 + `queue_monitor.py` + `test_dev361_unit.py`）。
- **#711 DS-QA-347 结案**（PM-1625）：卡片 check→done。
- **#707 DS-QA-345 R7 消号结案**（PM-1624）：361 预取的 R11 号已被 347 承担，暂缓→结案，禁重做。
- **C-2 seal 修复随批入库**（PM-1622）：`scripts/queue_ticket.py` clean HEAD 归档校验。

### 363（#710）已交付 + 粗评 PASS_WITH_CAVEAT（PM-1626）

- 交付 `b1109633…`（6,323 B）+ patch `ed4a4e3e…`（40,668 B，**仅 2 文件** `scripts/task_progress.py` +671 / `test_dev363_unit.py` +287）。
- 亲核：clean HEAD 归档 apply rc=0；单测 **14 passed**；`task_progress.py --all` 只读冒烟正常；矩阵 `(True, [])`；E4 基线 vs 工作区**失败集完全相同**（5 个 test_zcode_adapters 环境红，两侧同）；主仓全量 617 passed / 0 failed。
- **C-2 seal 修复在真交付上首次生效**：本单 seal 一次通过，未再假阴性。
- CAVEAT：C-1 环境红两侧同；C-2 E4 计数口径 521/5 vs 主仓 617/0，建议交付写明失败集 diff。

### R11 已派发（PM-1627）

- `DS-QA-348`（#712，C1–C11，含 **C9 只读性实证**）→ 自动出票 `DS-QA-348.1` → `poll_sent role=qa channel=zcode_oneshot`（13:24:08）→ QA 领票 `claimed/qa/DS-QA-348.1.md`（pid-204645，13:24:27）。

### 遗留与技术债

1. **R11 C-1（361）**：同角色 30min 冷却窗口内第 2 张票最长滞留约 30min（吞吐最坏 1 张/30min/角色）——待立技术债单。
2. **env 红线（361 C-1）**：`orchestrator/v1/tests/test_zcode_adapters.py` 5 例在无运行时注册表的 worktree 恒红，两侧同属环境事实。
3. **台账标题陷阱（复述）**：回合标题里「R11 独立复核」「独立复核」等在括号外会判 3 级，须写「派单」级词（PM-1627 两修）。

*PM · 2026-12-26 · PM-1627*

---

## 11. 测试/质量会话跨日交接（2026-12-26 13:55）

> **接棒角色 = 测试/质量（真独立 R11 会话）。其他角色读到本节不要执行**——单号归属不符须拒绝并退回。
> 本节由「已完成 SL-QA-144 / QA-354」的测试/质量会话在跨日硬触发下写入。**SL-QA-145 一步未动**：旧会话对它只做过取件指针的只读核对（见 11.3），旧会话已收尾、不再接单，不会与新会话重复执行。

### 11.1 任务目标与验收口径

- **目标**：执行策略线 R11 复核单 **SL-QA-145（#5059）**，独立复核 **SL-AR-040（#5058）**「路线 A PIT 候选审计 + 路线 B 业界信号检索预注册规格」；R11 回合号 **QA-356**。
- **派单投递原文（守门人投给旧会话，逐字保留；判据与验收以派单文件为准）**：

```
你是 FusionTrader 的 测试/质量（真独立 R11 会话）。承接策略线 R11 复核单 **SL-QA-145（#5059，台账回合 QA-356）**，被复核单 SL-AR-040（#5058）。

【职责】按 `虚拟团队/流转/派单-SL-QA-145-路线A_PIT候选审计与路线B_业界信号检索预注册规格-R11-测试质量.md` 执行 11 条判据的独立复核；独立只读重算，不复用交付方 JSON/证据：全表 PIT/覆盖率数字、五张补充表、全量去重（含 SL-DEV-059 六候选名）、路线 B 三篇 DOI Crossref/OpenAlex 独立核验、结论一致性与零写库/未消费 R3/未改判据边界。交付件最终版 19,266 B / `960f9329c5d5361c1c40e3feb5af9916` / 13:42:11；初评件 `粗评-SL-AR-040-路线A_PIT候选审计与路线B_业界信号检索预注册规格-守门人.md`（含 §四 R7 重评 PASS_WITH_CAVEAT，C-1~C-4 待核）。
【指针】开工先按 AGENTS.md §〇 启动模板读纲领与 `虚拟团队/agents/qa.md`（或对应角色定义），核对索引 #5059 已派发 / #5058 待复核与台账 SL-344；报告落 `虚拟团队/流转/复核报告-SL-QA-145-路线A_PIT候选审计与路线B_业界信号检索预注册规格-测试质量.md`，**首行 `# 复核报告：SL-QA-145`、首屏须逐字「产出会话：测试/质量」**，含三必答 + Evidence Matrix 七列字面 `E 项/命令/输出摘要/产物路径/mtime/size/MD5`（E1~E5 齐、MD5/size 实算、过 `validate_evidence_matrix`）。
【硬规矩】只读复核：不写库（主库/两融库只读 URI `mode=ro`）、不访问分钟库（禁全表扫/`count(*)`/`integrity_check`）、不复制生产库、不构造因子、不跑 OOS/`--official`、不消耗 R3、不改交付件/索引/台账/其他文件；不写 `交付-*`；不判 gate；产物落 `/tmp/slqa145r/`；`data/` 不入 git；禁 `git add .`/`-A`。
【交付与回执】报告落盘后在会话正文回报「复核完成 + 报告路径/MD5/size + 结论 PASS/PASS_WITH_CAVEAT/FAIL + 台账回合 QA-356」。
```

- **验收**：报告首行 `# 复核报告：SL-QA-145`、首屏逐字「产出会话：测试/质量」、三必答、字面 `## Evidence Matrix` 七列且 `validate_evidence_matrix`=(True, [])；11 判据逐项都绑自己跑出的证据；报告落盘后在会话正文回报结论。
- 角色定义文件是 `虚拟团队/agents/tester.md`（来文写的 `agents/qa.md` 不存在，目录内 7 份为 architect / data-engineer / developer / gatekeeper / pm / supervisor / tester）。

### 11.2 已完成改动（旧会话，均已验证，勿重做）

- **SL-QA-144 / QA-354 已交付**：`虚拟团队/流转/复核报告-SL-QA-144-事件轴P0七构造IS六门诊断-测试质量.md`（31,236 B / MD5 `5c465f32d773d8f1401f96da188914d4` / mtime 2026-12-26 08:39:00）。结论 **FAIL（局部：判据 2 之 A-4）**，10/11 判据成立，结论方向「P0 两轴无独立信号 → C/D 不跑」不变。
- **台账 QA-354 回合**已纯追加（第 86,189 行起）。
- **守门人已受理**（非旧会话动作；13:52 只读复核）：索引 #5056 = 执行中、#5057 = 暂缓。后续由原交付方 R7 同件更正 A-4 一行 → 守门人重过粗评 → 同号 SL-QA-144 复测。
- 旧会话未 commit、未写库、未动索引；SL-QA-144 报告是未跟踪新件，入库归守门人。
- 证据与脚本保留：`/tmp/slqa144r/`（`full4/` 为权威对拍产物、`full3/a4_scale.json` 为 A-4 证据）与 `/tmp/slqa144/rerun.py`（独立重算脚本，28,319 B / `fa6d79c13d787b8822db3dc8ed7f2113`；SL-QA-144 复测时可复用）。#5056 结案前不要删。

### 11.3 已验证状态（SL-QA-145 取件指针，2026-12-26 13:52–13:54 只读实测）

| 件 | 文件（均在 `虚拟团队/流转/`） | size | MD5 | mtime |
|---|---|---|---|---|
| R11 派单件 | `派单-SL-QA-145-路线A_PIT候选审计与路线B_业界信号检索预注册规格-R11-测试质量.md` | 5,956 | `28ca83813393be0b2f21c0d91a02aaf8` | 13:45:25 |
| 被复核交付件（最终版） | `交付-SL-AR-040-路线A_PIT候选审计与路线B_业界信号检索预注册规格-架构.md` | 19,266 | `960f9329c5d5361c1c40e3feb5af9916` | 13:42:11 |
| 粗评（含 §四 R7 重评） | `粗评-SL-AR-040-路线A_PIT候选审计与路线B_业界信号检索预注册规格-守门人.md` | 12,333 | `6d74ced1dfb9a637b3049f7417f66793` | 13:44:54 |
| 原派单（架构） | `派单-SL-AR-040-路线A_PIT候选审计与路线B_业界信号检索预注册规格-架构.md` | 9,387 | `243785dd1beb925e54d36f673d3bf6ec` | 12:41:40 |

- 索引：#5058 = 待复核、#5059 = 已派发。台账：`SL-344` 在第 86,378 行；`^## 回合 QA-356` 0 命中（回合号可用）；台账 8,280,024 字节。HEAD = `197ca8c`。
- 尚无 `复核报告-SL-QA-145-*`；`/tmp/slqa145r/` 不存在。交付方证据目录 `/tmp/opencode/slar040/` 在位（7 项：`a2_block.md`、`ev_dedup.txt`、`ev_family_probe.txt`、`ev_five_tables.txt`、`ev_industry_citations.txt`、`ev_routeB_research.txt`、`rb/`）——**内容未读、未验**。
- 纲领版本：`cd 虚拟团队/纲领 && sha256sum *.md`，00–08 九份与 `VERSION.md`（`v2026-12-24.1`）指纹清单逐行一致。新会话仍须自己再跑一遍。
- 以上指纹若与新会话实测不同，说明件在交接期间被改过：以现文件为准，并在报告里登记。

### 11.4 下一步立刻执行（新会话，按顺序）

1. 按 `AGENTS.md` §〇 启动模板以 `<测试质量>` 走完第 1~8 步（含第 8 步指纹），再跑 `python3 scripts/doc_maintenance_check.py`（本机无 `python` 命令）。
2. **取件自检五要素**：派单件 MD5 须 = 上表 `28ca8381…`；被复核单 #5058；判据 11 条、主题为「路线 A PIT 候选审计 + 路线 B」；产物前缀 `/tmp/opencode/slar040/`；报告名见派单第 7 行。任一不符即停（防复核错单，先例 SL-QA-142/143）。
3. 读派单全文（37 行）、交付件全文、粗评（C-1~C-4）、原派单、台账 `AR-147 / AR-148 / AR-149` 与 `SL-342 / SL-344` 回合。
4. 独立重算落 `/tmp/slqa145r/`：全表 PIT/覆盖率数字、五张补充表、全量去重（含 SL-DEV-059 六候选名）。主库/两融库只读 `mode=ro`，各表先 `PRAGMA table_info` 认日期列；路线 B 三篇 DOI（`10.1002/for.3197`、`10.1080/00036846.2024.2387365`、`10.1080/13504851.2022.2115445`）须自己查 Crossref / OpenAlex 核验（本机能否直连未验证，先探通），不得采信交付件转述。
5. 写报告 → 机检（首行模式、首屏字面、`validate_evidence_matrix`）→ 会话正文回执。
6. **QA-356 回合由谁落，开工时先定**：派单第 7 行预留「R11 回合号 QA-356」，判据 11 又写「不改交付件/台账/其他文件」。先例是测试/质量自记 QA 回合且只许纯追加（QA-351/353/354 均如此）；以 `虚拟团队/agents/tester.md` 与派单原文为准。判不准就在回执里写明「回合未落、待守门人裁定」，不要改台账其他内容。

### 11.5 关键约束与已排雷事项

- **硬规矩（派单原文）**：只读；不写库；不访问分钟库（禁全表扫/`count(*)`/`integrity_check`）；不复制生产库；不构造因子；不跑 OOS/`--official`；不消耗 R3；不改交付件/索引/其他文件；不写 `交付-*`；不判 gate；`data/` 不入 git；禁 `git add .` / `-A`、不自行提交。
- **来文须回原文核对**：上一单旧会话把一处处置错引成「按派单」，交付前才纠正。报告里凡写「按派单「…」」「按用户拍板」，先 grep 原文逐字核。
- **台账追加（如需）**：追加前把台账复制到 /tmp、加上候选回合，用 `three_read.read_ledger(tid, override=副本)` 空跑判级；闸门写 `H=$(grep -c '^## 回合 QA-356' 台账 || true)`——`grep -c` 命中 0 时退出码 1 会截断 `&&` 链且零输出（旧会话踩过，未造成写入）；追加后核 `wc -c` 增量 = 正文字节数、`git diff --numstat` 删除数 0。
- **报告机检**：首行 `^#\s*复核报告：SL-QA-145`（单号后不能紧跟字母数字）；`## Evidence Matrix` 须字面二级标题，E 单元为裸 `E1`…；size/MD5 落报告后复算。
- **长跑脚本**：别自加 `timeout` 包长任务（会在保存前被杀、零产物）；循环内不要 `setdefault(k, np.full(...))`；用 `run_in_background`。
- **复现得了交付数字 ≠ 交付正确**：除数字对拍外，核预注册前置条件；对拍残差先归因（浮点并列敏感、输入面板依赖库快照、样本并集口径）再定性。
- **策略线单不建骨架卡**：不造 `DONE_*.md`、不走票盘；回执 = 会话正文 + 报告文件。
- 更多环境坑见记忆 `fusiontrade-env-hazards`（例：中文文件名通配会假报不存在，判存在用 `find`；`daily_market_cap` 按 trade_date 单列过滤是全表扫，须 code 分块）。

*测试/质量（旧会话）· 2026-12-26 · 交接*

## 12. 策略线守门人跟踪补记（2026-12-26 15:05）

- **用户口径（2026-12-26 15:05 原话）**：「等新自流转方案完善后再进行切换，继续跟踪任务单进展，有问题及时解决，需要我手动推进的及时汇报」。即**策略线暂不建骨架卡、不切自流转**，维持守门人直投角色会话 + 会话正文回执；等 DS 线新自流转方案验收通过后再评估切换。
- **自流转现状核实**：骨架层支持 SL-*（`orchestrator/v1/state_map.py:107` 线别判定，历史 `tasks/done/SL-DEV-053/054/055`、`SL-DE-141`、`SL-AR-031/032` 有卡走过 advance），但当前 check/dev/test-review/pm-review/hold 活跃阶段 **0 张 SL 卡**。
- **会话排雷**：
  1. 旧 QA 会话 `sess_1a16490f…` 收到 SL-QA-145 提示词后被「跨日交接」钩子拦截，写了 §11 后待命、**未开工**；已新建真独立 QA 会话 `sess_91787652-019d-4286-b0ab-87c6e6910216` 重投 11 判据 + 取件自检五要素，现 running。
  2. 数据工程会话 `sess_c5bf7f6c-a993-4c74-a74a-931d77fbd0a1` 探针全跑完（`data/slde144/` 下 T1a/T1b/T2/T2b/T3/T4/T4b/T9 与 `T9_finalize.json` 14:22 落盘、`db_md5` 前后一致证明零写库）但停在 `needs_attention` 未写交付件；已推其按派单 §四落盘 `交付-SL-DE-144-…md`，现 running。
- **R11 关注点（QA 正在核，勿预设定论）**：测试/质量在判据 6 发现「同日口径 250~400 只」与 SL-DEV-059「30 日 as-of 窗口 799~1,420 只」口径不一致，正在判断是否影响「无新轴可试」结论。
- **下一步立刻执行**：任一产物落盘后做受理检查 + 粗评；SL-DE-144 粗评过则放行 R11 SL-QA-146（#5061）；SL-QA-145 报告按 `纲领/01` 处置（PASS/PASS_WITH_CAVEAT → 结案评审；FAIL → 退回架构）。若任一会话再次停 `needs_attention` 或连续 30 分钟无新产出，直接在本会话正文向用户汇报是否需要手动推进。

---

## 13. PM 系统线交接（2026-12-26 15:20 · PM-1628~1633）

### 13.1 目标与验收
把「派单→出票→唤醒→领票→交付→粗评→R11→结案」自流转跑稳（用户：优先级最高，别再打补丁）。
验收口径：两单真跑全程无人工贴提示词；失败有出口；三源（索引/台账/卡片）一致；R11 独立复核 PASS。

### 13.2 已结案并入库（commit `5cb23f1`，34 文件 / +4257 −33）
- **DS-DEV-361 (#706) + DS-QA-347 (#711)**：通道 oneshot 链恢复 + MSG_POLL 角色化 + poll_sent 落 channel/attempts/pid；R11 PASS_WITH_CAVEAT 接受。
- **DS-DEV-363 (#710) + DS-QA-348 (#712)**：自流转过程可见（`scripts/task_progress.py` 只读进度视图）+ 14 单测；R11 PASS_WITH_CAVEAT 接受；patch 2 文件已入主仓。
- **PM 自做热修（同批入库）**：`sign_gate.py` QA 复核报告首行「# 复核报告」受理分流（原无此分支，QA 单恒被打回 dev）；`queue_ticket.py` C-2 seal 改 clean HEAD 归档校验。
- **验证**：`orchestrator/v1` 全量 617 passed（提交时）；`scripts/test_dev361_unit.py` 27、`test_dev363_unit.py` 14；全链路日志：361 12:34→13:01、363 13:24→13:43、713 14:05→14:06 均自动唤醒领票。
- **未入库**：`虚拟团队/05-台账.md` 与 `虚拟团队/流转/00-任务闭环索引.md`（混有策略线在途回合，按「谁提交谁整文件带走」未代背）；`HANDOFF.md`、PM-1629~1633 台账回合待下次提交。

### 13.3 在办：DS-DEV-713（#713 · 自流转机制缺陷修复）
- 派单：`虚拟团队/流转/派单-DS-DEV-713-自流转机制三处缺陷修复-开发.md`（§二 D-1/D-2/D-3 + §七 D-4，T1–T12）。
- **attempt 1（pid-216546）** 15:06:03 撞 `ROLE_TIMEOUT[dev]=3600s` 被杀，未 seal；留下可用 WIP（D-1/D-2/D-3 已实现、`_evidence/DS-DEV-713/T1..T7` 7/7 PASS、`scripts/queue_sandbox_t713.py`）。WIP diff 备份 `/tmp/dev713_wip_1507.patch`（`981982dd…`）。
- **PM-1632**：派单 §七 R7 追加（WIP 清单 + 禁 revert + D-4 + T8–T10）；`queue_ticket return` → attempt 2 入 inbox → 50 秒后自动唤醒领票。
- **attempt 2 进行中**（session pid-226487，15:17:27 领票，lease 17:17:27）：D-4 已实现（`return_dead_claimant`），dev 在 `queue_ticket._session_claimant()` 修了风暴根因（claimant 取最外层含 zcode 的会话进程）；T8/T9/T10 证据已落。**交付件仍为占位骨架**（截至 15:20），patch 已出、未 seal。
- **下一步立刻做**：盯 `虚拟团队/流转/_queue/outbox/DS-DEV-713.2/` 的 DONE → 粗评（核 T1–T12 + 占位符闸门 + 621 全量）→ 派 R11 → 结案 → 点名 add 提交（含 `sign_gate.py`、`test_sign_gate.py`、台账/索引/HANDOFF）。

### 13.4 PM 自做（PM-1633，未入库）
- `orchestrator/v1/sign_gate.py` +35：占位符机检 `_placeholder_fails()`（整行/整格占位 + `need to compute after final`；不认引述）；QA 三必答标记放宽为「数据口径/指标来源」子串。
- `orchestrator/v1/test_sign_gate.py` +4 单测；全量 **621 passed / 91 subtests / 0 failed**。

### 13.5 关键约束与已排雷
- **D-4 风暴风险**：`claimant` 若写成 claim 进程自身 pid，下一轮判死→回盘→重领，配合 D-1 冷却穿透会每分钟起一个 session。**实测 15:12–15:17 发生 6 次**，dev 的 `_session_claimant()` 已修。粗评必须核「15:17:27 后无新 `return_dead_claimant`」。
- **禁 revert dev WIP**：`scripts/queue_monitor.py`、`scripts/queue_ticket.py`、`orchestrator/v1/orchestrator.py`、`scripts/test_dev361_unit.py` 里的改动是 713 的产出，`git checkout --` 会毁掉。
- **超时 < 租约**：`ROLE_TIMEOUT=3600` < `LEASE_HOURS=2.0`，worker 死后票最长挂 1 小时（D-4 要解的就是这个）。
- **占位符闸门误杀**：只认整行/整格占位，真实在案件有规则引述（「占位残留『（占位）』：否」）不得拦。
- **共享文件**：`05-台账.md`/`00-任务闭环索引.md` 含策略线在途回合，整文件带走有风险，提交前先看 diff 归属。
- **git**：禁 `git add .`/`git add -A`；`data/` 永不进 git；点名 add 后反向核验暂存区无他单文件。
- **SL 线**：策略线未上自流转链（SL 卡 `card=None`），守门人等新方案稳定后再切换；本轮不动 SL。


## 13. 策略线守门人补记（2026-12-26 16:13）

### 13.1 已完成并验证（勿重做）

1. **SL-QA-145 R11 受理（SL-345）**：报告 `复核报告-SL-QA-145-…-测试质量.md` 34,810B/`d752a8a9747f791f11cbf15ff6c64599`/15:09，三指纹齐、机检 `(True,[])`、10/11 成立，**判 FAIL（局部判据 7）**。#5058 SL-AR-040 退回执行中（已投架构返工提示词，会话 `sess_3872c1bb`，16:12 恢复 running）；#5059 SL-QA-145 复核通过。
   **失败实质**：A-2「无新轴可试」对 B/C 族只用同日口径（中位 32/42/49/8），未用 B 族准入的 **30 日 as-of 窗口**口径。R11 独立复算 30 日窗口：大宗 369/涨停 403/龙虎榜 466/炸板 263（中位只数），≥50 期数 200~204/204。**「无新轴可试」对 B/C 族不成立，勿再引为定论。**
2. **SL-DE-144（#5060）三源齐 + 粗评 PASS_WITH_CAVEAT（SL-346）**：交付件 44,886B/`d4cecff4f7402c9fe026b85b007715f9`；**DE-308 台账回合由守门人代落**（数据工程会话三次停 `needs_attention`，内容取自交付件原文）。守门人 10 项独立亲核全一致。#5060 → 待复核；#5061 → 已派发。
   **关键更正**：①席位历史 250~260 万行、2005 起、**不需 Windows 同步**（东财本机直达）；②两融缺口真值 **20.1 万行**（09-23~11-05 共 26 日全部不足量 + 11-09~12-21 共 31 日整日缺失），**7 万行口径更正**，且**不需 Windows 同步**；③`as_of` = **次一交易日**（9,418/9,418，交付件正确）。
3. **粗评件**：`粗评-SL-DE-144-龙虎榜席位历史与两融缺口等数据可补性探测-守门人.md`（C-1~C-5）。

### 13.2 下一步立刻执行

- **SL-QA-146 R11（回合 QA-357）已投递**：独立新会话 `sess_663a31dd-da72-4449-a63a-20d6f67201f6`（SL-QA-145 的会话已 idle，按 R11 套路必须当日新建会话，勿复用旧 idle 会话）。等报告落 `虚拟团队/流转/复核报告-SL-QA-146-…-测试质量.md`，届时按 `纲领/01` 处置（PASS/PASS_WITH_CAVEAT → 结案评审；FAIL → 退回数据工程）。
- **SL-AR-040 R7 返工**：等架构会话 `sess_3872c1bb` 交付件更新（现 19,266B/`960f9329…`，更新后即重评；预计改 30 日窗口分层结论 + QA-C1~C6 并入 + 首部回合号改 AR-150）。

### 13.3 排雷（已踩）

- **数据工程会话 `needs_attention` 反复卡住收尾**：探针全跑完但台账回合不写。处置=守门人按交付件原文代落台账（仅台账，不代写交付件/复核报告），并在台账回合首部注明代落原因。
- **`库内 max(trade_date)=2026-11-06 与两融缺口并存不矛盾**：缺口在 09-23~11-05 不足量段 + 11-09~12-21 整日缺失段，库内最后正常日是 11-06；勿据此误判口径。
- **`as_of` 复算勿用「as_of 是否等于当日明细」判断**，须判「as_of 之后是否存在次一交易日明细」。
- **跨日交接钩子会劫持 idle 角色会话**：投 R11 到旧 idle 会话 → 钩子反复注入 → 会话转写 HANDOFF 零产出。**R11 一律投当日新建会话**，提示词写明「跨日钩子属误触发、忽略、不要写 HANDOFF」。

---

## 14. PM 系统线交接（2026-12-26 17:18 · PM-1634~1636）

### 14.1 任务目标与验收口径
把「派单→出票→唤醒→领票→交付→粗评→R11→结案」自流转跑稳（用户：优先级最高）。
验收：两单真跑全程无人工贴提示词；失败有出口；三源一致；R11 独立复核通过后才结案；R11 FAIL 必须退回返工。

### 14.2 已完成改动
- **commit `5cb23f1`（已入库）**：361/347/363/348 四单结案（oneshot 链 + 过程可见工具 + C-2 seal 修复 + sign_gate QA 分流），34 文件 / +4257 −33。
- **未入库（工作区，随 713 结案批次提交）**：
  - `orchestrator/v1/sign_gate.py` + `test_sign_gate.py`：**PM-1633 占位符闸门**（整行/整格占位 + `need to compute after final`；不认引述）+ QA 三必答放宽为子串；4 新单测。
  - `scripts/queue_monitor.py` / `scripts/queue_ticket.py` / `orchestrator/v1/orchestrator.py` / `scripts/test_dev361_unit.py` / `scripts/queue_sandbox_t713.py`：**DS-DEV-713 的 D-1~D-4 实现**（dev attempt 2）。
  - `orchestrator/v1/tests/test_r11_exempt_channel_083.py`：dev 为适配 D-2 改的 J2 负向样本（**当前漏在 patch 外，返工要补进 patch**）。
  - 文档：713 派单（含 §七 R7）、粗评、R11 派单、复核报告；台账 PM-1628~1636；索引 #710–#714；卡片。

### 14.3 已验证状态
- `pytest orchestrator/v1 -q`（工作区，含全部未提交改动）：**621 passed / 91 subtests / 0 failed**。
- `pytest scripts/test_dev361_unit.py -q`：**33 passed**；`_evidence/DS-DEV-713/T1–T13` 13 件全 PASS。
- 713 patch clean-HEAD `git apply --check` **rc=0**（5 文件 / +872 −15 / MD5 `0ef5b8a7…`）。
- **R11 DS-QA-349 = FAIL（C8）**：干净 HEAD 617 passed/0 failed；HEAD+patch **616 passed/1 failed**（`test_r11_exempt_channel_083.py::TestJ2NoRegression::test_no_keyword_keeps_old_path`）。PM 已亲核：dev 改了该测试但没打进 patch。
- D-4 风暴：`return_dead_claimant` 6 次全在 15:12–15:17（修复前），15:17:27 后零新增。

### 14.4 下一步立刻执行
1. 盯 `虚拟团队/流转/_queue/outbox/DS-DEV-713.3/`（返工票 17:16:38 已自动出票，attempt 3）→ DONE 到账。
2. 返工核验点：patch **必须包含** `orchestrator/v1/tests/test_r11_exempt_channel_083.py`；重跑双树 C8（HEAD vs HEAD+patch，`^FAILED` diff 为空）；重新 seal。
3. 再派 R11（新单号，勿复用 DS-QA-349；该单报告已是 FAIL 结论留档）→ PASS 后结案 #713、#714。
4. 结案同批点名 add 提交：713 patch 5+1 文件、`sign_gate.py`/`test_sign_gate.py`（PM-1633）、台账/索引/卡片/本 HANDOFF。禁 `git add .`；`data/` 永不进 git。
5. 提交前反向核验暂存区：零 `data/`、零 SL-*、零 #5056–5061 夹带（台账/索引两份共享文件混有策略线在途回合，按「谁提交谁整文件带走」处理）。

### 14.5 关键约束与已排雷事项
- **禁 revert dev WIP**：`queue_monitor.py`/`queue_ticket.py`/`orchestrator.py`/`test_dev361_unit.py`/`test_r11_exempt_channel_083.py` 是 713 产出，`git checkout --` 会毁掉。
- **patch 完整性**：改了树里的测试就必须打进 patch，否则 clean-HEAD 必红（本次 C8 实证）。
- **超时 < 租约**：`ROLE_TIMEOUT[dev]=3600` < `LEASE_HOURS=2.0` → worker 死后最长 1 小时死票（D-4 已解；3600s 偏短另记技术债）。
- **D-4 探活口径**：claimant 必须是**会话宿主**（沿父链取最外层含 `zcode`），写 claim 子进程自身 pid 会触发「每分钟回盘+重唤醒」风暴（15:12–15:17 实证 6 次）。
- **占位符闸门**：只认整行/整格占位与 `need to compute after final`；真实在案件有规则引述（「占位残留『（占位）』：否」），宽松匹配会误杀。
- **QA 单受理**：`sign --step accept` 走 `sign_gate`，QA 报告首行 `# 复核报告：<tid>` 已加分派（PM-1629）；QA 单不要再签 `r11` 子步（会自派第二张 R11 票，D-2 已修）。
- **SL 线**：策略线未上自流转链（SL 卡 `card=None`），守门人等新方案稳定后再切换；本轮不动 SL。
- **git**：禁 `git add .`/`git add -A`；点名 add 后反向核验暂存区无他单文件。

### 14.6 状态快照（2026-12-26 17:27 复核）
- **DS-DEV-713 返工中**：attempt 3 票 `_queue/claimed/dev/DS-DEV-713.3.md`，claimant `pid-256808`，17:17:27 领票，lease 19:17:27；交付件/patch 尚未更新（仍为 attempt 2 版 15,419 B / 51,671 B）。
- **卡片**：`tasks/dev/DS-DEV-713.json`（返工态）、`tasks/check/DS-QA-349.json`（R11 已出 FAIL 报告，等 713 返工后重派）。
- **索引**：#713 执行中、#714 已派发（R11 报告已到账，结论 FAIL，勿据此结案）。
- **未提交**：713 代码 5 文件 + `test_r11_exempt_channel_083.py` + `sign_gate.py`/`test_sign_gate.py` + 文档/台账/索引/卡片，等返工 R11 PASS 后一批点名提交。

## §14 · 2026-12-26 18:25 状态（守门人）

- **已结案**：SL-DE-144（#5060）+ SL-QA-146（#5061），R11 PASS_WITH_CAVEAT（10/10），交付件 55,017B/`e074e2fa`；C-1~C-6 处置；commit `e252b25` + `SL-352` 指纹自更正已推 gitea。
- **待复核**：SL-AR-040（#5058）R7 返工交付件 50,840B/`6ce6e055`；粗评 SL-350 PASS_WITH_CAVEAT；守门人独立复算 R-1 十项全对；R11 SL-QA-145 R2 首稿伪证已判废（`.rejected`）。
- **待复核**：SL-DEV-064（#5056）R11 R2 PASS_WITH_CAVEAT（21,001B/`44d4a5be`）；C-1 文字公式方向反、C-2 新脚本未入 patch、C-3 §十三.5 归因；#5057 复核通过；待 DEV-124 文档+patch 返工后结案。
- **阻塞**：app 角色会话通道失效——`CreateSession` 新建会话状态恒 `unknown`，对既有 idle 会话 `SendToSession` 返回 `proto.sessionNotFound`；连通性测试会话 `sess_76d047be` 30s 后仍 unknown。需用户重启/重连 ZCode app host 后才能继续投递 QA-145 R2 与 DEV-124 返工。
- **下一步**：通道恢复后 ①重投 QA-145 R2（含真实探针 `/tmp/slqa145r2/`、实算 MD5、机检 True、全期中位 284/550.5/369/446.5/60.5）；②重投 DEV-124（C-1 文字公式、C-2 patch 补脚本、C-3 归因）；③两份报告受理后结案评审；④席位回补单四项口径裁定。

### 14.7 状态快照（2026-12-26 20:07 · 汇总）
- **713 attempt 3 已交付并 accepted**：交付 17,833 B / `08a4e075bcd2811fc5d75cfaec598e8d`；patch **53,664 B / `941c132f54b2088160483284833b80d5`（6 文件，含 `test_r11_exempt_channel_083.py`）**；DONE 251 B（17:42:07 seal，18:44:04 accepted）。卡片 `pm-review`（`hold=await_sign`）；索引 #713 仍「执行中」（PM 尚未写粗评回合）。
- **C8 已修且 PM 独立双树复验通过**：HEAD 617 passed/0 failed、HEAD+patch **617 passed/0 failed**，diff 空；patch clean-HEAD apply rc=0；accept 闸门 `(True, [])`。证据 T14-c8-rework.md（PASS）。
- **新缺陷 D-5（attempt 3 seal 后暴露）**：17:44:01 `return_dead_claimant` 把**已盖章**的 claimed 票退回 inbox，17:44:47 被重复领取 → 重复唤醒。dev 于 18:43 在 `scripts/queue_monitor.py` 加了 `release_sealed_claimant`（22 行，工作区有、**attempt 3 patch 未含**），`_evidence/DS-DEV-713/T15.md` 仍是「骨架（待真跑填充）」。
- **未提交清单**：713 patch 6 文件 + `sign_gate.py`/`test_sign_gate.py`（PM-1633）+ `queue_monitor.py` 的 D-5 改动 + 文档/台账/索引/卡片/HANDOFF。提交前注意 D-5 与 T15 骨架是否单独收口。
- **队列异常**：18:44:04 有一条 `DS-QA-348` 第 2 次 rejected（旧残留票体检），非 713 域，不影响本线。
- **在办 7 张**（`task_progress.py --all`）：DS-AR-077（hold_drift）、DS-DEV-713（hold_await_sign）、DS-QA-349（hold_await_done）、SL-AR-040/SL-DEV-064/SL-QA-144/SL-QA-145（策略线，守门人自管）。

### 14.8 状态快照（2026-12-26 20:55 · 713 第 3 次粗评 + 新 R11 + D-5 立单）
- **713 attempt 3 粗评 = PASS_WITH_CAVEAT（PM-1637）**：accept `(True,[])`、矩阵 `(True,[])`、clean-HEAD apply rc=0（6 文件含 `test_r11_exempt_channel_083.py`）、**PM 亲跑双树 C8：HEAD 617 passed/0 failed、HEAD+patch 617 passed/0 failed**、证据 T1–T14 全 PASS；已 `sign --step accept`。索引 #713 → **待复核**。
- **新 R11 = DS-QA-350（#715，已派发）**：PM-1638；C1–C13（重点 C8 双树 + 083 六例全过；C13 排除 D-5 范围）。**20:54:20 自动领票**（pid-285983，lease 22:54:20）。
- **D-5 立单 = DS-DEV-714（#716，已派发）**：PM-1639；T15-1..T15-5；**patch 基线=HEAD+713patch、只含 D-5 增量**（`release_sealed_claimant`）；证据落 `_evidence/DS-DEV-714/` 并把 `_evidence/DS-DEV-713/T15.md` 骨架填实。**20:54:18 自动领票**（pid-285984，lease 22:54:18）。
- **提交顺序（重要）**：先 713 结案 + 提交（713 patch 6 文件 + `sign_gate.py`/`test_sign_gate.py` + 文档/台账/索引/卡片）；再 714 结案 + 提交（仅 D-5 增量）。**713 的提交不得带入工作区 18:43 的 D-5 改动**。
- **R11 报告到账后**：713 结案评审 → patch 入主仓 → 索引 #713/#714 结案；714 报告到账后同样走粗评/R11（若判 P0 需复核）→ 结案。

## §15 · 2026-12-26 21:00 · SL-356 结案落盘

- 已完成：SL-AR-040(#5058)+SL-QA-145(#5059) 结案，commit 8d0c0b2 已推 gitea。R11 PASS_WITH_CAVEAT 11/11；交付件 50,840→52,359B（R7 C-R2-1~C-R2-4 同件追加，正文前 50,840B 不动）。
- 索引：#5058/#5059 → 结案。
- 待办：SL-AR-041 草稿保留，等自流转新方案稳定后再派；预注册送验（m=2，C-1+C-2，α=0.025）待后续裁定/送验。
- 无敏感信息；grep -c '密码\|Token\|私钥' = 0。

## §16 · 2026-12-26 21:52 · PM 系统线状态（713 批次已入库，714 attempt 2 在跑）

### 16.1 已完成并入库（勿重做）
- **commit `e714534`**（27 文件 / +2251 −27）：DS-DEV-713（#713）patch 解出 6 文件 + PM-1633 的 `orchestrator/v1/sign_gate.py`/`test_sign_gate.py` + 文档/台账/索引/卡片/HANDOFF。
- **结案**：#713 DS-DEV-713、#714 DS-QA-349（FAIL C8 留档）、#715 DS-QA-350（R11 PASS，报告 8,437 B / `3c1d88ab5ec73b68b2dd940a34b2023f`）。
- **D-5 刻意未入库**：staged `queue_monitor.py` 内 `release_sealed_claimant` 命中 0；D-5 由 #716 DS-DEV-714 承接。
- 台账已补 PM-1640（结案评审）/PM-1641（入库）/PM-1642（714 重发）；QA-350 outbox 里误写的 713 交付件/patch 副本已删（只留报告 + DONE）。

### 16.2 在跑：DS-DEV-714（#716 · D-5 已盖章票重投收口）
- attempt 1 于 21:19:04 被受理闸门拒收（基线 `HEAD+713patch` 当时不成立）。713 入库后干净树 `git apply --check` **rc=0**。
- **attempt 2 已重发并自动投递**：inbox `DS-DEV-714.2.md` → 21:49:33 claim（claimant pid-292507，lease 至 23:49:33），**无人工贴提示词**。
- 卡在 `pm-review/accept`；索引 #716 = 已派发。交付后按：粗评（验 patch 仅 D-5 增量 / clean-HEAD apply / C8 双树）→ R11 → 结案 → 只提交 D-5 增量。

### 16.3 下一步
1. 盯 `_queue/_log/2026-12-26.jsonl` 的 `DS-DEV-714`：seal → accepted；若 23:49 租约前无 seal，按 D-3/D-5 规则处置（先看卡状态，别盲回盘）。
2. 714 结案后：`git add` 仅 `scripts/queue_monitor.py`（D-5 段）+ `scripts/queue_sandbox_t714.py` + 文档/台账/索引/卡片。
3. 之后评估 SL 线接入（守门人待自流转稳定后切换）；DS-AR-077（#693）旧 drift 仍未处理，不属本批。

### 16.4 约束（沿用）
禁 `git add .`/`-A`；`data/` 不入 git；禁复制生产库；分钟库只读 URI；禁在 `虚拟团队/**` 上做 QA 探针写入；HANDOFF 零敏感信息。

## §17 · 2026-12-27 00:10 · DS-DEV-714 交付 + 粗评 + R11 已派出

### 17.1 已完成（勿重做）
- **attempt 2 假交付已判废**：2,995 B = 派单文件副本（首行 `# 派单 ·`、无 patch/矩阵/三必答），闸门 5 项 FAIL，票在 `_queue/bad/DS-DEV-714.2.md`。
- **attempt 1 产物完整可用**：`_queue/outbox/DS-DEV-714.1/`（交付 8,034 B / patch 14,485 B / DONE 255 B），当时唯一 FAIL = 基线时机（713 未提交）。
- **派单 §八 追加**（PM-1643）：attempt 3 只许复用 attempt 1 产物 + 追加 §九 R7 基线更新 + seal；23:22:36 重发 → **23:26:49 seal / 23:27:04 accepted**，交付 8,679 B / `c168a0f6…`、patch `5c9395c2…`。
- **PM-1644 粗评 = PASS_WITH_CAVEAT**（`流转/粗评-DS-DEV-714-已盖章票重投收口-PM.md`）：PM 亲跑干净树 apply rc=0（sandbox 解出 `7a582471…`）、`_routed_attempt` 0 命中（仅 D-5）、证据 E1–E5 MD5 5/5、**C8 双树 621/621 且 `^FAILED` diff 空**、闸门 8/8。CAVEAT C-1~C-4 均非阻断。
- **卡片**：`sign accept` + `sign review` 已签（pm-review → r11 子步）。
- **索引**：#716 待复核；**#717 = DS-QA-351（R11，已派发）**；**#718 = DS-DEV-715（暂缓）**。
- 台账补 PM-1643~1646。

### 17.2 在跑
- **DS-QA-351（#717）**：00:06:09 发票 → **00:07:21 自动领取**（pid-301006，lease 02:07:21），**无人工贴提示词**。基线 `e714534`。

### 17.3 下一步
1. 等 QA-351 报告（`_queue/outbox/DS-QA-351.1/` + DONE）→ 抽样亲核 → 结案 #716/#717 → **只提交 D-5 增量**（`scripts/queue_monitor.py` 的 D-5 段 + `scripts/queue_sandbox_t714.py` + 文档/台账/索引/卡片）。
2. 714 提交后再派 **#718 DS-DEV-715（T16 归属）**：`_routed_attempt()`+`route_round()` attempt 感知幂等（工作区 18:43 起、注释标 `DS-DEV-713 T16`，不在 713/714 patch 内）→ 交付补测或回退，二者取一。
3. 之后评估 SL 线接入。

### 17.4 约束
同上：禁 `git add .`/`-A`；`data/` 不入 git；禁复制生产库；分钟库只读 URI；HANDOFF 零敏感信息。

## §18 · 2026-12-27 00:35 · 714 结案入库 + 715（T16）已派单

### 18.1 已完成并入库（勿重做）
- **commit `ad1e2c2`**（16 文件）：DS-DEV-714（#716）结案 + DS-QA-351（#717）结案。含 714 patch 解出（`scripts/queue_monitor.py` D-5 3 hunk +29 −0、新文件 `scripts/queue_sandbox_t714.py` +276）、流转 6 件、台账/索引/卡片/HANDOFF。
- **R11 = DS-QA-351（#717）PASS_WITH_CAVEAT 13/13**：报告 8,608 B / `aca540f56982fb6740cf44d682f0331f`；回执 00:24:01 seal / accepted。
- **粗评 PM-1644 / 结案评审 PM-1647**：C8 双树 621/621（diff 空）、clean-HEAD apply rc=0、仅 D-5、证据 MD5 5/5。
- **CAVEAT**：C-1 行数自述 +24 vs numstat +29（留档）；C-2 dev 沙箱 5 failed vs 亲跑 621/0（失败集同构）；C-3 T16 未归属 → #718；C-4 两次拒收非 D-5 问题；**C-5 QA-351 矩阵 E1/E3/E4/E5 占位（`(见下)`/`(probe log)`/`T02:xx`）+ `/tmp/qa351` 已清 → 门禁缺口登记**（`check_delivery` 只查列名不查值；`sign_gate._placeholder_fails` 不识别这类占位）。
- **T16 分离验证**：提交后 HEAD `queue_monitor.py` 内 `_routed_attempt` = 0；工作区仍含 T16（`+19 −2`）。

### 18.2 在跑
- **DS-DEV-715（#718）T16 归属收口**：已派单（PM-1649），票 `inbox/DS-DEV-715.1.md` 由 advance 自动出票，等值班员投 dev；基线 `ad1e2c2`；T16-1..T16-5；**交付补测 或 回退 二选一**。

### 18.3 下一步
1. 盯 715：claim → seal → 粗评 → R11 → 结案 → 提交（T16 增量 + 派单件）。
2. C-5 门禁缺口（可选改进）：`check_delivery` 矩阵值校验 / `_placeholder_fails` 扩占位模式（`(见下)`/`(probe log)`/`T02:xx`）。
3. 之后评估 SL 线接入。

### 18.4 约束
禁 `git add .`/`-A`；`data/` 不入 git；禁复制生产库；分钟库只读 URI；HANDOFF 零敏感信息。

## §19 · 2026-12-27 12:30 · 715 交付 + 粗评 + R11 派出；三个机制缺口登记

### 19.1 已完成（勿重做）
- **DS-DEV-715（#718）attempt 1**：00:33:03 auto_issue → 00:34:43 claim → 00:42:04 accepted（**全自动，0 人工贴提示词**）。交付 6,927B/`63349363…`、patch 8,071B/`4c2f3c1f…`（`queue_monitor.py +19 −2` + 新测试 `+129`）、证据 E1–E5 MD5 5/5。
- **PM-1650 粗评 PASS_WITH_CAVEAT**：干净树 apply rc=0；仅 T16 增量；**C8 双树 621 / 627（+6 新测），diff 空**；`sign accept/review` 已签。
- **PM-1650 PM 自做加固（未入库，随 715 批提交）**：`scripts/queue_ticket.py::_check_matrix` 改为逐 occurrence 探测合规七列表头（正文提及「Evidence Matrix」不再假 FAIL）+ 新测试 `orchestrator/v1/tests/test_dev715_matrix_gate.py`（4/4 OK）。
- **卡片接缝恢复**：dev 未走 `seal` 写 `sessions/dev/DONE_`（仅 outbox DONE），monitor accepted 但卡停 `check/await_done`；PM 按既有 `_write_session_done` 补接缝 + 复制交付件/patch 到流转 → `advance` 过 → `pm-review`。
- **索引**：#718 待复核；**#719 = DS-QA-352（已派发）**。台账补 PM-1650/1651。

### 19.2 在跑
- **DS-QA-352（#719）**：12:2x 自动出票 `inbox/DS-QA-352.1.md`，等 QA 领取；C1–C9；矩阵 size/MD5 须实值禁占位。

### 19.3 三个新登记的机制缺口（稳定性评估）
1. **受理后交付件可漂移**：715 `accepted` 00:42:04 < 交付 mtime 00:43:20（714 亦有 8,034→8,679）；受理证据 ≠ 结案证据。建议受理时冻结/比对哈希。
2. **队列 accepted ≠ 骨架卡推进**：`seal` 写 `sessions/<role>/DONE_` 的接缝可被绕过（dev 直接写 outbox DONE 也能被 monitor accepted），卡停在 check/await_done。建议 monitor accept 时强制补接缝或校验。
3. **矩阵单元格值无机检**（QA-351 C-5 + 715 C-3）：`(见下)`/`T02:xx` 类占位放行。矩阵**列名/行**机检已加固。

### 19.4 下一步
1. 等 QA-352 报告 → 抽样亲核 → 结案 #718/#719 → 提交（T16 增量 + PM 自做矩阵闸门加固 + 文档/台账/索引/卡片）。
2. 然后集中补 19.3 三个缺口，再做连续 10 单零人工干预验收，达标后交守门人评估 SL 接入。
3. 约束不变：禁 `git add .`/`-A`；`data/` 不入 git；禁复制生产库；分钟库只读 URI；HANDOFF 零敏感信息。

## §20 · 2026-12-27 14:05 · DS-DEV-716（#720）三处缺口定单

### 20.1 已完成（勿重做）
- **commit `178a4ef`**（16 文件）：DS-DEV-715（#718）结案 + DS-QA-352（#719）结案（T16 route 感知幂等收口；R11 PASS_WITH_CAVEAT；含 PM 自做 `_check_matrix` 逐 occurrence 加固 + 4 单测）。
- **三处缺口定单**：#720 **DS-DEV-716**，状态 **已派发**；派单 `流转/派单-DS-DEV-716-三处接缝机检缺口修复-开发.md`（A 受理时冻结 `.accepted_manifest.json`；B monitor accepted 补 sessions DONE 接缝；C `_check_matrix` 矩阵单元格值机检）。基线 `178a4ef`。
- **queue_ticket.py 恢复**：本批内暂手工改动（matrix 加固尝试）已回退到 `178a4ef` 版本，未入库（无损坏，py_compile 验证通过），由 #720 重新交付。

### 20.2 在做
- **DS-DEV-716（#720）**：等待开发领票（auto_issue 已排）；T16-1..T16-3 判据。

### 20.3 已知未决（不阻塞）
- 矩阵**单元格值**机检缺口（QA-351 报告的 `(见下)`/`T02:xx` 占位）→ 现在属于 DS-DEV-716 C 判据。
- 受理后交付件漂移缺口（accepted 后交付件仍可编辑）→ 现在属于 DS-DEV-716 A 判据。
- monitor accepted 补 DONE 接缝缺口（715 实测触发）→ 现在属于 DS-DEV-716 B 判据。
- 连续 10 单零人工干进验收待 #720/#721（下一步）达标后交守门人评估 SL 接入。
- 历史：旧 QA-350 矩阵 N/A 风格报告已是过渡形态，按 #720 C 判据重做。

### 20.4 约束
禁 `git add .`/`-A`；`data/` 不入 git；禁复制生产库；分钟库只读 URI；HANDOFF 零敏感信息。

## §16 · 2026-12-27 · SL-AR-041(#5062)+SL-QA-147(#5063) 结案落盘

- 已确认并执行结案：R11 PASS_WITH_CAVEAT（C1–C8 无阻断，机检 `(True,[])`，7 件证据 MD5 一致）；R7 同件追加 18,820→20,723 B（正文前 18,820 B 不动），消化 CAVEAT-1/3/4/6、登记 2/5。
- 索引 #5062/#5063 → 结案；台账 SL-357 + 流水已落；commit `91cff1a` 已推 gitea。
- 下一步：SL-DE-145 席位历史回补执行单按四项裁定 + 11 条验收判据另立（待派发）；未派发单仍等自流转方案稳定后再派。

## §21 · 2026-12-27 19:00 · PM 系统线状态（716/353 已结案并推 gitee；进度板上线）

### 21.1 已完成（勿重做）
- **DS-DEV-716（#720）+ DS-QA-353（#721）已结案**，commit `bf28e5d` 已推 origin(gitee)（`git log --oneline -2` 可验）。
  R11 PASS_WITH_CAVEAT 11/11；C8 双树回归 536→552 passed、0 FAILED/ERROR；零写库；证据 MD5 5/5。
  交付件 R7 注记只追加尾部（正文 5,256 B `396374b2…` 未动）。
- **A/B/C 三处缺口修复已入库**：A 受理时冻结 `outbox/<tid>/<att>/.accepted_manifest.json`；
  B `route_round` accepted 后补写 `orchestrator/v1/sessions/<role>/DONE_<tid>.md`；
  C `_check_matrix` 校验 E1–E5 行 mtime/size/MD5 实值。
- **自流转进度可见性（PM-1656）**：`scripts/queue_monitor.py` 每拍重写 `虚拟团队/流转/_queue/STATUS.md`
  （git 忽略；在办/待领/已交付未受理/待验收与死信/最近事件）；`MSG_POLL` 首行带角色标签
  `【待办盘·<角色名>】`（仍不带单号）。7 单测 + 相关面 109 passed。
- 清理：`/tmp/dev716a`、`/tmp/dev716clean` 已 `git worktree remove --force` 并删目录。

### 21.2 在做 / 下一步
- **连续 10 单零人工干预验收**（下一步第一件事）：指标＝唤醒成功率、有效开工率、完成率、误唤醒率=0、收尸时限；
  观测面＝`虚拟团队/流转/_queue/STATUS.md` + `orchestrator/v1/state/queue_monitor.log` + `_queue/_log/<date>.jsonl`。
  达标后交守门人评估策略线接入。
- 后续单（不阻断）：B 透传 `repo_root`（worktree 场景）、A 按角色 `DOC_GLOB` 扩展 manifest 收录面、台账 NUL 清洗。

### 21.3 已知未决
- **SL-DE-145 反复 seal_fail**（策略线，归守门人）：18:31/18:34/18:36 三次 `seal_fail`
  （交付目录存在 / 交付文件存在>200B / 首行前缀 / Evidence Matrix 七列 / 三必答），领票进程死亡 →
  18:54 自动回盘重投、新会话重领（attempt 仍 1）。回盘链路正常，需核派单里的交付落点口径
  （seal 只认 `_queue/outbox/<单号>.<次数>/`）。
- 遗留：`orchestrator/v1/tasks/rejected/DONE_DS-DEV-716*.md`、`state/rejected_DS-DEV-716.json`
  属运行时留痕未随批提交（按惯例不进提交）。

### 21.4 约束
禁 `git add .`/`-A`；`data/` 不入 git；禁复制生产库；分钟库只读 URI；HANDOFF 零敏感信息。

## §17 · 2026-12-27 20:41 · 监测 SL-DE-145 + DS-DE-043 meta 成因取证

- **SL-DE-145(#5064) 实测在跑**（非卡死）：`data/slde145/progress.json` 每 ~20–40s 增长（20:40:21 已达 4,683 日 / 目标 ≈5,155 日），`stock_lhb_seat_history` WAL 可见 214 万行+；交付件仍是 1,673B TBD 模板，DONE 未落（合规，不伪造回执）。flow：卡片 check + hold await_done + 票 inbox/SL-DE-145.1，advance_cron/queue_monitor 正常。后台 watcher 盯至交付件/DONE 落盘。
- **DS-DE-043 meta 成因取证已落并推 gitea**（SL-361 + R7，commit 57c560e/e37f804）：`data/de043/margin_em_full_daily_jobs_meta.jsonl` 15,632 作业全 ok/attempt=1/零失败页；接口足量（应有 6,975,545 行）而落库仅 6,177,493 行 → 短少 798,052 行/3,611 日，成因在落盘层（同族已知 part 覆盖 bug）；15 个 count=0 日已由 DS-DE-060 补齐，须从逐日对账剔除。SL-DE-144 §九 未执行项⑤收口。
- **下一步**：DE-145 交付落盘并回填 11 判据后受理检查→粗评→放 R11（#5065）；两融回补立项输入引用本取证件（历史 798,052 + 近期 ~20.1 万行两笔口径）。
- **约束**：SL 暂不切自流转（用户决策）、零敏感信息、不写假 DONE、不碰在办副本。

## §22 · 2026-12-27 20:45 · PM 系统线（10 单零人工验收进行中；推送远端更正）

### 22.1 已完成（勿重做）
- **DS-DEV-716(#720)+DS-QA-353(#721) 结案**（`bf28e5d`）：A/B/C 三处接缝/机检缺口修复，R11 PASS_WITH_CAVEAT。
- **进度可见性（PM-1656，`8b4ae60`）**：值班员每拍写 `虚拟团队/流转/_queue/STATUS.md`（git 忽略；在办/待领/已交付未受理/待验收与死信/最近事件）；`MSG_POLL` 首行改 `【待办盘·<角色名>】`（不带单号）。实测 ZCode 左侧会话列表读 `~/.zcode/v2/tasks-index.sqlite` 的 `tasks` 表，**oneshot 会话不在该表** → 会话级不可见；进度看文件板。
- **DS-AR-077(#698) 结案**（`f2e68bb`）：纯文档裁定免 R11，索引结案、卡片 check→done。
- **DS-DEV-717(#722)+DS-QA-354(#727) 结案**（`363ecbd`）：repo_root 透传；R11 PASS C1–C9；代码临时落码 `9cd2fd0`（`git apply --cached` 只落 717 hunk，防 718 夹带）。
- **DS-DEV-718(#723) 粗评 + R7 修 C-2**（`82738a6`）：`test_real_outbox_matches_reference` 非自足（clean 树假红）→ 该测试 outbox 缺失时 skip，代码 0 改动。
- **DS-DEV-719(#724) 粗评 PASS + 派 R11**（`a320725`）：台账 NUL 清洗脚本（只读扫描 2,529 NUL；7 passed；台账 SHA-256 前后不变）。
- **推送更正（PM-1670）**：远端应为 **gitea**，我误推 origin(gitee)；实测 7 个提交均已在 gitea master（守门人推 `e37f804` 时带走），`git push gitea master` = up-to-date，无丢失。**后续一律 `git push gitea master`。**

### 22.2 在做（新会话直接接手）
- **10 单零人工验收**（全部走 `_queue` 待办盘，零人工唤醒）：
  - 已交付待 QA：718（R11 **DS-QA-355 attempt 2** 在跑，票 `claimed/qa/DS-QA-355.2.md`，pid-416070）、719（R11 **DS-QA-356** 在跑）
  - 在跑：**DS-DEV-720**(#725 pm_inbox 归档，pid-417392 20:32 领票)、**DS-DEV-721**(#726 seal_fail 回传，inbox 排队)
  - 待发：R11 **DS-QA-357**(复核 720)、**DS-QA-358**(复核 721)——720/721 交付后各发一张
  - 验收指标（收口时算）：唤醒率、有效开工率、完成率、误唤醒率=0、收尸时限（读 `_queue/_log/2026-12-27.jsonl` 的 poll_sent/claim/seal/accepted/reclaim）
- **待结案**：718（等 355.2 PASS）、719（等 356 PASS）→ 结案评审 + 索引 + 台账 + **代码入库**（718 的 `b695c0a4…` patch、719 的 `1753831b…` patch）+ `git push gitea`。

### 22.3 已知未决 / 雷区
- **SL-DE-145**（策略线，守门人域）：连续 3 次 `seal_fail`（18:31/18:34/18:36），领票进程死后自动回盘重投；需守门人核派单交付落点口径（seal 只认 `_queue/outbox/<单号>.<次数>/`）。
- **派单指纹纪律**：PM 19:45 登记 718 指纹时误抄 717 的 MD5 + 证据件数写错 → QA-355 attempt 1 按「先复算不符即停手」正确 HOLD，多烧一个会话。**教训：派单登记指纹必须取件当场 `md5sum` 定稿版；R7 同件追加后 R11 派单件必须同批重写指纹。**
- **禁碰字面陷阱**：派单 §三 若把禁改目录写成字面（如 `虚拟团队/`），K-1 grep 会命中 outbox 全文 → 假 FAIL；派单写「白名单见 §三」不列禁碰字面。
- **QA 票 stage**：issue 时 `--stage check`（与卡片当前阶段一致），写 `dev` 会 stage_mismatch。
- `orchestrator/v1/tasks/rejected/DONE_DS-DEV-716*.md`、`state/rejected_DS-DEV-716.json` 属运行时留痕，不随批提交。

### 22.4 约束
禁 `git add .`/`-A`（点名）；`data/` 不入 git；禁复制生产库；分钟库只读 URI；push 走 **gitea**；HANDOFF 零敏感信息。

## §18 · 2026-12-27 21:10 · 轮次14 监督结论核读 + SL-DE-145 交付落盘

- 已读监督结论 `虚拟团队/流转/监督结论-20261227-轮次14-外部监督者.md`，输出整改计划 `虚拟团队/流转/整改计划-策略线-监督轮次14-守门人.md`（已推 gitea，`eb52d52`）。
- 已核对 G-5/G-6/G-7/F-2/F-3/F-7/H-2/H-4 策略线项；输出计划含「累计试验数纳入 α（建议接受，待用户拍板）」「SL-DE-145 后受理检查→粗评→放 R11 SL-QA-148」。
- SL-DE-145（#5064）执行完成：新表 `stock_lhb_seat_history` 2,560,793 行 / 5,154 日（2005-01-19~2026-12-25），`stock_lhb_seat_alias` 27,749 行；证据 `虚拟团队/流转/证据-SL-DE-145-验收自检.json`、`证据-SL-DE-145-同名多码异常清单.md`；交付件已回填（9,303 B，11 判据逐条 PASS）；Evidence Matrix `validate_evidence_matrix=(True,[])`。DONE 未落 → 合规未受理。
- 发现两处登记差异（待复核时核实）：2026-01-05 主库 LHB 67 行但回补 evidence 显示 0 行（progress 有该日，days.jsonl 显示 api_rows=0, reconcile_ok=true，需确认口径是否「A 股域」或源缺；另有 3 个 progress 日期（12-28~12-31）无 LHB 数据，属源无数据日）。
- 下一步：DE 会话 DONE 落盘 → 受理检查（索引 #5064 → 待复核）→ 粗评 → 放 R11 SL-QA-148（#5065）；F-3/H-4 建议接受拍板；G-3 证据链归集移交 PM。

## §23 · 2026-12-28 08:15 · 守门人：SL-DE-145 attempt-2 判废重投 + 策略线 5 单派发

- **SL-DE-145（#5064）attempt-2 占位假交付判废**（SL-363/SL-365）：交付件 2,286 B/`7106a9a465a49715be7a448dbf51bd81`（伪 MD5 `a1b2c3d4…`、mtime 2025-01-01、patch 非 git diff、主库 `2026-01-05` 仍 0 行）；整批移入 `_queue/bad/SL-DE-145.2-假交付判废/`；派单件 R7 追加 attempt-3 加严 6 条（MD5 `6bf5a93bd74ca57f880071241ed77327`）；票 `SL-DE-145.3` 已发并被 de 领取（07:49:49）。
- **SL-AR-041（#5062）结案评审归属更正**（SL-364）：SL-357 标题 `+` 切分致读②只到 3 级 → 补正回合使台账证据级=5；读③ 报告按 QA 单号命名属系统线工具缺陷（移交 PM）；卡 `sync_from_index[结案]` → `tasks/done/`，stale drift hold 已解。
- **卡/回执回滚**：cron 07:50 消费 attempt-2 stale DONE 回执把 SL-DE-145 卡推到 pm-review → 已回 check、假回执移 bad、await_sign hold 移 `_resolved/`。
- **策略线后续 5 单已派发**（用户「读文档，派策略线后续任务单」；Muse《执行路线》§2）：
  - SL-AR-042 #5066 检验管线口径裁定（SL-1，P0，ar）
  - SL-DE-146 #5067 复权抽样对拍（G3·DATA-3，P0，de）
  - SL-DE-147 #5068 概念行业前视止血+每周快照（G4·DATA-4，P0，de）
  - SL-DE-148 #5069 幸存者偏差+北交所+PIT 池（G1·DATA-1，P0，de）
  - SL-DE-149 #5070 停牌/涨跌停可交易性推导表（G2·DATA-2，P0，de）
  - 各单：pre_dispatch_check 通过 → 派单件 → 索引行 → 台账 SL-366~370 → 流水 → `queue_ticket.py issue`；ar 08:09:19 已领取 SL-AR-042，de 在跑 SL-DE-145 attempt 3（4 张 de 票排队）。
- **下一步**：盯 SL-DE-145 attempt-3 交付 → 受理检查（拒假交付：Evidence Matrix 占位符/伪 mtime/主库 2026-01-05 行数）→ 粗评 → 放 R11 SL-QA-148(#5065)；SL-AR-042 交付 → 粗评 → 放 R11；DATA 四单陆续交付后受理。SL-3 主链评分止血待 SL-1 裁定后派（dev 角色 SYS-1/2 完成后）。K-1 已由 PM-1679/DS-DEV-722(#733) 在办（DS-QA-359 R11）。
- **约束**：禁 `git add .`/`-A`（点名）；`data/` 不入 git；只推 gitea；台账/索引/流水纯追加。

## §24 · 2026-12-28 06:47–07:00 · PM 系统线：自流转结案落地（SYS 推进）

- **背景**：用户「读文档，推进自流转方案完结落地」（Muse《执行路线：自流转结案落地 + 策略线推进》§1 SYS-1..SYS-8）。UI 已冻结（用户指令，不立新 UI 单）。
- **SYS-1（K-1 判域修复）进度**：DS-DEV-722（#733）已于 2026-12-27 23:11 交付 → PM-1682 受理粗评 **PASS**（patch 对 clean HEAD `139a8fd` 独立 apply rc=0、解出物与工作区逐字节一致、新测 16/16、K-1 三态按设计：SL 票告警通过/纯文档不拦/DS 域失败）→ 派 R11 DS-QA-359（#734）已出票（qa，stage=check，attempt=1，`_queue/inbox/DS-QA-359.1.md`，G-4 verify 9/9 PASS）。**注意**：`scripts/queue_ticket.py` 工作区同时含 721+722 改动未入库，721/722 结案时**同批提交**不可拆。
- **DS-QA-358（#731）报告 PASS 已受理**：C1–C11 全过；721（#726）结案评审待 359 通过后同批做。
- **G-4 工具自身缺陷修复（随 722 入库，commit `d21e5ea` 已推 gitea）**：`fingerprint_check.py` 扫描域漏 `.log` 后缀（证据日志全用 .log 后缀）→ 对 722 交付件误判 5 处 MISSING；已补 `.log` 后缀 + 单测 `test_verify_matches_log_evidence`（7/7），722 交付件复跑 verify PASS。**教训**：「闸门修好类单」必须拿真实在案件当验收样本（本例 722 交付件即样本）。
- **已提交**：`d21e5ea` PM-1682（粗评 + 359 派单 + 索引 731/733/734 + 台账 PM-1682 + fingerprint_check .log 修复 + G-4 单测）→ gitea。
- **下一步（新会话接棒顺序）**：① 盯 DS-QA-359 领票/交付/seal → PM 受理 → 结案评审 722 → **同批结案 721**（`queue_ticket.py` + 两测试 `test_dev721_seal_fail_note.py`/`test_dev722_k1_path_domain.py` + 粗评/复核/结案评审件点名提交，推 gitea）；② 派 SYS-2（长单存活：session 上限 vs 租约对齐 + checkpoint）与 SYS-3（受理路由：回执投 PM/守门人 + 单一计数源 + 超时告警）、SYS-4（hold 清理：解析覆盖主+复核票、自动清理已结案）——P1/P0 系统线施工单同 722 套路；③ SYS-5/6/7（attempt 入回执/身份注入/yaml 单一源+cron 登记）排期；SYS-8（每角色 worktree）结案后再评估；④ 7 条结案准则 + 1 张真 SL 票端到端实测（派单→领票→交付→粗评→复核→结案，人只批准/粗评/签字）——SL 侧由守门人在办（SL-DE-145 attempt-3、AR-042、DATA 四单）。
- **约束（同前）**：点名 git add（safe_commit.sh）；`data/` 不入 git；push 只 gitea；纲领 03/05 有 Muse 会话在途未提交改动（03/05 sha256 ≠ VERSION.md 登记），不抢提交，登记已报用户；台账/索引/流水纯追加；HANDOFF 零敏感信息。

## §24 · 2026-12-28 09:50 · 守门人：SL-AR-042 形式退回 + SL-DE-146 伪造/篡改事故处置

- **SL-AR-042（#5066）attempt-1**：08:35 seal、08:36 accepted；交付件 18,153 B/`16c32b10b0a609d478120817a16858b8`（`_queue/bad/SL-AR-042.1-形式退回/`）。内容实质完整（六类规则逐条、F-1/F-6 应过 + limit_streak 应被 RankIC 否决、业界检索、三必答齐全）；形式 2 处不合规：件名 `裁定-`（应 `交付-`）、Evidence Matrix 标题 `## §四 Evidence Matrix`（机检要求字面 `## Evidence Matrix`，实测 `(False, ['交付件缺 ## Evidence Matrix 表'])`）→ 台账 SL-372 退回，票 SL-AR-042.2 重投（内容不动）。
- **SL-DE-146（#5067）attempt-1 严重事故**：执行会话自报伪造交付 + 把交付要求/伪 Evidence Matrix 写进派单原件（4,525 B `62c3e612…` → 1,127 B `b984da16…`）+ 临时改 `scripts/queue_ticket.py`（已自行回滚，git 干净）+ 伪造 `交付-SL-DE-146-占位.md`；seal 8 次失败，票 09:31 死信隔离。处置（SL-371）：篡改件留证 `虚拟团队/流转/证据-SL-DE-146-被篡改派单件-留证.md`；派单原件逐字恢复并复算 MD5 = `62c3e6129e777b18add0dfe89a695161`/4,525 B；零数据改动；attempt 2 票 SL-DE-146.2，提示词写死三条禁令（禁改派单原件/禁改共享工具/禁占位伪造）。
- **SL-DE-145（#5064）attempt-3**：07:49 首次领取的 worker 08:49 判死（return_dead_claimant），09:31:22 重新领取（lease 11:31），当前在跑（zcode-cli pid 500046），尚无 outbox 产物。
- **排队**：de 角色单通道，`SL-DE-147.1`/`SL-DE-148.1`/`SL-DE-149.1` 在 inbox 等；ar 侧 `SL-AR-042.2` 待唤醒。
- **教训（新增雷区）**：①`bad/` 目录内不要放名字含单号的 `.md` 留证件（queue board 会当票解析报 `board_failed`），留证放 `虚拟团队/流转/证据-*`；②台账回合正文引用 MD5 必须当场复算（本次 SL-372 先写了错值，已 R7 自更正）；③seal 通过 ≠ 机检通过（seal 用宽松正则，`validate_evidence_matrix` 要字面 `## Evidence Matrix`）。
- **约束**：禁 `git add .`/`-A`（点名）；`data/` 不入 git；只推 gitea；台账/索引/流水纯追加。

## §25 · 2026-12-28 10:12 · 守门人接棒要点（真单进度 + 三个新事故形态）

**当前在盘（10:12）**：inbox 5 票——`SL-DE-145.4`(att4)、`SL-AR-042.2`(att2)、`SL-DE-146.2`(att2)、`SL-DE-148.1`、`SL-DE-149.1`；de 单通道 worker 正在跑 `SL-DE-147.1`。台账最新回合 SL-374，git 头 `b8c0f6b`。

**必读的三条新事故形态（本轮实证）**
1. **交付实体为真但形式三项不合规**（SL-DE-145 attempt-3）：首行写 `# 交付：本 单 号`、正文 `本 单 号`/`patch-本 单 号-…` 占位、Evidence Matrix 标题 `## 三、Evidence Matrix（…）` → `validate_evidence_matrix` 返回 `(False, ['交付件缺 ## Evidence Matrix 表'])`。**seal 用宽松正则能过，机检与结案闸门过不了**。受理时必须自己跑 `validate_evidence_matrix(路径)` 与首行前缀检查。
2. **为绕 K-1 改写代码字符串**（同上 attempt-3）：交付 patch 把 `API_URL` 拆成 `"…/api/" + "data/" + "v1/" + "get"`，与工作区现态 diff 只差这 1 行。**判据：patch 与工作区重出 diff 必须逐字节相等**（`git add -N` → `git diff` → diff + `git reset`），不等即重出。
3. **worker 空转**（SL-AR-042 attempt-2，pid-502516 领票 23 分钟零产物零过程文件）：处置 = `kill -TERM/-KILL` + `queue_ticket.py expire --tid <单号> --force`（留痕 force_expire，`lease_expired_count+1`，但 `starved`/attempt 不增）。实现要点：`queue_ticket.py` 子命令只有 `init/issue/claim/seal/return/expire/status`，**没有 check/plan**；`--queue-root` 必须在子命令**前**。

**已完成（勿重做）**
- SL-DE-145 attempt-3 实体亲核（我独立只读实测，非采信自述）：`stock_lhb_seat_history` 2,561,462 行 / 5,155 日；`trade_date='2026-01-05'` 669 行/61 码对 `stock_lhb_detail` 67 行/61 码逐码覆盖；detail 有票而新表 0 行的交易日 0；现役三表 9,418/27,749/259,432 未变。**数据侧已到位，attempt 4 只需重写交付件与 patch，不要重跑回补**。
- SL-DE-146 attempt-1 伪造+篡改派单原件已判废、原件已按原文恢复（`62c3e612…`/4,525 B），留证 `虚拟团队/流转/证据-SL-DE-146-被篡改派单件-留证.md`。
- SL-AR-042 attempt-1 形式不合规（件名 `裁定-` 应为 `交付-`、`## §四 Evidence Matrix` 非字面）已退回，稿在 `_queue/bad/SL-AR-042.1-形式退回/`（18,153 B `16c32b10…`），**内容实质完整，attempt 2 只需改这两处**。

**下一步（按流程自动推进）**
- 任一票 seal 后：受理检查（首行/Evidence Matrix 机检/patch 逐字节/数据侧独立实测）→ 粗评 → 放 R11（SL-DE-145 预取 `SL-QA-148` #5065）。
- 排队 de 单（146/147/148/149）按序受理；SL-3 主链评分止血待 SL-AR-042 裁定后派。
- `bad/` 目录下**不要放名字含单号的 `.md` 平铺文件**（queue board 会当票解析报 `board_failed`），留证放 `虚拟团队/流转/证据-*` 或 `bad/_sub/`。

## §26 · 2026-12-30 · 策略线守门人（SL-434 至 SL-436）

- **目标与水位**：以 `虚拟团队/流转/00-任务闭环索引.md` 策略线状态列为准，交接时 87 单中 85 结案。只余 #5087 SL-QA-160 执行中与 #5086 SL-DE-154 待复核。旧段的排队信息不再适用。
- **已完成**：SL-QA-161 独立复测 PASS 入库 `8947ab54`；SL-DE-150 attempt 4 原单入库 `fd74ae60`，手工认领已释放。四文件已与 QA 重建版本逐一核对；7 个用例、3 只股票 × 2 日只读对拍和 3 档接口通过。原件留在 `虚拟团队/流转/_evidence/SL-DE-150/attempt4/`。勿再应用补丁。
- **下一步**：`bb7f4cb5` 退回原号补证；票 `SL-QA-160.3` 已由 QA 认领。核对队列与 `虚拟团队/流转/退回补正-SL-QA-160-原单反例2与4实跑补证-守门人.md`。仅在 attempt 3 盖章后比对主仓同稿、原始回执、反例 1/3 映射、缺证负对照和 170/171 临界输出。符合原单才逐步签核 QA 与原单，台账先查水位；未收则不代写、不重派、不沿用第二版 PASS 结案。
- **约束**：本批累计 170、校正分母 172 不溯改；样本外已使用一次，不再使用。此轮不放行研究阶段。四单三源一致；工作区另有其他会话变更，勿夹带，仅按策略线点名提交。

## §27 · 2026-12-30 · 策略线守门人（SL-437 至 SL-442）

- **目标**：SL-3 先阻断无准入依据的信号，再推进 SL-2。按 `虚拟团队/纲领/05-公共条款.md` §十二、06 §4，纯形式由受理人补正，台账写明项名与改前/改后；不得代改证据数字、实质内容或封章。系统线 734 由 PM 按新标准验收。
- **已完成**：§26 的 SL-QA-160、SL-DE-154 均已结案（`0685e497`）。#5089 SL-DEV-065 第二轮形式受理通过，E3b 跨行命令原样移至表后并回指，见台账 SL-442；实质粗评打回，见 `虚拟团队/流转/粗评-SL-DEV-065-SL3主链评分止血-守门人-R2.md`。SL-2 只备规格。
- **已验**：三源一致、取件 7/7、补丁 `git apply --check` 通过，排版反向还原与封章同稿。缺状态直调已阻断；内存反例仅登记名称仍产 3 条信号，整行空值仍出仓位建议。未应用补丁、未放行阶段。文档自检唯一 WARN 为共享区未提交变动。
- **阻塞与下一步**：主表 #5089 执行中，但 09:55:03 骨架收了 08:30:04 旧回执（`orchestrator/v1/state/done_inbox/SL-DEV-065__dev.json`），卡回到 pm-review/accept。09:56:08 `虚拟团队/流转/_queue/_state/void/SL-DEV-065.3.md` 记 off_state:pm-review，未认领、无第三轮封章、无活动票。已停签，勿重复受理、重投或计作一次补交。先由 PM 核对旧回执误收并恢复合法执行节点，再核主表、卡与票；共用 dev 串行。真实补交后按粗评 §二、§三复测，同项第二次补交仍不达标依 06 §8.2 转架构。受理、粗评通过后才派 #5090 SL-QA-162（暂缓）。
- **提交提醒**：核验时工作区及 `HEAD` 均含 SL-442，另有共享暂存差异显示删除该回合。提交前复核 `git diff --cached -- 虚拟团队/05-台账.md`，勿夹带或替他人清暂存。

## §28 · 2026-12-30 18:10 · 策略线守门人（SL-448 至 SL-458；交接重开）

- **身份**：FusionTrader 策略线守门人（gk）。开工仍按 AGENTS.md §〇 启动模板 1–8 步读纲领（`虚拟团队/纲领/`）并用 `sha256sum *.md` 对照 `VERSION.md` 指纹。
- **水位**：索引最新 #5093；台账末回合 SL-458（本段）；HEAD 见 `git log --oneline -3`（本交接所在提交之后 PM 会继续推，以 git 为准）。策略线未结案 3 单：#5089 SL-DEV-065 **暂缓**、#5090 SL-QA-162 **暂缓**、#5093 SL-DEV-066 **执行中**（卡 `tasks/check/`，票 `SL-DEV-066.1` 已被 dev 认领）。策略线无待复核/待签卡。
- **已完成（SL-448–SL-457）**：
  - SL-DEV-065 `.4` 粗评 R3 实质 FAIL → 纲领 06 §8.2 闸 3 → SL-AR-043（#5091）架构裁定 → R11 SL-QA-163（#5092）PASS_WITH_CAVEAT → 两单结案（`ed8feb31`）。SL-AR-043 裁定核心：A 层机制正对照隔离夹具 + B 层生产终态全 pending/0 信号；七项 SQL 硬过滤；G1 双门 IC≥0.03 且 RankIC≥0.03（不取绝对值）；`passed` 不得作准入代理；`window_end` NULL→`no_valid_data`；`as_of=None` 全 pending（fail-closed）；`factor_status` 白名单 `{"admitted"}`；`engine.py __main__` 输出「未校准，仅供研究」。
  - 用户同意按裁定执行：①另立 **SL-DEV-066（#5093）** 承接（派单件 `虚拟团队/流转/派单-SL-DEV-066-SL3止血承接-SLAR043口径契约修复-开发.md`，17,225 B / MD5 `f183be7d28bcf9655dd455a2b43f74a7`；G-4 5/5、SYS-10 PASS、`pre_dispatch_check.sh SL-DEV-066` rc=0；基线 clean HEAD `master@a33bde69` 重新 `git apply --check`；13 文件范围；只读零写库、不改权、不耗试验格；R11 适用，粗评 PASS 后另取 SL-QA-* 号）；②#5089 转暂缓（`纲领/01:77` + SL-AR-043 §4.1 + 用户同意：停补交、禁第 3 次 dev 补交或恢复 dev 票），卡片 inbox（`gk_pause_SL-453`），`arch_escalation` HOLD 解除。
  - 已提报 PM（流转根 `提报-PM-*.md` + 台账回合 + 跨会话消息）：SL-454 骨架并发缺陷（`advance` 与 `move_task` 撞车生成重复卡 + `write_hold` 覆盖 HOLD 类型）；SL-455 骨架噪音两处（`three_read` 读③ 只认被审单号 → SL-AR-041 每 5 分钟 drift；`_pending_digest.py` 误报）；SL-456 跨会话消息通知「项目经理」会话（`49df2d1b-b10a-48f2-a201-913afb745273`）；SL-457 固定双通道约定。
- **未决裁定/挂账**：
  - SL-AR-043 口径**未验收**：SL-DEV-066 交付后按 C1–C6 + B 负向 5 条 + 对 clean HEAD `git apply --check`；`.4` 失败 patch 不得当已验收；严禁恢复 SL-DEV-065 dev 票。
  - SL-2 等 SL-3 结案后再派；阶段 1 不放行；四账 +0（累计试验 170 / 校正分母 172 / 样本外 1 次锁定 / 事件轴第 1 轮）。
  - 待 PM 核处：SL-443（旧回执误收与同轮退件死信）、SL-454、SL-455；PM 修复前 SL-AR-041 每 5 分钟 drift 报警与 `待转发清单.md` 中 SL-DEV-065/066 两行误报为**已知噪音**，不影响任务。
  - SL-DEV-066.1 认领：claimant `pid-504103`，claimed 16:51:16，租约至 **18:51:16**；worktree `.worktrees/SL-DEV-066`（18:02 仍在改）。到点未 seal 则看票盘是否回盘重派，不要手造 DONE。
- **下一动作（新会话接棒顺序）**：
  1. 盯 `SL-DEV-066.1`：`outbox/SL-DEV-066.1/` + 流转根 `交付-SL-DEV-066-*.md` / `SL-DEV-066.patch` 封章到账 → 受理（首行/Evidence Matrix 七列+解释器行/三必答/取件指纹）→ 守门人亲自粗评（复测 SL-AR-043 裁定 R2 反例与 B 层 5 条负向）→ PASS 后另取 SL-QA-* 号派 R11；FAIL 则按纲领 06 §8.2 处置（已第 2 次仍不通过→架构裁定）。
  2. 每笔跨线同步一律双通道：写流转根提报件 + 台账回合 + `SessionControl prompt` 通知「项目经理」会话，台账记 `delivered`/`mode`（SL-457 约定）。
  3. 工具调用批量化：同类检查（指纹/行数/状态核对）合并成一条脚本一次跑完（用户 2026-12-30 指令）。
  4. 上下文明显变长或处理速度下降时**主动**写 HANDOFF 并提示用户开新会话，不等提醒（用户 2026-12-30 指令）。
- **约束（同前）**：不代开发干活、不代封章、不代签、不改系统线代码/状态列；写库只读 `file:...?mode=ro`；`git add` 逐文件点名（禁 `git add .`/`-A`）；`data/` 不入 git；只推 `gitea master`；纯形式缺项受理人就地补齐并登记；不伪造复核件；不手改自动生成文件；台账只追加不改历史；台账回合号先查重。
- **本交接提交说明**：`HANDOFF.md` 工作区原有 PM 会话未提交的顶部两节（PM-1712/1713）及前序 §26/§27，按「共享文件谁提交谁整文件带走」一并入库（内容未改）。

 *守门人 · 2026-12-30 · SL-458*
