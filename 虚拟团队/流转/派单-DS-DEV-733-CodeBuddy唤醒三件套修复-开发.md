```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["scripts/queue_monitor.py", "scripts/queue_ticket.py", "orchestrator/v1/adapters/codebuddy_oneshot.py", "orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py"]
  parallel_ok: false
```

# 派单：DS-DEV-733 · CodeBuddy 唤醒三件套修复（心跳/退避/单飞/会话清理）· 开发

> **单号** DS-DEV-733｜**索引** #752｜**派单回合** PM-1732（2026-12-29）
> **派发角色** PM｜**承接角色** 开发｜**优先级** P1｜**R11 适用**
> **施工基线** `master@ca2fe4a0`（派单时 HEAD；工作区已含 731 接线）｜**施工 worktree** `.worktrees/DS-DEV-733`
> **来源**：用户 2026-12-29 立单——「731 接线后 qa 唤醒可见，但 20:54–20:59 QA-160 每分钟刷一个待办盘会话（claim→seal_fail→判死回收→重唤醒），并行会话抢同一票」
> **入库顺序**：731 接线 → 732 盖章检查 → 本单（均改 `scripts/queue_monitor.py` 或 `scripts/queue_ticket.py`，`parallel_ok: false`）。

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `grep DS-DEV-733 虚拟团队/白名单.md` | 否 | PM 2026-12-29 |
| 读索引实行 | `grep -n "DS-DEV-733" 00-任务闭环索引.md` | 不存在（新立 #752） | PM 2026-12-29 |
| 读台账最新回合 | `tail 虚拟团队/05-台账.md` | SL-431（hand@user）/ SL-430 / PM-1731 | PM 2026-12-29 |
| 读交付件 mtime | 新单无交付件 | 不适用 | PM 2026-12-29 |
| 三源一致性 | 索引/台账/交付件 | 一致（新单） | PM 2026-12-29 |
| G-4 取件指纹 | `.venv/bin/python scripts/fingerprint_check.py verify-dispatch --tid DS-DEV-733` | 基线 3/3 PASS | PM 2026-12-29 |

## §一 根因实证（PM 独立核实）

- `scripts/queue_monitor.py:547` `probe_claimant()` 只认 `pid-<pid>` 且 `/proc/<pid>/cmdline` 含 `zcode`；CodeBuddy 会话 cmdline 含 `codebuddy` 不含 `zcode` → 恒返回 `False`（死）。
- `reclaim_dead_round()`（593 行）每轮把已死 claimant 的未盖章票退回 inbox，`plan_round()` 下一分钟再唤醒新 CodeBuddy 会话 → `claim → seal_fail → 判死回收 → 重唤醒` 无限循环。
- 现场日志 `queue_monitor.log`：`SL-QA-160 attempt=1` 连续 `pid-77001 / 82305 / 83621 / 86304 / 87507` 五次 `return_dead_claimant → inbox/SL-QA-160.1.md`；`channel=codebuddy_oneshot` 已 19 条（731 接线生效）。
- 票面已有 `seal_fail_count` / `last_seal_fail`（`queue_ticket.py:1053`），但无指数退避与上限隔离；无同票单飞锁；无 CodeBuddy 会话自动清理/归档。

## §二 四项实施内容

### ① CodeBuddy claimant 存活判定改会话心跳/租约（不再靠 pid 误判死）
- `probe_claimant()` 对 CodeBuddy claimant（如 `sid-<session-id>` / `codebuddy-<session-id>`，或带心跳文件的 claimant）走心跳/租约判据：读取 `orchestrator/v1/state/codebuddy_oneshot/<session-id>.heartbeat`（或票面 `heartbeat_at`），心跳新鲜 + `lease_until` 未过期 → 活；心跳过期且无 seal → 死。
- 保留 zcode `pid-*` 旧判据与 `hand@pm` / `hand@user` 手动 claimant「不可判→保留」语义，不回退；**禁止再以 cmdline 无 `zcode` 判 CodeBuddy 会话死**。
- `codebuddy_oneshot.py` 启动会话时写心跳，退出/ seal 时清心跳。

