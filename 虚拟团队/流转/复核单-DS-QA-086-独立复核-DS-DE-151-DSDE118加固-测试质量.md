# 复核单 · DS-QA-086 · 独立复核 DS-DE-151（DSDE118 调度器加固：R-0 print bug + R-1 重试 + R-2 降级 + R-3 断点续跑 + R-4 清理 + R-5 日志归位）· 测试/质量

- **派单**：PM-516（项目经理，2026-11-24 09:5x）
- **承接**：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）
- **单号**：DS-QA-086（QA 段前最大 085→086、全库前缀查重=0、`pre_dispatch_check.sh DS-QA-086` 管道 EXIT=0）
- **复核对象**：交付件 `虚拟团队/流转/交付-DS-DE-151-dsde118调度器cninfo重试降级断点续跑副本清理日志归位-数据工程.md`（mtime 21:2x，台账 DE-181）+ `scripts/dsde118_disclosure_scheduler.py`（加固后）+ `tests/test_dsde118_hardening.py`（5 用例）+ `data/dsde118/`（run log、fp_diff、backup/replica、md5_before/after、cleanup_log、single_ticket_fail_sim.json）
- **派单依据**：派单-DS-DE-151（PM-510）、17:27 补跑 print bug、16:00 计划任务 504 失败
- **复核性质**：**全量 R11**（涉及生产调度器代码修复 + 新增单测，必走 R11）

---

## 一、复核核心目标（必答项）

### C-1（核心）R-0 print bug 修复到位
- **现状**：`selfcheck_s5` 返回 `{"S5":{...,"failed_count":...}, "pass":..., "failed_codes":...}`，顶层无 `failed_count`。
- **修复点**：
  - 第 563 行（原 563）：`print(f"... failed={s5['S5']['failed_count']}")` ✅
  - 第 717 行（run_log 构造）：`"S5_failed_count": s5["S5"]["failed_count"]` ✅
  - 所有 `print(f"... s5[...] ...")` 加防御性 `.get()` ✅
- **验收**：单测 `test_r0_print_bug_fix` 过；`selfcheck_s5` 返回结构 `{"S5":{...,"failed_count":...}, "pass":..., "failed_codes":...}`，顶层无 `failed_count`。

### C-2（核心）R-1 cninfo 有限重试（3 次 × 指数退避）
- **代码**：`_build_session_with_retry()` → `urllib3.util.retry.Retry(total=3, backoff_factor=1, backoff_jitter=0.5, status_forcelist=[502,503,504], allowed_methods=[HEAD,GET,OPTIONS,POST])`
- **应用**：`fetch_cninfo_window` / `fetch_cninfo_active` 使用带重试 Session
- **仅对 502/503/504 + Timeout/ConnectionError 重试**，耗尽抛 `RetriesExhausted(code6, last_status, reason)`
- **验收**：单测 `test_r1_retry` 过；Session 重试策略配置正确。

### C-3（核心）R-2 单票失败降级（不得整单崩）
- `build_records` 循环内 `try/except RetriesExhausted / Exception` → `write_error_log` + `cninfo_fail_codes.append` + `continue`
- 主流程结束后汇总 `cninfo_fail_codes` 进 `run_log`
- 失败票不抛出中断、error log 必有记录
- **验收**：单测 `test_r2_degrade` 过；`RetriesExhausted` 异常已定义，降级逻辑在 `build_records` 中。

### C-4（核心）R-3 断点续跑（run_id 幂等）
- `_progress_file(run_id)` / `_load_progress(run_id)` / `_save_progress(run_id, completed_codes)`
- `main()` 入口加载进度、过滤 universe；成功后写入 `progress_{run_id}.json`；`--force` 存在时自动跳过已完成票
- **验收**：单测 `test_r3_progress` 过；进度文件读写正确。

### C-5（核心）R-4 副本清理（磁盘告急）
- `_cleanup_old_replicas(keep_latest=2)`：成功写入主库后自动清理本次 `backup_dsde118_*.db` / `replica_dsde118_*.db`；失败保留；按 mtime 排序保留最近 2 场失败残留，其余删除并写 `cleanup_log.txt`（含文件名、释放字节数）
- **防御性断言**：只删 `backup_dsde118_*.db` / `replica_dsde118_*.db` 两模式
- **验收**：单测 `test_r4_cleanup` 过；只保留最近 2 组，清理日志正确。

