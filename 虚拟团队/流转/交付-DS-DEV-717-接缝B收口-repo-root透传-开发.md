# 交付：DS-DEV-717 · 接缝 B 收口：`repo_root` 透传到 session DONE 落点 · 开发 · 第 1 次

> **单号** DS-DEV-717｜**索引** #722｜**票** `_queue/claimed/dev/DS-DEV-717.1.md`（attempt=1，stage=check）
> **承接角色** 开发（系统线）｜**优先级** P1｜**线**：系统线 DS
> **派单基线** `8b4ae60`；施工时 HEAD = `f2e68bb`（PM-1660 纯文档结案，未触 `scripts/`）
> **结论**：T17-1 / T17-2 / T17-3 全部满足；E1–E5 实值见 §四。

## §一 三必答三字段

- **数据口径声明**：本单不读写任何行情/财务数据；运行主库与分钟线库零访问。改动只在 `scripts/` 两个脚本的路径参数透传 + 一个单测文件。
- **指标来源声明**：无业务指标。唯一"指标"是 pytest 用例结果（passed/failed 计数）与 `git apply --check` 返回码，来源均为本机实跑命令，见 §四 命令列。
- **未成交·未执行记录声明**：无交易动作。未执行项：无。

## §二 改动清单

| # | 文件 | 改动 | 判据 |
|---|---|---|---|
| 1 | `scripts/queue_monitor.py`（B 接缝补写，约 2 行） | `route_round` 的 accepted 后补写调用改为 `qt._session_done_path(role, tid, repo_root)` 与 `qt._write_session_done(role, tid, stage, repo_root)`，`route_round` 形参 `repo_root` 直达落点 | T17-1 |
| 2 | `scripts/queue_ticket.py`（`cmd_seal` 约 2 行） | `_write_session_done(role, args.tid, s_stage, repo_root)`，复用 `cmd_seal` 已有的 `--repo-root`（缺省 `None` → `_session_done_path` 回落 `REPO_ROOT`，与现状一致） | T17-2 |
| 3 | `orchestrator/v1/tests/test_dev717_repo_root_done.py`（新文件） | 4 个单测：T17-1 落目标树不写主仓 / 已存在不覆盖；T17-2 `--repo-root` 透传 / 缺省回落 | T17-1、T17-2 |

**未改**：`queue_ticket._session_done_path` / `_write_session_done` 本体（已支持 `root`，无需改）；未触 `src/`、`data/`、`虚拟团队/`、卡片、台账、索引。

## §三 判据对照 T17-1..T17-3

| # | 判据 | 实测 | 证据 |
|---|---|---|---|
| T17-1 | monitor 透传：`route_round(queue_root, repo_root=X)` accepted → `X/orchestrator/v1/sessions/<role>/DONE_<tid>.md` 存在；主仓同名路径未被写 | ✅ 2 passed；主仓 `REPO_ROOT` 被 monkeypatch 到独立沙箱 M，断言 M 树无该文件；另断言 X 树已存在 DONE 时内容与 mtime 均不变 | E1 |
| T17-2 | seal 透传：`seal --repo-root X` 写 X 树；缺省行为与现状一致（写 `V1_ROOT`） | ✅ 2 passed；缺省用例断言回落 `REPO_ROOT` 沙箱并落盘 | E2 |
| T17-3 | 不回归：`test_dev716_seam_gates.py`（A/B 接缝）全绿 | ✅ 8 passed | E3 |
| 补强 | 基线（HEAD 未修）上跑新测试 → 缺口可复现 | ✅ 3 failed, 1 passed（通过的那个是"缺省回落"现状用例） | E4 |
| 补强 | patch 对干净 HEAD 归档 `git apply --check` | ✅ rc=0，stderr 空 | E5 |

## §四 Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `cd orchestrator/v1 && python3 -m pytest tests/test_dev717_repo_root_done.py::TestMonitorRepoRootPassThrough -v` | 2 passed in 0.10s | 虚拟团队/流转/_evidence/DS-DEV-717/E1-T17-1.txt | 1798370372 | 1068 | 145347f3793a6fb92f85e188caa42156 |
| E2 | `cd orchestrator/v1 && python3 -m pytest tests/test_dev717_repo_root_done.py::TestSealRepoRootPassThrough -v` | 2 passed in 0.08s | 虚拟团队/流转/_evidence/DS-DEV-717/E2-T17-2.txt | 1798370373 | 1079 | 1c17a01ac90295757a9f4f1e26f9477d |
| E3 | `cd orchestrator/v1 && python3 -m pytest tests/test_dev716_seam_gates.py -q` | 8 passed in 0.08s | 虚拟团队/流转/_evidence/DS-DEV-717/E3-T17-3.txt | 1798370374 | 473 | 74c304d512e8d5af17eaad9764f97cf7 |
| E4 | HEAD 未修脚本 + 新测试跑 pytest（temp 沙箱，`git show HEAD:scripts/...` 还原） | 3 failed, 1 passed in 0.16s | 虚拟团队/流转/_evidence/DS-DEV-717/E4-baseline.txt | 1798370295 | 3399 | b63149135dbf54e119530cc25dbff025 |
| E5 | `git archive HEAD` → tar 解包 → `git apply --check --whitespace=nowarn <patch>` | rc=0，stderr 空 | 虚拟团队/流转/_evidence/DS-DEV-717/E5-apply-check.txt | 1798370383 | 235 | c0775549e3d3ad51b90204f31839df39 |


## §五 风险与回滚

- 改动仅两处参数透传，行为差异只在"传了非 `None` 的 `repo_root`"时生效；缺省路径与现状逐字节一致（E2 缺省用例 + E3 回归）。
- 回滚：`git revert`（或反向 apply patch），无数据面影响。
