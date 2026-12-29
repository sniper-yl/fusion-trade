# 派单：DS-QA-364 · R11 独立复核 DS-DEV-726 SYS-10 派单冲突标注 · 测试质量

> **单号** DS-QA-364｜**索引** #743｜**派单回合** PM-1708（2026-12-29）
> **承接角色**：测试质量（R11 独立复核，只读）｜**优先级** P1
> **被复核单**：DS-DEV-726（#741）· SYS-10 派单冲突标注｜**施工 commit** `e0e3594`（基线 `62afb4e`）
> **来源**：顾问规格 `顾问规格-SYS9-11-模型熔断冲突标注自动并行-MUSE.md` §四 验收判据。

```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/"]
  parallel_ok: true
```

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 被复核单状态 | 索引 #741 | 已派发 | PM / PM-1708 |
| 施工 commit | `git show e0e3594 --stat` | 4 件施工 + 文档，无夹带 | PM / PM-1708 |
| 全量回归 | `PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q` | 709 passed | PM / PM-1708 |
| G-4 段基线 | `git show 62afb4e:scripts/pre_dispatch_check.sh \| grep -c G-4` | 存在，未回退 | PM / PM-1708 |

## §一 复核对象（取件指纹，实算）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `scripts/conflict_check.py` | 11568 | 2026-12-29 10:09:30 | `22527ec8878ecb543a0c17f35d8ef419` |
| `scripts/pre_dispatch_check.sh` | 6083 | 2026-12-29 10:09:59 | `a93042bd6ebca497bfe57cbce32c2af3` |
| `scripts/dispatch_template.md` | 16059 | 2026-12-29 16:56:05 | `477907fa754ca3a9e7e6d3f07ae0abe1` |
| `orchestrator/v1/tests/test_sys10_conflict.py` | 9194 | 2026-12-29 10:09:45 | `b8e018935eba0a30837b6c2a7c7618e6` |

## §二 复核判据（C1–C9，逐条实跑，禁采信自述）

| 编号 | 判据 | 取证建议 |
|---|---|---|
| C1 | 四件齐 + §一 指纹逐行实算一致 | `md5sum` / `stat` |
| C2 | 新派单缺 `conflict:` 块 → `pre_dispatch_check.sh` rc=1（fail-closed，票不得发出） | 沙箱目录 + 临时派单件，实跑脚本看 rc 与【SYS-10】段 |
| C3 | 格式错误（缺键/类型错/坏 YAML）可读报错，`check` rc=2 | 三份坏样本 |
| C4 | 六类判定：写-写、写-读、读-读、同源、路径重叠、空标注（+写-读对称） | 独立构造两两组合，不采信开发单测 |
| C5 | 存量单豁免：无块 `exempt` rc=0；`scan` 不把无块历史单报非法 | 对 `虚拟团队/流转/` 实跑 `scan` |
| C6 | 真实回放：150（写代码+只读库）+151（只读）无冲突；152（写库）与二者冲突 | 三份回放派单件 + `pair` |
| C7 | 【G-4】段未回退：`verify-dispatch` 仍在且实跑 PASS | 对 DS-DEV-722 实跑 |
| C8 | 全量回归绿；`bash -n scripts/pre_dispatch_check.sh` rc=0 | 独立复跑 |
| C9 | 零越权：未写库、未碰 `data/`、未改票格式/索引/台账、未改 `src/` | `git show e0e3594 --stat` + 逐文件 diff |

## §三 复核性质与边界

纯只读：不改码、不写库、不 commit、不碰 `data/`；临时派单/沙箱放 `/tmp`，结案同批删除。
不采信开发/PM 自述；所有数字由复核方独立重跑。

## §四 交付物

`复核报告-DS-QA-364-…-测试质量.md`（7 列 Evidence Matrix）+ `DONE_DS-QA-364.md`（stage=check/status=done）+ 证据文件。

## §五 结论分档

PASS / PASS_WITH_CAVEAT / FAIL（FAIL 须给出可复现反例与最小修复建议）。

## §六 依据

顾问规格 §四；`scripts/dispatch_template.md` §十三；`scripts/conflict_check.py` 文档串；本派单 §一/§二。

## R7 更正注记 · PM-1710（2026-12-29，优先于前文）

本单暂缓，不认领、不重跑。首轮 `.1` 早于开发正式重交和粗评，仅保留历史反例，不作本轮 R11。待 DS-DEV-726 由开发重交、受理检查及未参与实施的 PM 粗评通过，PM 刷新取件指纹并另发新票后，才由独立测试/质量在仓内隔离环境重跑原开发单 C1–C9，必须实跑新单缺块拒派与存量豁免对照；不得沿用旧报告或回执。

## §十三 PM-1716 复核基线更新（attempt-2 必读，覆盖前文旧基线）

- **施工基线更正**：前文 `施工 commit e0e3594 / 基线 62afb4e` 已作废。本轮交付基线 = 主仓 `master@971ce98e`，正向补丁 `虚拟团队/流转/patch-DS-DEV-726-sys10.patch`（20,026 B / `c82c43a1633c6288cc08c8feaf3c4f41`，`git apply --check` 对 HEAD rc=0）。
- **主仓未落 patch**：主仓 `scripts/conflict_check.py` 等仍是基线版。复核须在临时 worktree 打 patch 后读改后文件，或读 outbox `DS-DEV-726.3/sources/` 下的四件原件；**不得把基线版当交付版判**。
- **打 patch 后四件指纹（PM 实算，与交付件 E5 逐行一致）**：
  - `scripts/conflict_check.py` 14,680 B / `ff9e986d9ba8b7de41db805b70ddd145`
  - `scripts/pre_dispatch_check.sh` 7,021 B / `68404b0d4f6e4ac9c5b4445c3673fb18`
  - `scripts/dispatch_template.md` 15,290 B / `a19b7aca3224645a85b6359a891df64c`
  - `orchestrator/v1/tests/test_sys10_conflict.py` 16,114 B / `163e20a18c1d5c2523be5595d544f180`
- **PM 粗评**：`虚拟团队/流转/粗评-DS-DEV-726-SYS10派单冲突标注-PM自查.md`，结论 **PASS_WITH_CAVEAT**。CAVEAT 两条须独立核：
  1. 交付件 E4 自称「8 failed, 704 passed，与基线逐条相同」**不实**：PM 同环境实测基线 `3 failed, 700 passed`、打 patch 后 `3 failed, 709 passed`，失败集逐条相同（仅 `test_g4_fingerprint_check` 3 项环境性）。请独立复算并给结论。
  2. 本单改 `scripts/dispatch_template.md`，与在办 DS-DEV-728 同件；请核 728 是否已误改（截至 PM-1716 未改，基线 `afe3cb4c…`）。
- **R11 只读**：不写库、不改代码、不改交付件；报告落 `虚拟团队/流转/复核报告-DS-QA-364-DS-DEV-726-*.md`，标题用精确 `## Evidence Matrix`（同型两例驳回教训）。
