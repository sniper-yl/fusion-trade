# 交付：DS-DEV-726 · SYS-10 派单冲突标注 · 开发（第 3 次）

> **单号** DS-DEV-726｜**索引** #741｜**角色** 开发｜**attempt** 3
> **取件基线** `master@bfa37576`（worktree `.worktrees/DS-DEV-726.3`，仓内隔离，未用仓外目录）
> **施工日期** 2026-12-29｜**PM-1711 二次退件**：旧 `.2` 为 0 字节 patch，本版为重交正向非空 patch + 实测证据
> **一句话**：C2/C5 已实改——新单缺 conflict 块真实预检 rc=1、合法新单 rc=0、有可核实历史依据的存量单豁免 rc=0；33 项 SYS-10 单测全过，全量回归 8 失败与基线逐条相同（环境性，非本单引入）。

## §一 交付物清单

| 类别 | 路径 | 说明 |
|---|---|---|
| 交付件 | `交付-DS-DEV-726-SYS10派单冲突标注-开发.md` | 本文件 |
| patch | `patch-DS-DEV-726-sys10.patch` | 正向非空，20026 B，4 文件，`git apply --check` 对 PM 主仓 HEAD rc=0 |
| 四件原件 | `sources/conflict_check.py`、`sources/pre_dispatch_check.sh`、`sources/dispatch_template.md`、`sources/test_sys10_conflict.py` | worktree 工作区实际文件副本 |
| 复现脚本 | `repro_sys10.sh` | 三组预检场景可复现（真实脚本 + 隔离沙箱） |
| 日志 | `logs/E1_sys10_unit.log` ~ `logs/E5_fingerprint.log` | E1–E5 原始输出 |

## §二 取件基线核对（C1）

§二 四件取件指纹逐行实算一致（`git show bfa37576:<path>`）：

| 件 | 基线 size | 基线 MD5（§二） | 实算 MD5 | 一致 |
|---|---|---|---|---|
| `scripts/conflict_check.py` | 11568 | `22527ec8878ecb543a0c17f35d8ef419` | 同 | ✅ |
| `scripts/pre_dispatch_check.sh` | 6083 | `a93042bd6ebca497bfe57cbce32c2af3` | 同 | ✅ |
| `scripts/dispatch_template.md` | 14651 | `afe3cb4c6b55e1f7bf709a95915348e9` | 同 | ✅ |
| `orchestrator/v1/tests/test_sys10_conflict.py` | 9194 | `b8e018935eba0a30837b6c2a7c7618e6` | 同 | ✅ |

PM 主仓 `master@85c86de5` 上同四件 MD5 与基线**逐件相同**，故 patch 可直接 apply（E5 附修改后指纹）。

## §三 修改内容（C2 / C5 实改）

1. **`scripts/conflict_check.py`**：新增 `legacy_basis()` 与收紧后的 `is_exempt()`——存量单豁免必须同时满足「正文无 conflict 块」**且**「派单文件位于 git 仓库内、其仓库相对路径已在 HEAD 提交」；未提交/非 git（身份不明）一律 fail-closed 不豁免。`scan` 同步按新判据跳过存量单。
2. **`scripts/pre_dispatch_check.sh`**：新增【SYS-10】段——按 `派单-<单号>-*.md` 精确锁定本单派单（禁止 `head -1` 误取引用型他角色派单），再兼容历史命名并排除首段单号≠本单号的引用件；`exempt` 判豁免，否则 `check`，`rc≠0` 即 `exit 1` 禁派。
3. **`scripts/dispatch_template.md`**：§十三 补写「存量单豁免（C5 收紧 · PM-1711）」判据说明，并修正 `conflict_check.py` 用法示例（§十一→§十三 引用）。
4. **`orchestrator/v1/tests/test_sys10_conflict.py`**：新增回归用例——新单缺块真实预检 rc=1、合法新单 rc=0、存量单已提交豁免、未提交缺块不豁免、QA 派单不遮蔽本单缺块、精确锁定本单派单；并修正两处断言（失败结论落 stderr，与 G-4 段一致）。

## §四 判据 C1–C9 逐条结果

