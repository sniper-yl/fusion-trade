# 交付：DS-DEV-324 · 写回模块测试质量清理（自反断言修复 + 幂等边角 + 流水日期口径 + k5 时序判据）

> **承接**：开发　**线别**：系统线（DS-）　**索引**：#649　**派单回合**：PM-1363
> **基线**：worktree `/tmp/dsdev324-wt` · branch `dev/dsdev324` · commit `3d2a99e`（PM-1361 DS-DEV-318 结案补记）
> **结论自评**：**PASS**（E1–E6 + R1–R5 全过，before/after 证据齐；无未消解阻断项）
> **交付时间**：2026-12-14

---

## 影响面声明回执（派单 §二 · 05 §十.1）

| # | 文件 | 性质 | 实际改动 | 一致 |
|---|---|---|---|---|
| 1 | `orchestrator/v1/writeback.py` | 修改 | O2 `_flow_last_done` 幂等扫描 + O5 `_flow_row` 日期列本地化；其余一字不改 | ☑ |
| 2 | `orchestrator/v1/tests/test_writeback.py` | 修改 | O1 两条自反断言修复（:126 E2 前部基线对照 / :173 E6 写前 md5 对照）+ setUp 存流水基线文本；其余用例不动 | ☑ |
| 3 | `orchestrator/v1/tests/test_min_loop_contract.py` | 修改 | 317-C1 仅 `test_k5_dispatched_must_move` 内 mtime 显式 `pending_at+1` + 注释；其余用例不动（:149 K2 的 `os.utime(done, None)` 按派单范围未动） | ☑ |

`git diff --stat`（= patch 全部内容，三文件 27+/9−）：

```
 orchestrator/v1/tests/test_min_loop_contract.py |  8 +++++++-
 orchestrator/v1/tests/test_writeback.py         |  9 ++++++---
 orchestrator/v1/writeback.py                    | 19 ++++++++++++++-----
 3 files changed, 27 insertions(+), 9 deletions(-)
```

**禁止触碰清单核验**：`safeio.py`、`state_map.py`、`v1bridge.py`、`three_read.py`、`heartbeat.py`、`sign_gate.py`、`orchestrator.py`、`orchestrator/proto/` 全部 `git diff` 为空（E5 项实测）；真实索引/流水/台账零写入（测试全走 override/tempfile 夹具）；策略线表未碰。

## O2 契约固化声明（派单 §五.3）

**契约：每单流水至多一行「→ 结案」行。** 理由：变更流水只记「变过什么」（`纲领/05` §三），单号是幂等键；单被打回重开后再结案属同一单的同一结案事实，不重复追加结案行（不压制：索引状态格在重开后再次 close 时仍正常写回「结案」，见 R3-d 实测）；当前状态唯一查询入口是索引状态列，不是流水。`_flow_last_done` 改为**扫描本单全部流水行**，命中任一「单号列含 tid 且状态变化列以结案结尾」的行即返回 True；回退行（`结案 → 执行中`）不结尾于结案、不误判（R3-c 实测）。

