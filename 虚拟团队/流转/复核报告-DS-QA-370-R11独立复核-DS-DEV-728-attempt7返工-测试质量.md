# 复核报告：DS-QA-370 · R11 独立复核 DS-DEV-728 attempt 7 返工（API 兼容 + 写库闸门 + 派单模板）

> **单号** DS-QA-370（#757，系统线）｜**被复核** DS-DEV-728（#745）attempt 7 返工交付
> **复核角色** 测试质量（R11 独立复核，只读）｜**复核日期** 2026-12-30
> **施工基线** `fd74ae60`；三件改动已在主仓工作区（scripts/db_snapshot.py、backup_scope_check.py、dispatch_template.md），patch 可干净应用于 `git archive fd74ae60`
> **结论**：**PASS_WITH_CAVEAT**（C1–C6 全部通过；保留派单 §三 两条 CAVEAT）

独立性声明：本报告由测试/质量会话独立产出，不采信开发/PM 自述；所有数字与结论均为复核方独立实跑或构造探针得到，证据落盘于 `虚拟团队/流转/_queue/outbox/DS-QA-370.2/evidence-*.txt`，沙箱库与临时目录全部放在 `/tmp/qa370_*`，结案同批已清理，未触碰生产库与 `data/`。

结论：PASS_WITH_CAVEAT（C1–C6 全过；保留派单 §三 两条 CAVEAT）

（PM 受理补正 PM-1758：报告头部 `> **结论**：…` 行因引用块前缀 `>` 不被 sign_gate 行首正则识别，按 05 §十二 在正文补行首结论行；结论文字与实质未改）

## 一、取件指纹（三源一致）

| 件 | 声明 size / MD5 | 实测 size / MD5 | 结论 |
|---|---|---|---|
| 交付件（流转根） | 8,589 B / `ce23bde2ccb8a27439e09e27d073940b` | 8,589 B / `ce23bde2ccb8a27439e09e27d073940b` | 一致 |
| 交付件（outbox `DS-DEV-728.7/`） | 同左 | 8,589 B / `ce23bde2ccb8a27439e09e27d073940b` | 一致 |
| patch `patch-DS-DEV-728-api-compat-scope-gate.patch` | 12,220 B / `57f42bfa5c54a2a50aae1e182b1f1ae5` | 12,220 B / `57f42bfa5c54a2a50aae1e182b1f1ae5` | 一致 |
| 粗评 `粗评-DS-DEV-728-attempt7返工-PM.md` | 2,855 B / `5954662b12b5473235683676b35a235d` | 2,855 B / `5954662b12b5473235683676b35a235d` | 一致 |
| 主仓三件 | — | `b531fd0c10409a0a8cf7d94653796a9b` / `6c0a1f78ad6a6e860d6944e6144bec9f` / `530f5e40543a1c309027768124919fd2` | 与 patch 应用产物逐件一致 |

## 二、C1–C6 逐项复核

| 判据 | 复核方式 | 实测结果 | 结论 |
|---|---|---|---|
| C1 API/CLI 分层 | 沙箱库 `/tmp/qa370_src/sandbox.db` 上分别直调 `db_snapshot.snapshot()` 与 CLI | API 缺 `full_db_reason`：rc=0，产快照 `api_*.db`，manifest `mode=full`、`full_db_reason=None`；CLI 缺 `--full-db-reason`：rc=2，`/tmp/qa370_out_cli` 产 0 个文件；CLI 带理由：rc=0 产快照 | PASS |
| C2 写库单闸门 | `backup_scope_check.py --write-op` 四组探针 | 写库单+full（已填 `full_db_reason='probe'`）→ FAIL rc=2，reason 明示「已填 full_db_reason='probe' 但不豁免」；非写库单+full 有理由 → PASS rc=0；写库单+表级 → PASS；写库单+表级缺声明表 → FAIL rc=2 | PASS |
| C3 回归 | `PYTHONPATH=scripts pytest tests/test_dsde289a_freshness_update.py -q`；`db_snapshot.py --selftest` | 9 passed rc=0；selftest rc=0，含 R3a（API 兼容，`manifest.full_db_reason=None`）、R3b（CLI 缺理由 rc=2、快照数 0→0）、keep=2 轮转（第 3 份生成时删除最旧） | PASS |
| C4 模板同步 | `scripts/dispatch_template.md` 逐段 grep | §二-B（L70–73）含 `[--write-op]` 核查命令与语义「写库单必带，已填 `full_db_reason` 也不豁免」；§三-B R4（L92）反例已改写为「写库单 + `mode=full` → FAIL rc=2，填了理由也不豁免」；18,157 B / `530f5e40…` | PASS |
| C5 patch 一致性 | `git archive fd74ae60` 取三件到干净目录，`git apply --check` + `git apply` | `apply --check` rc=0；应用后三件 MD5 `b531fd0c…`/`6c0a1f78…`/`530f5e40…`，与主仓逐件一致 | PASS |
| C6 改动边界（R2/R4/R5/R11/R12 + C 约束） | diff 范围、红线编号、调用点扫描 | 主仓 `git diff fd74ae60 --` 三件：+54/−24，未越出本单三件，未改 `data/`、未写库；红线口径仍以 04 为唯一源（R1–R12+R11.1）；patch 仅涉 3 文件；API 缺省兼容使 57 处存量调用点不被打断 | PASS |

## 三、CAVEAT（两条，独立核实成立）

