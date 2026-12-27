# 交付：DS-DEV-361 · 自流转 v2 实施（常驻会话轮询唤醒）· 开发

> **单号** DS-DEV-361　**索引** #706　**台账回合** DEV-116（首轮）+ DEV-117（M1 返工）+ **DEV-119（M2 返工，本文档现行版见 §八）**
> **承接角色** 开发（系统线）　**派发角色** PM（PM-1597 派发；PM-1609 粗评 R7 退回返工 M1；PM-1610 粗评 R7-2 再退回返工 M2）
> **基线** 首轮 `9201611`（patch 12 文件，已入 HEAD `4a0e948`）；M1 返工 patch 基线 `8b7591f`（2 文件，已并入 M2 patch）；**M2 返工 patch 基线 `bea276d`（当前 HEAD），5 文件**（含未入库的 M1 改动）。
> **白名单禁改**：`orchestrator/v1/wakeup.py`（#701 在办）、`orchestrator/v1/orchestrator.py`（归属以 PM 粗评为准）——首轮与返工 patch 文件头**均不含**这两者（返工 `git diff --stat -- orchestrator/v1/wakeup.py` 空）。
> **R11**：交付后另出 **DS-QA-345（#707）**
> **协议依据**：`流转/协议-自流转目录待办盘-v2-常驻轮询唤醒-PM.md` §六 落地清单（用户 2026-12-24 批准常驻轮询）

## 结论

**本轮（DEV-117 · R7 返工）只做 §十二 M1：常驻轮询的 per-role 会话 id 已接回 loader.py 正路，票能真投出去、失败原因可辨识。** 返工 patch 2 文件 / 10,517B / MD5 `45d27467a2aa171a5a424c514422923f`，基线 `8b7591f`，`git apply --check` rc=0，解出物与工作区**逐字节相等（2/2 EQ）**。V1–V6 全部真跑通过（V1 在 `FT_ZCODE_MODE=host` 下用真票走到 `ok=true` + `_log` 落 `poll_sent`）；定向单测 **18/18 绿**（13 原有 + 5 新增含非 mock 用例）、dev360 回归 **30/30 绿**、全量 v1 **602 passed / 91 subtests passed**（PM 首轮同口径；只跑 `tests/` 子目录为 511/89）**零新增红**。同件顺手登记 **C-19**（`FT_QUEUE_POLL_COOLDOWN_S` 从「写了没人读」改为真读）。

**首轮（DEV-116）结论保留不变**：T1–T4 全部完成，T5 按派单移出本单。首轮交付件 12 文件（4 工具/脚本 + 7 角色文档 + 1 新测试），patch 53,392B / MD5 `e977632b386734c77a07a52b2434c7df`，基线 `9201611`，`git apply --check` rc=0，解出物与工作区**逐字节相等（12/12 EQ）**。首轮定向单测 13/13 绿；DS-DEV-360 回归 30/30 绿（无破坏）。首轮 patch 已由 PM 验收入库（HEAD `4a0e948`），本轮返工 patch 仅在其上叠加 M1 增量。

**两处如实上报（不阻断，但 PM 需知）**：
- **C-1 `sync_agents.sh --check` 在本机无法通过**：加载点 `~/.zcode/agents` 不存在（本平台直接读仓库源 `虚拟团队/agents/`）。`--check` 必然 exit=1，属环境事实非代码问题。T4 的可验证证据改为「源侧 7 份均含领取条 + 单测 T4AgentsTest」。
- **C-2 两个临时 worktree 目录未清干净**：`/tmp/dev361wt.lCgP`、`/tmp/dev361chk.OhHT`（均 detached 基线 `9201611`，仅用于生成/校验 patch，未改任何东西）。沙箱拒绝 `git worktree remove` 与 `rm -rf` 该路径，故残留。`git worktree prune` 亦需先删目录。**待结案后由有权限会话 `git worktree remove --force <两路径>`**；不影响仓库工作区与 patch。

## 三必答

### 数据口径声明

不涉及任何生产数据口径；本单仅改自流转工具脚本与角色文档，不动 `data/`、不动生产库、不碰复权口径。

### 指标来源声明

不涉及指标计算；仅自流转唤醒机制改动，无新增指标。

### 未成交·未执行记录声明

不涉及交易/成交；本单为基础设施改动，无交易执行记录。

## 一、逐项判据

### T1 · `scripts/queue_monitor.py` 去 spawn、改投轮询（核心）✔

