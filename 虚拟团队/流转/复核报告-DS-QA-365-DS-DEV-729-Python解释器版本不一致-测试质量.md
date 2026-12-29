# 复核报告：DS-QA-365 · R11 独立复核 DS-DEV-729 Python 解释器版本不一致 · 测试质量（第 1 次）

> 结论：**PASS_WITH_CAVEAT**（C1–C5 全部 PASS；CAVEAT #1 坐实——交付件 E5 通过数 720 不实，实为 700；CAVEAT #2 核销——导出件与 outbox 一致）
> 被复核单：DS-DEV-729（#746）· 交付件 `DS-DEV-729.1`（14,735 B / `082479a2aa9b9561c4a34ce6b7eb4d3c`）
> 复核基线：`master@971ce98e`（派单基线）；施工基线 `aacd4c74`（交付件声明的 patch 基线，本复算以此为准）
> 复核人：测试质量（R11 独立复核，只读）｜日期 2026-12-29｜优先级 P1
> 证据：`_queue/outbox/DS-QA-365.1/logs/E*.log`（7 份，本复算实跑）

---

## 一、功能与测试（独立复算）

**复跑命令/环境**：见 Evidence Matrix E1–E5（`FT_ZCODE_MODE=inline`，A/B 同路径 `/tmp/ft729_base_aacd`）。

| 判据 | 独立复算结果 | 证据 |
|---|---|---|
| C1 裸 `python3` 清零 | **PASS** | `grep -rn "python3 " …` rc=1（0 命中）；`grep -rnE '(^|[^/[:alnum:]_.-])python( |$)' …` rc=1（0 命中）。交付件自述改前 4 处→改后 0 处，与本复算一致 | E1 |
| C2 PATH 前置生效 | **PASS** | `--verify-spawn-env` 实跑：PATH[0]=`repo/.venv/bin`；`shutil.which('python3')`→`.venv/bin/python3`；`python3 -V`=3.14.10；`which git`=/usr/bin/git；覆写 PATH 反例可检出（git=None）。rc=0 | E2 |
| C3 机检非 3.14.x 打回 | **PASS** | `--selftest` 实跑 4 组必测全中（3.14.10 rc=0 / 3.12.3 rc=2 / 缺行 rc=2 / 格式非法 rc=2）+ 反例 3 rc=2；总 rc=0。`--selftest-constraints`：only_template=FAIL / all_9=PASS。rc=0 | E3 |
| C4 系统 Python 未变 | **PASS** | `/usr/bin/python3 -V`=3.12.3；dpkg 3.12.3-0ubuntu2.1；symlink→python3.12；无 python3.14 包。与交付件 C4 改前/改后一致 | E4 |
| C5 无新回归 | **PASS** | A/B 同路径同环境：基线 `3 failed, 700 passed, 3 skipped`；打 patch 后 `3 failed, 700 passed, 3 skipped`——失败集逐条相同（g4_fingerprint_check ×3），**patch 未引入新失败**。**但通过数为 700，非交付件自述 720**（见 CAVEAT #1） | E5 |
| patch 基线可应用 | **PASS** | `git apply --check` 对 `aacd4c74` rc=0；应用后 11 件 MD5 与交付件 §一 11/11 逐行一致 | E6 |
| 导出一致性 | **PASS** | 交付件/patch 与 outbox `cmp` 一致；取件指纹 MD5 与派单 §一一致 | E7 |

**功能缺陷**：无。

## 二、红线与约束（独立复核）

- **R11（独立复核只能由测试/质量产出）**：本报告由测试/质量独立产出，未采信开发/PM 自述，全部命令本会话实跑。符合。
- **R7 / R11.1**：本单只读、无写库、未碰 `data/`；未越界代写。符合。
- **约束 C1–C5（被复核单验收门槛）**：见上表，5/5 PASS。
- **红线 R1–R12 其余**：本单为只读文档/机检脚本，不触发 R1–R6、R8–R12 的实质判定；未发现触碰。符合。

## 三、CAVEAT 两条（独立核）

1. **E5 数字不实（第三次）**：**坐实**。交付件 Evidence Matrix E5 与正文写「3 failed / 720 passed，施工后同」；本复算同环境（`FT_ZCODE_MODE=inline`）A/B 实测基线=打 patch 后=`3 failed, 700 passed, 3 skipped, 97 subtests`。**不存在 720**，正确通过数为 **700**（与 PM 实测 700 一致）。功能结论「无新回归」成立，但数字须在结案评审时更正。
2. **交付件未导出到 `虚拟团队/流转/` 根**：**核销**。PM 已补导出，本复算 `cmp` 确认交付件与 patch 均与 outbox 逐字节一致，取件指纹 MD5 与派单 §一一致（`082479a2…`/`7b61156c…`）。

## 四、红线逐条（R1–R12 + R11.1）