### ② seal_fail 指数退避 + 上限隔离
- 基于票面 `seal_fail_count`：失败后按 `base * 2^(n-1)` 退避（如 1m / 2m / 4m…），退避期内 `plan_round` 不唤醒、不重投；
- 达上限（如 `seal_fail_count >= 3` 或可配置）→ 票移入 `_queue/bad/`，记 `seal_fail_isolated` 日志并报 PM，不再每分钟重投；
- 正常未失败的票行为不变。

### ③ 同一票单飞锁
- `claimed/` 中同 `(tid, attempt)` 未释放，或存在在飞锁（flock / 锁文件），`plan_round` / 唤醒入口直接跳过，**不得对同一票并发唤醒第二个会话**；
- claim 与 seal 释放锁的时序须原子，防并行会话抢同一票。

### ④ 会话自动清理（侧边栏只保留在飞与常驻角色会话）
- 两类会话自动归档：a) 无票返回的待办盘会话（claim 空/无票即退）；b) 已结案票的执行会话（DONE/seal 完成或票已结案）。
- CodeBuddy CLI 支持归档则调用归档；不支持则删除会话记录，并在台账留 `session-id` 清单（写入 `orchestrator/v1/state/codebuddy_oneshot/archive_manifest.jsonl`，含 `session_id` / `tid` / `reason` / `action=archive|delete` / `ts`）；**禁止误删在飞会话与常驻角色会话**。
- 拒绝伪造归档结果：不支持归档时如实记 `delete` + session-id 清单，由 PM 落台账。

## §二-B 备份范围
**不适用**（零写库、零快照）。

## §三 验收门槛

### §三-A 正向门槛（C1–C5）
- **C1 存活判定**：CodeBuddy 会话心跳新鲜时 `probe_claimant` 返回 True（不被判死回盘）；心跳过期/无 seal 才返回 False；zcode 与手动 claimant 语义不回退。
- **C2 退避与隔离**：`seal_fail_count=1/2` 按指数退避不重投；达上限隔离到 `bad/` 并留日志；无失败票不受影响。
- **C3 单飞锁**：同一票连续多轮 poll 只产生 1 个会话；`claimed` 未释放不唤醒新会话。
- **C4 会话自动清理**：无票返回与已结案票会话自动归档/删除并留 session-id 清单；在飞与常驻会话不被删；侧边栏只剩在飞与常驻角色会话。
- **C5 真实 qa 票全程实测（核心）**：用一张真实 qa 票跑完整 `claim → 唤醒 → seal → 结案` 链路，证据须含：①全程**只产生一个会话**（`channel=codebuddy_oneshot` 与 session-id 唯一、无 `return_dead_claimant` 重投）；②**结案后自动归档**（`archive_manifest.jsonl` 对应条目 + 侧边栏会话消失，或归档成功记录）；③零积分消耗；④失败回退 zcode 仍有效。不可得即停手报 PM，禁 mock 顶替。
- **C6 回归与证据**：定向单测覆盖 C1–C4 + 反例 R1–R5；全量回归失败集与基线逐条相同；交付件 `## Evidence Matrix` 七列含 `解释器` 行 `3.14.10`；零写库、零改 `data/`、零改纲领正文、零改 `.gitignore`。

### §三-B 反例门槛（必填，不得少于 3 条）

| # | 反例输入 | 期望行为 |
|---|---|---|
| R1 | CodeBuddy 会话在跑、cmdline 无 `zcode`、心跳新鲜 | `probe_claimant` 判活，票不回 inbox，不重唤醒 |
| R2 | 心跳过期且无 DONE/seal | 判死回盘（attempt 不变），允许一次重唤醒 |
| R3 | `seal_fail_count=1` 后立刻下一轮 poll | 退避期内不唤醒、不重投；达上限隔离 `bad/` |
| R4 | 同票 `claimed/` 未释放时并发第二次 poll | 单飞锁拒绝，不产生第二个会话 |
| R5 | 在飞会话 / 常驻角色会话进入清理扫描 | 不归档、不删除；仅无票返回与已结案会话被清理 |

**判定**：五条全过才算交付；任一未验＝交付不完整。