- **删除 spawn 分支**：`spawn_role()` 整函数删除（单测 `test_spawn_role_removed`）；`--no-spawn`/`--spawn-cooldown-s` 保留为兼容 no-op（help 注明「v2 已无 spawn」）。
- **投轮询**：`plan_round` 按 role 分组，仅对**有票**角色生成候选（`inbox_count>0`，无票不打扰）；`poll_role()` 经 `adapters.zcode_app.ZcodeAppAdapter._deliver_via_host`（per-role 常驻宿主，`session/resume`+`session/send`）投 §二 模板 `MSG_POLL`；content 非空 → 不触发 `pointer_message`、不写 `delivered`。
- **消息不带单号**：`MSG_POLL` 正则 `[A-Z]{2,}-[A-Z]{2,}-\d+` 零命中（`test_message_has_no_tid`）；三硬规则写进模块头 docstring。
- **无票不打扰**：inbox 空 → `poll_role` 零调用（`test_no_ticket_no_poll`）。
- **失败 poll_failed 不计 attempt**：`poll_role` 失败（import 异常 / host_unavailable / ok=False）→ 落 `poll_failed` 流水、票留 inbox、**不写冷却**（ledger 无 `poll|<role>`），下一轮可重投（`test_poll_failed_keeps_ticket_and_no_cooldown`）。
- **同角色冷却 ≥30min**：`POLL_COOLDOWN_DEFAULT=1800`；冷却按 role 粒度（key=`poll|<role>`），冷却内跳过并落 `poll_cooldown`（`test_cooldown_skips_and_logs`）；`--poll-cooldown-s` 有硬下限 `max(1800, 入参)`（`test_poll_cooldown_floor_30min`）。
- **成功 poll_sent 不写 delivered**：`test_poll_sent_on_success` 断言流水含 `poll_sent`、不含 `delivered`。

### T2 · `scripts/queue_ticket.py` seal → advance 接缝 ✔

- seal 通过写 outbox `DONE_<tid>.md` 后，**同步写** `orchestrator/v1/sessions/<role>/DONE_<tid>.md`（`_write_session_done`）。
- `stage` 取卡片当前阶段（`_card_stage` 读 `orchestrator/v1/tasks/<state>/<tid>.json` 的 `state`）；读不到卡（沙箱/脱库）回落票上 `stage`，**不因缺卡阻断盖章**（`test_write_session_done_uses_ticket_stage_when_no_card` / `test_card_stage_reads_tasks_json`）。
- front-matter 含 `task_id`/`role`/`stage`（实值，非 done）/`status: done`。**不改 advance 本身**。

### T3 · `scripts/advance_cron.sh` 去 wakeup + `cron_queue_monitor.sh.example` ✔

- `advance_cron.sh`：删除第 2 步 wakeup 调用块（原 `timeout $WAKEUP_TIMEOUT $PYTHON $WAKEUP_SCRIPT --once …` 及前置 CONFIG/WAKEUP_SCRIPT 存在性检查），仅保留 advance；第 2 步位置改为「已停用」注释；文件头补「2026-12-24 协议 v2：wakeup 停用，唤醒归 queue_monitor 投轮询」。`bash -n` 通过；单测 `test_advance_cron_has_no_wakeup_call` 断言无可执行 `--once` 调用。
- `cron_queue_monitor.sh.example`：v2 说明（不 spawn、投模板消息）；**取消 `ZCODE_BIN` 硬前置**（`${ZCODE_BIN:?}` 已移除，`test_example_no_zcode_bin_hard_requirement`）；新增 `FT_QUEUE_POLL_COOLDOWN_S` 说明。

### T4 · `虚拟团队/agents/*.md`（7 份）加【待办盘】领取条 ✔（源侧）

- 7 份均加同一条（pm 在「派单规则」末、其余在「硬规矩」首）：
  > **收到【待办盘】消息时**：执行 `.venv/bin/python scripts/queue_ticket.py claim --role <本角色>` → 按票上指针读派单 → 干活 → 交付物放 `虚拟团队/流转/_queue/outbox/<单号>.<次数>/` → 跑 `seal` 盖章 → 会话正文回报一行。没有票就什么都不做。
- 校验：`grep` 7/7 命中；单测 `test_all_seven_have_claim_bar` 断言 7 份均含领取条且指向 `queue_ticket.py claim`。
- **`sync_agents.sh --check` 环境阻断**：见 C-1。加载点 `~/.zcode/agents` 不存在，`--check` exit=1（「错误：加载点不存在」）。源侧文件本身一致，按平台读源模式不受影响。

### T5 · `wakeup.py` 弃用注记（移出本单）✔

不在本单 patch 内（文件头核对：12 个 `diff --git` 无 `wakeup.py`/`orchestrator.py`）；cron 停调已由 T3 达成；弃用注记随 #701 收口批补。

---

## 二、运行时实证（沙箱，非断言自述）

- 全部测试用 `tempfile` 沙箱；投轮询一律 `mock.patch.object(qm, "poll_role", …)` 与 `mock.patch.object(qt, "REPO_ROOT", tmp)`——**不拉起真实会话、不连 app-server、不写真实 `sessions/`/`tasks/`/`虚拟团队/流转/`/`data/`**。
- 首跑（T2 写真实路径那次）曾泄漏一个 `orchestrator/v1/sessions/dev/DONE_DS-DEV-995.md`，**已即时 `rm` 清除并复核不存在**；后续已加 `REPO_ROOT` mock，复跑零残留。

