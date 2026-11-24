# 复核报告 — DS-QA-086（独立复核 DS-DE-151：DSDE118 调度器加固 R-0~R-5）

**产出会话**：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）
**复核单**：`虚拟团队/流转/复核单-DS-QA-086-独立复核-DS-DE-151-DSDE118加固-测试质量.md`（mtime 2026-11-24 09:5x）
**被复核交付件**：`虚拟团队/流转/交付-DS-DE-151-dsde118调度器cninfo重试降级断点续跑副本清理日志归位-数据工程.md`（mtime 2026-11-23 21:2x，台账 DE-181）
**复跑取证目录**：`data/dsqa086/`（`independent_verification_summary.md`）
**本复核报告 mtime**：晚于复核单 09:5x（写盘时刻 ≈10:3x）
**复核性质**：**全量 R11**（涉及生产调度器代码加固 + 新增单测，必走 R11）

**红线声明（全程遵守）**
- 零写生产库：单测跑 `FT_TEST_DB=data/fusiontrader_slim.db`；本复核全程只读，**不跑实跑写库、不动计划任务设置、不改业务代码**。
- 零写交付件/取证目录：`scripts/dsde118_disclosure_scheduler.py`、`tests/test_dsde118_hardening.py`、`data/dsde118/` 均只读核查，无一被改动。
- 不判 gate(0/23)/admission/OOS/registry/资产；不起子代理；不改主表与既有回合；台账仅文末追加、回合号只增不复用。

---

## 0. 结论速览（三档）

**总评：PASS_WITH_CAVEAT**

| 必答项 | 结论 | 关键证据 |
|---|---|---|
| **C-1 R-0 print bug** | ✅ 成立 | L717/L733 已改 `s5['S5']['failed_count']`；单测真建 DB 实跑 `selfcheck_s5`，3 条强 assert 过 |
| **C-2 R-1 cninfo 重试** | ✅ 成立 | `_build_session_with_retry` Retry(total=3, forcelist={502,503,504})；单测 4 条 assert 过 |
| **C-3 R-2 单票降级** | ⚠️ 代码成立·单测假绿 | 降级 try/except 双分支在位（L354-372）；**但 `test_r2_degrade` 零 assert，恒 PASS** |
| **C-4 R-3 断点续跑** | ✅ 成立 | `_progress_file/_load_progress/_save_progress` + main 入口过滤；单测读写过 |
| **C-5 R-4 副本清理** | ✅ 成立（范围安全） | 仅 glob 两模式+限 EVID 目录内，无越界；单测 4 组→清到 2 过 |
| **C-6 R-5 日志归位** | ✅ 成立 | `WORK=data/dsde118`；`data/slde090r/` 未被污染；CONFLICTS 路径不符预期（CAVEAT） |
| **C-7 md5 基线自取** | ✅ 成立 | 现取 `7620ac73…`（未照抄 `4c316448…`）；本复核零写库 |
| **C-8 边界与红线** | ✅ 成立 | gateway_discover/service.py mtime 未改、slde094/registry 未碰、S1~S5 未动 |

**判定依据**：
- C-1~C-8 中，**生产代码五项加固全部真实在位**（本复核代码读核独立确认），核心验收通过；
- 但**三项 CAVEAT**：①R-2 单测假绿（`test_r2_degrade` 零 assert）；②R-5 CONFLICTS 路径与复核单预期不符；③交付件声称的 `md5_before/after.txt`/`cleanup_log.txt`/`single_ticket_fail_sim.json` 实际未生成（首跑未跑）；
- 无红线触碰（R1 无造数、R4 无指标改动、R7 只增不改、零写库），无 FAIL 级缺陷；
- **复核放行 ≠ 守门人 admitted 裁定**；复核放行/退回 ≠ 守门人资产裁定。

---

## 1. 独立复跑 5 用例（防假绿，逐用例读断言）

命令：`FT_TEST_DB=data/fusiontrader_slim.db .../python.exe -m pytest tests/test_dsde118_hardening.py -v`
结果：`5 passed in 1.39s`。

