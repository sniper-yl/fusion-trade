# 交付：DS-DEV-725 · SYS-9 模型健康熔断（R7 整改重交）· 开发

> **单号** DS-DEV-725（#740，系统线）｜**索引** #740｜**票** `DS-DEV-725.4`（stage=check / role=dev）｜**基线** `master@bfa37576`｜**施工 worktree** `.worktrees/DS-DEV-725`（detached `bfa37576`，独立隔离，未提交 git）
> **产出会话声明**：本交付由开发角色按 `虚拟团队/流转/派单-DS-DEV-725-SYS9模型健康熔断-开发.md`（含 R7 更正注记 PM-1710，优先于前文）独立完成；不冒认 PM 首轮实施或 `.2`/`.3` 退件，不复用/覆盖 `.1–.3` 产物，主仓 `.2` 残留与并行在途现场零触碰。
> **三必答**：
> - **数据口径声明**：纯代码整改，不写库、不碰 `data/`、不改票格式、不改告警阈值/流程顺序；状态仅落 `_queue/_state/` 与 `alarm.jsonl`（告警通道），日志扫描只读尾部 8KB（`tail_bytes=8192`）；单测隔离在 `tmp_path` 沙箱内，实盘 `tasks/state/sessions` 零触碰；开关 `enabled=false` 默认关、不开灰度。
> - **指标来源声明**：无回测、无因子、无信号、无成交、无下单；指标仅为 SYS-9 单测 29 passed、全量回归 711 passed / 2 skipped / 97 subtests（补 G-4 夹具后）及 707 passed / 3 skipped（夹具缺失如实记录）、patch 干净基线 `git apply --check` rc=0、四件取件指纹 4/4 与修改后逐件实算 MD5。
> - **未成交·未执行记录声明**：本单无交易类动作，未成交、未执行、未下单，交易类记录 NA。
> **结论**：PASS（交付待非实施方 PM 亲验粗评，之后另派 DS-QA-363 独立 R11）——R7 双条件冲突修正（已认领不能遮蔽本轮错误签名；无认领超窗或命中签名均记死、同次只计一次），C1–C9 全部达成。

---

## 一、C1 取件与修改后逐件指纹（分开列）

§二取件基线 `bfa37576`（四件 4/4 与派单声明逐字节一致，E1）：

| 件 | 取件 size / MD5 | 修改后 size / mtime(Unix) / MD5 | 影响 |
|---|---|---|---|
| `scripts/model_health.py` | 17739 / `502a3fb42bceb9101639b671b3fb6829` | **18179 / 1798619009 / `194b697a392608950cc4cd50da93aad1`** | `sweep_deaths` 签名优先于认领判定、新增 `alarm_path` 透传（+15/−9） |
| `config/model_health.yaml` | 1126 / `0a78a61db6354a31808e9bf51607e29b` | 1126 / 1798613897 / `0a78a61db6354a31808e9bf51607e29b` | 未改（`enabled=false` 默认关） |
| `scripts/queue_monitor.py` | 56915 / `0c19978a8b68a493622931f422b9968c` | 56915 / 1798613897 / `0c19978a8b68a493622931f422b9968c` | 未改（4 处接线沿用基线） |
| `orchestrator/v1/tests/test_sys9_model_health.py` | 10329 / `c2a0ff6212c4aea8589933715319cf0d` | **17033 / 1798619040 / `42e43d6f7f1ee6ec054baa9a3eb8739b`** | 追加 R7 冲突修复回归 7 例（+133/−0，既有 22 例一字未改） |

> **主仓 G-4 现状如实说明（E1）**：主仓 `verify-dispatch --tid DS-DEV-725` 仍报 `FAIL：2/4 行不符`（`model_health.py` 为 `.2` 残留 17,949 B / `3ef0d6de…`，`queue_monitor.py` 为并行在途 80,284 B / `f111f984…`），PM-1711/1712 已确认「保留现场」。本单按 `.4` 票指定在 `.worktrees/DS-DEV-725`（`bfa37576`）施工，**不清理、不触碰主仓残留**，正向 patch 仅基于基线→整改两件，不夹带主仓漂移。

