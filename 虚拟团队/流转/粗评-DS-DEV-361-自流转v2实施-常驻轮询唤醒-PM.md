# 粗评：DS-DEV-361 · 自流转 v2 实施（常驻轮询唤醒）· PM

> **单**：DS-DEV-361（#706，执行中→待复核）｜**回合**：PM-1607
> **交付**：交付件 `交付-DS-DEV-361-自流转v2实施-常驻轮询唤醒-开发.md`（10,534B / MD5 `e640e7072e57`）+ `patch-DS-DEV-361-自流转v2实施-常驻轮询唤醒-开发.patch`（53,392B / `e977632b386734`，12 文件）+ 回执 `DONE_DS-DEV-361.md`（`stage: check`）+ 台账回合 **DEV-116**
> **结论**：**PASS_WITH_CAVEAT**（T1–T5 全过；C-1 patch 基线陈旧、C-2 sync_agents 环境不可用、C-3 临时目录残留、C-4 死变量、C-5 骨架回执收取时序缺陷 C-18）
> **放行**：**DS-QA-345（#707）**；#706 索引置「待复核」

---

## A. 流程 / 交付面（PM 独立重跑，不采信自述）

| # | 核项 | 实测 |
|---|---|---|
| A1 | 受理闸门 | 卡 `pm-review`、`pm_step=review`（`sign accept` 已过：交付件齐全 + 首行/三必答） |
| A2 | 四件齐 + MD5 | 交付件 10,534B/`e640e7072e57`；patch 53,392B/`e977632b386734`；回执 `DONE_DS-DEV-361.md`；台账 DEV-116 —— 与 DEV-116 回合登记值逐项一致 |
| A3 | **patch 可应用性** | 基线 `9201611`（派单 §四）：`apply --check` rc=0 → `apply` rc=0；**解出物 12/12 与工作区逐字节相同**（`md5sum` 全 SAME）。**HEAD `apply --check` 失败**（见 C-1） |
| A4 | 回归 | `scripts/test_dev361_unit.py` 直跑 **13 tests OK**（unittest 结构，pytest 不收）；`test_dev360_fixes.py` **30 passed**；`orchestrator/v1` 全量 **602 passed / 91 subtests（72.14s，PM 亲跑）** |
| A5 | T1 去 spawn 改投轮询 | `queue_monitor.py`：`def spawn_role` **0 处**；`MSG_POLL/poll_failed/poll_cooldown` **15 处**；消息不带单号、失败不计 attempt（单测覆盖） |
| A6 | T2 seal→advance 接缝 | `queue_ticket.py:654` 起「seal → advance 接缝」，`_write_sessions_done()` 写 `sessions/<role>/DONE_<tid>.md`（front-matter stage/status=done） |
| A7 | T3 去 wakeup + 示例 | `advance_cron.sh` 非注释行 **无 wakeup 调用**（仅「第 2 步：wakeup（已停用）」注释段 + 残留变量，见 C-4）；`cron_queue_monitor.sh.example` 无 `ZCODE_BIN` 硬前置 |
| A8 | T4 角色文档 7/7 | `虚拟团队/agents/*.md` 7 份**全部含「待办盘」领取条**（逐份 grep=1） |
| A9 | T5 边界 | `git diff HEAD -- orchestrator/v1/wakeup.py` **为空**（T5 弃用注记按派单移出，patch 未含 `wakeup.py`） |

## B. CAVEAT（接受 / 需后续处置）