| # | 用例 | 结果 | 断言强度独立评估（防假绿核心） |
|---|---|---|---|
| 1 | `test_r0_print_bug_fix` | ✅ | **强**：3 条 assert（S5 子字典含 failed_count / 顶层无 failed_count / 值==2），真建临时 DB 喂 selfcheck_s5 |
| 2 | `test_r1_retry` | ✅ | **强**：4 条 assert（total==3 / forcelist=={502,503,504} / methods=={HEAD,GET,OPTIONS,POST}），验 Session 适配器 |
| 3 | `test_r2_degrade` | ✅ | ⚠️ **零 assert（假绿）**：全函数仅 print，无任何断言 |
| 4 | `test_r3_progress` | ✅ | **中**：2 条 assert（loaded 回等 / 文件名），真读写临时目录 |
| 5 | `test_r4_cleanup` | ✅ | **中**：4 条 assert（剩 2+2 / log 存在 / 含 DELETED），4 组→清到 2 |

**假绿专项**：grep 全文 assert 仅出现在 L49-51(R-0)/70-74(R-1)/139-143(R-3)/176-183(R-4)，**L78-121 `test_r2_degrade` 零 assert**。虽 mock 抛 `RetriesExhausted`，但无断言——无论 `build_records` 是否真降级恒 PASS。**属测试强度不足，非生产代码缺陷**（R-2 生产代码已由本复核代码读核独立确认）。

---

## 2. C-1 R-0 print bug 修复 ✅

代码读核：L552（S5 子字典构造 `"failed_count": len(failed)`）、**L717 已改 `s5['S5']['failed_count']`**、**L733 已改 run_log `S5_failed_count: s5["S5"]["failed_count"]`**。
单测：真建临时 DB（3 行、2 条 actual 空）→ `selfcheck_s5` 实跑，断言 `s5["S5"]["failed_count"]==2`、顶层无 `failed_count`。PASS。**返回结构确认** `{"S5":{...,"failed_count":...}, "pass":..., "failed_codes":...}`，顶层无 failed_count。✅

---

## 3. C-2 R-1 cninfo 有限重试 ✅

代码读核：L61 `RetriesExhausted(code6,last_status)`、L202-208 `Retry(total=3,backoff_factor=1,status_forcelist=[502,503,504])`、L225/255 window/active 用带重试 Session、L294/297 耗尽抛 `RetriesExhausted`。
单测：断言 Session 适配器 total/forcelist/methods。PASS。✅

---

## 4. C-3 R-2 单票失败降级 —— 代码成立 / ⚠️ 单测假绿

**代码读核**（L354-372，`build_records` 循环内）真实在位：
```python
cninfo_fail_codes = []                       # L354
try: anns = fetch_cninfo_active(code6)       # L360
except RetriesExhausted as e:                # L361
    write_error_log(...); cninfo_fail_codes.append({...}); continue
except Exception as e:                       # L367
    write_error_log(...); cninfo_fail_codes.append({...}); continue
```
双分支 + write_error_log + append + continue，**失败票不中断主流程**。✅

**⚠️ `test_r2_degrade` 零 assert（如实登记为 CAVEAT）**：mock 虽抛 `RetriesExhausted`，但无任何断言，恒 PASS。属**测试强度不足（假绿）**，非生产代码缺陷。建议后续补 assert（如断言 `cninfo_fail_codes` 收录、`build_records` 返回不抛）。

---

## 5. C-4 R-3 断点续跑 ✅

代码读核：L79 `_progress_file`、L84 `_load_progress`、L96 `_save_progress`、L666 main 入口加载+过滤、L746 成功后保存。
单测：真读写临时目录（替换 EVID），断言 loaded 回等、文件名正确。PASS。✅

**CAVEAT（对应复核单 §五.1）**：进度文件与 run_log「异常中断后重跑一致性」场景，单测未覆盖；本复核以代码读核确认读写路径自洽，但**未真实构造异常中断场景验证**——登记为待观察项，不阻断。

---

## 6. C-5 R-4 副本清理 ✅（删除范围安全）

代码读核（L102-127）：仅 `EVID.glob("backup_dsde118_*.db")` / `EVID.glob("replica_dsde118_*.db")` **两模式**，且限定 `EVID=data/dsde118/` 目录内 → **删除范围安全、无越界**。按 mtime 排序保留最近 2、其余删并写 `cleanup_log.txt`（含文件名、释放字节）。
单测：真建 4 组→清到 2，断言剩 2+2、log 存在、含 DELETED。PASS，临时目录无污染。✅

**CAVEAT（对应复核单 §五.2）**：交付件自陈「代码有 glob 模式限定、未写 `startswith` 防御性 assert」。本复核独立确认：glob 已天然限定两模式+目录内，**删除范围安全**；缺防御性 assert 属**深度防御建议**，非缺陷。

