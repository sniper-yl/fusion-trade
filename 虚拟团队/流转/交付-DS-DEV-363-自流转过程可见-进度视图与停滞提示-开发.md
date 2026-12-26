# 交付：DS-DEV-363 · 自流转过程可见（进度视图 + 活跃度 + 停滞提示） · 开发 · 第 2 次

> **单号** DS-DEV-363｜**索引** #710｜**票** `_queue/claimed/dev/DS-DEV-363.2.md`（attempt=2，stage=check）
> **承接角色** 开发（系统线）｜**基线** `197ca8c`（开工前 `git rev-parse HEAD` 实测一致）
> **隔离工作区** `/tmp/dev363_wt`（clean HEAD 197ca8c 的临时 worktree，结案同批清理）
> **派单** `虚拟团队/流转/派单-DS-DEV-363-自流转过程可见-进度视图与停滞提示-开发.md` §三 T1–T4 / §四 E1–E4

## 结论

新增只读聚合工具 **`scripts/task_progress.py`** + 沙箱单测 **`scripts/test_dev363_unit.py`**（14 例全过）。
只新增 2 个文件，**不改** `scripts/queue_monitor.py`、`orchestrator/v1/*`、`agents/*.md`、纲领、cron、票盘内文件；不写任何状态文件、不联网。

- **T1 单号视图**：卡片（`orchestrator/v1/tasks/*/<tid>.json` 的 state / pm_step / last_check.ok/index_word / pending_at 键 / 最近 3 条 history）、索引行状态列（受控六词）与备注末 120 字、hold 是否存在及类型+原因首行、票盘（inbox / claimed/<role> / outbox / bad / pm_inbox，含 attempt / stage / claimant / claimed_at / lease_until / 剩余租约，已过期标 `EXPIRED`）、`_log` 中该单记录、回执（sessions PENDING/DONE、state/receipts、outbox 目录内容）。
- **T2 执行活跃度**：自动发现隔离工作区（`git worktree list` 输出 + 仓库顶层 `*-wt` 目录），每个 worktree 给 `git diff --stat` 摘要、最近 5 个改动文件 mtime（排除 `.git`/`__pycache__`/`.pytest_cache`/`.pytest_tmp`）、`last_activity`，并标 `related`（改动路径/派单/交付含该单号）；worker 日志取 `_queue/_log/poll-<role>-*.log` 最新一份的 size/mtime 与最后 3 条可读行（过滤 node 警告行）；最近 60 分钟与该单相关的文件 3 条含 mtime。**不整仓遍历**（只用 git 状态与已知路径，避免触达大数据目录）。
- **T3 停滞/风险提示**（只提示不阻断）：inbox 超 `--stale-min`（默认 10）分钟未领；租约过期；claim 起超 `ROLE_TIMEOUT`（dev/qa/de 3600s、ar 1800s，优先导入 `queue_monitor.ROLE_TIMEOUT`，导入失败用本地常量并在输出 `timeout_source` 标明）；已领但相关工作区久无文件改动；worker 日志久未更新；`hold=drift`/`await_sign` 记 warn；`hold=await_done` 记 info（不算警告）；无卡片/票/hold/索引行时明确报「未找到」。
- **T4 CLI**：`task_progress.py <单号>` / `--all`（列在办单：卡片非 done 或索引为 已派发/执行中/待复核/复核通过）/ `--json`（机器可读 dict）/ `--repo-root` / `--stale-min`；退出码 0 正常（含未找到与有警告）、2 参数或环境错误。

## 三必答声明

| 字段 | 声明 |
|---|---|
| 数据口径声明 | 所有字段直读卡片 JSON、索引行、hold 文件、票 frontmatter、日志行原文，不另造口径；状态列只按受控六词识别，未命中则不臆测 |
| 指标来源声明 | 租约剩余、`ROLE_TIMEOUT`、工作区活跃度（`git diff --stat` / `git status` 变更文件 mtime）、worker 日志 size/mtime 均来自真实命令与文件；`timeout_source` 在输出中标明取值来源 |
| 未成交·未执行记录声明 | 本次仅新增 2 个文件（工具 + 单测），无删改既有文件；未写库、未联网、未动状态文件与票盘；临时 worktree 结案同批清理 |

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `.venv/bin/python -m pytest scripts/test_dev363_unit.py -q -k TestE1SingleView -v`（worktree 内） | 2 passed：`--json` 可解析，T1 卡片/索引/hold/票盘/回执与 T2 worktree/worker 日志/相关文件字段齐全；人类可读输出含各节标题 | `虚拟团队/流转/_evidence/DS-DEV-363/e1_view.log` | 2026-12-26 12:59:34 | 422 | 9fb441b7bb25273cde0aabceb1d4a1af |
| E2 | `.venv/bin/python -m pytest scripts/test_dev363_unit.py -q -k TestE2Warnings -v` | 8 passed：lease_expired / inbox_stale / workspace_idle / worker_log_stale / claim_timeout / hold_drift(warn) / await_done 不产生 warn / 未找到 | `虚拟团队/流转/_evidence/DS-DEV-363/e2_warn.log` | 2026-12-26 12:59:36 | 421 | e292eaf65c69b073192a7f477c384694 |
| E3 | `.venv/bin/python scripts/task_progress.py DS-DEV-361 --repo-root <仓库根>` 与 `--all --repo-root <仓库根>`；运行前后对索引/台账/hold/tasks/receipts/sessions/票盘做 mtime+size 快照与 md5 对比 | 两次 rc=0；DS-DEV-361 视图完整（pm-review/待复核/await_sign 警示）；`--all` 列 9 张在办单；快照 diff 为空、md5 全同 → 只读成立 | `虚拟团队/流转/_evidence/DS-DEV-363/e3_361.txt`；`e3_all.txt`；`e3_readonly_snapshot.txt` | 2026-12-26 12:56:31 | 9329 | f7ff3e1242e2a37ce2353acf2a191334 |
| E4 | 单测 `python scripts/test_dev363_unit.py`（14 passed）；`orchestrator/v1` 全量 `python -m pytest tests -q` 分别在基线 worktree 与补丁 worktree 各跑一次并比对失败集 | 14 passed；基线 `5 failed, 521 passed`、补丁后 `5 failed, 521 passed`，失败集逐条相同（均为 test_zcode_adapters 既有环境失败）→ **0 新增失败** | `虚拟团队/流转/_evidence/DS-DEV-363/e1e2_unit.log`；`e4_base.log`；`e4_wt.log`；`e4_unit_readonly.log` | 2026-12-26 12:59:24 | 1251 | d49af0c5538034af9abbde54969f74f5 |
| E5 | `git apply --check <patch>`（clean HEAD 197ca8c）；K-1 禁改域 grep（`data` 路径 / 策略线单号 token / 纲领正文路径） | rc=0 可应用；交付件与补丁 K-1 零命中 | `虚拟团队/流转/_evidence/DS-DEV-363/e5_apply_check.log`；`patch-DS-DEV-363-自流转过程可见-进度视图与停滞提示-开发.patch` | 2026-12-26 12:59:24 | 15 | 0b220bc215c64fb15ee3cd89e9cb7c57 |

## 备注

- 第 1 次（attempt=1）租约到期超时、未 seal；本次（attempt=2）为完整实现与全套证据，覆盖 T1–T4。
- 只读工具不进入执行链路：`queue_monitor.py` 未改动，cron/唤醒行为不变。
- 证据目录：`虚拟团队/流转/_evidence/DS-DEV-363/`（可复跑；临时 worktree `/tmp/dev363_wt`、`/tmp/dev363_base` 结案同批清理）。