## 二、判据对照（C1–C9 + R7）

| 项 | 要求 | 状态 | 证据 |
|---|---|---|---|
| C1 | 四件齐 + 取件指纹逐行一致；修改后逐件指纹/影响面 | 达成 | 上表 + E1（基线四件 4/4 与派单相符） |
| C2 | 默认关零行为变化（`enabled=false` 不开灰度） | 达成 | E2 `test_r7_default_off_zero_behavior_change`（`run_round(spawn=True, dry_run=True)` model_health.enabled=False，无 `_state/` 写入）；`config/model_health.yaml` 未改 |
| C3 | 连续 2 次死亡 → 第 3 次不投递、`state=open`、`alarm.jsonl` 有 `model_circuit_trip` | 达成 | E2 `test_r7_two_consecutive_signature_deaths_trip_and_alarm`（含 `apply_circuit` kept=[]、告警字段齐） |
| C4 | 半开探活放行且只放一条；成功复位/再死重新计时 | 达成 | E2 既有 22 例 + `test_r7_half_open_probe_signature_rearms_open` / `test_r7_half_open_probe_clean_claim_recovers`；`apply_circuit` 基线例 |
| C5 | 手动复位即时生效（`manual_reset_at` 审计） | 达成 | E2 `test_manual_reset` / `test_cli_record_death_and_reset` |
| C6 | 签名词表可配置；日志只读尾部 8KB | 达成 | E2 `test_match_signature_configurable` / `test_match_signature_new_word_no_code_change`；E5 `tail_bytes=8192` |
| C7 | 全量回归绿（`PYTHONPATH=orchestrator/v1`） | 达成（如实列基线夹具失败） | E3-A 未补 G-4 实盘夹具：707 passed / 3 failed / 3 skipped（3 failed 均属 `test_g4_fingerprint_check.py` 依赖主仓 `outbox/DS-DEV-721.1`，基线工作树无此目录）；E3-B 补只读夹具后：**711 passed, 2 skipped, 97 subtests, RC=0**；E4 应用后 SYS-9 29 passed |
| C8 | 零越权：未改 `_check_patch`/`_check_matrix`/K-1；未写库/票/data/ | 达成 | E5 worktree 仅 2 授权件；patch 仅 `scripts/model_health.py` + `orchestrator/v1/tests/test_sys9_model_health.py` |
| C9 | 告警格式向后兼容（`at`/`task`/`reasons` 保留 + `role`/`signature`/`deaths`） | 达成 | E5 `append_alarm` 字段实核；E2 告警断言 |
| R7 #2 | 修正「已认领即成功」冲突；复现 C1-4b；同次只计一次、无签名认领不误杀 | 达成 | E2 `test_r7_claimed_but_signature_counts_death_not_recover` / `test_r7_claimed_no_signature_recovers_no_false_kill` / `test_r7_single_poll_counts_once`（共 7 条新增回归） |
| R7 #3 | 重跑 E4 附真实起止/命令/退出码/原始日志，解释首轮时间倒置 | 达成 | E4 起止 `16:34:16→16:34:21 +0800`，5 条命令逐条 RC=0；首轮 `.3` 日志起止同为 11:56:11（0 秒区间）、无逐命令 RC，属取证不足 |

## 三、R7 双条件冲突修复说明

`scripts/model_health.py` `sweep_deaths` 原实现先判「`claimed > ts` → recover」再扫签名，导致已认领却命中本轮错误签名（如 HTTP 400 / function call 不支持）被判成功并复位——与 §一「无认领超窗 **或** 命中错误签名均记死亡」冲突。现改为：
1. 先扫本轮投递日志尾部 8KB 错误签名（`scan_log_for_signature`）；
2. 仅当 `signature is None and claimed is not None and claimed > ts` 才判 `recover`；
3. 否则记一次死亡（`signature` 命中值或 `no_claim_within_window`），同一次投递只调用一次 `record_death`；
4. 达阈值时 `append_alarm` 支持 `alarm_path` 透传，便于隔离取证；告警字段向后兼容。

## 四、patch 与 E4 原始取证