---

## 7. C-6 R-5 日志路径归位 ✅（附 CONFLICTS 路径 CAVEAT）

代码读核：L41 `WORK = ROOT / "data" / "dsde118"`（已从 slde090r 改）、L43 `EVID = ROOT / "data" / "dsde118"`。
**`data/slde090r/` 未被污染核查**：`ls data/slde090r/ | grep progress_|run_log|error_log` **为空** → 未新增本单文件 ✅。

**⚠️ CONFLICTS 路径 CAVEAT（对应复核单 §五.3）**：
- 交付件 §二 R-5 声称「CONFLICTS 仍按裁定路径 `data/slde090r/conflicts/`」；
- 实测 `data/dsde118/conflicts/` 目录存在（mtime 11-24 09:49），conflicts **现落 `data/dsde118/conflicts/`**（随 L43 EVID 改 dsde118）；
- 复核单 §五.3 预期 CONFLICTS「仍落 `data/slde090r/conflicts/`」与实测不符。
- **定级（本复核独立裁定）**：派单 R-5「不要碰」针对的是**不迁移 CONFLICTS 历史**、避免扰动 slde090r 存量——现 conflicts 落 dsde118 新目录，**未删除/未扰动 slde090r 历史**，实质不违背 R-5 意图；但**与交付件自述文字不符**（交付件写 slde090r、实落 dsde118）。属**文档与实现不一致的登记项**，建议后续统一口径。**不构成 FAIL**。

---

## 8. C-7 生产库 md5 基线自取 ✅

- **旧锚点 `4c316448…`**：已被 SL-DE-094（15:49）写库打破，**未照抄** ✅
- **本复核现取实测**：`certutil -hashfile data/fusiontrader.db MD5` → **`7620ac73c05de56d2b960b88a63bd00b`** = 交付件 17:27 补跑后基线 ✅
- 本复核全程只读，md5 前后一致（**本复核零写库成立**）

**关于交付件声称的 md5_before/after**：交付件 §五表格 `md5_before.txt`/`md5_after.txt` 标 `TBD`，`cleanup_log.txt`/`single_ticket_fail_sim.json` 声称在 `data/dsde118/` 但**实测未生成**（首跑未跑，加固后首次计划任务触发才生成）。**这是交付件「代码已就绪、首跑未跑」状态的如实反映**，非缺陷；但**加固后的实库零误写/清理证据链尚待首跑后补齐**——登记为待观察项（对应 C-5 清理实际行为、C-7 首跑 md5），**不阻断本单代码加固的复核放行**。

---

## 9. C-8 边界与红线 ✅

| 项 | 核查 | 结果 |
|---|---|---|
| `src/gateway_discover.py`（DE-145） | mtime 2026-11-23 12:18 | ✅ 未改 |
| `src/data/realtime/service.py`（DE-148） | mtime 2026-11-23 13:41 | ✅ 未改 |
| `data/slde094/` / l4 表 / registry | 本单仅改 dsde118 调度器 | ✅ |
| `selfcheck_s5` 返回结构 / S1~S4 | 仅调用处修正字段访问，函数体未动 | ✅ |
| 任务计划触发器 | 未动 | ✅ |
| 单测隔离 | FT_TEST_DB=slim | ✅ |

---

## 10. 三档判定依据

| 档位 | 判定 | 理由 |
|---|---|---|
| **PASS** | 五项加固生产代码全部真实在位（本复核代码读核独立确认）；C-1/C-2/C-4/C-5/C-7/C-8 全成立 | 核心验收通过 |
| **CAVEAT** | ①R-2 `test_r2_degrade` 零 assert（假绿）；②R-5 CONFLICTS 落 dsde118 而非交付件自述 slde090r；③首跑证据（md5_before/after、cleanup_log、single_ticket_fail_sim）未生成 | 三项登记，均非 FAIL 级 |
| **FAIL** | — | 无 |

**最终结论：PASS_WITH_CAVEAT**

---

**复核人**：测试/质量（真独立会话）
**台账登记**：本回合追加至 `虚拟团队/05-台账.md` QA 段，回合号 **QA-097**（落盘前 grep QA 段最大 QA-096，任务号 DS-QA-086 与回合号 QA-097 双轨，只增不复用）。

（完）