# 交付：DS-DEV-358 自流转目录待办盘实现（值班员 + 票 + 收件盘）· 开发

> **单号**：DS-DEV-358｜**索引**：#699｜**派发回合**：PM-1576｜**承接**：开发｜**日期**：2026-12-24
> **设计基线**：commit `7561162`（DS-DEV-357 已入库，方案 A 协议 v1 落盘）｜**R11**：另单 DS-QA-341（#700）
> **上位协议（唯一判据源）**：`虚拟团队/流转/协议-自流转目录待办盘-v1-PM.md`
> **patch**：`虚拟团队/流转/patch-DS-DEV-358-自流转目录待办盘实现-开发.patch`（6 文件，基线 `7561162`，`git apply --check` rc=0）
> **回执**：`orchestrator/v1/sessions/dev/DONE_DS-DEV-358.md`（`stage: check` / `status: done` / `role: dev`）

---

## 一、交付物与实现位置（T1–T4）

| # | 文件 | 状态 | 说明 |
|---|---|---|---|
| T1 | `scripts/queue_ticket.py` | ✅ | `init` / `issue` / `claim` / `seal` / `return` / `expire` / `status`；并承载票读写、排序、机械体检（供 T2 复用，避免两套口径） |
| T2 | `scripts/queue_monitor.py` | ✅ | 值班员四件事：看待办起会话 / 看超时回盘 / 看 outbox 机械体检 → `pm_inbox` 或 `bad` / 提醒；并发上限 + 排序 + 幂等 |
| T3 | `scripts/role_prompt.py` | ✅ | 启动词 + 「去 `_queue` 领 `<role>` 的票」；**提醒不带单号**（用通用措辞，单号由 `claim` 现领） |
| T4 | `.gitignore`（+1 行 `虚拟团队/流转/_queue/`）· `scripts/dispatch_template.md`（+§十二 发票三步）· `orchestrator/v1/config/cron_queue_monitor.sh.example`（每分钟 cron 示例，**不改现网**） | ✅ | 运行态 ignore / 派单模板 / 定时示例 |

**旁路定位**：不改现有 `orchestrator` 代码（卡片/索引/台账仍是状态的记录），只新增 sidecar 脚本 + 一处 `.gitignore` + 模板一节 + 一个示例文件。

## 二、关键约定落实对照（派单 §三 1–8）

| 约定 | 落点（函数/实现） | 说明 |
|---|---|---|
| 1. 领活是一次移动 | `cmd_claim`：`os.replace(inbox/x → claimed/<role>/x)` | 同盘移动天然只成功一次；`FileNotFoundError`/`OSError` → 看下一张；全空 → 打印「无任务，待命」退 0，不轮询 |
| 2. 租约 2h + 3 次过期进 bad | `cmd_claim`（`lease_until=now+2h`）/ `expire_round` / `cmd_expire` | 过期移回 inbox（attempt 不变，`lease_expired_count` 累计）；≥3 → `bad/` 并 `report_pm` 记流水 |
| 3. 盖章 fail-closed | `cmd_seal` → `check_delivery` | 六项逐项打印；任一不过 → 退出码 1、**不写 DONE、不删产物** |
| 4. DONE stage＝票上实值、禁 done | `cmd_seal`（写 DONE 时 `stage=票上`）/ `cmd_issue`（禁发 done） | `status: done`；DONE 落 `outbox/<tid>.<attempt>/DONE_<tid>.md` |
| 5. 并发上限 dev1/qa2/de1/ar1 | `ROLE_LIMITS` + `plan_round`（`claimed_count >= limit` 即不 spawn） | 每角色每轮至多起一个会话 |
| 6. 排序 priority + FIFO + 防饿死 | `order_key` / `effective_rank` / `plan_round` | P0 插队；同 P 级按 `created_at` FIFO；被反复跳过 `starved>=3` 视为 P0（防饿死） |
| 7. 起会话 setsid+timeout，读 env `ZCODE_BIN` | `spawn_role` | `setsid -f timeout <s> $ZCODE_BIN --prompt … --cwd … --mode … --no-browser --json`；**缺 `ZCODE_BIN` 报错退出，不降级 fs_queue**；超时 dev/qa/de 3600s、ar 1800s |
| 8. 幂等 | `_state/spawned.json` + `claim` 移动 + `route_round` 幂等跳过 | 同一 (role,tid,attempt) 冷却窗（默认 300s）内只起一次；已进 `pm_inbox/` 或 `bad/` 的不重复处理 |

## 三、逐项验收（E1–E9，命令 + 输出 + 判定）

> 全部在沙箱 `/tmp/queue358/` 跑（`harness.py` 自检），对真实 `data/`、真实 `_queue` 无写入；真实 `_queue` 仅被 `init` 建空目录（`.gitignore` 忽略）。命令统一为
> `python scripts/queue_ticket.py` / `python scripts/queue_monitor.py`（下表用 `qt`/`qm` 简写）。

