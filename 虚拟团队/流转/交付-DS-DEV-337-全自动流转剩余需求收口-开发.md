# 交付：DS-DEV-337 · 全自动流转剩余需求收口（G1–G8 八项同批）

> 承接角色：开发　｜　线别：系统线　｜　索引：#662　｜　R11 适用：是
> 派单：`虚拟团队/流转/派单-DS-DEV-337-全自动流转剩余需求收口-开发.md`（PM-1415 / 实测修正 PM-1416 / T4 范围修正 PM-1417）
> 范围界定：`虚拟团队/流转/范围界定-DS-DEV-337-全自动流转剩余需求收口-PM.md`
> 基线：`1475301`；交付时 worktree HEAD 亦 `1475301`（未 commit，PM 合入）
> patch：`虚拟团队/流转/patch-DS-DEV-337-全自动流转剩余需求收口-开发.patch`
> 　MD5 `9cbe6f6b3b665d15f4b0992cf24be930`
> 　SHA256 `a3f85a9b5979131a6da680ae1bf4de14803da22282cf84c04cd83e944a43271c`（PM-1418 退回后重算落地 patch 实测值，与 DONE 回执一致）
> 　在 `1475301` 上 `git apply --check` rc=0（已独立 checkout 复验）
> 交付时间：2026-12-16

---

## 0.5 方案口径与早期误判更正（必读，防 QA 误读会话历史）

1. **T4 解法以派单 §1.2 / PM-1417 为准 = per-role 常驻/detached 宿主（B）**，不是「只把 20s 窗口改成不 terminate」。
   本会话开工汇报段曾误写「选 A」；**该口径作废**。落地为：
   - `ZcodeAppAdapter.deliver` 优先 `_deliver_via_host` → 宿主投完即返回 `turn_state=accepted`，**投递进程不 terminate**；
   - 宿主 `_RoleHost` 以 `start_new_session=True` detached，持有 app-server stdio，空闲/硬超时才收尸；
   - inline 仍保留兼容（缺省 `FT_ZCODE_MODE=inline` 不破既有单测），观察窗 **只读不杀**：到上限返回 `pending`/`accepted`，**不得**调用 `_shutdown`。
   真机生产建议 `FT_ZCODE_MODE=host`（或 auto+宿主目录可写）；本回合自举即靠「用户手贴提示词」绕开旧 cron 强杀（PM-1417 §四 例外）。

2. **T3 DONE 兼容按派单 §1.2 T3 = 「精确名 → 扫 `DONE_*.md` 按内容解析」**（G2 实测样本 `DONE_DEV-334.md`），不是「DEV/DS 前缀双猜」。会话中段曾出现「双路径前缀」表述，**以本件正文为准**。

3. **测试基线以实测为准**：派单 §三.9 写「基线 38」是相对 336 单文件局部数；全量基线 `cd orchestrator/v1 && python3 -m unittest discover -s tests` = **224**（含 336 的 17 例）。本单后 **247**（+21 `test_dev337` +2 zcode 新增 R3/指纹 + 修订 hold 不增计数）。另跑根目录 `test_done_guard.py` = **12 OK**（不在 discover 的 `tests/` 目录）。

---

## 【交付】本回合标准字段

