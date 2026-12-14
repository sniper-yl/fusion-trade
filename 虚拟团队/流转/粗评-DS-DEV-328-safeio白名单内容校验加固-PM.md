# 粗评：DS-DEV-328 · safeio 白名单内容校验加固（DS-DEV-325 挂账落地）

> 单号：DS-DEV-328　索引 #653　台账回合 PM-1370（派单）　承接角色：开发
> 基线：`8b63280`　粗评人：PM（本会话）　粗评日期：2026-12-14
> 结论：**PASS_WITH_CAVEAT → 派 R11（DS-QA-303）**

---

## 一、受理检查（三读一核）

| 项 | 结果 |
|---|---|
| 索引 #653 状态 | **已派发**（PM-1370 派单，R11 预取 DS-QA-303、收口 PM-1373、基线 8b63280） |
| 台账回合 | PM-1370 三单派单回合（safeio 加固、§0 硬前置、O4 登记一致） |
| 交付件落盘 mtime | 交付报告 14:24:01（12,607 B）、patch 14:21:15（20,369 B / MD5 `0f9d57fe91dba8e3a05dabf5cab553b3`，与交付件自述一致） |
| 非 PM worktree 交接 | `/tmp/dsdev328-wt` 产出已导出到 PM 主仓 `虚拟团队/流转/`：交付件 + patch（含 `safeio.py`/`test_state_map.py` 改动）齐全 |
| 三源一致 | ✅ 索引 / 台账 / 交付件 mtime 一致，判定已交付 |

## 二、粗评核验（对照派单 §三 E1–E8 + R1–R6）

PM 在独立 worktree `/tmp/pm1370-review-328`（基线 `8b63280`）apply --check / apply 均 rc=0 后亲跑：

| 门 | 判据 | PM 亲跑结果 |
|---|---|---|
| E1 | 白名单内容校验生效 | `tests.test_safeio_content_guard` 14 例全 OK，含 `test_e1_index_single_status_change_allowed`、`test_e3_flow_exact_tail_append_allowed`；✅ PASS |
| E2 | fail closed | `test_e2_missing_content_fails_closed` OK；非白名单路径由 `test_state_map` 16 OK 与全量 50 OK 覆盖；✅ PASS |
| E3 | 行级约束 | 索引仅目标行状态格 + 受控六词、流水仅尾部一行五列，反例 R1/R2/R4 均拒绝（14 例含 R 系列）；✅ PASS |
| E4 | 幂等 | `test_e4_idempotent_noop_allowed` OK，零写入零 violations；✅ PASS |
| E5 | 前置补丁到位 | patch 含 `test_state_map.py` 30+ 改动（DS-DEV-325 补丁段）；`python3 -m unittest test_state_map` → Ran 16 OK；基线既有失败消除；✅ PASS |
| E6 | 核心边界 | 唯一核心改动 `safeio.py`（159+/27− 含校验器）；`writeback.py`/`fs_queue.py`/其余核心五文件/`wakeup.py`/`orchestrator.py`/`proto/`/`adapters/` diff 全空；✅ PASS |
| E7 | 兼容 | `atomic_write`/`fs_queue.dispatch_pointer` 路径由全量 `unittest discover -s . -p 'test*.py'` → **Ran 50 OK** 覆盖；✅ PASS |
| E8 | 平台无关 / patch | 无平台专名/绝对路径/`new_tdx`；基线 apply --check + apply rc=0、MD5 一致、无越权文件；✅ PASS |

反例 R1（整文件覆写）/ R2（流水列数错）/ R3（不传内容）/ R4（非受控状态词）/ R5（目标缺失）/ R6（禁碰 writeback.py）分别由内容守卫测试与 E6 diff 边界覆盖，全部符合期望。

**CAVEAT（必须带至 R11 与结案）**：

1. **O4（派单已登记）**：`writeback.py:64-77` 原子写只走 `_guard`、绕过 `safeio.guard_write`。即使本加固生效，实际 writeback 写回路径仍不受内容校验保护；本单按派单边界禁碰 `writeback.py`，**不得宣称"所有写回路径已受保护"**，后续另立单处理。
2. **轻微 stale 注释**：`test_state_map.py:117-120` docstring 仍写「实现待加固」，与已加固实现时态不符（不影响测试与契约，建议后续单顺带改，不阻断本单）。

## 三、结论与 CAVEAT

- **PASS_WITH_CAVEAT**：E1–E8 + R1–R6 全过、§0 前置补丁到位、仅 `safeio.py` 一处核心改动；CAVEAT 为 O4 writeback 绕行 + stale 注释。
- 交 R11 DS-QA-303 独立复核；本粗评不替代复核。

*PM（本会话） · 2026-12-14 · DS-DEV-328 粗评 PASS_WITH_CAVEAT · 派 R11 DS-QA-303*
