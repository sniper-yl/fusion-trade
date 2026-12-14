# 粗评：DS-DEV-327 · 修复测试污染真实 `state/violations.jsonl`（O3 另单）

> 单号：DS-DEV-327　索引 #652　台账回合 PM-1370（派单）　承接角色：开发
> 基线：`8b63280`　粗评人：PM（本会话）　粗评日期：2026-12-14
> 结论：**PASS_WITH_CAVEAT → 派 R11（DS-QA-302）**

---

## 一、受理检查（三读一核）

| 项 | 结果 |
|---|---|
| 索引 #652 状态 | **已派发**（PM-1370 派单，R11 预取 DS-QA-302、收口 PM-1372、基线 8b63280） |
| 台账回合 | PM-1370 三单派单回合（O3 另单、范围/编号/五要素投递一致） |
| 交付件落盘 mtime | 交付报告 13:57:04（10,641 B）、patch 13:55:24（3,204 B / MD5 `3d93c37013eb46b236b0831fa7f04e36`） |
| 非 PM worktree 交接 | `/tmp/dsdev327-wt` 产出已导出到 PM 主仓 `虚拟团队/流转/`：交付件 + patch（含两测试文件改动）齐全 |
| 三源一致 | ✅ 索引 / 台账 / 交付件 mtime 一致，判定已交付 |

## 二、粗评核验（对照派单 §三 E1–E8 + R1–R4）

PM 在独立 worktree `/tmp/pm1370-review-327`（基线 `8b63280`）apply --check / apply 均 rc=0 后亲跑：

| 门 | 判据 | PM 亲跑结果 |
|---|---|---|
| E1 | 真实 violations.jsonl 前后 sha256 一致 | `sha256sum state/violations.jsonl` 前 = 后 = `be31ee82c83de8cd5fc7119356c1943dfd9b1f5dd54b94d13a3a9e68a2286d9e`（三套件跑完再核）；✅ PASS |
| E2 | 违规行落沙箱 | 交付件 §六取证：三个沙箱 violations 文件各 1 行；`test_080_isolation_guard` Ran 3 OK；✅ PASS（R11 可复证） |
| E3 | 旧断言/契约不破 | `test_done_guard` Ran 12 OK、`tests.test_writeback` OK、`test_080_isolation_guard` Ran 3 OK；✅ PASS |
| E4 | 实现零改动 | patch 只含 `test_done_guard.py` + `tests/test_writeback.py`（17+/6−）；`safeio.py`/`writeback.py`/核心六文件/`wakeup.py`/`orchestrator.py`/`proto/`/`adapters/` diff 全空；✅ PASS |
| E5 | 样板对齐 | `SandboxCase` 继承 + `mock.patch.object` + `self.addCleanup(p.stop)`，与 DS-DEV-080 `test_state_map.py:91-103` 一致；✅ PASS |
| E6 | 不碰历史数据 | 真实 violations 历史行零改动（E1 sha256 已证）；✅ PASS |
| E7 | 平台无关 | 无平台专名、绝对路径、`new_tdx`；✅ PASS |
| E8 | patch 可套用 | 基线 apply --check + apply 均 rc=0，文件清单 + MD5 一致；✅ PASS |

反例 R1（单跑 TestDoneWriteBan）/ R2（单跑 test_writeback 两例）/ R3（全量连跑 3 次）由 E1/E3 覆盖；R4（禁改实现）由 E4 diff 边界覆盖。

**CAVEAT（如实登记）**：全量 `python3 -m unittest discover -s . -p 'test*.py'` → Ran 49、FAILED(failures=1)，唯一失败 `test_state_map.TestSafeWriteGuard.test_authority_files_forbidden`（断言索引/流水仍拒写，与 DS-DEV-312 白名单契约矛盾）。该失败在基线 `8b63280` 即存在，开发交付件 §四已如实登记，且已由本批 DS-DEV-328 §0 硬前置负责补应用 DS-DEV-325 测试补丁修复——**不构成本单缺陷**。

## 三、结论与 CAVEAT

- **PASS_WITH_CAVEAT**：E1–E8 + R1–R4 全过、实现零改动、真实日志零新增；唯一 CAVEAT 为上段基线既有失败（归属 DS-DEV-328）。
- 交 R11 DS-QA-302 独立复核；本粗评不替代复核。

*PM（本会话） · 2026-12-14 · DS-DEV-327 粗评 PASS_WITH_CAVEAT · 派 R11 DS-QA-302*
