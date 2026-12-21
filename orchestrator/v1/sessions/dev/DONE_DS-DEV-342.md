# DONE · DS-DEV-342 · zcode_app 投递可靠性收尾（-32010 自动重试 + 发送端幂等去重）

> **单号**：DS-DEV-342
> **索引**：#668
> **台账回合**：PM-1448 / DEV-090
> **派发角色**：PM　**承接角色**：开发
> **派发时间**：2026-12-17　**结案时间**：2026-12-17
> **优先级**：P1（自动闭环投递可靠性收尾；不修则 QA/test 阶段偶发 -32010 静默转文件队列、重复投递，闭环不稳）
> **来源**：DS-DEV-341 闭环取证暴露两处宿主投递缺陷（PM-1445 台账 + PM-1447 提交 message 均留档）
> **R11 适用**：是（zcode_app 投递路由代码 + 回归测试）→ **R11 预取 DS-QA-319**
> **交付件**：`虚拟团队/流转/交付-DS-DEV-342-zcode_app投递幂等与32010自动重试-开发.md`
> **patch**：`虚拟团队/流转/patch-DS-DEV-342-zcode_app投递幂等与32010自动重试-开发.patch`
> 　MD5 `93e3f49b190e0e78b4ebd508daa8234b`
> 　SHA256 `66064d3ca57d29090a7a7eaa78917c99dc15973c631eac9371e1eb2f38177a1c`
> **改动面**：3 文件——`orchestrator/v1/adapters/base.py`（+1 字段 + 包装层透传）+ `orchestrator/v1/adapters/zcode_app.py`（+143/-2 net +141）+ `orchestrator/v1/tests/test_zcode_app_delivery_idempotency.py`（新建 360 行）
> **测试**：本单新测试 27/27 passed；全量 257 passed / 7 ambient（零新增红）；干净基线 `/tmp/d342-verify` `git apply --check` rc=0 + apply 复跑同结果
> **R11 状态**：已预取 DS-QA-319，待 QA 会话独立复核报告 + DONE

---

## 一、三必答

**必答一 · 改了什么、为什么**：两处宿主投递缺陷：① `session/send` 返 `-32010`（prompt already running）时原逻辑只记 `retryable=True` 降级 fs_queue，无 lifecycle restart 后重投一次——宿主被 -32010 静默转文件队列，投递不生效；② 同 `(role, task_id, sha256(content))` 指纹第二次投递仍发 `session/send`（同 input 二次 promoted），致重复内容。修复=① `_send_with_32010_retry` 助手：首次 -32010 → restart + 重投一次，重投仍失败才 `ok=False retryable=True`，有界不循环，非 -32010 原样上抛（fail-closed 不放宽）；② `state/zcode_app/dedup.json` 小状态文件按三维度指纹查重，命中返回 `skipped_duplicate=True` 且**不再发 send**，成功投递才记指纹（失败不记，否则后续合法补投被误抑制）；③ `_deliver` 入口统一 `pointer_message` 生成 content，指纹与实际发送内容一致。

**必答二 · 怎么改的**：base.py 加 `skipped_duplicate: bool = False` 字段 + `ExceptionSafeAdapter.deliver` 包装层透传；zcode_app.py 新增 `_is_prompt_running`（错误码 + 消息串兜底，实测宿主把码拼进 message、code 为 None）、`_send_with_32010_retry`（核心缺陷①）、dedup family（`_dedup_path`/`_dedup_key`/`_dedup_load`/`_dedup_hit`/`_dedup_record`，落 `state/zcode_app/dedup.json`，600s 窗口 + 500 条上限 + 过期裁剪）、`_log_delivery_event`（`state/zcode_app/deliver.jsonl`，非阻塞写）、`_deliver` 重写（入口统一 content + dedup 门 + host/inline 分发 + 成功后记指纹）。两处 `session/send` 站点（`_deliver_inline`、`_op_deliver`）均接 `_send_with_32010_retry`。

**必答三 · 改完什么样**：-32010 自愈成功 → `ok=True`，回执 detail 含 `-32010（prompt 在跑）→ restart 重投：成功`，send 调 2 次 + restart 1 次；-32010 重投仍失败 → `ok=False retryable=True`，detail 含 `仍失败`，send 调 2 次 + restart 1 次（有界）；同内容第二次投递 → `ok=True skipped_duplicate=True`，detail 含 `不再发 session/send`，send 调 1 次（关键：没再发）；不同内容 → 正常发送；失败投递不记指纹，下次同内容仍真投递。