| 子集 | 命令 | 结果 |
|---|---|---|
| E1 | `python3 scripts/test_dev361_unit.py T1PollTest` | Ran 8 · OK |
| E2 | `python3 scripts/test_dev361_unit.py T2SealTest` | Ran 2 · OK |
| E3 | `python3 scripts/test_dev361_unit.py T3CronTest` | Ran 2 · OK |
| E4 | `python3 scripts/test_dev361_unit.py T4AgentsTest` | Ran 1 · OK |
| E5 | `python3 scripts/test_dev361_unit.py`（全量） | Ran 13 · OK |
| 回归 | `PYTHONPATH=orchestrator/v1/tests python3 orchestrator/v1/tests/test_dev360_fixes.py` | Ran 30 · OK（无破坏） |

---

## 三、机检与验收

| 机检 | 工具/方法 | 结果 |
|------|------|------|
| 三必答 | `validate_deliverable(text, role="dev")` | 通过（三必答齐全） |
| deliverable head | 首行 `# 交付：DS-DEV-361` | 通过 |
| 证据矩阵 | 本文件 `## Evidence Matrix` E1–E5 五行 7 列 | 通过 |
| bash 语法 | `bash -n scripts/advance_cron.sh` | OK |
| py 语法 | `py_compile` queue_monitor / queue_ticket / test | OK |

---

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `FT_ZCODE_MODE=host .venv/bin/python scripts/queue_monitor.py --json --repo-root <repo> --queue-root /tmp/q361_v1b`（沙箱内真票 DS-QA-902 + `source wakeup_env.sh`） | `polled[0]={"role":"qa","ok":true,"inbox_count":1,"channel":"zcode_app"}`；`_log` 同刻落 `poll_sent` | /tmp/q361_v1b_out.txt | 2026-12-25 13:24:58 | 281 | b03c771f2bf1a4f59d6369e24332217f |
| E2 | 同沙箱立即二次跑（V3 冷却） | `polled=[]`；`_log` 新增 `poll_cooldown role=qa` | /tmp/q361_v3_out.txt | 2026-12-25 13:31:22 | 213 | ac00bb6ea56f5e2b36aa6a0ce75e5f43 |
| E3 | `FT_ZCODE_MODE=inline … --queue-root /tmp/q361_v2e`（V2 无票） | `polled=[]`、`would_poll=[]`；`_log` 文件不存在（零 poll_* 行） | /tmp/q361_v2e_out.txt | 2026-12-25 13:31:14 | 183 | 843775d25cdba0f1f72179b15fc2b0d0 |
| E4 | `FT_ZCODE_MODE=inline … --queue-root /tmp/q361_v24`（V4 失败路径，有票 DS-QA-900） | `polled[0]={"role":"qa","ok":false,"inbox_count":1,"failed":true,"detail":"mode_inline"}`；票仍在 inbox、`attempt: 1` 不变 | /tmp/q361_v4_out.txt | 2026-12-25 13:31:15 | 299 | 6aaaf480736d46e01cdd5841c3b15596 |
| E5 | `python3 scripts/test_dev361_unit.py -v` / `pytest test_dev360_fixes.py -q` / `pytest orchestrator/v1 -q` | `Ran 18 tests … OK`（13 原有 + 5 新增，含 V5 非 mock 用例）/ `30 passed` / `602 passed, 91 subtests passed` | scripts/test_dev361_unit.py | 2026-12-25 13:26:34 | 12322 | a7a4908b51710849f7b3a1e530551086 |

> 首轮（DEV-116）的 5 行证据矩阵已被上表取代（同一 `test_dev361_unit.py` 已加 T5 用例，MD5 由 `8ec34ff4…` 变为 `a7a4908b…`）；首轮时点值见 §七「首轮证据留痕」，**勿按当前文件复算**。

---

## 四、补丁白名单

**返工 patch（现行，2 文件，基线 `8b7591f`）**：

| # | 路径 | 类型 |
|---|---|---|
| 1 | `scripts/queue_monitor.py` | 改（M1：loader 正路注入 session + detail 可辨识 + C-19） |
| 2 | `scripts/test_dev361_unit.py` | 改（M1：新增 T5 会话注入/失败 detail 5 用例） |

**patch 文件**：`流转/patch-DS-DEV-361-自流转v2实施-常驻轮询唤醒-开发.patch`（**10,517B，MD5 `45d27467a2aa171a5a424c514422923f`，2 个 `diff --git`，基线 `8b7591f`（当前 HEAD）**）。

**首轮 patch（历史，已入 HEAD `4a0e948`，12 文件）**：`scripts/queue_monitor.py`(改/T1) · `scripts/queue_ticket.py`(改/T2) · `scripts/advance_cron.sh`(改/T3) · `orchestrator/v1/config/cron_queue_monitor.sh.example`(改/T3) · `虚拟团队/agents/{architect,data-engineer,developer,gatekeeper,pm,supervisor,tester}.md`(改/T4，7 份) · `scripts/test_dev361_unit.py`(新/测试)。首轮文件 53,392B / MD5 `e977632b386734c77a07a52b2434c7df`，基线 `9201611`，已由 PM 验收入库。

---

## 五、patch 方法

**返工**：`git diff -- scripts/queue_monitor.py scripts/test_dev361_unit.py`（只列显式路径，不 `git diff HEAD` 全量、不 `git add .`/`-A`，工作区他单改动不进 patch）→ 干净 detached worktree（`git worktree add --detach /tmp/b361chk HEAD`）内 `git apply --check` **rc=0** → `git apply` → 2/2 文件 `md5sum` 与工作区逐字节相等（`517f527f…` / `a7a4908b…`）。