## §四 结论分档
PASS / PASS_WITH_CAVEAT / FAIL；R11 独立复核后由 PM 结案评审。

## §五 执行约束
- 🐍 **Python 硬约束**：一切 Python 调用写 `.venv/bin/python`，禁裸 `python3`/`python`；禁升系统 Python（`/usr/bin/python3` 仍 3.12.3）。
- 📊 **Evidence Matrix `解释器` 行**：七列，命令 `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'`，摘要 `3.14.10`；机检 `interpreter_version_check.py`。
- 🚫 禁 `git add .`/`-A`/裸 commit；交付件 + patch + 证据同批导出到 `虚拟团队/流转/` 根。
- 🚫 不改仓库外文件；禁伪造真实 qa 实测证据；禁删在飞/常驻会话；禁写库、禁碰 `data/`。
- 📏 与 731（接线）、732（盖章检查）同改面，入库顺序 731→732→本单；施工可基于当前工作区增量开发，提交不得夹带未结案单文件。

## §六 交付物与取证
1. `scripts/queue_monitor.py`（修改）
2. `scripts/queue_ticket.py`（修改，如退避/单飞需票面字段）
3. `orchestrator/v1/adapters/codebuddy_oneshot.py`（修改，心跳/会话归档）
4. `orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py`（新增）
5. 交付件 + patch + 真实 qa 全程实测证据 + session-id 清单 + DONE 回执。

## §七 零越权边界
不改仓库外文件、不写库、不碰 data/、不改纲领正文、不删在飞/常驻会话、不代 PM 结案评审、不代 R11。

## §八 后续流程
受理检查 → PM 粗评 → R11 独立复核（测试质量，报告精确标题 `## Evidence Matrix`）→ 结案评审 → 结案/闭环 → git 逐文件点名提交。本单落地后复启 727 观察期。

## §九 依据
- 用户 2026-12-29 立单（CodeBuddy 唤醒三件套修复）
- `queue_monitor.log` 20:54–20:59 SL-QA-160 五次死 claimant 回盘实证
- 731 派单与交付 `虚拟团队/流转/交付-DS-DEV-731-queue_monitor接CodeBuddy通道与CODEBUDDY_BIN注入-开发.md`
- 业界参考：【适配】基于心跳/租约的会话存活判定（替代 pid liveness）+ 指数退避与上限隔离（circuit breaker）+ 单飞锁（single-flight）；【原创】CodeBuddy 侧边栏会话归档/删除清单机制。

## §十 Git 结案提交锁定

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | 协调线（结案人=PM，DS-DEV-733） |
| 判定依据 | DS- 系统线，改 `scripts/queue_monitor.py`、`scripts/queue_ticket.py`、`orchestrator/v1/adapters/` |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | PM-1731 |
| 预取结案编号 | PM-1732（结案时按实际最大号 +1 重算并说明漂移） |
| 锁定时点 | 2026-12-29 |

### ③ 结案判据
- [ ] 判据 1：C1 心跳/租约存活判定 + R1/R2
- [ ] 判据 2：C2 seal_fail 指数退避 + 上限隔离 + R3
- [ ] 判据 3：C3 同一票单飞锁 + R4
- [ ] 判据 4：C4 会话自动清理 + session-id 清单 + R5
- [ ] 判据 5：C5 真实 qa 票全程实测（只产生一个会话、结案后自动归档）
- [ ] 判据 6：C6 回归、解释器行、零越权
- [ ] 独立复核：R11 适用，测试质量出 `## Evidence Matrix` 报告
- **结案判定**：☐ 全部通过 → 结案放行　☐ 未通过 → 退回/返工

### ④ 交付物文件边界（结案 commit 只 add 这些）
| # | 文件/路径 | 性质 | 归属确认 |
|---|---|---|---|
| 1 | `scripts/queue_monitor.py` | 修改 | ☐ 属本单 |
| 2 | `scripts/queue_ticket.py` | 修改 | ☐ 属本单 |
| 3 | `orchestrator/v1/adapters/codebuddy_oneshot.py` | 修改 | ☐ 属本单 |
| 4 | `orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py` | 新增 | ☐ 属本单 |
| 5 | `虚拟团队/流转/交付-DS-DEV-733-*.md` 与 `patch-DS-DEV-733-*.patch` | 新增 | ☐ 属本单 |
> **边界声明**：仅覆盖上表文件（731/732 未结案改动不并入本单 commit）。