- **任务对应**：DS-DEV-337（全自动流转剩余需求收口 G1–G8 · 代码单）
- **线别**：系统线
- **改了什么**（12 文件，patch 净增 **2985 / 删 119**）：

  | 文件 | 动作 | 要点 |
  |---|---|---|
  | `orchestrator/v1/adapters/base.py` | 改 +7 | `DeliveryResult` 增 `turn_state` / `output_sha`（空串=旧通道未上报） |
  | `orchestrator/v1/adapters/zcode_app.py` | 改 ~1008 | T4 host/inline 双路径、`_observe_after_delivery` 不杀在途、`_ensure_host`/`_RoleHost`/`host_main`、`host_alive_hint`、三态、产出指纹 |
  | `orchestrator/v1/wakeup.py` | 改 +275 | T1 `_delivered_since` 跨 stage、`clear_on_progress`、`_already_escalated` 认 cleared、T2 升级/退避分离、`turn_killed` 不计 delivered |
  | `orchestrator/v1/v1bridge.py` | 改 +77 | T3 `locate` 双路径 + `naming_drift` 接收告警 |
  | `orchestrator/v1/orchestrator.py` | 改 +51 | board `esc=N` 改未解除 episode 计数；兼容旧无 `event` 的 escalated 行 |
  | `orchestrator/v1/supervise.py` | 新 240 | T5 digest(escalations) / esc=N / by_reason / cleared |
  | `scripts/commit_release.py` | 新 314 | T6 §十 四字段解析 → dry-run 默认 / `--apply --approved-by` 才 add/commit |
  | `scripts/clean_done_inbox.py` | 新 163 | T7 已结案 inbox → `state/receipts/inbox/`，在办跳过 |
  | `orchestrator/v1/adapters/loader.py` | 改 +136 | T8 `probe_session_alive` + `load_chain(probe_alive=…)` 剔 dead、保 fallback |
  | `orchestrator/v1/tests/test_zcode_adapters.py` | 改 +111 | **修订** hold 口径；新增 R3 在途不杀、output_sha 指纹 |
  | `orchestrator/v1/tests/test_dev337.py` | 新 719 | T1–T8 + §三-B R1/R3/R4 演练 21 例 |
  | `orchestrator/v1/tests/test_min_loop_contract.py` | 改 +3/-1 | K5 DONE mtime 贴边 flake 加固（`utime(+60)`） |

- **未越权面**：`advance` / `sign_gate` / `three_read` / 证据门 / 状态机推进**零改**；`state_map` 六词零改；PENDING 无 DONE 仍不伪造；推送面写仍经既有通道（`wakeup`→`state/wakeup.jsonl`+`escalations.jsonl`；alarm 经 `orchestrator.alarm`）。
- **没动什么（点名）**：
  - `~/.orca/wb-sign-notify/advance_cron.sh`、crontab、alarm_notify 脚本
  - `state/agents_runtime.json`、`state/zcode_app/**` 运行时产物（仅代码可写）
  - `orchestrator/v1/sessions/dev/PENDING_DS-DEV-334|335|336.md`
  - `data/**`、台账/索引/流水正文、纲领、角色定义
  - `delivery_watch.py`（336 已结案主路径）
  - 测试夹具 `escalations.jsonl` 历史行格式仍可读（新写带 `event`，旧无 event 兼容）
- **怎么验收**（PM/QA 可直接复跑）：
  1. `git apply --check` 已绿；合入后 HEAD 应为含本 patch 的新提交
  2. `cd orchestrator/v1 && python3 -m unittest discover -s tests -p "test_*.py"` → **本单新增 21 例（test_dev337）+ done_guard 12 例全绿（无条件）；全量 247 全绿为时钟条件性真——test_delivery_watch 11 项失败 = 336 遗留夹具日期炸弹（t0 硬编码 + 6h 判龄，真实时钟越 2026-12-16 14:00 CST 必现），与本单改动无关，另立 DS-DEV-338 处置；交付时点在炸弹点前，当时 247×3 全绿属实**
  3. `cd orchestrator/v1 && python3 -m unittest test_done_guard` → **12 OK**
  4. 反例单测名：
     - R1：`tests.test_dev337.TestT1MaxWakes.test_successes_are_stage_scoped` / `test_run_clears_then_allows_redelivery`
     - R3：`tests.test_dev337.TestT4TurnStates.test_wakeup_killed_not_counted_as_delivered`、`tests.test_zcode_adapters.…test_r3_inflight_turn_not_terminated_on_window_expiry`
     - R4：`tests.test_dev337.TestT3DoneNaming.test_fallback_content_match_accepts_with_drift`
  5. `cd orchestrator/v1 && python3 supervise.py --json` → `esc` 为 open episode 数；`python3 -c "import orchestrator,argparse; orchestrator.cmd_board(None)"` 看待办牌 `esc=N`
  6. `python3 scripts/clean_done_inbox.py` dry-run；`--apply` 才移动
  7. `python3 scripts/commit_release.py --dispatch 虚拟团队/流转/派单-DS-DEV-337-…-开发.md` 默认 dry-run；**不得**在未拍板时 `--apply`
  8. host 冒烟（可选，需假服务）：`FT_ZCODE_MODE=host FT_ZCODE_APP_SERVER_CMD=…` 下 `wakeup.run` 应 `delivered` 且 detail 含 `host accepted`，投递进程退出后 `state/zcode_app/dev/status.json` 仍可读