**首轮**：干净 detached worktree（基线 `9201611`）→ 复制白名单 12 文件 → `git add -N scripts/test_dev361_unit.py` → `git diff -- <12 显式路径>` 生成。第二个干净基线 worktree `git apply --check` rc=0 → `git apply` → 12/12 文件 `cmp` 与工作区逐字节相等（全 EQ）。

---

## 六、R7 注记

**R7-1（本轮新增，DEV-117）**：本交付件首轮头写「基线 `9201611` / patch 12 文件」；返工后 patch 已重出为「基线 `8b7591f` / 2 文件」。**两版都真实存在且各有其时点含义**——首轮 12 文件已入 HEAD `4a0e948`（`git cat-file -e HEAD:scripts/queue_ticket.py` 等 5 文件实测 HEAD:yes），故返工不得再以 `9201611` 为基线重出全量 patch（会把已入库改动重复计入），改以当前 HEAD `8b7591f` 为基线只出 M1 增量。首轮 patch 文件已被覆盖，其 MD5/size 保留在 §四 历史段。

**R7-2（首轮）**：无新增口径更正（本单为唤醒机制 v2 实施，不涉及口径变更）。**C-1 / C-2 为环境/沙箱事实**，已在结论节如实上报，非规则口径变更。

---
## 七、R7 返工正文（DEV-117 · 只做 §十二 M1）

**退回依据**：`流转/粗评-DS-DEV-361-自流转v2实施-常驻轮询唤醒-PM.md` R7 缺陷 D-1 —— 首轮 `poll_role` 构造 `ZcodeAppAdapter(binary=…, cwd=…)` **不传 `session`**，`zcode_app._deliver_via_host` 在 `if not self._session: return None` 处短路，`poll_role` 一律记 `host_unavailable`，票永不离开 inbox；首轮 V1 靠 mock 才「过」。

### M1-1 会话解析接回 loader 正路（禁硬编码、禁第三入口）

`scripts/queue_monitor.py` 新增 `_import_loader()` + `_resolve_role_session(role)`：延迟导入 `orchestrator/v1/adapters/loader.py`（首轮唤醒链路已在用的既有解析正路），调 `loader.load_chain(role, probe_alive=False)` 取链里 `name == "zcode_app"` 的适配器 `_session`；**没有新增任何第二/第三种解析入口**（`grep -n "_import_loader\|_resolve_role_session" scripts/queue_monitor.py` 命中 102/111/118/151 四处，全在本文件内自用）。

`poll_role` 改为：

```python
session, sdetail = _resolve_role_session(role)
if not session:
    return {"role": role, "ok": False, "inbox_count": n, "failed": True, "detail": sdetail}
ad = zc.ZcodeAppAdapter(session=session, binary=zbin, cwd=str(repo_root))
```

**无硬编码会话 id**：`grep -n "sess_" scripts/queue_monitor.py` → **rc=1（零命中）**；`grep -nE "session\s*=\s*['\"]sess" scripts/queue_monitor.py` → **rc=1（零命中）**。

### M1-2 detail 可辨识（no_registry / no_session 不再与宿主启动失败混为 host_unavailable）

| 情形 | detail | 判据落点 |
|---|---|---|
| 注册表无该角色（且链里也无可用 zcode_app 会话） | `no_registry` | `reg = json.loads(Path(loader.default_runtime_path()).read_text())`；`not isinstance(reg.get(role), dict)` |
| 注册表有该角色但 id 为空 | `no_session` | 同上，`entry` 是 dict 但无可用 `_session` |
| 未导 `FT_ZCODE_MODE=host`（适配器 inline 短路） | `mode_inline` | `res is None` 且 `zc._env_mode() == "inline"` |
| host 模式但宿主起不来/首投超时 | `host_start_failed` | 构造异常 或 `not res.ok` 且 `res.detail` 含「宿主不可用」 |
| 解析器自身异常 | `loader_error: …` | `except` 分支（不吞异常、不降级成 host_unavailable） |

### M1-3 `_ensure_host` 的 mode 依赖显式化 + 部署口径

**部署口径（必须写进 crontab）**：值班员 cron 行必须 `source /home/super/.orca/wb-sign-notify/wakeup_env.sh`（该文件导出 `ZCODE_BIN=/home/super/.zcode/server/bin/zcode`、`FT_ZCODE_MODE=host`、`FT_ZCODE_HOST_IDLE_S=1800`）。**未导 `FT_ZCODE_MODE=host` 时 `_env_mode()` 缺省 `inline`，轮询必然投不出去**——此时 `poll_role` 记 `detail="mode_inline"` 并在 `_log` 落 `poll_failed`，可一眼区分「部署没配」与「宿主真挂了」；不得再笼统报 `host_unavailable`。

### C-19（非阻断，同件顺手改）