- **C-1 patch 基线陈旧（PM 派单侧根因）**：patch 基线 = `9201611`（PM-1597 立单时的 HEAD），但 #704 于 `2ad1517` 才把 360 的 C-15/M5/M6 合入；patch 由「9201611 干净树 + 复制 12 文件」生成，因此**含 360 改动**、在 HEAD 上 `apply --check` 失败（fail-closed，无静默回滚）。PM 按派单 §四 在 9201611 验证并逐字节对拍工作区 12/12 SAME → **交付成立**。R7 落派单件（基线更正 + 放行时须刷基线规则）。
- **C-2 `sync_agents.sh --check` 环境不可用**：`错误：加载点不存在 /home/super/.zcode/agents`（本机事实，非交付缺陷）；按 AGENTS.md 第 8 条改用「源侧 7/7 + T4 单测」作证据，接受。
- **C-3 临时目录残留**：`/tmp/dev361wt.lCgP`、`/tmp/dev361chk.OhHT`（沙箱拒删）→ PM 同批清理。
- **C-4 死变量**：`advance_cron.sh:59` 的 `WAKEUP_SCRIPT` 已无调用点 → 建议后续清理（不影响行为）。
- **C-5 骨架回执收取时序缺陷（新，登记 C-18）**：卡在 `check` 交付时，执行方把索引写「待复核」→ 三源 drift hold → 回执不收取；PM 把索引改回「执行中」后 `sync_from_index` 把卡 `check→dev` 且 `move_task` 清空 `pending_at` → `DONE(stage=check)` 被判「无 PENDING 投递登记，mtime 时序不可证」拒收。**PM 按四件齐人工确认交付成立**，`move_task(event=pm_accept_receipt_recovery)` 修复至 `pm-review`。建议转维护单：check 阶段交付的回执收取路径（sync 顺序 / pending_at 保留 / carryover 兼容）。

## C. 结论与处置

- **结论**：**PASS_WITH_CAVEAT**。T1–T4 实现到位、T5 边界守住、回归零红、patch 对拍一致。
- **处置**：
  1. 放行 **DS-QA-345（#707）** 独立复核（判据：T1–T5 逐项 + 接缝行为 + 零越权 + 回归）；
  2. #706 索引置「待复核」；C-1/C-5 转 R7/维护单登记；
  3. 361 的 12 文件 + 交付件 + patch 随本批入主仓。

*PM · 2026-12-25 · PM-1607 · 粗评 DS-DEV-361 PASS_WITH_CAVEAT*
---

## R7（PM-1609 · 2026-12-25）：结论改判 **PASS_WITH_CAVEAT → 退回返工**

> **触发**：v2 真单彩排（用户 2026-12-25 拍板「先装 v2 轮询定时任务，再用 DS-QA-345 真单走全链」）。装完 cron、发票后**首环即失败**，非环境问题，是交付缺陷。本 R7 取代上文 D 段结论，上文 A/B/C 各节事实不变。

### 缺陷 D-1（阻断）：值班员轮询路径结构性死路

| 环节 | 实测证据 |
|---|---|
| 现象 | `queue_monitor.py --json` 返回 `polled:[{role:qa, ok:false, detail:"host_unavailable"}]`；`_log` 落 `poll_failed`（10:50:22）；票留 inbox、attempt 不变（行为符合设计，但**永远投不出去**） |
| 根因① | `scripts/queue_monitor.py:115` `zc.ZcodeAppAdapter(binary=zbin, cwd=str(repo_root))` **未传 `session`** |
| 根因② | `orchestrator/v1/adapters/zcode_app.py:732-734` `__init__` 仅 `self._session = session`，**无 env / 无注册表回退** |
| 根因③ | 同文件 `_deliver_via_host` 首行 `if not self._session: return None`（约 955 行）→ 调用方 `poll_role` 把 None 记为 `host_unavailable` |
| 排除环境 | 显式 `. wakeup_env.sh`（`FT_ZCODE_MODE=host`、`ZCODE_BIN` 齐备）后独立探针复现同一结果；`adapter._session = None`；注册表 `state/agents_runtime.json` 存在且 qa 有 id（`sess_ae161fde-…`），`_host_status("qa")` = alive False / ready True |
| 影响 | v2 唯一新增唤醒能力（常驻轮询）**零生效**：票不动、租约不产生、DONE 不收、pm_inbox 不写 —— 即「卡死单」形态。cron 每分钟空转，靠 inbox 无票才静默 |
| 为何测试没抓到 | `scripts/test_dev361_unit.py` 第 63/69/80/98 行把 `qm.poll_role` 整体 mock（含直接返回 `host_unavailable` 的用例），从未执行真实 session 解析；「13/13 OK」只证明冷却记账与返回值分派，不证明链路通 |

### PM 自认的粗评缺陷（登记 C-20，属流程侧非交付侧）

原粗评 A2/A3 只核了「符号存在（0 spawn / 15 poll）+ 单测绿 + patch 解出物对拍」，**未跑一次真实投递探针**。对「唤醒/投递」类判据，符号与 mock 测试均不构成证据。更正：此后此类判据粗评必含**一次真跑**（可空盘/可 no-op），并把原始输出贴进粗评件。