- **复跑结果（PM-1419 口径更正，2026-12-16）**：本单新增 21 例（`tests.test_dev337`）+ `test_done_guard` 12 例**无条件全绿**；全量 discover 247×3 OK 在**交付时点属实**（2026-12-16 13:37 CST，炸弹点 14:00 CST 前 23 分钟），但属**时钟条件性真**——真实时钟越 2026-12-16 14:00 CST 后同一 tree 实测 `Ran 247 tests … FAILED (failures=11, errors=1)`（2026-12-16 07:12Z 于 `02c4456` + 本 patch 复测），11F+1E 全部落在 `tests.test_delivery_watch`，与本单改动零关联（336 遗留夹具日期炸弹，另立 DS-DEV-338 处置，该 patch 已导出待 PM 合入；合入后同 tree `Ran 247 tests … OK`，2026-12-16 07:12Z 实测）；`git apply --check` on `1475301` rc=0。

---

## 三必答声明

1. **口径一致性**
   - DONE / PENDING / escalations / wakeup 字段语义与 `纲领/01`、设计 §4.3/§4.6 一致；`turn_state` 仅是推送面回合态，**不替代** DONE 落盘作为执行确认权威。
   - 升级事件只追加、不删历史；`cleared_on_progress` 为对账事件。
   - board `esc=N` 从「历史条数」改为「未解除 episode 数」，与 `supervise.digest` 同口径；旧无 `event` 行兼容，避免 #662 现网 escalations 读成 0。
   - 第三套复权：不涉及 `src/` 行情/复权路径，**零引入**。

2. **来源可追溯**
   - 全部改动可追溯到派单 §1.2 T1–T9、范围界定 G1–G8、PM-1416/1417 实测修正、`zcode_app.py` 源码、`escalations.jsonl` 三行样本、rollout `model-io-sess_1038e082-*.jsonl` 两回合 `durationMs=17700/text=0`。
   - 业界对照（05 §九）：Jupyter kernel client「常驻进程、cell 完成信号驱动、client 不逐 cell 杀 kernel」→ 对齐 T4 常驻宿主；投递受理≠执行完成对齐设计 §4.3。标注【适配】非【照搬】：本项目无现成 socket 宿主，用 detached 子进程 + `state/zcode_app/<role>/{req,resp,status}.jsonl/json` 文件 RPC。

3. **影响面**
   - **受益链**：334 可触发 + 336 兜底告警 + 本单不杀在途 → 实质开发单可脱离「手贴提示词」闭环（观察期再证）。
   - **行为变更**：
     - 同 `(task,stage)` delivered≥3 后若 episode 被 `cleared_on_progress` → **允许再投**（R1 期望）；
     - `turn.killed` 写 `event=turn_killed` + escalations `turn.killed` + alarm，**不计 delivered**；
     - 非标准 DONE 名在内容可证时**接收**并 `naming_drift` 告警（R4）；
     - board esc 数可能比旧「行数」更小（去重 episode）；
     - 默认 `FT_ZCODE_MODE=inline` 保持单测不破；生产建议改 host。
   - **风险**：
     - inline 成功 pending 路径故意不收尸 → 父进程退出后 pipe 可能 EOF 杀 app-server；**交付件与代码注释均标明生产须 host**，避免误以为 inline 已等价宿主。
     - host 空闲自杀上限缺省 1800s、在途硬超时 `max(idle*12,7200)`；过短仍可能打断超长回合（调 `FT_ZCODE_HOST_IDLE_S`）。
     - `commit_release.py` 解析 §十 为宽松正则，派单表格格式大改时需同步；**默认 dry-run**，不拍板不会提交。
     - 本回合自举仍依赖用户手贴提示词（PM-1417 例外），**不能**据此宣称定时链已全自动。