`orchestrator/v1/config/cron_queue_monitor.sh.example:15` 写了 `FT_QUEUE_POLL_COOLDOWN_S`，但首轮代码全仓 **0 处读取**（只有 `--poll-cooldown-s`，下限硬取 `max(1800, n)`）——文档-代码不一致。本轮改为 `--poll-cooldown-s` 默认 `None`，缺省时真读 `FT_QUEUE_POLL_COOLDOWN_S`（非法值回落 `POLL_COOLDOWN_DEFAULT`），硬下限仍 `max(1800, n)`：

```python
if poll_cd_raw is None:  # C-19：样例 cron 的 FT_QUEUE_POLL_COOLDOWN_S 现在真的被读取
    try:
        poll_cd_raw = int((os.environ.get("FT_QUEUE_POLL_COOLDOWN_S") or "").strip() or POLL_COOLDOWN_DEFAULT)
    except ValueError:
        poll_cd_raw = POLL_COOLDOWN_DEFAULT
poll_cd = max(POLL_COOLDOWN_DEFAULT, poll_cd_raw)  # 硬下限 ≥30min
```

### V1–V6 逐条真跑原始输出（沙箱，未污染现网 `_queue`）

**V1 · host 模式一张真票 → `ok=true` + `_log` 落 `poll_sent`**（沙箱 `/tmp/q361_v1b`，`queue_ticket.py init/issue --tid DS-QA-902 --stage test-review`，`source wakeup_env.sh`）：

```
$ .venv/bin/python scripts/queue_monitor.py --json --repo-root <repo> --queue-root /tmp/q361_v1b
{"dry_run": false, "spawn": true, "queue_root": "/tmp/q361_v1b", "polled": [{"role": "qa", "ok": true, "inbox_count": 1, "channel": "zcode_app"}], "would_poll": [], "expired": [], "routed": [], "pm_pending": 0, "reminders": ["PM 有 0 件待验收", "role=qa 有 1 张票可领"]}
```

`_log/2026-12-25.jsonl`：

```
{"ts": "2026-12-25T13:24:58+08:00", "kind": "issue", "tid": "DS-QA-902", "role": "qa", "attempt": 1, "priority": "P1", "path": "/tmp/q361_v1b/inbox/DS-QA-902.1.md"}
{"ts": "2026-12-25T13:24:58+08:00", "kind": "poll_sent", "role": "qa", "inbox_count": 1, "cooldown_s": 1800}
```

**V2 · 无票角色不投**（沙箱 `/tmp/q361_v2e` 空盘）：

```
{"dry_run": false, "spawn": true, "queue_root": "/tmp/q361_v2e", "polled": [], "would_poll": [], "expired": [], "routed": [], "pm_pending": 0, "reminders": ["PM 有 0 件待验收"]}
```

`_log/2026-12-25.jsonl` **不存在**（`cat` → No such file，零 `poll_*` 行）。

**V3 · 同角色 30 分钟内二次跑 → `poll_cooldown`**（同沙箱立即再跑）：

```
{"dry_run": false, "spawn": true, "queue_root": "/tmp/q361_v1b", "polled": [], "would_poll": [], "expired": [], "routed": [], "pm_pending": 0, "reminders": ["PM 有 0 件待验收", "role=qa 有 1 张票可领"]}
```

`_log` 新增：`{"ts": "2026-12-25T13:31:22+08:00", "kind": "poll_cooldown", "role": "qa", "inbox_count": 1}`

**V4 · 失败路径票留 inbox、attempt 不变**（沙箱 `/tmp/q361_v24` 有票 DS-QA-900 + 未导 host 模式）：

```
{"dry_run": false, "spawn": true, "queue_root": "/tmp/q361_v24", "polled": [{"role": "qa", "ok": false, "inbox_count": 1, "failed": true, "detail": "mode_inline"}], "would_poll": [], "expired": [], "routed": [], "pm_pending": 0, "reminders": ["PM 有 0 件待验收", "role=qa 有 1 张票可领"]}
```

`_log`：`{"ts": "2026-12-25T13:21:03+08:00", "kind": "poll_failed", "role": "qa", "inbox_count": 1, "detail": "mode_inline"}`；`ls /tmp/q361_v24/inbox` → `DS-QA-900.1.md`（仍在）；`grep -n attempt /tmp/q361_v24/inbox/DS-QA-900.1.md` → `6:attempt: 1`（未变）。

**V5 · 非 mock 用例：拦截适配器构造参数断言 session 非空且来自注册表**（`scripts/test_dev361_unit.py::T5SessionInjectionTest`，读真实 `orchestrator/v1/state/agents_runtime.json`，用 `_Spy` 替换 `zc.ZcodeAppAdapter` 捕获 kwargs，断言 `captured["session"] == reg["qa"]["zcode_app"]` 且非空；另 4 例覆盖 `no_registry` / `no_session` / `mode_inline` / `host_start_failed`）。

**V6 · 回归**：

```
$ .venv/bin/python scripts/test_dev361_unit.py -v
...
Ran 18 tests in 0.1s
OK
$ PYTHONPATH=orchestrator/v1:orchestrator/v1/tests .venv/bin/python -m pytest orchestrator/v1/tests/test_dev360_fixes.py -q
30 passed in 0.19s
$ PYTHONPATH=orchestrator/v1:orchestrator/v1/tests .venv/bin/python -m pytest orchestrator/v1/tests -q
511 passed, 89 subtests passed in 68.94s (0:01:08)
$ PYTHONPATH=orchestrator/v1:orchestrator/v1/tests .venv/bin/python -m pytest orchestrator/v1 -q
602 passed, 91 subtests passed in 71.86s (0:01:11)
```

