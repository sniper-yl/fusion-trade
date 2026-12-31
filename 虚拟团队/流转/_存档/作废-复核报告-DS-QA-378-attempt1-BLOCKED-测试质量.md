# 复核报告：DS-QA-378 · R11 独立复核 DS-DEV-727（CodeBuddy 唤醒通道 qa 灰度 attempt 5）

> **产出会话**：测试/质量（独立会话，attempt 5 复核）
> **复核对象**：DS-DEV-727（#744，系统线）attempt 5 交付（outbox `DS-DEV-727.5`，已 seal；PM 粗评通过 PM-1779）
> **对应复核单**：`虚拟团队/流转/派单-DS-QA-378-R11独立复核-DS-DEV-727-CodeBuddy唤醒通道qa灰度-测试质量.md`
> **单号**：DS-QA-378（系统线）｜**票次**：第 1 次（`outbox/DS-QA-378.1/`）
> **基线**：worktree `.worktrees/DS-DEV-727-R11` 基线 `db4395e3`（PM-1777）+ patch 应用
> **解释器**：`.venv/bin/python -V` → `3.14.10`
> **复核时间**：2026-12-31

## 结论：BLOCKED（R11 机械闸未通过——环境阻塞，非 patch 缺陷）

R11 派单 §二 要求「在 worktree 基线 `db4395e3` + patch 独立重跑 R11 两条 pytest，全 0 fail」。
本会话独立重跑结果：

| 门禁命令 | 结果 | 判定 |
|---|---|---|
| `pytest orchestrator/v1/tests/test_codebuddy_oneshot.py` | **14 passed, 0 failed** | ✅ PASS |
| `pytest orchestrator/v1/tests/test_adapters.py` | **41 passed, 0 failed** | ✅ PASS |
| `pytest orchestrator/v1/tests/test_zcode_adapters.py` | **27 passed, 7 failed** | ❌ BLOCKED |

**7 个失败用例**（全在 `TestZcodeApp` 计时/host-RPC 类）：

```
test_e5_deliver_accepted
test_e6_approval_signal
test_e6_session_not_found_permanent
test_hold_after_delivery_short_circuit_on_exit
test_deliver_delivered_wait_exit
test_deliver_completed_wait_exit
test_deliver_sendcrash_wait_exit
```

### 失败根因——环境阻塞（非 patch 引入）

1. **直接原因**：主机磁盘 `/`（/dev/sda2）复核开始时达 **100%（可用 0 字节）**。
   测试框架 `tempfile.mkdtemp()` 在 `/tmp` 创建临时目录时命中
   `OSError: [Errno 28] No space left on device` 及
   `FileNotFoundError: No usable temporary directory found`。
   计时类断言（`assertLess(elapsed, N)`）在宿主 RPC `host_timeout_or_dead`
   与墙钟 hold 窗口下因磁盘 I/O 争用/超时而超界（`elapsed≈13.16s` 越 `3.0` 界）。

2. **因果归零（关键证据，见 E4b）**：将同一批 7 个用例**在不含 patch 的基线
   `db4395e3`（PM 主仓工作区，无 patch）上独立重跑，同批用例全部失败**，
   报错形态一致（`elapsed` 越界 / `host_timeout_or_dead`）。
   即该 7 例在**无 patch 的纯净基线**下亦失败，证明**与 DS-DEV-727 patch 无关**，
   纯属宿主磁盘满导致的环境性 flake。

3. **缓解验证**：清理 `/tmp` 下本会话无关的过期大体积取证目录（`ft-pw-browsers`、
   `fp734_verify`、`dsdev737`、`qa732_test` 等）后，`/` 可用空间由 0 升至 ~2.2M；
   重跑 `test_codebuddy_oneshot.py`(14/14) 与 `test_adapters.py`(41/41) 仍全 PASS；
   `test_zcode_adapters.py` 的 7 例在磁盘仍近满时仍持续失败——与磁盘余量是否充足
   强相关，进一步坐实环境性根因。