4. **数据口径声明**：本轮未触碰 `data/` 行情、复权（`adj_factor`/`level_tag`）或因子数据——改动全在 `orchestrator/v1/` 编排链路代码与测试，零数据清洗/填充逻辑，无数据打标记。
5. **指标来源声明**：本轮不产出任何选股/收益指标（非因子/选股/回测链路），无盘后/实时口径同步问题。
6. **未成交记录**：本轮无下单委托动作、无信号触发未成交情形（非交易执行链路）。

---

## 逐缺口闭环证据

### G1 / T1+T2（wakeup.py）
- `_delivered_since(..., since=cleared)`：stage 切换必为 0；cleared 后重计。
- `clear_on_progress()`：hold 消失 / 卡片离开 stage / receipts 有 DONE → 追加 `cleared_on_progress`。
- `_already_escalated`：`last_clr > last_esc` 则不再封锁；`escalate()` 写 `event`+`episode`。
- run()：先 clear 再投；delivered 满额且未清才 escalate；`skipped/backoff` 不计升级。
- 测试：`TestT1MaxWakes` 6 例。

### G2 / T3（v1bridge）
- `locate`：精确 `DONE_<tid>.md` → 否则同目录扫 `DONE_*.md` 用 front-matter/标题认单号 → `naming_drift`。
- `validate`：文件名漂移但 fm 正确 → warning 不拒收；错目录仍只认精确名。
- 测试：`TestT3DoneNaming` 3 例。

### G3 / T4（zcode_app + base + wakeup）
- 三态；host 投完即返回；inline 观察窗不 terminate。
- wakeup：`killed` → `turn_killed`，非 delivered；escalations `turn.killed`；alarm。
- 测试：`test_r3_inflight_turn_not_terminated_on_window_expiry`、`test_wakeup_killed_not_counted_as_delivered`、修订 `test_hold_after_delivery_max_is_bounded`。

### G4 / T5（supervise + board）
- `digest(rows, digest_sec=10800)`；CLI `--json` / `--esc-only` / 文本 digest。
- board 读当前 `STATE/escalations.jsonl` 的 open episode。

### G5 / T6（commit_release）
- 四字段抽取 + 边界白名单 + 禁 `git add .` + 预清非本单 staged。
- `--apply` 强制 `--approved-by`。

### G6 / T7（clean_done_inbox）
- done/archive 点名移动；在办保留；dry-run 默认。

### G7 / T8（loader）
- 默认关探活；开时 dead 剔、needs_attention 留、fallback 强制保留；宿主 hint 优先免 spawn。
- PM-1416 已判 dev 注册表**无漂移**，本项按派单仍做通用探活，非改 `agents_runtime.json` 内容。

### G8 / T9 三场演练
- `TestT9DrillScenarios`：降级全失败 rc=0 / 升级 max_wakes→esc≥1 / 红线权威 mtime 不变。
- 与 `drill/m6_e2e_drill.py` 离线模式互补（未改 drill 主脚本，避免碰已结案 319 面）。

---

## 合入建议（供 PM）