**全量 v1 无新增红**。**口径对齐 PM 首轮**：PM-1607 记录的「602 passed / 91 subtests」= `pytest orchestrator/v1`（含 `tests/` 之外被 conftest 收集的用例）；只跑 `orchestrator/v1/tests` 时为 511/89。两种口径本轮均全绿，返工前后一致（无新增红）。

### 禁改与副作用（如实上报）

- `orchestrator/v1/wakeup.py`：`git diff --stat -- orchestrator/v1/wakeup.py` **空输出**（零改动）；`orchestrator/v1/orchestrator.py` 同为零改动。
- 数据库：零写库（本轮全部为脚本 + 沙箱队列，`data/` 无任何写入；证据链为 `/tmp` 沙箱 `_log` / `inbox` 与测试输出）。
- **副作用**：V1 真跑在 `state/zcode_app/qa/` 起了/复用宿主进程（`ZCODE_BIN` 指向 `wakeup_env.sh`），并按 §二 模板（不带单号）向 qa 常驻会话投了一条消息。这是 V1「真票走到 ok=true」的必要动作，属彩排预期；未触碰卡片、索引、台账。

### 首轮证据留痕（DEV-116 时点值，勿按当前文件复算）

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `python3 scripts/test_dev361_unit.py T1PollTest` | Ran 8 OK（去 spawn/无票不投/poll_sent/poll_failed 不计 attempt/冷却/不带单号/≥30min/dry-run） | scripts/test_dev361_unit.py | 2026-12-24 22:02:39 | 8944 | 8ec34ff477395ea972a943e62b38aa8b |
| E2 | `python3 scripts/test_dev361_unit.py T2SealTest` | Ran 2 OK（seal 写 sessions/DONE stage=卡或票、status=done） | scripts/test_dev361_unit.py | 2026-12-24 22:02:39 | 8944 | 8ec34ff477395ea972a943e62b38aa8b |
| E3 | `python3 scripts/test_dev361_unit.py T3CronTest` | Ran 2 OK（advance_cron 无 wakeup --once；example 无 ZCODE_BIN 硬前置） | scripts/test_dev361_unit.py | 2026-12-24 22:02:39 | 8944 | 8ec34ff477395ea972a943e62b38aa8b |
| E4 | `python3 scripts/test_dev361_unit.py T4AgentsTest` | Ran 1 OK（7 份 agents 均含领取条） | scripts/test_dev361_unit.py | 2026-12-24 22:02:39 | 8944 | 8ec34ff477395ea972a943e62b38aa8b |
| E5 | `python3 scripts/test_dev361_unit.py` | Ran 13 OK（全量） | scripts/test_dev361_unit.py | 2026-12-24 22:02:39 | 8944 | 8ec34ff477395ea972a943e62b38aa8b |

---

## 八、R7-M2 返工（DEV-119 · PM-1610 · 2026-12-25）—— 唤醒通道改回 oneshot（AR-077 A6/A7/A8）

> **派单依据**：本单 §十三「必改项 M2」第 1–6 条；粗评 `粗评-DS-DEV-361-…-PM.md` R7-2 二.4 / 三。
> **本轮基线**：HEAD `bea276d`（M1 返工 patch 尚未入库，故新 patch 含 M1+M2，相对 HEAD 共 5 文件）。
> **M1 不回退**：`_resolve_role_session`（loader 正路解析）与 `_poll_via_app` 全量保留，只降为通道②。

### 1. 结论

`poll_role` 已按 AR-077 A6/A8 改为**链式降级**：通道① **oneshot 随用随建**（worker 主通道；`zcode --prompt <§二 模板> --cwd <repo> --mode guarded --no-browser --json` + `setsid -f` + `timeout`；**不读 `FT_ZCODE_MODE`**、永不 resume）→ 通道② **zcode_app 常驻宿主**（A7 降为可选兜底，M1 的 per-role 会话解析保留）→ 全链失败 `ok=False`，落 `poll_failed`、票留 inbox、不计 attempt。

**V1 真跑（缺省 env，未 source、`FT_ZCODE_MODE` 实测未设）一次通过**：`polled=[{role:qa, ok:true, channel:zcode_oneshot}]`、`_log` 落 `poll_sent`，且真会话回执为「待办盘无票，返回待命。」（`sessionId=sess_04d5b6c2…`）——证明**消息真的投进了 agent 会话**，不是只起了个进程。

新 patch **5 文件 / 27,661B / MD5 `305c9d2fc253be56d878967041ffe279`**，基线 `bea276d`，`git apply --check` rc=0，干净 worktree 解出物 **5/5 逐字节相等**。

### 2. M2 逐条落点（派单 §十三 第 1–6 条）