## Evidence Matrix（七列表头 · 派单 §三-A E6）

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `cd /tmp/dsdev324-wt/orchestrator/v1 && python3 -m unittest tests.test_writeback`（断言校验力另证见 R1 变体 A/B） | 全绿；篡改场景下修复断言 FAIL、自反断言绿（R1-a/b） | `data/dsdev324/R1_varA_fixed_assert_output.txt`、`R1_varB_selfref_assert_output.txt` | 2026-12-14 07:24 | 2589/1347 | 6ad651d2f82c720586cdd7b5b6be2c02 / 139e914d8872d16d5fa550fb3e8a1c70 |
| E2 | `python3 /tmp/dsdev324_sandbox/evidence_r15.py`（R2 段：末行他单结案行夹具 + 重复 close） | `_flow_last_done=True`；重复 close 不追加（md5 不变）；本单「→结案」行 count=1 | `data/dsdev324/R1_R5_evidence.txt`（R2-a/b/c 行） | 2026-12-14 07:24 | 2167 | 4f906e7e38ccc730a9bd324f18f50ad8 |
| E3 | 同上（E3 段）+ R4 冻结时刻对照 | 新流水行日期列=本地今天 2026-12-14（与 `date +%F` 同日）；既有行逐字节不变；R4 before=UTC 2026-12-13（缺陷在案）/ after=本地 2026-12-14 | `data/dsdev324/R1_R5_evidence.txt`（E3-a/b、R4-a/b/c 行） | 同上 | 2167 | 4f906e7e38ccc730a9bd324f18f50ad8 |
| E4 | `for i in $(seq 1 10); do python3 -m unittest tests.test_min_loop_contract.TestMinLoop.test_k5_dispatched_must_move; done` | k5 连跑 10 次全 `OK`；DONE mtime 显式 = `pending_at[check] + 1`（测试代码在案） | `data/dsdev324/E4_k5_run10.txt` | 2026-12-14 07:22 | 91 | 77484e467b964e372bf748dc94eba54c |
| E5 | `python3 -m unittest tests.test_writeback tests.test_min_loop_contract tests.test_adapters test_done_guard` | `Ran 73 tests / OK`（基线 before 61+12 同样全绿）；核心六文件 + `proto/` + `orchestrator.py` + `v1bridge.py` `git diff` 为空 | `data/dsdev324/E5_suites_final.txt`、`E5_baseline_suites_before.txt`、`E5_baseline_doneguard_before.txt`、`E5_diff_stat_final.txt` | 2026-12-14 07:24 | 452/280/98/252 | c33fc2919c0b8b0a2d684f455d62ae77 / b9b26dd46949f3646a93ccca5369c070 / 84e43d59aeaa52c17ad6bccc0c4b97b8 / df33ca39517e07eea3c04d9ad82cd922 |
| E6 | 本交付件 | 含七列表头 Evidence Matrix + E1–E6 行 + R1–R5 行 | 本文件 | 见顶部 | — | — |

### 反例门槛 R1–R5（派单 §三-B，全部实测）

| # | 造法 | 结果 |
|---|---|---|
| R1 | 变体 A：篡改流水前部 + 修复断言；变体 B：同篡改 + 断言退回自反式 | A **FAIL**（断言消息「流水前部被改动」在案）= 有校验力；B **绿**（恒真漏检）= 旧断言无效，修复必要 |
| R2 | 夹具：本单结案行后追加他单结案行，重复 close 本单 | `_flow_last_done=True`；`flow_appended=False`、流水 md5 不变，不重复追加 |
| R3 | 夹具：本单结案行后追加同单回退行（`结案 → 执行中`，R11 FAIL 打回），索引改回执行中再 close | 按 O2 契约不重复追加结案行（count=1）；回退行不误判；索引状态格仍正常写回结案；不静默重复写 |
| R4 | TZ=Asia/Shanghai + 冻结 UTC 2026-12-13T16:30Z（本地=次日 00:30），旧版/新版同刻对照 | 旧版日期列=2026-12-13（UTC 错位，缺陷在案）；新版=2026-12-14（本地，正确）；其余四列不变 |
| R5 | 单元级：`v1bridge.validate` mtime 截断到整秒 vs `pending_at+1`；端到端：k5 变体 mtime=`int(pending_at)`（同秒截断形态）3 连跑 | 截断 → 拒收（「时序倒挂」reasons 在案）；+1 → 放行；k5 变体 3 连跑全 FAIL（判据能暴露倒挂，+1 非侥幸通过） |

## 改了什么（git 改动文件清单，即 patch 内容）

1. `orchestrator/v1/writeback.py`（8114 B，md5 c4b007f9e734075b8a962feb7f38e47d）：`_flow_last_done` 末行判断 → 全行扫描 + 格级判据（O2）；`_flow_row` 日期列 `datetime.now(timezone.utc)` → `datetime.now().astimezone()`（O5，仅日期列，`now_iso()` 等 ISO 时间戳仍 UTC）。
2. `orchestrator/v1/tests/test_writeback.py`（16824 B，md5 69de5247a8095b3692d977048b700ae4）：setUp 存流水写前基线文本；E2 断言 `assertEqual(lines[:4], lines[:4])` → `assertEqual(lines[:-1], 基线)`；E6 断言 `md5(sl_idx) vs md5(sl_idx)` → 对照写前 `sl_idx0`。
3. `orchestrator/v1/tests/test_min_loop_contract.py`（15722 B，md5 7324de29dcaf7ba1ffc5ea715d38a603）：k5 内 `os.utime(done, None)` → 显式 `(pending_at + 1, pending_at + 1)` + 根因注释。**仅测试侧；`v1bridge.py:101` 生产判据一字未动（派单 §五.5）**。