| 判据 | 结果 | 证据 |
|---|---|---|
| C1 四件齐 + 取件指纹一致 | ✅ | §二 四件 MD5 全等；E5 修改后指纹 |
| C2 新单缺块真实预检 rc=1 | ✅ | E2 场景 A rc=1；E1 `test_new_dispatch_missing_block_rejected_rc1` |
| C3 格式错误 check rc=2 | ✅ | E3 `check` 缺块 rc=2；E1 `test_missing_key_invalid`/`test_bad_yaml` |
| C4 六类判定单测 | ✅ | E1 写-写/写-读/写-读对称/读-读/同源外部源/路径重叠 全过 |
| C5 存量单豁免（有依据才豁免） | ✅ | E2 场景 C rc=0；E3 历史单 EXEMPT rc=0、未提交单 rc=2 |
| C6 150/151/152 真实回放 | ✅ | E1 `test_replay_sl_150_151_152` 通过 |
| C7 G-4 段未回退 | ✅ | E1 `test_pre_dispatch_check_g4_and_manual_sections_intact` 通过 |
| C8 全量回归 + `bash -n` | ✅ | E4 704 passed / 8 failed / 3 skipped（8 failed 与 stash 后基线逐条相同，环境性）；E3 `bash -n` rc=0 |
| C9 零越权 | ✅ | 仅改 4 件，未触碰 `data/`、`config/`、`src/factors/`、生产库、红线文件 |

## §五 Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | PYTHONPATH=orchestrator/v1 python -m pytest orchestrator/v1/tests/test_sys10_conflict.py -v | 33 passed in 4.93s | logs/E1_sys10_unit.log | 1798531730 | 3505 | cd8ead85913927b355da28f9ef39a683 |
| E2 | bash repro_sys10.sh . | 三场景 ALL PASS 3/3：A rc=1 B rc=0 C rc=0 | logs/E2_pre_dispatch_three_scenarios.log | 1798531734 | 2025 | 13bacbd731b56d3611b25420bd82ea19 |
| E3 | bash -n scripts/pre_dispatch_check.sh + conflict_check.py exempt/check 正反例 | bash -n rc=0；历史单 EXEMPT rc=0；未提交单 rc=2；check 缺块 rc=2 | logs/E3_bash_n_and_exempt.log | 1798531785 | 650 | 39327b992a70690945eb79689e99d04c |
| E4 | PYTHONPATH=orchestrator/v1 python -m pytest orchestrator/v1/tests -q | 704 passed, 8 failed, 3 skipped；8 failed 与基线逐条相同 | logs/E4_full_regression.log | 1798531872 | 8857 | e242cb7f6c33fdbd0350b680e38567ee |
| E5 | stat + md5sum 四件与 patch | 四件修改后 size/mtime/MD5 + patch 20026 B | logs/E5_fingerprint.log | 1798531890 | 584 | 6de7c332ce01c81d57788cb6a0293949 |

## §六 三必答声明

- **数据口径声明**：本单不涉生产库与行情数据，无复权口径改动；全部验证在仓内 worktree 与 `mktemp` 隔离沙箱内完成，未写任何生产库，未引入第三套复权口径。
- **指标来源声明**：本单不新增指标；SYS-10 判据来自《顾问规格-SYS9-11》与派单 §二/§三，未自行增删判据。
- **未成交·未执行记录声明**：本单未执行任何交易、未调用实盘接口、未写 `data/` 与生产库；仅运行本地单测、`bash -n` 与预检脚本。

## §七 零越权边界（C9）

- 改动仅 4 件：`scripts/conflict_check.py`、`scripts/pre_dispatch_check.sh`、`scripts/dispatch_template.md`、`orchestrator/v1/tests/test_sys10_conflict.py`。
- 未改：`data/**`、`config/**`、`src/factors/**`、生产库、`虚拟团队/agents/**`、任何已结案报告。
- 未越权：不自行派单/结案/改索引台账；交付件放 outbox，待 PM 受理与 R11 独立复核。

## §八 与旧版 `.2` 的差异

- 旧 `.2`：0 字节 patch、仅 `bash -n`，无法证明 C2；本版 patch 20026 B、含 4 文件实改。
- 本版新增 9 项回归用例（24→33），覆盖 C2/C5 正反例与遮蔽场景；三组预检证据可独立复现（`repro_sys10.sh`）。