| # | 要求 | 落点 | 实测 |
|---|---|---|---|
| 1 | `poll_role` 不再只走 `_deliver_via_host` | `scripts/queue_monitor.py`：新增 `_oneshot_spawn`（v1 `spawn_role` 形态），原体抽为 `_poll_via_app`，`poll_role` 按 `POLL_CHANNELS` 链式降级 | W1 真跑 ok=true / channel=`zcode_oneshot`；T7-1/T7-2 绿 |
| 2 | 消息仍走 §二 通用模板、不带单号 | `_oneshot_spawn` 直接把 `content`（缺省 `MSG_POLL`）作为 `--prompt`，不拼单号 | T7-1 断言 `argv[--prompt]` == `qm.MSG_POLL`，且 `MSG_POLL` 不匹配 `(DS\|SL\|PM)-[A-Z]+-\d+` |
| 3 | 首通道失败按链降级，全链失败落 `poll_failed` | `POLL_CHANNELS = ("zcode_oneshot", "zcode_app")`；失败 detail 取末通道原因（保留 `no_registry/no_session/mode_inline/host_start_failed` 可辨识性） | W5 真跑：attempts=`no_zcode_bin` → `mode_inline`，`poll_failed` 落盘、票留 inbox |
| 4 | `ok` 只判「会话已起」，不伪造投递 | 返回 `detail=pid=<pid>` + `log` 路径；完成判据仍是 DONE 落盘（注释写明） | 代码注释 + W1 回执（ok=true 后由 DONE/outbox 判完成） |
| 5 | `agents.yaml` 若需改动给 diff 与理由 | `ar` 链首改 `zcode_oneshot`（A6：ar 属 worker），`zcode_app` 保留为**可选兜底**（A7「降为可选」）；`dev/qa/de` 本已 oneshot 链首未动；`pm`/`guardian` 常驻面未动；`supervisor` 归属待用户拍板（A6）故未动 | T7-5 断言 dev/qa/de/ar 链首 oneshot 且含 app 兜底、guardian 链首 app |
| 6 | 不得把 `FT_ZCODE_MODE=host` 当隐含前提 | `_oneshot_spawn` 只读 `ZCODE_BIN` / `FT_ZCODE_ONESHOT_MODE`（缺省 guarded）/ 超时，不读 `_env_mode` | W1 真跑 `FT_ZCODE_MODE` 未设仍 ok=true；T7-2 断言 `FT_ZCODE_MODE=inline` 下仍走 oneshot |

### 3. 改动文件与理由（含 2 个既有断言随配置口径更新）

| # | 文件 | 性质 | 理由 |
|---|---|---|---|
| 1 | `scripts/queue_monitor.py` | 修改 | 通道改回 oneshot + 链式降级（M2 第 1–4、6 条）；顺带删掉 HEAD 已有的 `ROLE_TIMEOUT` 重复定义行（零行为变化） |
| 2 | `scripts/test_dev361_unit.py` | 修改 | 新增 T7 六例；`_Base` 加通道 env 隔离（防继承真实 `ZCODE_BIN` 真起会话）；M1 的 3 个 T5 用例改用**沙箱注册表**——`state/agents_runtime.json` 是运行时文件不入 git，原写法在干净 worktree（R11 常见形态）必红，属假 FAIL 源 |
| 3 | `orchestrator/v1/config/agents.yaml` | 修改 | M2 第 5 条：`ar` 链首 oneshot |
| 4 | `orchestrator/v1/tests/test_adapters.py` | 修改（断言随配置） | 该用例逐字断言 `ar` 旧链序 `[zcode_app, zcode_oneshot, fs_queue]`；配置按 M2 改后必须同步，否则主仓回归永久假红 |
| 5 | `orchestrator/v1/tests/test_dev357_fixes.py` | 修改（断言随配置） | 同上：`test_t10` 把 ar 与 guardian/supervisor 绑在同一断言，已拆出 ar（判据强度不变） |