## 怎么验收（PM/R11 可复跑）

```bash
# 代码基线：worktree /tmp/dsdev324-wt（branch dev/dsdev324 @ 3d2a99e）
cd /tmp/dsdev324-wt/orchestrator/v1
python3 -m unittest tests.test_writeback tests.test_min_loop_contract tests.test_adapters test_done_guard   # 期望 Ran 73 / OK
python3 -m unittest tests.test_min_loop_contract.TestMinLoop.test_k5_dispatched_must_move                   # 期望 OK（连跑任意次）
git -C /tmp/dsdev324-wt diff --stat                                                                          # 期望恰 3 文件
git -C /tmp/dsdev324-wt diff -- orchestrator/v1/safeio.py orchestrator/v1/state_map.py orchestrator/v1/v1bridge.py orchestrator/v1/three_read.py orchestrator/v1/heartbeat.py orchestrator/v1/sign_gate.py orchestrator/v1/orchestrator.py orchestrator/v1/proto   # 期望空
```

patch 验收：`虚拟团队/流转/DS-DEV-324.patch`（5445 B，MD5 `ffef468d1f7fe629f59e34dc2edd00e9`，`git apply --check` 可用，仅命中声明三文件）。

## 覆盖了什么 / 没覆盖什么（派单 §五.6）

- **覆盖**：O1 两断言、O2 幂等扫描（R2/R3 两类边角）、O5 日期列（R4 跨日对照）、317-C1 k5 时序（E4×10 + R5 暴露性验证）、四套件回归、越界零改动核验。
- **没覆盖（范围外，如实登记）**：① `test_min_loop_contract.py:149`（K2 用例）同构 `os.utime(done, None)` 模式未改——派单 §二 明确只改 k5 用例，K2 同构风险留档不在本单；② R4 跨日对照用 TZ+冻结时刻模拟，未在真实跨日时刻守机实测；③ 本机文件系统 mtime 为 ns 粒度，R5 端到端用 `int(pending_at)` 截断形态复现「同秒截断」（与 v1bridge 单元级同构佐证）；④ 真实索引/流水/台账仅只读基线对照（E5/R3 系沙箱夹具），未在生产数据上演练 close。

## 三个必答声明

- **数据口径声明**：本轮未动任何数据清洗/填充/复权逻辑，未写库；`data/` 仅新增取证目录 `data/dsdev324/`（不进 git）。
- **指标来源声明**：本轮不涉指标计算，未动 `indicators/`。
- **未成交记录声明**：不适用（无回测/信号改动）。

## 遗留 / 风险

- 骨架状态文件（`tasks/*`、`receipts`、`PENDING_*`）未由本会话产出；索引 #649 状态列变更与流水/台账回合按流程由 PM/骨架写入。
- worktree 内测试运行痕迹 `orchestrator/v1/state/violations.jsonl`（test_r3 夹具设计即写 V1_ROOT/state）已 `git checkout` 还原，不入 patch；后续任何人跑该套件会再产生同样 +6 行，属测试设计行为非本单污染。

## 交付三行实况（公共条款 §一.4）

1. **交付件落点**：`虚拟团队/流转/交付-DS-DEV-324-写回模块测试质量清理-开发.md`（本文件）+ `虚拟团队/流转/DS-DEV-324.patch`。
2. **取证**：`data/dsdev324/` 共 13 件（R1×2、R5×3、R1_R5 汇总、E4 连跑、E5 before/after/final、diff_stat），逐件非零字节（`wc -c` 自检通过）。
3. **代码基线**：worktree `/tmp/dsdev324-wt` · branch `dev/dsdev324` · commit `3d2a99e`；patch MD5 `ffef468d1f7fe629f59e34dc2edd00e9`；未 commit / 未 push / 未 `git add .`。

---

> **R7 返工注记位**（若复核/粗评退回，追加于此线之下，不删上文）