## §十一 派单三步
1. 派单件已落盘；`pre_dispatch_check.sh DS-DEV-733` rc=0
2. 索引 #752 状态「已派发」
3. `orchestrator.py create --index-row 752 --task-id DS-DEV-733 --role DEV --title "CodeBuddy 唤醒三件套修复"`

## §十二 发票三步
`.venv/bin/python scripts/queue_ticket.py issue --tid DS-DEV-733 --stage check --priority P1 --pointer 虚拟团队/流转/派单-DS-DEV-733-CodeBuddy唤醒三件套修复-开发.md --title "CodeBuddy 唤醒三件套修复"`

## §十三 冲突标注
见文首 `conflict:` 块：`parallel_ok: false`——与 731/732 同改 `queue_monitor.py` 或 `queue_ticket.py`，入库顺序 731→732→本单。

## §十四 基线指纹（G-4）

| 文件 | size(B) | MD5 |
|---|---|---|
| `scripts/queue_monitor.py` | 62525 | `7f183a0e0b82fcaa352e642d87df2b45` |
| `scripts/queue_ticket.py` | 61530 | `8c9bb04b192b869ceaba7370188fdcac` |
| `orchestrator/v1/adapters/codebuddy_oneshot.py` | 18734 | `b6abbb559275e5f53fe348f2bf95ac02` |

*PM 派单 · 2026-12-29 · DS-DEV-733 · 索引 #752*

## §十五 补正说明（PM-1747 · 2026-12-30）

- **裁定**：用户 2026-12-30 选 a —— 733.1 补交件被值班员机械退件（`_queue/bad/DS-DEV-733.1.md`），且其 patch 已整份应用在主仓工作区未提交。PM 已回退（diff 备份 `虚拟团队/流转/_evidence/PM-1747-733回退备份/`），`verify-dispatch --tid DS-DEV-733` 恢复 **3/3 PASS**。
- **attempt 2 只补形式两项**（实质不动）：
  1. Evidence Matrix 标题必须**精确** `## Evidence Matrix`（H2，无括号、无前缀、无后缀）；
  2. 补三必答声明三字段：`数据口径声明` / `指标来源声明` / `未成交·未执行记录声明`。
- **代码以原 patch 为准重新应用**：PM 已核 `git apply --check` rc=0，原 `_queue/outbox/DS-DEV-733.1/patch-DS-DEV-733-CodeBuddy唤醒三件套修复.patch` 可原样应用；实质判据 C1–C6 与反例 R1–R5 不变。
- 补正后重 seal 为 **attempt 2**，重新走受理→粗评→R11（新开 DS-QA-369 不预占，待粗评放行后派）。

*PM · 2026-12-30 · PM-1747*

## §十六 观察项（PM-1763 · 2026-12-30，非新增要求）

- **来源**：策略线守门人跨线观察——SL-DEV-065 认领包装为 `timeout 3600`（约 12:44 会话被杀），而票租约到 13:44:15；若会话被杀，票会在 `claimed` 空挂至租约到期（首轮已因此空挂两小时）。
- **与本单关联**：属 C1「claimant 改会话心跳/租约判活」同域（会话存活判据 vs 租约到期判据不一致）。请在实现 C1 时一并考虑：**会话进程已消失（心跳超时）时应能提前回收租约**，而非等满租约；若认为超出 C1–C6 范围，在交付件 §判断 中写明理由即可，由 PM 另单处理。
- **不改变**：C1–C6 判据、R1–R5 反例、§十四 基线指纹均不变（本注记只改派单 .md、不改代码文件）。**注**：主仓工作区 `queue_monitor.py`/`queue_ticket.py` 含 733 在途未提交改动，`verify-dispatch --tid DS-DEV-733` 当前为 2/3 不符（与派单时 HEAD 基线不同），属派单后工作区状态，与本次注记无关；结案前以 `git show HEAD:<file>` 复核基线。