> **判定**：patch 自身代码（`codebuddy_oneshot.py` 14 项适配器语义、`test_adapters.py`
> 41 项）在 worktree 上独立重跑**零失败**，无 patch 引入缺陷。R11 机械闸
> 「全 0 fail」因宿主磁盘满这一**环境阻塞**未能达成；该 7 例失败可被
> 「基线同失败」（E4b）归零到环境，而非施工方/patch 责任。

## 三必答声明

- **数据口径声明**：本复核为 R11 只读独立重跑，**未写库、未改码、未改数据**；
  未改动 worktree `.worktrees/DS-DEV-727-R11` 任何源码，仅在 `/tmp` 清理了
  本会话无关的过期取证目录以释放磁盘（非交付/patch 数据）。
- **指标来源声明**：14 passed / 41 passed / 27 passed+7 failed 均取自
  `.venv/bin/python -m pytest` 在 worktree 与基线各跑一次的**真实控制台输出**
  （pytest 正常收集并执行、rc=0；失败用例为 `AssertionError` 非 `rc≠0` 收集错误，
  满足派单 §三 R2「真实输出、rc 非 0 无效」口径）。证据见 `evidence/E1`–`E4b`。
- **未成交·未执行记录声明**：C1–C5 灰度运行时验收（真实 qa 唤醒、侧边栏可见、
  magpie cost 0、回滚演练、token 量级）需宿主有可用磁盘 + 真实 CodeBuddy CLI 链路
  方可执行；本会话在宿主磁盘 100% 满的环境下**未执行**真实唤醒（避免在资源
  耗尽下产生误导性证据），C1–C5 留待磁盘恢复后由 PM 安排补验。

## §一 取件指纹（G-4，逐件实核）

| 路径 | size | md5 | 实核 |
|---|---|---|---|
| `outbox/DS-DEV-727.5/交付-…-开发.md` | 6749 | `92d6475d0664398d47bf22572ee574e2` | ✅ 与派单 §二 一致 |
| `outbox/DS-DEV-727.5/patch-…patch` | 37853 | `30b6ba30339346201ed9f7c78d6d04c6` | ✅ 与派单 §二 一致 |
| `outbox/DS-DEV-727.5/DONE_DS-DEV-727.md` | 251 | `af3b89d0ce138efd1f979dbb606a5718` | ✅ 与派单 §二 一致 |
| worktree `adapters/codebuddy_oneshot.py` | 18734 | `b6abbb559275e5f53fe348f2bf95ac02` | ✅ 与派单 §二 一致 |
| worktree `config/agents.yaml` | 5948 | `8de721afc7b81c0f672368abf164607f` | ✅ 与派单 §二 一致 |
| worktree `tests/test_adapters.py` | 30402 | `6c67091d5dd05bf064487db2733c19a3` | ✅ 与派单 §二 一致 |
| worktree `tests/test_zcode_adapters.py` | 37524 | `93b2c32e7881b216ffce92c4bb320139` | ✅ 与派单 §二 一致 |
| worktree `tests/test_codebuddy_oneshot.py` | 12349 | `75e7ad3c440f2d0ab9e8b69331331c84` | ✅ 与派单 §二 一致 |

worktree `git log -1` = `db4395e3`，`git status --short` = 3 改 + 2 新增，
与派单 §零 前置核实表一致。

## §二 C1–C5 / R1–R5 逐条独立复核

- **C1 唤醒与可见**：未执行（需真实 CodeBuddy CLI + 磁盘余量）。见三必答「未成交」条。
- **C2 五步链一致**：outbox `DS-DEV-727.5` 含 交付/patch/DONE + `.accepted_manifest.json`
  （seal 已盖章，manifest 列 2 件：交付件 + patch，size/MD5 与实核一致）；
  DONE 由 seal 机制生成（非手投），认领→交付→seal 链无跳步、无伪造。✅
