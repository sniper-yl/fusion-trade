# 粗评：DS-DEV-727 · CodeBuddy 唤醒通道 qa 灰度 · 开发（第 3 次交付）

> **单号** DS-DEV-727｜**索引** #744｜**粗评人** PM（派单方）｜**日期** 2026-12-29
> **性质**：**自查，非独立复核**（R11 未派发）
> **结论**：**FAIL（代码修复与机械项全部通过；C1/C2/C3/C5 核心判据未达成·架构边界阻塞，停手报用户裁定）**

## 一、PM 退件五项逐项复算（独立实跑，不采信自述）

| 退件项 | 复算方式 | 结果 |
|---|---|---|
| ①3 项真实回归 + E4 数字不实 | 基线 `master@196d8ba9` 干净 worktree 与打 patch 后同环境各跑 `PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q` | 基线 `3 failed, 700 passed`；打 727.3 patch 后 `3 failed, 714 passed`；失败集逐条相同（仅 `test_g4_fingerprint_check` 3 项环境性）。**3 项回归已修，E4 数字属实** |
| ②E8 根因 | `grep -Rni workbuddy orchestrator/v1/adapters/codebuddy_oneshot.py` | 0 命中；未给 `test_e8` 加豁免，**PASS** |
| ③A4/E7 期望随灰度更新 | 全量 pytest 中 `test_a4_agents_yaml_chain_heads` 与 `TestLoaderWiring::test_e7/e8` 全过 | **PASS**；保留 zcode 兜底断言 |
| ④C1/C2/C3/C5 真实唤醒证据 | `queue_monitor.py:236` `POLL_CHANNELS=("zcode_oneshot","zcode_app")`；`state/codebuddy_oneshot` 不存在；`queue_monitor.log` `channel=codebuddy` 0 条；`_queue/inbox` 与 `claimed/qa` 均 0 张；`wakeup_env.sh` 无 `CODEBUDDY_BIN` | **NOT_MET（阻塞属实，非伪造）**；交付件已如实标 NOT_MET 并附阻塞证据 |
| ⑤交付件/patch 导出 | root 与 outbox MD5 逐件比对 | 交付件 `1016db57…`、patch `e9e16e1a…`、E4 log `09b3579b…` 均一致，**PASS** |

## 二、机械项（PM 独立复算）

| 项 | 结果 |
|---|---|
| patch 基线可应用 | `git apply --check` 对 `196d8ba9` rc=0；`git apply` rc=0 |
| 六件指纹 | `codebuddy_oneshot.py` 18,734/`b6abbb55…`、`agents.yaml` 5,948/`8de721af…`、`test_done_stage_352.py` 20,237/`20b2eec3…`、`test_zcode_adapters.py` 37,524/`93b2c32e…`、`test_codebuddy_oneshot.py` 12,349/`75e7ad3c…`、`test_adapters.py` 30,402/`6c67091d…`，与工作区逐件一致 |
| 解释器 | `.venv/bin/python` = 3.14.10（本单派单早于 729，不强制解释器行） |
| C4 回滚演练 | 交付件 E5 loader 级 PASS；qa 链回落 zcode_oneshot |
| DONE 回执 | `stage=check status=done attempt=3`，机械体检盖章通过 |

## 三、不予放行理由（须用户业务裁定）

C1/C2/C3/C5 是派单 §三-A 的**核心验收判据**（真实 qa 唤醒与连续 3 张真实单观察期），不是附带 CAVEAT。阻塞根因已独立核实：生产 `scripts/queue_monitor.py::poll_role()` 硬编码 zcode 两通道、不消费 `agents.yaml` 链；`wakeup.py` 不在 cron 链；`wakeup_env.sh` 无 `CODEBUDDY_BIN`；当前无真实可唤醒 qa 票。本单授权面仅 `orchestrator/v1/adapters/` + `config/agents.yaml`，开发未越权，故**不能再以 attempt=4 重复催交**。

**请用户裁定（三选一）**：
- **A 扩围接线**：另派/扩围授权把 `queue_monitor` oneshot 投递接到 `adapters.loader.load_chain(role)` 并配置 `CODEBUDDY_BIN`，再补验 C1/C2/C3/C5；
- **B 提供真实 qa 票**：完成 A 的接线后提供可用真实 qa 票并跑连续 3 张观察期；
- **C 暂缓**：726/728/729/730 结案后统一处理接线再复启 727。

## 四、签字

- 粗评结论：**FAIL（核心判据未达成）**，不派 R11、不结案；索引 #744 转「暂缓」待用户裁定。
- 声明：本件为派单方自查，**非独立复核**。

*PM（本会话） · 2026-12-29 · 粗评-DS-DEV-727 · 自查，非独立复核*
