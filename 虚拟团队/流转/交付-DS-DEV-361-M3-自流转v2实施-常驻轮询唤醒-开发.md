# 交付：DS-DEV-361 · 自流转 v2 实施（常驻会话轮询唤醒）· 开发 · 第 2 次（M3 返工）

> **单号** DS-DEV-361｜**索引** #706｜**票** `_queue/claimed/dev/DS-DEV-361.2.md`（第 2 次，attempt=2）
> **承接角色** 开发（系统线）｜**派发角色** PM（PM-1597 派发；R7 退回链：PM-1609 → M1，PM-1610 → M2，PM-1611 → M3）
> **基线** `197ca8c`（当前 HEAD）｜**patch** 7 文件 / +439 −27 / 34,270B / MD5 `44c3854aa811e1e0d522d433a5f5b13a`
> **本轮范围** 派单文件 §十四 M3 必改项 1–3 + §十五（MSG_POLL 占位符）；**M1/M2 方向与实现不回退**
> **上位判据** 派单文件 §一 T1–T5、§二 三硬规则、§十一~§十五；协议 v2 §五（唯一判据源）

## 结论

**本轮只做 M3：把 M2 自引入的 2 处回归红修掉，并给出可复现的全量证据。**

1. **M3-1 两处红 → 改法①（保留 `ar` = `zcode_oneshot` 链首，合 AR-077 A6/A8）**：`test_done_stage_352.py`
   与 `test_zcode_adapters.py` 的 `ar` 断言按新语义改写，注释标 `DS-DEV-361 M2/M3`；
   `guardian` / `supervisor` 断言**保持 `zcode_app` 链首不变**，并在单测里新增显式断言钉死（防再次顺手漂移）。
2. **M3-2 全量可复现**：固定命令 + 固定环境口径（见 §B），实测 **526 passed / 89 subtests / 0 failed**；
   同命令在干净基线 `197ca8c` 上同为 526 passed（零新增失败）。
3. **M3-3 W7 端到端半成品**：新增单测 `W7EndToEndTest` —— 沙箱造票 → 值班员一轮投轮询（mock 通道）→
   `_log` 落 `poll_sent`、票仍留 `inbox/` → 角色会话按模板消息 `claim --role dev` → 票原子移入
   `claimed/dev/<tid>.1.md`（attempt 不变）→ `_log` 落 `claim` 行（claimant / lease_until 在位）。
   全程不碰真实票盘、不起真实会话。

## §A M3 逐项对账

| M3 项 | 要求 | 本轮落地 | 判据 |
|---|---|---|---|
| M3-1 | 修掉 2 处自引入红；两改法任选一并写理由；`guardian`/`supervisor` 必须仍 `zcode_app` | 选**改法①**：`ar` 属 worker（AR-077 A6/A8），链首 `zcode_oneshot` 随用随建、`zcode_app` 降为可选兜底。理由：M2 的意图就是 worker 化常驻面收敛到 PM/守护类；回退链序等于回退 M1/M2 已验收方向，且会让 `ar` 继续占常驻面。两处断言按新语义改写 + 注释标注；`guardian`/`supervisor` 断言不变并补显式钉死 | E5、E1（`test_worker_chains_head_oneshot_resident_only_pm_guardian`） |
| M3-2 | 全量 v1 可复现，不得再出现不可复现的「602 passed」 | 给出固定命令 + 环境口径；主仓工作区与干净基线各跑一次，均 526 passed | E2、E3 |
| M3-3 | C-1 端到端半成品证据 | 新增 `W7EndToEndTest.test_round_poll_then_claim_loop`（沙箱全链路） | E1 |

### M3-2 计数口径对账（回答「602 为什么不可复现」）

- PM R7-3 实测收集数 = **511**（`2 failed, 509 passed, 89 subtests`），对应 M2 交付时的基线树；
- 之后 HEAD `197ca8c`（DS-DEV-362 结案）新增 **15** 个用例 → 511 + 15 = **526**，与本轮实测一致；
- 上一版交付件写「全量 v1 602 passed」既不等于当时的收集数（511），也不等于现在的（526），属**未固定命令/未固定基线**的笔误，本轮以 E2/E3 两份日志代替该数字。

### M3-2 环境口径（PM 复跑必须照此，否则会看到 5 个与本单无关的红）

- **必须在未导出 `FT_ZCODE_MODE` 的 shell 里跑**：`TestZcodeApp` 5 例（`test_e5_deliver_accepted`、
  `test_e6_approval_signal`、`test_e6_session_not_found_permanent`、
  `test_hold_after_delivery_max_is_bounded`、`test_hold_after_delivery_waits_for_idle`）会读到
  ambient `FT_ZCODE_MODE=host` 而走「常驻宿主不可用」分支，**在干净基线 `197ca8c` 上同样红**（E4 实测
  `5 failed, 521 passed`），与本单改动无关；
