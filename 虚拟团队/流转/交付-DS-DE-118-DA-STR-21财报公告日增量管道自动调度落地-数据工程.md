# 交付 · DS-DE-118 · DA-STR-21 财报公告日增量管道自动调度落地（数据工程 · 系统线）

> **单号**：DS-DE-118（PM-342 §四第 2 步）· **台账**：DE-142 · **交付时点**：2026-11-21 20:2x
> **承接**：数据工程（真独立会话）· **基线**：`scripts/slde105_scheduler_hardened.py` V3（SL-QA-044 PASS）
> **性质**：实施落地单——把 AR-051 裁定调度口径工程化 + 实际挂载 Windows 任务计划程序 + 自验

---

## 一、结论速览

| 项 | 状态 | 关键证据 |
|---|---|---|
| §4.1 五项前置自检 | ✅ 全 GREEN | `data/dsde118/precheck.json` |
| C-1 CNINFO 覆盖+conflicts | ✅ 达标 | 单测 6/6 PASS `test_c1_result.json` |
| C-2 前视红线引用改标 L29 | ✅ 达标 | 脚本 docstring + 本交付件标 L29 |
| C-3 全标的+东财兜底 | ✅ 达标 | 东财 5222 只打底 + CNINFO 逐只覆盖 |
| 独立进程实跑（脱离会话） | ✅ 成功 | `run_20261121_202116.json` S1~S4 全过 |
| 调度挂载 | ✅ Ready | `FusionTrader-DSDE118-DisclosureScheduler` NextRun=11-23 16:00 |
| 零越权 | ✅ | 不改索引主表/registry/admission/gate/OOS/他人回合 |

---

## 二、开工前置自检（§4.1，写 `data/dsde118/precheck.json`）

1. **口径一致性 GREEN**：确认按 C-1「CNINFO 覆盖 + conflicts 留痕」实现（do_upsert 真覆盖口径保持，不按裁定正文「不覆盖」实现）。
2. **零越权基线 GREEN**：生产库 `mode=ro` 打开、写探测 blocked、mtime `2026-11-20 14:17:57` 未变、`src/` 最新 `11-18 22:56` 未改。

   > **【勘误注记·DS-QA-051 S-6】（R7 追加·原文不动）**：上条「mtime `2026-11-20 14:17:57` 未变」仅在 **precheck 时点（2026-11-21 20:14:51）** 成立；本单 20:21 获授权写库后生产库 mtime 即已刷新，「未变」非持久事实。另注：备份库 `mtime=20:21:14` 系 `shutil.copy2` 继承源库 mtime 的表象，真实备份时点应看 **ctime=20:44:02**。本注记仅更正 mtime 因果链表述，不影响「precheck 时点零越权」的结论。
   >
   > **【勘误注记·DS-QA-054 C-4】（R7 追加·本注记更正上一条 S-6 注记中的备份库时点数字，原文一字不动）**：上一条 S-6 注记所写「备份库 `mtime=20:21:14` … 真实备份时点应看 `ctime=20:44:02`」**系 DE-117 备份库的时点数字误植到 DE-118 语境**。经 QA-054 独立实测（`data/dsqa054/qa_evidence.json` 四字段）：
   > - **被更正来源**：S-6 注记中的「备份库 mtime=20:21:14 / ctime=20:44:02」。
   > - **正确事实**：本单（DE-118）自身备份库 `data/dsde118/backup_dsde118_20261121_201949.db` 真实 **mtime=2026-11-20 14:17:57 / ctime=2026-11-21 20:19:49**；而 `20:21:14 / 20:44:02` 实为 **DE-117 备份库** `data/dsde117/backup_20261121_204402.db` 的 mtime/ctime（`C4_DE118_backup_mtime/ctime` 与 `C4_DE117_backup_mtime/ctime`）。
   > - **依据**：QA-054 C-4 独立实测四字段（qa_evidence.json）。
   > - **不影响结论**：仅时点数字归属更正（把误植的 DE-117 时点归还 DE-117、DE-118 备份时点以文件名 ts=20:19:49 为准），S-6 注记核心更正方向（「生产库 mtime 未变」仅 precheck 时点成立）仍成立、DE-118 交付其余内容不变、零越权结论不变。
   > - 四字段逐字对照：`C4_DE118_backup_mtime=2026-11-20 14:17:57`、`C4_DE118_backup_ctime=2026-11-21 20:19:49`、`C4_DE117_backup_mtime=2026-11-21 20:21:14`、`C4_DE117_backup_ctime=2026-11-21 20:44:02`。