> **文件域说明（请 PM 裁定，非本单判据）**：#4/#5 属**他单的断言文件**，本单只改「ar 链序」这一处期望值（各 4–5 行，含注释），未改任何判据强度；不改则本单入库后主仓回归必红。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `git apply --check` + `git apply`（干净 worktree `/tmp/patch361r7`，HEAD `bea276d`） | rc=0；解出物 5/5 `EQ` | `虚拟团队/流转/patch-DS-DEV-361-自流转v2实施-常驻轮询唤醒-开发.patch` | 2026-12-25 15:51:26 | 27661 | 305c9d2fc253be56d878967041ffe279 |
| E2 | `.venv/bin/python -B scripts/test_dev361_unit.py` | `Ran 24 tests … OK`（13 首轮 + 5 M1 + 6 M2）；主仓与干净 worktree 均 24/24 | `scripts/test_dev361_unit.py` | 2026-12-25 15:51:08 | 19024 | 27755bad7e53a5c552e03326703a9e32 |
| E3 | `pytest orchestrator/v1/tests/{dev360_fixes,dev359_fixes,dev357_fixes,adapters}.py -q` | `93 passed`（主仓与干净 worktree 一致） | `orchestrator/v1/tests/test_adapters.py` / `test_dev357_fixes.py` | 2026-12-25 15:47:09 | 30273 / 18135 | b02ec318c83d92e188a42265cedcaf3f / ae3ed3acd3122c336bef145940d3fdcd |
| E4 | W1 真跑（缺省 env，`ZCODE_BIN`=真二值，沙箱队列 1 张 qa 票）→ `run_round` | `polled=[{role:qa,ok:true,channel:zcode_oneshot}]`；`poll_sent` 落盘；真会话回执「待办盘无票，返回待命。」`sessionId=sess_04d5b6c2…` | `/tmp/w1_361_537e0_wo/q/_log/poll-qa-20261225T154759.log`、`…/_log/2026-12-25.jsonl` | 2026-12-25 15:48:48 / 15:47:59 | 856 / 109 | 41947460910756501d9cb3f1f80cc71d / ea4c2d5c5337258595ed3a7d586238c9 |
| E5 | W5 真跑（`env -u ZCODE_BIN -u FT_ZCODE_MODE`）→ `poll_role` + `run_round` | attempts=`[{no_zcode_bin},{mode_inline}]`；`poll_failed` 落盘；票留 inbox | `/tmp/w5_361_7ha34t6g/q/_log/2026-12-25.jsonl` | 2026-12-25 15:48:25 | 116 | b37fee7ce2025c85abcc14b6df90f87b |
| E6 | W2 真跑 `scripts/queue_monitor.py --dry-run --repo-root $PWD` | `投轮询: 0 投 / 0 失败 / 计划 0`，无写入 | 主仓真实队列 | 2026-12-25 15:48 | — | — |
| E7 | 禁改与零写库：`git diff --stat -- orchestrator/v1/wakeup.py orchestrator/v1/orchestrator.py data/`；`grep -c sess_ scripts/queue_monitor.py` | 空输出（0 行）；`0`（无硬编码会话 id） | — | — | — | — |
| E8 | 通道源文件 | — | `scripts/queue_monitor.py` | 2026-12-25 15:42:31 | 30152 | 5e3bcce49211e9e21a09ae7e0061753f |
| E9 | 角色链配置 | — | `orchestrator/v1/config/agents.yaml` | 2026-12-25 15:42:55 | 5437 | 489e78b18740182c61eabf718d6fcced |

### 4. 三必答

**数据口径声明**：本轮零数据写入。未改 `data/`（`git status --short -- data/` 0 行）、未动复权/清洗/填充逻辑；全部证据在 `/tmp` 沙箱队列。

**指标来源声明**：未动指标计算（`src/factors/`、`indicators/` 零改动），不涉 R4。

**未成交/未执行记录**：不涉回测与信号，无 R9/R10 事项。通道侧「未执行」只有 W5 故意构造的全链失败一次：票留 inbox、不计 attempt，符合 M2 第 3 条。

### 5. 遗留与风险

- **CAVEAT-1（口径解读，请 PM 确认）**：M2 第 5 条「常驻 zcode_app 只留 PM/守门人」，本单实现为「worker 链首一律 oneshot、app 仅作**可选兜底**」——依据 A7 原文「zcode_app 降为可选」，未从 worker 链中整行删除 app（删行会连带改变 `wakeup.py` 的 pointer 投递面，超出本单「值班员唤醒」范围）。若 PM 要求整行删除，请另下指令。
- **CAVEAT-2**：`pm` 链首仍是 oneshot（DS-DEV-352 的 D1 修复），与 A6「常驻面=PM/守门人」的措辞不完全一致；该链序非本单范围，未动。
- **CAVEAT-3**：`supervisor` 链未动（A6 明示「归属属 §四待用户拍板」）。
- **R-1（本轮已修，供复核参考）**：M1 的 3 个 T5 用例原依赖仓库内 `state/agents_runtime.json`，在干净 worktree 会 3 红（实测：`no_registry != host_start_failed/mode_inline`，且 `FileNotFoundError`）。已改沙箱注册表，干净 worktree 24/24 绿——**R11 若在 worktree 跑不会再被这个环境事实误判**。
- **真实副作用**：W1 在 `state/zcode_app/qa/` 侧起过一次真实 oneshot 会话（回执「待办盘无票，返回待命。」后自行退出，无残留进程）；未触碰卡片/索引/台账/主库。

### 6. 本单改动文件清单（结案人显式 add，禁 `add .` / `add -A`）

1. `scripts/queue_monitor.py`（修改）
2. `scripts/test_dev361_unit.py`（修改）
3. `orchestrator/v1/config/agents.yaml`（修改）
4. `orchestrator/v1/tests/test_adapters.py`（修改 · 断言随配置）
5. `orchestrator/v1/tests/test_dev357_fixes.py`（修改 · 断言随配置）
6. `虚拟团队/流转/交付-DS-DEV-361-自流转v2实施-常驻轮询唤醒-开发.md`（修改 · 本文档）
7. `虚拟团队/流转/patch-DS-DEV-361-自流转v2实施-常驻轮询唤醒-开发.patch`（修改 · 新 patch）
8. `虚拟团队/05-台账.md`（追加 DEV-119 回合）
9. `orchestrator/v1/sessions/dev/DONE_DS-DEV-361.md`（回执，`stage: dev`）