| E | 命令（要点） | 关键输出 | 判定 |
|---|---|---|---|
| E1 | `qt --queue-root q init` → `issue DS-DEV-900` → `claim --role dev` → `seal --repo-root repo` → `return` → `claim` → `seal` | `seal1 rc=0 DONE1=True`；`claim2.attempt=2`；`seal2 rc=0 DONE2=True`；`return: 第 1 次退回 → inbox/DS-DEV-900.2.md` | ✅ |
| E2 | 两进程并发 `claim --role dev --json` 同一票 | 一进程 `{"status":"claimed",…}`、另一 `{"status":"idle","msg":"无任务，待命"}`；`claimed_files=1 inbox_files=0` | ✅ 恰好一个成功 |
| E3 | 3×（`claim` → 把 `lease_until` 改过去 → `qm --no-spawn --json`） | 每次 `lease_expired` 记流水；第 3 次后 `bad/DS-DEV-902.1.md` 存在；`expired_logs=3 inbox=0` | ✅ |
| E4 | 六种缺陷各跑一次 `seal` | 缺交付件 / 空文件 / 首行错 / 矩阵缺 / patch apply 失败 / 回执 stage 写 `done` → 六次 `seal` **全部 rc≠0 且不产新 DONE** | ✅ fail-closed |
| E5 | `seal` 通过 → `qm --no-spawn --repo-root repo --json` | `pm_inbox/DS-DEV-904.md` 生成，含六字段：单号 / 角色 / 自称结论 / 机械检查 / 改动行数 / 风险标记 | ✅ |
| E6 | 三/两票造序 + `qm --dry-run --json`；真实一轮（假 bin）看 starved | `P0插队 first=DS-DEV-912`；`FIFO first=DS-DEV-920`；`并发1 dev_would_spawn=0`；`防饿死 first=DS-DEV-940`；`starved 递增 DS-DEV-950 starved=1` | ✅ |
| E7 | `qm --dry-run --queue-root 真实_queue --json`；`qt init` 真实目录；`git status --porcelain` | `dry_run_created=False`；`git_status_lines_with_queue=[]`（`_queue` 被 ignore） | ✅ 零误伤 |
| E8 | 假 `ZCODE_BIN` 脚本 → `qm --json`；另真 zcode 一次最小 prompt（中性 cwd） | argv 含 `setsid` + `timeout 3600` + `--prompt` + `--cwd`；假 bin 收到 `--prompt/--cwd`；prompt 不含单号；真 zcode `rc=0 response="OK"` | ✅ |
| E9 | `python -m unittest discover -s orchestrator/v1 -p 'test_*.py'` | `Ran 91 tests … OK`；禁改域（src/ 纲领/ adapters/ wakeup.py）`git status` 为空 | ✅ 零回归 |

## Evidence Matrix

> 沙箱产物在 `/tmp/queue358/`（重启即失，命令与输出已在上表内联；mtime/size/MD5 为本次运行实测）。

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `python3 /tmp/queue358/harness.py`（e1） | seal1/2 rc=0, DONE1/2=True, claim2.attempt=2 | /tmp/queue358/e1/transcript.txt | 2026-12-24T07:13:52 | 2478 | b5339b895effd7da1813a66a173d19aa |
| E2 | 同上（e2） | claimed=1 idle=1 claimed_files=1 inbox=0 | /tmp/queue358/e2/transcript.txt | 2026-12-24T07:13:53 | 365 | 01710ab31a23838678f682be466ce094 |
| E3 | 同上（e3） | bad_exists=True expired_logs=3 inbox=0 | /tmp/queue358/e3/transcript.txt | 2026-12-24T07:13:54 | 1584 | b5839aaa1ab13218aa8bd981eb3cbd59 |
| E4 | 同上（e4） | 六种缺陷 seal 全 rc≠0 且不产 DONE | /tmp/queue358/e4/transcript.txt | 2026-12-24T07:13:58 | 4437 | 9d200ce48d29fc8946c6fbf9dbddbb05 |
| E5 | 同上（e5） | pm_inbox 六字段齐 | /tmp/queue358/e5/q/pm_inbox/DS-DEV-904.md | 2026-12-24T07:13:59 | 268 | 8f54cff45b3f7216065c84f5f943329b |
| E6 | 同上（e6） | P0/FIFO/并发1/饿死 bump/starved=1 | /tmp/queue358/e6/transcript.txt | 2026-12-24T07:14:03 | 259 | ac3b7256ea19db8c9d543dd3731feefb |
| E7 | 同上（e7） | dry_run_created=False, queue_leak=[] | /tmp/queue358/e7/transcript.txt | 2026-12-24T07:14:03 | 304 | ab4096542dfa33f4012348241ebcef66 |
| E8 | 同上（e8） | setsid/timeout/prompt/cwd 全 True, tid_in_prompt=False | /tmp/queue358/e8/transcript.txt | 2026-12-24T07:14:03 | 1784 | 728fa6c8f4d05f97b854437323465ff7 |
| E9 | 同上（e9） | unittest rc=0 ran=91；禁改域 clean | /tmp/queue358/e9/transcript.txt | 2026-12-24T07:14:05 | 209 | 0c8b3394fd76561014fb5f3758ccec7a |

## 四、改动域合规