1. 在 PM 主仓：`git checkout 1475301` 等价基线上 `git apply 虚拟团队/流转/patch-DS-DEV-337-全自动流转剩余需求收口-开发.patch`
2. 跑：
   ```bash
   cd orchestrator/v1
   python3 -m unittest discover -s tests -p "test_*.py"   # 本单新增 21 例 + done_guard 12 例无条件绿；全量 247 为时钟条件性真（越 2026-12-16 14:00 CST 后 test_delivery_watch 11F+1E = 336 遗留夹具日期炸弹，另立 DS-DEV-338 处置）
   python3 -m unittest test_done_guard                     # 12 OK
   python3 supervise.py --esc-only                         # esc=N（现网约 2–3，取决于 cleared）
   python3 scripts/clean_done_inbox.py                     # 先 dry-run
   ```
3. 定时挂接建议（观察期后）：dev 链 `FT_ZCODE_MODE=host`；若暂不改 crontab，至少接受 inline **不再 20s 强杀**的过渡语义。
4. R11：DS-QA-313 按 §三 判据独立复跑；本件不代写复核。

---

## Evidence Matrix

> 回边补充（PM-1424 close 闸门硬校验）：既有 303/311/312/313/316/336 交付件同款表，本次补齐。
> **全部数值 `stat` / `md5sum` 实取于 2026-12-16 17:10 ±5min，无任何估算值。**

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `git apply --check 虚拟团队/流转/patch-DS-DEV-337-全自动流转剩余需求收口-开发.patch`（HEAD 归档解包树，338 先叠） | rc=0；12 文件，净增 2985/删 119；`git diff --stat` 合入态与 patch 自述一致 | `虚拟团队/流转/patch-DS-DEV-337-全自动流转剩余需求收口-开发.patch` | 2026-12-16 13:04:56.887 +0800 | 159660 B | `9cbe6f6b3b665d15f4b0992cf24be930` |
| E2 | PM 主仓合入态全量回归：`python3 -m unittest discover -s tests`（v1 目录，338+337 均已合入） | `Ran 247 tests … OK`（本单新增 21 例 test_dev337 + done_guard 1 例）；另 `python3 -m unittest test_done_guard` → `Ran 12 tests … OK` | `orchestrator/v1/tests/test_dev337.py` | 2026-12-16 17:09 +0800 | 12 文件合入后 | 与 E1 patch 同源 |
| E3 | R11 独立复核（QA-313）结案依据：回执 `DONE_DS-DEV-337_20261216090502.md` | QA 判 **PASS**（带注记）：T4 per-role 常驻宿主实测通过、投递/告警判据独立复核、338 零交叉污染 | `orchestrator/v1/state/receipts/DONE_DS-DEV-337_20261216090502.md` | 2026-12-16 17:04:03.569 +0800 | 1819 B | `2acc81c8b671f817e137d94d47aba0a6` |
| E4 | T4 per-role 常驻宿主闭环：`_RoleHost`（`start_new_session=True` 脱离 `deliver()` 存活）+ `python3 supervise.py --esc-only` | 观察窗口语义落地（不再 20s 强杀在途回合）；新增 `scripts/clean_done_inbox.py`、`scripts/commit_release.py` 后续待观察期后启用 | `orchestrator/v1/supervise.py` | 2026-12-16 13:04:56.887 +0800 | 合入后在位 | 与 E1 patch 同源 |
| E5 | dev 补交付轮 DONE 回执（含三必答字面量） | 回执含 `数据口径声明`/`指标来源声明`/`未成交` 三必答 + `rework` 补交付字段 + `交付-` 路径同步 | `orchestrator/v1/state/receipts/DONE_DS-DEV-337_20261216082503.md` | 2026-12-16 16:24:54.086 +0800 | 1801 B | `2700d7b709bb365026f169ad0a2f744e` |

---

*开发（本会话） · 2026-12-16 · DS-DEV-337 · G1–G8 同批收口；本单新增 21 例 + done_guard 12 例无条件绿，全量 247 属时钟条件性真（336 遗留夹具日期炸弹，另立 DS-DEV-338 处置），patch 已导出 PM 可读落点。*