- 固定命令：`cd orchestrator/v1 && env -u FT_ZCODE_MODE ../../.venv/bin/python -m pytest tests/ -q`。

## §B 可复现命令（PM 直接照抄）

```bash
# 定向回归（本单全部用例）
.venv/bin/python scripts/test_dev361_unit.py

# 全量 v1（本单工作区）
cd orchestrator/v1 && env -u FT_ZCODE_MODE ../../.venv/bin/python -m pytest tests/ -q

# 全量 v1（干净基线 197ca8c，用于「零新增失败」对照）
git worktree add --detach /tmp/dev361_wt 197ca8c
cd /tmp/dev361_wt/orchestrator/v1 && env -u FT_ZCODE_MODE ../../.venv/bin/python -m pytest tests/ -q

# patch 可复现（干净基线 worktree 内，检查 + 应用 + 逐字节比对）
git -C /tmp/dev361_wt apply --check <本目录 patch>
git -C /tmp/dev361_wt apply <本目录 patch>
git -C /tmp/dev361_wt apply -R <本目录 patch>   # 还原，保持 seal 时 apply --check 可用
```

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `.venv/bin/python scripts/test_dev361_unit.py`（主仓根，沙箱全 mock） | `Ran 26 tests … OK`（既有 25 + 本轮 W7 端到端 1）；含 `poll_sent`/`poll_failed`/`poll_cooldown`/无票不投/消息无单号/claim 闭环 | `虚拟团队/流转/_evidence/DS-DEV-361/dev361_unit_m3.log` | 2026-12-26 10:44:36 | 415 | 09ae7230f6a4c6a565ec3fcd7ed85223 |
| E2 | `cd orchestrator/v1 && env -u FT_ZCODE_MODE ../../.venv/bin/python -m pytest tests/ -q`（本单工作区） | `526 passed, 89 subtests passed in 77.86s`（0 failed） | `虚拟团队/流转/_evidence/DS-DEV-361/v1_full_m3.log` | 2026-12-26 10:45:55 | 1049 | 989e590f50ede3063259d4b4f31141e1 |
| E3 | 同上命令，在干净基线 `197ca8c` 的独立 worktree 内 | `526 passed, 89 subtests passed in 78.63s` → 与 E2 同数 = **零新增失败** | `虚拟团队/流转/_evidence/DS-DEV-361/v1_full_baseline_head.log` | 2026-12-26 10:47:29 | 674 | 2abaee3129406a88ddfdd9580d473668 |
| E4 | 同 E3 但**保留** ambient `FT_ZCODE_MODE=host` | `5 failed, 521 passed, 89 subtests` —— 5 红全为 `TestZcodeApp`，基线即红，属环境口径非本单回归 | `虚拟团队/流转/_evidence/DS-DEV-361/v1_full_baseline_head_ambient_env.log` | 2026-12-26 10:49:03 | 5119 | 9f3d1107c9cddf9a0debefa71967451e |
| E5 | `cd orchestrator/v1 && env -u FT_ZCODE_MODE ../../.venv/bin/python -m pytest tests/test_done_stage_352.py tests/test_zcode_adapters.py -q` | `48 passed in 20.63s` —— M3-1 两处原红已转绿，同文件其余断言未破 | `虚拟团队/流转/_evidence/DS-DEV-361/two_red_fixed.log` | 2026-12-26 10:47:51 | 475 | dc25cdcb88a98195ce6a41abf9521cee |
| E6 | `bash -n scripts/advance_cron.sh && bash -n orchestrator/v1/config/cron_queue_monitor.sh.example && python -m py_compile scripts/queue_monitor.py scripts/queue_ticket.py scripts/test_dev361_unit.py` | `bash -n OK; py_compile OK`（T3 两个脚本仍无 wakeup/ZCODE 调用，见 §D） | `虚拟团队/流转/_evidence/DS-DEV-361/syntax_m3.log` | 2026-12-26 10:49:04 | 26 | 37ec14dba3385ef121a52528977084d1 |
| E7 | `git -C /tmp/dev361_wt apply --check <patch>`（干净基线 `197ca8c`）+ `apply` 后逐文件 md5 比对 7/7 | rc=0；应用后 7 个文件与主仓工作区**逐字节相等**（`queue_monitor.py 03564e25…`、`test_dev361_unit.py 327b26b1…`、`agents.yaml 489e78b1…`、`test_adapters.py b02ec318…`、`test_dev357_fixes.py ae3ed3ac…`、`test_done_stage_352.py 81849c79…`、`test_zcode_adapters.py 5d1a4314…`）；随后 `apply -R` 还原，worktree 回到干净态 | `虚拟团队/流转/_queue/outbox/DS-DEV-361.2/patch-DS-DEV-361-DEV-361-v2-M3.patch` | 2026-12-26 10:42:13 | 34270 | 44c3854aa811e1e0d522d433a5f5b13a |
| E8 | 计数对账：PM R7-3 收集数 + HEAD 新增用例 | 511（PM-1611 实测）+ 15（`197ca8c` 新增）= 526（E2/E3 实测）→ 三方自洽 | `虚拟团队/流转/_evidence/DS-DEV-361/v1_full_m3.log` | 2026-12-26 10:45:55 | 1049 | 989e590f50ede3063259d4b4f31141e1 |