1. **`--write-op` 为人工开关**：机械闸门依赖粗评方在写库单核查命令上确实传该开关；模板 §二-B 已写「写库单必带」，是否在 PM 受理清单强制待后续裁定。本单实现与模板一致，不构成缺陷。
2. **存量调用点产出 `full_db_reason=null` 整库快照**：这是 API 向后兼容的预期代价（保 20:00/21:45 定时链路），表级化属独立改造单。独立扫描 `scripts/tests/src` 中 `db_snapshot.snapshot(` 调用点 65 处（含别名导入），未失配。

## 四、阻断项

无。

## 五、证据清单

## Evidence Matrix

解释器：`.venv/bin/python` Python 3.14.10（`pytest 9 passed` 同解释器）

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | 冻结交付件/patch/粗评/主仓三件 `md5sum` | 交付 2 份均 `ce23bde2ccb8a27439e09e27d073940b`、patch `57f42bfa5c54a2a50aae1e182b1f1ae5`、粗评 `5954662b12b5473235683676b35a235d`，三源一致 | `虚拟团队/流转/_queue/outbox/DS-QA-370.2/evidence-E1-fingerprint.txt` | 1798602251 | 1442 | 3dc0582b00ce1c1cf987915636b14c0c |
| E2 | `PYTHONPATH=scripts .venv/bin/python -m pytest tests/test_dsde289a_freshness_update.py -q` | `9 passed in 0.26s`，rc=0 | `虚拟团队/流转/_queue/outbox/DS-QA-370.2/evidence-E2-C3-pytest.txt` | 1798602264 | 103 | e1e4a9c27a77c8ab8916277277fe52c0 |
| E3 | `.venv/bin/python scripts/db_snapshot.py --selftest` | R3a ✅ `manifest.full_db_reason=None`；R3b 缺理由 rc=2 快照数 0→0；keep=2 轮转删除最旧；rc=0 | `虚拟团队/流转/_queue/outbox/DS-QA-370.2/evidence-E3-C3-selftest.txt` | 1798602264 | 2856 | 9b5f8400b8795ffe805952720a9bcde0 |
| E4 | 沙箱库 API 直调 `snapshot()`（无 reason）+ CLI 无 `--full-db-reason` + CLI 带理由 | API rc=0 `full_db_reason None`；CLI 无理由 rc=2 产 0 文件；带理由 rc=0 产快照 | `虚拟团队/流转/_queue/outbox/DS-QA-370.2/evidence-E4-C1-api-cli.txt` | 1798602277 | 882 | 5867c25def761d4b0f43287654f7ef2d |
| E5 | `backup_scope_check.py --write-op` 写库+full / 非写库+full / 写库+表级 | 写库+full FAIL rc=2（已填理由不豁免）；非写库 PASS rc=0；表级 PASS rc=0 | `虚拟团队/流转/_queue/outbox/DS-QA-370.2/evidence-E5-C2-scope-gate.txt` | 1798602292 | 1705 | 29e71a6dc51ef96a74ce118c0ff4b0c4 |
| E6 | `scripts/dispatch_template.md` §二-B / §三-B R4 grep | 含 `[--write-op]` 命令与「写库单必带」「不豁免」语义；R4 已改写；18,157 B | `虚拟团队/流转/_queue/outbox/DS-QA-370.2/evidence-E6-C4-template.txt` | 1798602295 | 4606 | 3c4e4ac1e3fc64faf2ef7a63d1559115 |
| E7 | `git archive fd74ae60` + `git apply --check` / `apply` 三件 | check rc=0、apply rc=0，三件 MD5 `b531fd0c…`/`6c0a1f78…`/`530f5e40…` 与主仓一致 | `虚拟团队/流转/_queue/outbox/DS-QA-370.2/evidence-E7-C5-patch.txt` | 1798602321 | 794 | 40d417f325ba045eff5a5bba1d6f1b5b |
| E8 | `git diff --stat fd74ae60 -- <三件>`、红线编号与调用点扫描 | +54/−24，仅三件；patch 仅涉 3 文件；未改 `data/` | `虚拟团队/流转/_queue/outbox/DS-QA-370.2/evidence-E8-C6-diff.txt` | 1798602309 | 644 | 0665542ad153347556e4afe5b4a7e8e4 |

## 三必答

1. **数据口径声明**：不适用（纯文档/脚本复核单，未读写任何行情库或 `data/`；探针只用 `/tmp/qa370_src/sandbox.db` 合成表，非生产口径）。考没考过？考过。C1–C6 全部独立实跑通过：C1 API 缺省 rc=0 且 `full_db_reason None`、CLI 缺理由 rc=2 产 0 快照；C2 写库单+full FAIL rc=2 且填理由不豁免、非写库单 full PASS；C3 pytest 9 passed、selftest rc=0（R3a/R3b/keep=2）；C4 模板 §二-B `[--write-op]` 与语义、§三-B R4 改写到位；C5 patch 在 `fd74ae60` 干净应用、MD5 一致；C6 改动边界仅三件、未写库、未改 `data/`。
2. **指标来源声明**：不适用（本单不涉及指标计算或盘后/实时来源比对）。有没有残留？无残留：探针沙箱库与产物在 `/tmp/qa370_*`，已在本会话清理；未改生产库、未改 `data/`、未对主仓做任何写入；outbox 仅落本报告与 evidence 文件。
3. **未成交·未执行记录声明**：不适用（本单不涉及交易执行或成交记录）。能不能结案？可以，**PASS_WITH_CAVEAT**（2 条 CAVEAT：`--write-op` 为人工开关、存量调用点 `full_db_reason=null` 整库快照属预期兼容代价）。无阻断项，建议 PM 结案评审后交 PM 入库；本会话只读复核，不代签结案。