---

## 二、证据矩阵

| 列 | 内容 |
|---|---|
| **E1** | 改动面与意图 |
| **E2** | 五项行为亲跑 |
| **E3** | 红→绿对照 |
| **E4** | 全量测试 |
| **E5** | 三源一致 |

### E1 · 改动面与意图

| 子项 | 文件 | 改动 | 行数 |
|---|---|---|---|
| ① -32010 自动重试 | `adapters/zcode_app.py` | `_send_with_32010_retry` + `_is_prompt_running` + `_deliver_inline`/`_op_deliver` 两站点接入 | +87/-0 |
| ② 发送端幂等去重 | `adapters/zcode_app.py` | dedup family + `_deliver` 重写 + `_log_delivery_event` | +47/-2 |
| ③ DeliveryResult 新字段 | `adapters/base.py` | `skipped_duplicate: bool = False` + 包装层透传 | +1/-0 |
| ④ 回归测试 | `tests/test_zcode_app_delivery_idempotency.py` | 新建 360 行 | +360/-0 |
| ⑤ 合入范围 | — | 3 文件，无第三方依赖新增，无 API 破坏 | — |

意图：禁放宽 fail-closed gate（非 -32010 原样上抛）、禁置假 accepted（重投失败 `ok=False`）、禁循环重试（有界 1 次）、禁写生产库/分钟线库（dedup 只落 `state/zcode_app/`）。

### E2 · 五项行为亲跑

| # | 行为 | 预期 | 亲跑结果 |
|---|---|---|---|
| 1 | -32010 → restart + 重投成功 | `ok=True`，send×2 + restart×1，detail 含「成功」 | ✅ 27/27 passed，含 `test_d01_32010_recovers_end_to_end` |
| 2 | -32010 重投仍失败 | `ok=False retryable=True`，send×2 + restart×1（有界） | ✅ `test_d02_stuck_32010_degrades_without_fake_accept` |
| 3 | 同内容第二次投递 | `skipped_duplicate=True`，send×1（不再发） | ✅ `test_d03_same_content_second_delivery_not_sent` |
| 4 | 不同内容正常发送 | `ok=True skipped_duplicate=False`，send×2 | ✅ `test_d04_different_content_still_sent` |
| 5 | 失败投递不记指纹 | 同内容下次仍真投递 | ✅ `test_d06_failed_delivery_not_fingerprinted` |

额外覆盖：`_is_prompt_running` 错误码 + 消息串兜底（`test_a01`~`test_a04`）、dedup 三维度独立（`test_c02`）、窗口过期重开（`test_c03`）、零窗口逃生阀（`test_c04`）、损坏文件不致命（`test_c05`）、条目上限裁剪（`test_c06`）、禁写生产库（`test_c07`）、新进程仍判重（`test_d05`）、dedup 事件留痕（`test_d07`）、DeliveryResult 默认值不破既有（`test_e01`~`test_e02`）。

### E3 · 红→绿对照

| 基线（HEAD `61ca56c`） | 本回合 | 结论 |
|---|---|---|
| `test_zcode_adapters` 5 ambient reds（`FT_ZCODE_MODE=host` 泄漏） | 同 5 ambient | 零新增红 |
| `test_zcode_adapters` 其他全绿 | 同 | 零新增红 |
| 本单新测试 27 cases | 27/27 passed | 零新增红 |
| 全量 `257 passed / 7 ambient` | `257 passed / 7 ambient` | 零新增红 |

7 ambient 红归因：① `test_e5_deliver_accepted`、② `test_e6_approval_signal`、③ `test_e6_session_not_found_permanent`、④ `test_hold_after_delivery_max_is_bounded`、⑤ `test_hold_after_delivery_waits_for_idle`（5 例 zcode 宿主探活，`FT_ZCODE_MODE=host` shell 泄漏）；⑥⑦ m6 cron 竞态（`check_historical_slots` + `drill_snapshot_keep_last_N`）。均与 DS-DEV-342 无因果。

### E4 · 全量测试

`cd orchestrator/v1 && python3 -m unittest discover -s tests`：
- `257 passed`
- `7 failed`（ambient，见 E3）
- `0 skipped`