- patch `虚拟团队/流转/patch-DS-DEV-725-SYS9模型健康熔断-开发.patch`：10,356 B / `d5093a66bdbfb13eb821514a30c7a749`；`git apply --numstat`：`scripts/model_health.py` +15/−9、`orchestrator/v1/tests/test_sys9_model_health.py` +133/−0（合计 +148/−9，正向差异）。
- 干净基线 `bfa37576` `git archive` 解到 `/tmp/dsdev725/apply` 后 `git apply --check` rc=0、`git apply` rc=0、`py_compile` rc=0、SYS-9 29 passed（E4 真实起止 `2026-12-30T16:34:16+08:00` → `16:34:21+08:00`）。
- E3-B 复跑前只读复制主仓 `虚拟团队/流转/_queue/outbox/DS-DEV-721.1` 至 worktree gitignored 夹具目录（不入 patch）；E5 已恢复 worktree 实盘 monitor 追加的 `state/alarm.jsonl` 至基线。

## Evidence Matrix（七列）

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | .venv/bin/python -c "import sys; print(sys.version.split()[0])" | 3.14.10 | 虚拟团队/流转/_queue/outbox/DS-DEV-725.4/evidence/E5_scope_compat.txt | 1798619733 | 1796 | e852bd852827bb498a62183bc5778096 |
| E1 | 四件基线指纹逐行实算 + 修改后逐件实算 + 主仓 verify-dispatch | 基线 4/4 一致；主仓残留 2/4 不符如实保留 | 虚拟团队/流转/_queue/outbox/DS-DEV-725.4/evidence/E1_fingerprints.txt | 1798619687 | 1373 | 2a001b6247fbb6c5ea24cfc82f49d3e4 |
| E2 | PYTHONPATH=scripts:orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests/test_sys9_model_health.py -q | 29 passed in 2.00s（含 R7 7 条回归） | 虚拟团队/流转/_queue/outbox/DS-DEV-725.4/evidence/E2_sys9_pytest.txt | 1798619687 | 304 | 5fb2a9fe78436f4b7cf304608d37a759 |
| E3 | E3-A 无夹具全量 + E3-B 补 G-4 夹具全量 | A: 707 passed/3 failed/3 skipped（夹具缺失如实列）；B: 711 passed/2 skipped/97 subtests RC=0 | 虚拟团队/流转/_queue/outbox/DS-DEV-725.4/evidence/E3B_full_regression_with_fixture.txt | 1798619733 | 1187 | 073a51a325298f6f44d966238455af61 |
| E4 | git apply --check + numstat + apply + py_compile + SYS-9 单测（附起止与 RC） | 16:34:16→16:34:21；5 命令全 RC=0；29 passed | 虚拟团队/流转/_queue/outbox/DS-DEV-725.4/evidence/E4_patch_apply.txt | 1798619687 | 961 | aec7cd8b5e3f56070f2e87c12472617b |
| E5 | worktree status + 8KB 尾部扫描 + 告警字段 + 解释器 + 两件 MD5 | 仅 2 授权件；tail_bytes=8192；告警字段齐；3.14.10 | 虚拟团队/流转/_queue/outbox/DS-DEV-725.4/evidence/E5_scope_compat.txt | 1798619733 | 1796 | e852bd852827bb498a62183bc5778096 |

## 五、边界与交接

- **零越权**：仅 `.worktrees/DS-DEV-725` 内 2 授权文件；未改 `scripts/queue_ticket.py`、`scripts/queue_monitor.py`、`scripts/model_health.py` 于主仓；未改 `agents.yaml`、`data/`、`dispatch_template.md`、`纲领/*.md`；不开灰度、不改默认关配置。
- **交接**：交付件与正向 patch 同稿导出 PM 主仓 `虚拟团队/流转/`，并落 `_queue/outbox/DS-DEV-725.4/`；按新票实际 stage（check）`seal`，由执行方会话自落 `sessions/dev/DONE_DS-DEV-725.md`；不写台账/索引/流水、不提交 git；粗评由非实施方 PM 会话亲验，之后另派 DS-QA-363 独立 R11。