3. **标的清单 GREEN（带 mitigation）**：主表在册 **5222 只 / 241314 行**。CNINFO `hisAnnouncement` 单次响应固定 30 条、无全市场一次拉取能力 → 采用「东财 `stock_yysj_em` 全市场打底 + CNINFO 逐只当期窗口覆盖」控制请求数（全量 5222 只约 31min，2h 限额内）。
4. **依赖可达 GREEN**：CNINFO 直连 HTTP 200、akshare 1.18.97 import OK、`proxies=None` 不依赖 `CODEBUDDY_MCP_CONFIG`。
5. **调度回退 GREEN（带 note）**：现有 FusionTrader 任务仅 DE065/DSDE116/DSDE119，无 DSDE118 重复，可 `Unregister` 回退。交易日校验采「周末硬跳过 + trade_calendar 缺行告警不误跳」（实测 2026-11-21 周五在 `trade_calendar` 整行缺失，已在 precheck 记录，不误判为非交易日漏跑）。

   > **【勘误注记·DS-QA-051 S-2】（R7 追加·原文不动）**：上条「2026-11-21 周五」表述有误——**2026-11-21 实为周六**。本次实跑系手动 `--force` 绕过周末闸门触发，**不能充当「交易日自动跑」证据**；真正的 11-23（周一）16:00 交易日自动跑待触发（见派单块 D）。本注记仅更正日期事实，不影响 §二.5「trade_calendar 缺行告警不误跳」机制本身的有效性。

→ **五项全 GREEN**，进入实现。

---

## 三、三关注点落实（PM-404 C-1/C-2/C-3）

### C-1 CNINFO 一手优先覆盖 + conflicts 留痕
- `do_upsert` 保持 V3 真覆盖口径：`old_actual != actual` → **UPDATE 以新记录（CNINFO 一手）为准** + `append conflicts(date_mismatch)`，**不**按裁定正文「不覆盖」实现（否则两源不一致时数据不更新，比 V3 已验 UPDATE 行为倒退）。
- **单测** `scripts/dsde118_test_c1.py`：构造同主键 `(sz.000001, 20260930)` 主表 actual=`2026-10-31`(东财) vs 新记录 `2026-08-15`(CNINFO)，断言 6 项全 PASS：
  updated=1 / actual→`2026-08-15` / source_tag→cninfo / change_count→2 / conflicts 含该记录（old=10-31,new=08-15,source=cninfo,reason=date_mismatch）/ 仅目标表无其他表写入。留证 `data/dsde118/test_c1_result.json`。

### C-2 前视红线引用统一改标 L29
- 裁定 Q1 依据表把「禁固化时点/前视红线」标为 L16~22；PM 复核 L16~22 是 R1「不得造数」，前视偏差硬约束实质在 **L29**。本单脚本 docstring 与本交付件引用统一改标 `01-红线与约束.md` **L29**，不推翻裁定（R11）。

### C-3 全标的循环 + 东财兜底实接
- ① **全标的循环**：东财 `stock_yysj_em(symbol=沪深A股, date=20260930)` 一次返回全市场 **5222 只**打底，天然覆盖主表全部在册标的（不再单标的 600519）。
- ② **东财兜底实接**：`fetch_eastmoney_all()` 实接（V3 仅定义未调用 → 本单实调）。
- ③ **CNINFO 命中即停**：`fetch_cninfo_active(code6)` 按当期活跃窗口逐只抓取，命中即返回、该主键以 CNINFO 覆盖东财（`build_records` 中 CNINFO 优先）。
- ④ **多窗口去重**：沿用 V3 `_PERIOD_WINDOWS` + `title_to_period`，不退回硬编码 Q2。
- **来源优先级硬编码**：CNINFO > eastmoney，build_records 固定 CNINFO 覆盖东财对应主键，不动态倒置。

---

## 四、调度挂载 + 独立进程实跑

### 交易日校验（盘后防节假日误跑）
`is_trading_day()`：周末 `weekday≥5` 硬跳过 + 查 `trade_calendar`（`is_open=0` 跳过；**缺行仅告警不误跳**，防日历数据缺口导致漏跑）。