## §C 三必答声明

- **数据口径声明**：本轮**不读、不写、不建任何行情/业务库**，无 SQL、无因子、无回测；测试全部在
  `tempfile` 沙箱票盘内完成，夹具即造即删。故无数据口径可声明，也无口径变更。
- **指标来源声明**：本单无收益/回撤/胜率类指标；文中唯一数字是测试用例计数（pytest / unittest 输出原文），
  来源为 E1–E5 日志，命令与日志一一对应。
- **未成交·未执行记录声明**：本轮未对真实票盘、真实会话做任何投递；`poll_role` 全链 mock，
  真实会话 0 次拉起（`ZCODE_BIN` 等通道环境变量在沙箱内显式 `pop` 掉）。因此不存在「已投未回」「已投未领」记录。

## §D 变更文件清单与回滚口径

| 文件 | 变更 | 归属 | 回滚口径 |
|---|---|---|---|
| `scripts/queue_monitor.py` | v2 值班员：去 spawn 分支改投轮询（oneshot 随用随建主通道 → zcode_app 常驻兜底）、同角色冷却 `poll_cooldown`、`poll_sent`/`poll_failed` 留痕、`MSG_POLL` 按角色实填（§十五）、`--no-spawn`/`--spawn-cooldown-s` 兼容 no-op | T1 + §十五 | 整文件回退到基线版本即回 DS-DEV-358 的 spawn 形态（不推荐） |
| `scripts/test_dev361_unit.py` | 定向回归 26 例（含本轮 W7 端到端 1 例、`supervisor` 常驻面显式断言） | T1–T5 证据 | 删该文件即无本单证据（测试专用，无运行时引用） |
| `orchestrator/v1/config/agents.yaml` | `ar` 链改 `[zcode_oneshot, zcode_app, fs_queue]`（M2 既定，M3 不回退）；`guardian`/`supervisor`/`pm` 不动 | M2/M3 | 把 `ar` 两行换回顺序即回 DS-DEV-357 D9 的常驻优先链，零代码改动 |
| `orchestrator/v1/tests/test_done_stage_352.py` | `ar` 链首断言改 `zcode_oneshot`；`guardian`/`supervisor` 断言保持 `zcode_app` | M3-1 | 随 `agents.yaml` 一并回滚 |
| `orchestrator/v1/tests/test_zcode_adapters.py` | 同上（`e7_real_config_file` 的 `ar` 分支） | M3-1 | 同上 |
| `orchestrator/v1/tests/test_adapters.py` | `ar` 链期望值改 `[oneshot, app, fs_queue]`（M2 既定） | M2 | 同上 |
| `orchestrator/v1/tests/test_dev357_fixes.py` | D9 用例对 `ar` 的链期望按 M2 新语义改写 | M2 | 同上 |

**未动**：`scripts/queue_ticket.py`（seal/claim 逻辑本轮零改动）、`scripts/advance_cron.sh`、
`orchestrator/v1/config/cron_queue_monitor.sh.example`（E6 复核仍无 wakeup/ZCODE 调用）、
禁改域（行情/业务库、策略线文件、纲领正文）**零触碰**。

## §E 风险与遗留

1. **环境敏感（非代码问题）**：`TestZcodeApp` 5 例在 ambient `FT_ZCODE_MODE=host` 下必红（基线同红，E4）。
   建议 PM 复跑一律带 `env -u FT_ZCODE_MODE`；是否把该测试改成显式隔离 env 属新单范围，本单不擅自扩范围。
2. **`ar` 常驻面收敛为一次性会话**后，`ar` 若确实需要常驻（架构裁定）需另单改 `agents.yaml` 单行，不影响本轮判据。
3. 台账/索引/派单/回执之外的共享件（`05-台账`、`00-任务闭环索引`）由 PM 在受理时按流程登记，本单未改。

---

**开发 · 2026-12-26 · DS-DEV-361 第 2 次（M3）交付**
