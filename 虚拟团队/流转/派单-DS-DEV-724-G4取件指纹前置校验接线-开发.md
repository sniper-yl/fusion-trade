# 派单：DS-DEV-724 · G-4 取件指纹「前置校验」机械接线 · 开发

> **单号** DS-DEV-724｜**索引** #738｜**派单回合** PM-1703（2026-12-29）
> **承接角色**：开发（本轮由 PM 按最小改法实施，R11 独立复核 DS-QA-362）｜**优先级** P2
> **来源**：外部监督轮次14 §G-4「对 R11.1 增加『指纹登记前置校验』，避免 QA-355 attempt 1 HOLD 类返工」；PM-1702 复盘确认 `scripts/fingerprint_check.py` 已存在但**未接线**（可用不强制）。
> **基线**：master `d003ea7`（施工时 HEAD）

## §零 前置状态核实表

| 核查项 | 核查结果 | 核查人/时间 |
|---|---|---|
| 白名单 | 否（非白名单任务） | PM / PM-1703 |
| 索引实行 | 新立 #738（本回合建行，状态「已派发」） | PM / PM-1703 |
| 同主题在办 | 无（G-4 无既有单，DS-QA-* 无重复派发） | PM / PM-1703 |
| 预检 | `pre_dispatch_check.sh DS-DEV-724` 跑通（新单无派单文件→G-4 SKIP） | PM / PM-1703 |

## §一 目标

把「取件指纹校验」从**可选工具**变成**发票前置门**，凡派单表行登记的 `path/size/MD5` 与实物不符即拒绝发票。

## §二 取件指纹（机出，禁止手抄；本单无 outbox，取施工件）

| 件 | size(B) | MD5 |
|---|---|---|
| `scripts/fingerprint_check.py` | 8527 | `131acaad791f853f9c915889c9f32395` |
| `scripts/queue_ticket.py` | 61530 | `8c9bb04b192b869ceaba7370188fdcac` |
| `scripts/pre_dispatch_check.sh` | 5132 | `2e82cf2dc6236af7593d4eb06928674d` |
| `orchestrator/v1/tests/test_dev724_g4_issue_gate.py` | 6938 | `cc6e1cdc1832e008070b761a3641e1c3` |

## §三 改动清单（4 件）

1. `scripts/fingerprint_check.py`（+90 行）
   - 新增 `ROW` 正则：只认取件指纹表行 `| `path` | size | mtime | `md5` |`；
   - 新增 `verify_rows(path, base)`：逐行核 `存在 / MD5 / size`，不符 exit 1；**无表行 → SKIP exit 0**（不误拒未登记指纹的单）；
   - 新增 `cmd_verify_dispatch(tid, flow)`：按 `派单-<tid>-*.md` 定位，逐文件核；无派单 → SKIP exit 0。
   - 保留既有 `dump` / `verify`（全域 MD5 反查）行为不变。
2. `scripts/queue_ticket.py`（`cmd_issue` 接线）
   - 新增 `_fingerprint_gate(q, tid)`：以 `q.root.parent` 为流转目录调 `verify-dispatch`；
   - `issue` 发票前机核：不符 → **rc=2 拒绝发票**，票不落盘；校验器缺失 → 放行并 WARN（不因工具缺位卡死流转）；
   - 新增 `--skip-fingerprint` 显式豁免；`_log` 的 issue 记录新增 `fingerprint` 字段（审计可查）。
3. `scripts/pre_dispatch_check.sh`（+13 行）
   - 三源一致性判定后追加【G-4】段：派单文件存在即机核，`rc≠0` → 退出 1 禁派单；不存在则 SKIP。
4. `orchestrator/v1/tests/test_dev724_g4_issue_gate.py`（新增 175 行 / 12 例）
   - `verify_rows` 6 例（PASS/MD5 不符/size 不符/实物缺失/无表行 SKIP/3 列表兼容）；
   - `cmd_verify_dispatch` 2 例（无派单 SKIP、有派单检出）；
   - `issue` 接线 4 例（不符拒发且票不落盘、一致放行且日志带 fingerprint、`--skip-fingerprint` 豁免、无派单 SKIP 放行）。

## §四 判据（R11 逐条核）

| # | 判据 |
|---|---|
| C1 | `scripts/fingerprint_check.py verify-dispatch --tid DS-DEV-722` exit 0（历史派单表行全对） |
| C2 | 表行 MD5/size 不符或缺文件 → exit 1，且 stderr 有 `FAIL`/`MD5_MISMATCH`/`SIZE_MISMATCH` |
| C3 | 无取件指纹表行 / 无派单文件 → exit 0 且输出 `SKIP`（不阻断） |
| C4 | `queue_ticket.py issue` 在派单表行不符时 rc=2、inbox 无票、stderr 含 `G-4` |
| C5 | 一致时 rc=0、票落盘、`_log` 的 issue 记录含 `fingerprint` |
| C6 | `--skip-fingerprint` 放行且输出 `SKIP` |
| C7 | `pre_dispatch_check.sh` 语法通过（`bash -n`），G-4 段在派单存在时生效 |
| C8 | 全量 `orchestrator/v1/tests` 0 failed（本单施工后实测 663 passed / 97 subtests） |
| C9 | 不触碰 `data/`、不改 `_check_patch`/`_check_matrix`/K-1 判域（本单只加发票前门） |

## §五 边界

- 不改 R11 既有闸（`_check_matrix` / `_check_patch` / K-1）；只加「发票前」一道。
- 不改 `data/`、不写库。
- 豁免唯一入口 `--skip-fingerprint`，须在派单文件写明理由并进台账。