| 红线 | 判定 | 备注 |
|---|---|---|
| R1–R6 | 未触发 | 本单只读、无数据写入/回补/复权改动 |
| R7 | 通过 | 未写库、未碰 `data/`（交付件声明零写库，本复算未发现反证） |
| R8–R10 | 未触发 | 无指标/因子/策略改动 |
| R11 | 通过 | 本报告由测试/质量独立产出，无代写 |
| R11.1 | 通过 | 只读复核，未批量改索引 |
| R12 | 未触发 | 无生产数据操作 |

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `grep -rn "python3 " scripts/dispatch_template.md 虚拟团队/agents/*.md .workbuddy/STARTUP_INSTRUCTIONS.md`；`grep -rnE '(^|[^/[:alnum:]_.-])python( |$)' …` | 两命令均 rc=1（0 命中）；交付件自述改前 4 处→改后 0 处一致 | `_queue/outbox/DS-QA-365.1/logs/E1-C1-bare-python3.log` | 1798546538 | 488 | 330da3bc420b9799ece6af0a0bc81b41 |
| E2 | `.venv/bin/python scripts/interpreter_version_check.py --verify-spawn-env` | PATH[0]=repo/.venv/bin；which python3→.venv/bin/python3；python3 -V=3.14.10；git 可用；覆写 PATH 反例可检出；rc=0 | `_queue/outbox/DS-QA-365.1/logs/E2-C2-spawn-env.log` | 1798546546 | 800 | e7bf1e41be23a8b0521ed766cf12d40f |
| E3 | `.venv/bin/python scripts/interpreter_version_check.py --selftest`；`--selftest-constraints` | 4 组必测全中（3.14.10 rc=0/3.12.3 rc=2/缺行 rc=2/格式非法 rc=2）+反例 3 rc=2；硬约束审计 only_template=FAIL/all_9=PASS；总 rc=0 | `_queue/outbox/DS-QA-365.1/logs/E3-C3-selftest.log` | 1798546555 | 1314 | 6ce36cd94c80fa8f29f929026b167ffa |
| E4 | `/usr/bin/python3 -V`；`dpkg -l python3`；`readlink -f /usr/bin/python3`；`ls -la /usr/bin/python3`；`.venv/bin/python scripts/interpreter_version_check.py 交付件.md` | 系统 3.12.3 / dpkg 3.12.3-0ubuntu2.1 / symlink→python3.12 / 无 python3.14；交付件解释器行 3.14.10 机检 PASS rc=0 | `_queue/outbox/DS-QA-365.1/logs/E4-C4-system-python.log` | 1798546579 | 806 | 75428015597dded0fa89fd8bcaa9216e |
| E5 | `cd /tmp/ft729_base_aacd && FT_ZCODE_MODE=inline PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q`（基线 vs 打 patch 后，同路径同环境） | 基线 `3 failed, 700 passed, 3 skipped, 97 subtests`（88.59s）；打 patch 后同（93.79s）——失败集逐条相同；**通过数=700，非 720** | `_queue/outbox/DS-QA-365.1/logs/E5-C5-regression.log` | 1798546616 | 1148 | 87c15b43ac0d8072eb34a9e7cf568a51 |
| E6 | `git apply --check …patch`（对 aacd4c74）；`md5sum` 11 件 | rc=0；应用后 11 件 MD5 与交付件 §一 11/11 一致（如 queue_monitor 27014482726f…/dispatch ca6e77b0…/interpreter a3e63a30…） | `_queue/outbox/DS-QA-365.1/logs/E6-patch-fingerprints.log` | 1798546634 | 1517 | 594a2cb3a5a8cdb7c5c7ba1581795483 |
| E7 | `cmp` 交付件/patch（流转根 vs outbox）；`md5sum` 取件 | 交付件与 outbox 一致；patch 与 outbox 一致；取件 MD5 `082479a2aa9b9561c4a34ce6b7eb4d3c`/`7b61156c0c3dbfb175b694763ff0938d` | `_queue/outbox/DS-QA-365.1/logs/E7-export-consistency.log` | 1798546643 | 724 | 656ca772f1b77489fb91d9b63b35a716 |
| 解释器 | `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` | 3.14.10（3.14.x，机检 PASS） | — | — | — | — |

## 三必答声明

- **数据口径声明**：本复算零写库，未触碰 `data/` 任何库文件或目录；未改动 `adj_factor` / `level_tag` 等任何复权口径。
- **指标来源声明**：本复算不涉及指标计算，未改动任何指标/因子代码。
- **未成交·未执行记录声明**：本复算不涉及回测、信号、下单或实盘动作。

---

## 结论

**PASS_WITH_CAVEAT**（C1–C5 全 PASS；CAVEAT #1 坐实——交付件 E5 通过数「720」不实，实为 700，不要求开发返工，结案评审时更正；CAVEAT #2 核销）。

> 复核依据（只读）：`虚拟团队/流转/派单-DS-DEV-729-*.md`、`虚拟团队/流转/交付-DS-DEV-729-*.md`、`虚拟团队/流转/粗评-DS-DEV-729-*.md`、`虚拟团队/纲领/01-状态与流程定义.md`、`虚拟团队/纲领/04-红线与约束.md`。