- **允许域内**：`scripts/queue_ticket.py|queue_monitor.py|role_prompt.py`（新）、`.gitignore`（仅 +1 运行态行）、`scripts/dispatch_template.md`（+§十二）、`orchestrator/v1/config/cron_queue_monitor.sh.example`（新示例，**不改现网 crontab**）。
- **零 data**：`data/` 零写入。
- **零 SL**：无策略线文件。
- **零纲领正文**：未改 `虚拟团队/纲领/`。
- **零骨架代码改动**：`git status --porcelain -- src/ 虚拟团队/纲领/ orchestrator/v1/adapters/ orchestrator/v1/wakeup.py` 为空（E9 实测）。
- **patch 自证**：基线 `7561162` 干净 worktree 上 `git apply --check` rc=0 → `git apply` → 6 文件 MD5 与工作区逐一相等。

## 五、三必答声明

1. **数据口径声明**：`data/` 零写入；沙箱仅 `/tmp/queue358/`；未触碰复权口径 / `adj_factor` / `level_tag`，未引入第三套复权。
2. **指标来源声明**：E1–E9 命令与真实输出见 §三 与 Evidence Matrix（mtime/size/MD5 实测）；`unittest` 91 条全绿。
3. **未成交·未执行记录声明**：无任何交易；未在真实 `_queue` 投生产票（仅 `init` 建空目录）；未起真实任务会话（E8 用假 `ZCODE_BIN`；另在中性 cwd 做一次最小 prompt，`response="OK"`，未派任何任务）。

## 六、票格式与协议 v1 逐条对照（哪一条落在哪个函数）

| 协议 v1 条目 | 落点 |
|---|---|
| §一 目录结构 `inbox/claimed/<role>/outbox/<tid>.<n>/bad/pm_inbox/_log` | `Queue.dirs()` / `cmd_init`（另加 `_state/` 存 spawn 台账） |
| §二 票格式 `tid/role/stage/priority/attempt/pointer/created_at/created_by` | `cmd_issue` 写 frontmatter；`role` 由单号第二段 `role_from_tid` 自动校验 |
| §二「票只做索引、不复制判据」 | `cmd_issue` body 只写「见 `pointer`」 |
| §三 领取：同盘移动一次成功 + claimant + lease +2h | `cmd_claim`（`os.replace` + 写 `claimant/lease_until`） |
| §三 领不到「无任务，待命」不轮询 | `cmd_claim`（`{"status":"idle"}` 退 0） |
| §三 租约到期回盘、3 次进 bad | `expire_round` / `cmd_expire`（`lease_expired_count`） |
| §四 交货：产物放 `outbox/<tid>.<n>/` | `check_delivery` 在该目录内校验 |
| §四 `seal` 检查通过才写 DONE | `cmd_seal`（fail-closed） |
| §四 DONE `stage`＝票上实值、禁 `done` | `cmd_seal` / `_check_receipt`（既有回执 stage=done 也判失败） |
| §五 值班员四件事 | `run_round` = `plan_round`(看待办) + `expire_round`(看超时) + `route_round`(看结果) + `reminders`(记流水/提醒) |
| §五 机械体检表（按角色） | `check_delivery`（交付件>200B / 首行前缀 / Matrix 七列E1–E5 / 三必答 / patch --check / 回执 stage-status） |
| §五 合格写 `pm_inbox/<tid>.md` 六字段摘要 | `route_round` → `_summary_fields`（单号/角色/自称结论/机械检查/改动行数/风险标记） |
| §五 不合格移 `bad/` 报 PM | `route_round`（写 `bad/<tid>.<n>.md` + `report_pm` 流水） |
| §六 提醒不带单号 | `role_prompt.build_prompt`（E8 实测 prompt 不含单号） |
| §七 并发 dev1/qa2/de1/ar1 | `ROLE_LIMITS` + `plan_round` |
| §十 setsid+timeout（dev/qa/de 3600s、ar 1800s） | `spawn_role`（`ROLE_TIMEOUT` / `FT_QUEUE_ROLE_TIMEOUT_S`） |
| §十二 不做（skill/自动置待签/搬档案/删审计件） | 全部未实现（旁路只做叫人/领活/收货/提醒） |

## 七、局限与后续（供 R11 复核与 PM 验收）

1. **`_state/` 第 7 目录**：协议 §一 列六区，本实现加 `_state/spawned.json`（spawn 幂等台账，运行态、同被 `.gitignore` 覆盖）。属实现细节，未改协议六区语义；如 R11 认为越界，可改为在 `_log/` 内落台账。
2. **patch 校验口径**：`check_delivery` 用 `git apply --check`（当前工作区）＋若给 `--baseline` 则同时报告 HEAD 是否对齐；基线不等时仅告警不阻断（避免沙箱/真库时钟差误伤）。
3. **防饿死计数在真实轮次推进**：`starved` 落在票 frontmatter，由真实 spawn 那轮对被跳过票 +1（dry-run 不写，保证「重复 dry-run 结果一致」）。
4. **真实 `_queue` 仅被 `init` 建空目录**（`.gitignore` 已 ignore）；未投生产票、未起真实任务会话，符合「旁路先跑、不动现有骨架」。