### 独立进程实跑（脱离 WorkBuddy 会话）
`python scripts/dsde118_disclosure_scheduler.py --limit 5 --force`：
- 东财 5222 行全市场打底 → CNINFO 逐只覆盖命中 9 条（请求 5 只）→ 合并主键 5228 → 主库 UPSERT 更新 1 条
- **S1~S4 全过**：四列非空率 100% / UPSERT 计数一致 / 指纹变化表**仅目标表** / forward_actual=0·null_source_tag=0·null_as_of=0·neg_cc=0
- 留痕：`data/slde090r/run_20261121_202116.json`、备份 `data/dsde118/backup_dsde118_*.db`、指纹 `fp_before/after/diff_*.json`
- 全量生产跑（不带 `--limit`）5222 只 CNINFO 逐只约 31min，2h 执行限额内

### 注册（PM-342 §四第 4 步授权）
- `scripts/dsde118_schedule_config.py` 生成配置 + 实际 `Register-ScheduledTask` 执行
- 任务名 `FusionTrader-DSDE118-DisclosureScheduler`：周一/三/五 16:00 盘后（DaysOfWeek=42）、脚本内交易日校验、IgnoreNew、2h 限额、StartWhenAvailable
- **State=Ready，NextRunTime=2026-11-23（周一）16:00**；任务 XML 导出 `data/dsde118/task_export_*.xml`
- 回退：`Unregister-ScheduledTask -TaskName 'FusionTrader-DSDE118-DisclosureScheduler' -Confirm:$false`

---

## 五、裁定 §四 10 条硬条款对齐

| # | 硬条款 | 落实 |
|---|---|---|
| 1 | as_of 运行时动态、零硬编码/外部传入 | `now_as_of()` 秒级，主流程无 as_of 参数 |
| 2 | actual/announce ≤ as_of[:10] 违反拒写+告警 | S4 forward_actual=0 |
| 3 | as_of 秒级不降级日级 | `now_as_of()` 返回 `%Y-%m-%d %H:%M:%S` |
| 4 | 写库白名单仅目标表 | `assert TARGET_TABLE` + `assert_target_table()` |
| 5 | 来源优先级 CNINFO>交易所>东财 硬编码 | build_records 固定 CNINFO 覆盖东财 |
| 6 | 两源不一致→conflicts+run log，不越界写库 | do_upsert + conflicts 留痕（单测证） |
| 7 | S1~S4 全过 | 实跑 run log all_selfcheck_pass=true |
| 8 | 不触 OOS | 不读不写验证层表、窗口不含未来报告期 |
| 9 | 告警留痕完整 | run_*/error_*.json（含 stack_trace） |
| 10 | 历史回补不在范围 | 仅增量 UPSERT，无回补 |

---

## 六、零越权边界声明

- 未改 `00-任务闭环索引.md` 主表状态行、未写任何 `复核报告-*.md`（R11）、未起子代理、未改 `data_source_registry`、未升 admission、未判 gate1（仍 0/23）、不触 OOS、未改他人回合。
- 未改 `data/slde090r/` 既有证据（R7，仅新增本单 run log）；目标表 `stock_disclosure_schedule` 写入经 AR-051/派单授权，其余业务表零改动。
- **本单完成 ≠ 注册启用完成**：须经 PM 粗评 + 测试/质量 R11 独立复核「自动跑一次与人工跑一致」放行后，方为 PM-342 §四第 4 步闭环。

---

## 七、交付物清单

| 类别 | 路径 |
|---|---|
| 调度脚本 | `scripts/dsde118_disclosure_scheduler.py` |
| 注册配置脚本 | `scripts/dsde118_schedule_config.py` |
| C-1 单测 | `scripts/dsde118_test_c1.py` |
| 台账追加脚本 | `scripts/dsde118_ledger_append_de142.py` |
| 前置自检 | `data/dsde118/precheck.json` |
| C-1 单测留证 | `data/dsde118/test_c1_result.json` |
| 备份/副本/指纹 | `data/dsde118/backup_*.db`、`replica_*.db`、`fp_*.json` |
| 注册配置/PS/XML | `data/dsde118/schedule_config_*.json`、`register_task_*.ps1`、`task_export_*.xml` |
| run log | `data/slde090r/run_20261121_202116.json` |
| 台账 | `05-台账.md` DE-142 |

---

*数据工程独立交付 · 2026-11-21 · DS-DE-118 · DE-142 · 待 PM 粗评 + R11 复核*