### 处置

1. #706 索引 待复核 → **执行中**（退回返工），必改项见派单件 §十二 R7；
2. #707（DS-QA-345）待复核 → **暂缓**：复核对象将变更，恢复时按该单 §六 R7 新判据（增 C12 端到端 poll 真跑）；
3. 彩排票 `DS-QA-345.1.md` 撤出 inbox → `_queue/_state/withdrawn/`，`_log` 落 `withdraw`（避免返工期空转与误唤醒）；
4. cron 条目已补 `. wakeup_env.sh`（本项属部署侧，与 D-1 无关，保留）。

---

## R7-2（PM-1610 · 2026-12-25）：返工版 M1 验收 **通过**；方向更正 → **再退回（新增 M2）**

> **触发**：DEV-117 返工交付到账（卡已自动收到 `pm-review`）；同时用户 2026-12-25 当场质疑「常驻轮询是本人拍板」并给口径「**只要稳定的自流转方案，不限制任何方式**」。

### 一、返工版 PM 亲核（M1 缺陷 D-1 已修）

| # | 核项 | 实测 |
|---|---|---|
| 1 | 四件指纹 | 交付件 22,828B/`87889882ec8e`；patch 10,517B/`45d27467a2aa`（2 文件）；回执 `stage: dev`；台账 DEV-117 |
| 2 | patch 可复现 | `8b7591f` 上 `git apply --check` rc=0；解出物 2/2 与工作区逐字节相等 |
| 3 | 修复落点 | `poll_role` 改走 `adapters.loader.load_chain(role, probe_alive=False)` 取会话并注入 `ZcodeAppAdapter(session=…)`；`grep sess_ scripts/queue_monitor.py` rc=1（无硬编码） |
| 4 | 单测 | **18/18 OK**（13 原有 + 5 新增，含拦截构造参数断言 session 非空的非 mock 用例） |
| 5 | 禁改件 | `wakeup.py`、`data/` 相对 HEAD 零 diff |

### 二、V1 真跑：卡从「代码」移到「通道」

PM 自己发票（`_queue/inbox/DS-QA-345.1.md`，QA/attempt 1）+ `FT_ZCODE_MODE=host`，连跑 4 次（13:45 / 13:47 / 13:48 / 13:53）：

```
polled:[{role:qa, ok:false, detail:"host turn.killed；-32004: Session runtime is not ready"}]
```

- `state/zcode_app/qa/resp.jsonl` 有 4 条 `ok:false state:killed` 留痕；宿主进程 `alive=True / ready=True`（期间自愈过一次 `-32010`）。
- 结论：`host_unavailable`（D-1 结构死路）已消失 → **M1 修复有效**；现在卡的是 zcode_app 常驻通道的会话运行时（`-32004`），dev 自述 13:21–13:23 曾 `ok=true` 一次，PM 4/4 未能复现。
- 通道层属 **AR-077** 范围，不再靠加班次硬试。

### 三、方向更正（PM 认领归属错误）

- 用户 2026-12-25：**未确认**「2026-12-24 拍板常驻会话轮询」；口径为「只要稳定、不限方式」。
- `裁定-DS-AR-077`（AR-136）A6/A7/A8 早已裁定：常驻面收缩至 PM·守门人，**worker 角色（qa/dev/de/ar）oneshot 一次性、永不 resume 为主**，zcode_app 降可选。v2「常驻轮询」与之相悖 → 系 PM 把自选方案记成「用户拍板」带偏，撤回该口径（协议 v2 头部已加 R7 更正注记）。
- 因此返工版仍**退回**：新增 **M2 唤醒通道改正**（见派单件 §十三 R7）。

### 四、处置

1. #706 维持「执行中」；卡 `pm-review` → `tasks/dev`，PENDING 重投；
2. M1 已验通过，**不得回退**；M2 见派单件 §十三 R7；
3. #707（DS-QA-345）维持「暂缓」，待 M2 交付后再恢复（复核对象按新 MD5 取件）；
4. 登记 C-21：PM 粗评对「通道是否可用」只核了符号与 mock 单测，与 C-20 同族（已两次复发 → 转维护批统一收口）。

