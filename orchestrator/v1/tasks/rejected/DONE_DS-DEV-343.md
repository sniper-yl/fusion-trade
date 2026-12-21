---
task_id: DS-DEV-343
role: dev
---

# DONE · DS-DEV-343 · 自动闭环投递全链路可靠性（完成契约 + 路由 + parked 出口 + 342 并入）

> **单号**：DS-DEV-343
> **索引**：#669
> **台账回合**：PM-1451 / DEV-091
> **派发角色**：PM　**承接角色**：开发
> **派发时间**：2026-12-17　**结案时间**：2026-12-17
> **优先级**：P1（不修则「投而不醒」闭环断链）
> **R11 适用**：是 → 统一预取 **DS-QA-320**（342 原预取 DS-QA-319 作废）
> **交付件**：`虚拟团队/流转/交付-DS-DEV-343-自动闭环投递全链路可靠性-开发.md`
> **patch**：`虚拟团队/流转/patch-DS-DEV-343-自动闭环投递全链路可靠性-开发.patch`（1188 行 / 6 文件）
> 　MD5 `f57b40ca5f7b0867c55405efb4d03aa1`
> 　SHA256 `d20f4fff70305ab5aaa1ff20902acaccc37bda6453b4c8a615bbccc247765943`
> **改动面**：6 文件 +970/−29——`wakeup.py`（+120/−13，完成判据/墙钟/parked/路由）、`tests/test_wakeup.py`（+4/−3）、`tests/test_wakeup_completion_contract.py`（新 +240）、342 三文件（`adapters/zcode_app.py` +206/−12、`adapters/base.py` +5/−1、`tests/test_zcode_app_delivery_idempotency.py` 新 +395）

## 一、交付内容

1. **① 完成契约**：`wakeup.py:691` 起 DONE 文件（`state/receipts/DONE_*.md`）为唯一完成判据；`turn_state` 降级为 wakeup.jsonl 提示字段；`DONE_TIMEOUT_S=3600.0`（2×idle_s=1800 / 4×repeat_sec=900），DONE 未落盘且超墙钟 → `timeout_redeliver` 重投（不重置退避 n）；回收不依赖易失通知。
2. **② 路由修复**：`resolve_role`（`wakeup.py:173`）check/dev 阶段按卡片 role 小写路由（DE→de、AR→ar、QA→qa），非默认角色留 warning；test→qa、pm-review/test-review→pm 不变；DE-296 式误投消除。
3. **③ parked 出口**：max_wakes 升级后不再 `continue` 永久卡死；`_last_escalation_at` + `PARKED_REDELIVER_S=3600s` 墙钟窗口，窗口内跳过、窗口过写 `parked_redeliver` 并重投，只升级一次；与 `repeat_sec × backoff^n` 退避计数分离。
4. **④ 342 并入**：342 交付件 + patch + DONE 显式声明纳入，3 文件原样进统一 patch；统一 patch 哈希重算（342 原哈希保留为原单证据，不复用）。

## 二、取证摘要（详见交付件 E1–E5）

- 新回归测试 `tests/test_wakeup_completion_contract.py` 15 项：路由 a01–a08 / DONE 与 turn_state b01–b03 / parked c01–c02 / 墙钟 d01–d02 → **15/15 OK**。
- 红→绿：无 patch HEAD + 新测试 8 红 → patch 后全绿；干净 worktree `git apply --check` + apply → 343+342 共 **42/42 OK**。
- 全量：`python3 -m unittest discover -s tests` 7 failures，均为环境基线（5 zcode 宿主探针 + 2 m6 cron race），零新增红。
- 三源：索引 #669（PM 维护，dev 只读）/ 台账 PM-1451+DEV-091 / patch+交付件+本 DONE 本批落盘。

## 三、边界与后续

- 未改 `data/`、分钟线库、systemd timer、角色定义；未放宽 sign/three_read gate；未引入第三套完成口径。
- `accepted` 仍表示通道受理；`turn.completed` 仅提示；`turn.killed` 仍记 `turn_killed` + alarm；完成只认 DONE 文件。
- dev 不自判 gate、不改索引状态；待 PM 调度 **DS-QA-320** 独立复核。

---

*开发（本会话） · 2026-12-17 · DS-DEV-343 交付完成；请转 DS-QA-320 独立复核。*