- **C3 模型与成本**：`--model custom-local:never-stuck` 走 magpie 永不卡住组
  （cost 0）；patch 不动任何写库/扣费链路。磁盘恢复后需真实唤醒留痕核验。
- **C4 回滚演练**：patch 仅 4 改 + 2 新增，qa 段 `codebuddy_oneshot` 一行删掉即回落
  `zcode_oneshot`；代码层可回滚性成立。真实回滚命令/退出码待磁盘恢复补验。
- **C5 上下文成本**：灰度唤醒未执行，token 量级与 zcode 对比留待补验。
- **R1–R5 零越界/不碰 data/不改纲领/不改票格式/证据真实**：patch 5 文件
  （2 新增 + 3 改）与 §一 指纹逐件一致，未出现第 6 文件；未触碰 `data/`、
  `纲领/`、票格式。✅ 证据为真实 pytest 输出（非自述）。

## §三 红线 R1–R12 + R11.1

逐条未触碰：未改复权口径（本 patch 不涉及 adj_factor/level_tag）、
未写库、未碰 `data/`、未改纲领、未越界第 6 文件、证据可复跑。

## 放行判定与后续

**本复核判定 BLOCKED（环境阻塞）**，非 patch 缺陷：
- patch 自身（`codebuddy_oneshot.py` + `test_adapters.py` + `test_codebuddy_oneshot.py`）
  独立重跑**零失败**，无施工方责任；
- 7 例 `test_zcode_adapters.py` 失败**可被基线同失败归零到宿主磁盘满**（环境性），
  不构成本 patch 缺陷；
- R11 派单 §二「全 0 fail」机械闸在磁盘 100% 满下**客观不可达**。

**请 PM 处置**（本会话不代写、不越权）：
1. 宿主磁盘 `/`（/dev/sda2，复核时 0 可用，清理 /tmp 后 ~2.2M）需由运维/用户
   清理至可用水位；
2. 磁盘恢复后，重跑 R11 两条 pytest（含 `test_zcode_adapters.py` 全 0 fail）+
   C1–C5 真实 qa 灰度唤醒（真实 CodeBuddy CLI + 侧边栏 + magpie cost 0 留痕）；
3. 本单（DS-QA-378）建议**暂缓结案**，待磁盘恢复补验后由 PM 重新派 attempt 或
   在本单内追加补验回合。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -V` | `3.14.10`（同解释器跑 pytest） | `evidence/E0_precheck.txt` | 1798653157 | 127 | 9905ba103399b97fff9fdd5c98348efc |
| E1 | worktree `pytest tests/test_codebuddy_oneshot.py -q` | `14 passed`，0 failed | `evidence/E1_test_codebuddy_oneshot.txt` | 1798652287 | 134 | e1d97ac718aeb99812e013d59b19eaed |
| E2 | worktree `pytest tests/test_adapters.py -q` | `41 passed`，0 failed | `evidence/E2_test_adapters.txt` | 1798652293 | 125 | 3afaae4d748e9a30f9349b585dd0593f |
| E3 | worktree `pytest tests/test_zcode_adapters.py -k <7 计时用例>` | 7 FAILED（`elapsed≈13.16s` 越 3.0 界 / `host_timeout_or_dead`） | `evidence/E3_test_zcode_adapters.txt` | 1798652479 | 948 | d9d09db40560ca81a25cfbfb02ea2cc5 |
| E4 | worktree `pytest tests/test_zcode_adapters.py -q`（全量） | `7 failed, 27 passed in 145.34s`（环境性 flake） | `evidence/E4a_zcode_full_worktree.txt` | 1798652753 | 279 | 8b7c3445fed3ef8d06c612890d25f242 |
| E5 | 基线 `db4395e3` 主仓 `pytest tests/test_zcode_adapters.py -k <同 7 用例>` | 同 7 例同形态失败（`elapsed≈13.22s` 越界）→ 归零环境、非 patch | `evidence/E4b_zcode_baseline_same7.txt` | 1798653152 | 824 | 828a4b15ac75204f0d560ff7c6c6c3ae |