---

## R7-3（PM-1611 · 2026-12-25）：M2 返工版（DEV-119）验收 —— **通道实测通过 / 回归引入 2 新红 → 再退回（M3）**

### 一、M2 交付物 PM 亲核

| # | 核项 | 实测 |
|---|---|---|
| 1 | 四件指纹 | 交付件 32,697B/`8a0cba447692e084892aed802464604e`；patch 27,661B/`305c9d2fc253be56d878967041ffe279`（5 文件）；回执 `stage: dev`；台账 DEV-119 |
| 2 | patch 可复现 | 基线 `bea276d` 上 `git apply --check` rc=0；解出物 **5/5** 与工作区逐字节相等 |
| 3 | 单测 | **24/24 OK**（18 + 新 6） |
| 4 | 硬编码 | `grep -c sess_ scripts/queue_monitor.py` = 0；`wakeup.py`/`orchestrator.py`/`data/`/纲领 零 diff |
| 5 | 文件域 | 除 §十三 W6 白名单 3 文件外，另动 `orchestrator/v1/tests/test_adapters.py`、`test_dev357_fixes.py`（`ar` 链序断言连带改写）→ 记 CAVEAT，同 359 C-1 同族 |

### 二、随用随建通道：PM 独立实测（不采信 dev 沙箱自述）

- 沙箱票盘 `/tmp/qpm1610` 发票 `DS-QA-902.1.md` → **缺省 env（不 source `wakeup_env.sh`、不设 `FT_ZCODE_MODE`，仅给 `ZCODE_BIN`）** 跑一轮：
  `polled:[{role:qa, ok:true, channel:"zcode_oneshot"}]`，`_log` 落 `poll_sent`（16:22:11）；紧接第二轮落 `poll_cooldown`（16:24:00）→ W1/W2/W3 成立。
- 同一条命令前台直跑取证（`zcode --prompt … --mode guarded --no-browser --json`）：真会话 `sess_65d7c1af-d4aa-4b0d-a1da-0ade1c8ae55f`、`response:"oneshot-probe-ok"`、`RC=0`、`totalTokenCount 18591` → 一次性会话确实起得来、答得出（W4 的机制前提成立）。
- **反向证据（重要）**：值班员那轮 spawn 的 `poll-qa-*.log` 只有 node 警告、无 JSON 回执 → 印证「`ok=true` 仅表示进程被拉起，业务完成判据仍是 DONE 落盘」。彩排必须验到 claim/seal，不能停在 ok=true。

### 三、阻断缺陷 D-2：M2 引入 2 处新回归红

PM 真跑全量（cwd=`orchestrator/v1`，`python -m pytest tests/ -q`）：

```
2 failed, 509 passed, 89 subtests passed in 72.40s
FAILED tests/test_done_stage_352.py::TestA4YamlChains::test_a4_agents_yaml_chain_heads
FAILED tests/test_zcode_adapters.py::TestLoaderWiring::test_e7_real_config_file
E  AssertionError: 'zcode_oneshot' != 'zcode_app'  : ar
```

- **归属**：M2 把 `agents.yaml` 的 `ar` 链首由 `zcode_app` 改为 `zcode_oneshot`，同步改了 `test_adapters.py`/`test_dev357_fixes.py`，**漏改** `test_done_stage_352.py:249` 与 `test_zcode_adapters.py::test_e7_real_config_file`。
- **基线对照**：`git show bea276d:` 的 `ar` 链首为 `zcode_app`、两处断言当时成立 → 二者在基线绿，**新红由本单引入**，非环境/非他单。
- **自述不实**：DEV-119 与交付件称「全量 v1 602 passed / 91 subtests」——PM 实测收集数 511、2 红，该数字不可复现（口径亦未注明运行目录/命令）。属 C-4 同族（交付数字与实跑不符）。

### 四、结论与处置

**M2 结论：通道方向正确、实测可用；但回归引入 2 新红 + 自述数字不实 → 不通过，再退回（M3）**。#706 维持「执行中」，卡 `pm-review` → `tasks/dev` 重投 PENDING。必改项见派单件 §十四 R7。#707（DS-QA-345）维持暂缓，复核对象改按 M3 版取件。