### C-6（核心）R-5 日志路径归位（治理口径）
- `WORK = ROOT / "data" / "dsde118"`（原 `slde090r`）
- run/error log 落 `data/dsde118/`，不再污染 `data/slde090r/`
- CONFLICTS 仍按裁定路径 `data/slde090r/conflicts/`
- **验收**：`WORK` 常量已改；跑一次后 run log 落在 `data/dsde118/`，`data/slde090r/` 未新增非本单文件。

### C-7（核心）生产库 md5 基线自取（旧锚点已失效）
- 旧锚点 `4c316448…` 已被策略线 SL-DE-094（15:49:48）写库打破，**禁止照抄当判据**
- 本单基线 = 17:27 补跑后 `7620ac73c05de56d2b960b88a63bd00b`
- **零误写库判据**：单测跑在 `FT_TEST_DB`；加固后首跑用 `--limit 0` 或命中幂等跳过写入时 md5 不变；如真写了数据，**md5 变更是预期**，取证以 fp_diff "仅目标表变化、unexpected=[]" 为准。

### C-8 边界与红线
- 不改 `stock_disclosure_schedule` 表结构 / 东财取数 / 交易日判定 / 任务触发器
- 不碰 `data/slde094/` / `stock_l4_fund_flow_eastmoney` / `data_source_registry` / `gateway_discover.py`
- 不改 `selfcheck_s5` 返回结构 / S1~S4 自检逻辑
- CONFLICTS 仍落 `data/slde090r/conflicts/`（未迁移，按派单 R-5 "不要碰" 执行）

---

## 二、可复跑命令

```bash
# 1. 单测 5 项独立跑（预期 5 passed）
FT_TEST_DB=data/fusiontrader_slim.db "C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe" -m pytest tests/test_dsde118_hardening.py -v

# 2. 加固后首跑（用 --limit 0 验证 md5 不变、run log 落 data/dsde118/）
FT_TEST_DB=data/fusiontrader_slim.db "C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe" -u scripts/dsde118_disclosure_scheduler.py --limit 0

# 3. 生产库 md5（应=7620ac73…）
md5sum data/fusiontrader.db

# 4. 代码读核（六项加固全在）
grep -n "S5\['failed_count'\]" scripts/dsde118_disclosure_scheduler.py   # 应为 S5['failed_count']
grep -n "_build_session_with_retry\|Retry" scripts/dsde118_disclosure_scheduler.py
grep -n "cninfo_fail_codes\|RetriesExhausted" scripts/dsde118_disclosure_scheduler.py
grep -n "_progress_file\|_load_progress\|_save_progress" scripts/dsde118_disclosure_scheduler.py
grep -n "_cleanup_old_replicas\|cleanup_log" scripts/dsde118_disclosure_scheduler.py
grep -n "WORK =" scripts/dsde118_disclosure_scheduler.py   # 应为 data/dsde118

# 5. 边界未碰
stat -c "%y %n" src/gateway_discover.py src/data/realtime/service.py
```

---

## 三、边界声明

- 本复核全程只读（SQL `mode=ro` + `query_only=1`；不跑实跑写库）。
- 未改代码/单测/证据/交付件/既有报告原文（R7）；未造数（R1）。
- 未判 gate(0/23)、未判 admission、未触 OOS、未升 admission、未改 registry、未重判资产、未起子代理、未改索引主表、未改他人回合。
- **本复核不构成守门人 admitted 裁定**；复核放行/退回 ≠ 守门人资产裁定。

---

## 四、交付物

- 复核报告：`虚拟团队/流转/复核报告-DS-QA-086-独立复核-DS-DE-151-DSDE118加固-测试质量.md`（首屏「产出会话：测试/质量」+ 三档总评 PASS / PASS_WITH_CAVEAT / FAIL）
- 取证：`data/dsqa086/`（pytest 输出、代码读核 grep、首跑 run log、fp_diff、md5_before/after、cleanup_log、边界 mtime、md5 复算）
- 台账回合：QA 段自取号（落盘前 grep 实际最大，撞号报 PM）

---

## 五、CAVEAT 提示（交付件 §八 已登记，复核需覆盖）

1. **R-3 进度文件与 run_log 一致性**：异常中断后重跑 progress 与 run_log 是否一致，留待本复核验证。
2. **R-4 清理断言只删自家两模式**：建议加防御性断言 `assert f.name.startswith(('backup_dsde118_','replica_dsde118_'))`。
3. **R-5 CONFLICTS 仍落 data/slde090r/conflicts/**：未迁移，按派单 R-5 "不要碰" 执行，非缺陷。

---

*派单时间：2026-11-24 09:5x，PM-516*