干净基线 `/tmp/d342-verify`（`git apply --check` rc=0 后 apply + 复跑）：
- `257 passed`
- `7 failed`（ambient 同上）
- `0 skipped`

patch 落盘后 `patch --check` 通过；MD5/SHA256 实测与交付件声明一致（`93e3f49b` / `66064d3c`）。

### E5 · 三源一致

| 三源 | 状态 | 详情 |
|---|---|---|
| ① 索引 #668 | `check / dev / 在办` | PM-1448 派发，advance 三源对齐后投 dev；wakeup stage=dev 自动投递本件 |
| ② 台账回合 | PM-1448 派单 + 本回合 DEV-090 交付 | 派单件已附提示词 + 状态可感知；本回合交付件 + DONE + 台账回合 DEV-090 |
| ③ 交付件 mtime | 2026-12-17 | `虚拟团队/流转/交付-DS-DEV-342-…-开发.md` frontmatter `交付时间：2026-12-17` |

三源一致；本回合无白名单单（不在白名单 DS-QA-034/DS-AR-046/DS-DE-101/DA-SYS-05/hm_map registry/DA-SYS-05 解锁），按通用三读一核执行。

---

## 三、合入范围

- `orchestrator/v1/adapters/base.py`：`DeliveryResult` 加 `skipped_duplicate` 字段 + `ExceptionSafeAdapter.deliver` 包装层透传
- `orchestrator/v1/adapters/zcode_app.py`：`_send_with_32010_retry` + dedup family + `_deliver` 重写 + 两处 `session/send` 站点接入
- `orchestrator/v1/tests/test_zcode_app_delivery_idempotency.py`：新建 360 行回归测试

未改：`wakeup.py`（341 已改 `pointer_for` stage-aware，342 无关）、`advance_cron.py`（无 cron 调度改动）、`scripts/*`（无探针改动）、`config/*`（无配置改动）、`data/`（禁写生产库）。

---

## 四、已知限制

1. **dedup 窗口 600s 固定**：`FT_ZCODE_DEDUP_S` 环境变量可调（0 = 关幂等逃生阀），但默认值硬编码 600s。若同 content 跨窗口需重投，幂等不命中——这是设计意图（窗口外允许补投）。
2. **dedup 条目上限 500**：`DEDUP_MAX_ENTRIES` 硬编码，超出按 `at` 时间戳保留最新 500 条。若高并发同 role+task 场景超 500，最旧指纹被裁——裁的是已过窗口的条目，安全。
3. **dedup 状态只落 `state/zcode_app/dedup.json`**：进程重启指纹不丢（落盘），但**进程间不实时同步**——若两个独立 cron 进程并发投递同 content，可能都通过 dedup 门（都发 send）。这是 fail-safe 设计（宁可重复投递，不可静默丢），与 -32010 重试的 fail-closed 互补。
4. **-32010 重试只 restart 一次**：`_send_with_32010_retry` 有界 1 次 restart + 1 次重投。若 restart 后 prompt 仍被占用（如宿主卡死），降级 `ok=False retryable=True` → fs_queue。宿主恢复后 fs_queue 自动重投。
5. **`_log_delivery_event` 非阻塞写**：deliver.jsonl 写失败不抛异常，仅 print 警告。若磁盘满或权限问题，事件留痕丢失——不影响投递主路径，仅影响运维排查。
6. **`skipped_duplicate` 默认 `False`**：向后兼容既有构造（`DeliveryResult(ok=True, channel="zcode_app")` 无关键字参数仍合法）。

---

## 五、禁忌项

- 禁放宽 fail-closed gate：非 -32010 的 `_ProtocolError` 必须原样上抛，不得降级
- 禁置假 `accepted=True`：重投失败必须 `ok=False`
- 禁循环重试：`_send_with_32010_retry` 有界 1 次 restart + 1 次重投
- 禁写生产库 / 分钟线库：dedup 只落 `state/zcode_app/dedup.json`
- 禁扫分钟线库：dedup 状态查询按日期范围，不触发全表扫
- 禁改 `wakeup.py` / `advance_cron.py` / `config/*`：342 范围仅限 adapters + tests
- 禁 commit 342 代码（R11 预取 DS-QA-319，待 QA 复核通过后再合入）

---

*开发（本会话） · 2026-12-17 · DS-DEV-342 交付；patch/证据均落 PM 可读落点；请转 DS-QA-319 独立复核。*