# 交付 · DS-DE-216 · 盘后数据手动 --once 入库 + sync_tdx_to_ubuntu.ps1 默认值修正

> **交付完成时间戳：2026-11-28 00:35（+0800）**
> 任务对应：DS-DE-216（索引 #448）　台账回合：**DE-200**（派单 PM-667）
> 线别：**系统线**　优先级：P0　承接：数据工程

---

## 【交付】

**任务对应**：DS-DE-216「盘后数据手动 --once 入库 + ps1 默认值改 super」。

**结论先行：2026-11-27 日线已入库，`rows_inserted=5219`，`stock_daily MAX(trade_date)` 由 2026-11-26 推进至 **2026-11-27**，R-4 检测滞后 **0 交易日（info）**。ps1 默认值未改——该文件在 Windows 本机，不在 Ubuntu 仓库/文件系统中，需用户侧执行（见 §五）。**

### 一、入库验收三项（派单 §三-A）

| 验收项 | 实测 | 判定 |
|---|---|---|
| **rows_inserted** | **5219 行**（1 个交易日 2026-11-27，5219 票；`source=post_close`、`vendor=tdx_local` 计数同为 5219） | ✅ >0，非占位 |
| **db_latest** | `MAX(trade_date)` = **2026-11-27**，与本地 TDX 抽样最新日（2026-11-27）**完全一致**，差异 0 个交易日 | ✅ 一致 |
| **R-4 检测** | `daily: 本地=2026-11-27 / 库内=2026-11-27 / 预期=2026-11-27 / lag=0 / severity=info` | ✅ 无滞后 |

补充事实：

- 代码集 5578 票，其中 **359 票本地无 `.day`**（`no_data_count=359`，如 sh.600001/600002 等非在市代码），按 R1 如实登记于 `no_data_codes_20261128_001415.json`，**未填 0/NULL 占位**。
- 六步写库指纹差异：`changed=['stock_daily']`、`unexpected=[]`、`pass=true` —— **除 `stock_daily` 外无任何表被改动**。
- 行数：14,269,668 → 14,274,887（+5,219），与副本验证阶段预测的 +5219 完全一致。

### 二、执行路径说明（重要：跨日导致 `--once` 走 no_op）

会话实际执行时刻为 **2026-11-28 00:14（周六，非交易日）**，而派单写于 2026-11-27 23:3x 的交易日盘后。因此：

1. 先按要求跑 `.venv/bin/python scripts/dsde155/dsde155_main.py --once` → **按设计 no-op**（`today=2026-11-28` 不在交易日历），落 `no_op_20261128_001410.json`。**这同时就是 §三-B R1 的真实反例证据**。
2. 改用同一入口的 `--daily` 子命令完成**入库目标本身**（`--daily` 与 `--once` 内的 R-1 调用同一个 `daily_update.run_daily_incremental`，参数一致），落 `daily_result_*` 之外的完整六步证据（fp_before/fp_after/fp_diff/fingerprint_after/no_data_codes）。
3. `--once` 才会产出的 R-4 检测与边界 mtime，用 `data/dsde216/r4_detect.py` 按 `cmd_once` **完全相同的调用路径**只读复现（不写库、不做 R-3 维度刷新），产出 `detect_result_20261128_001806.json`、`boundary_mtime_20261128_001806.json`、`detect_20261128_001806.json`。

> 未强行伪造「11-27 当天跑 --once」的假象；实际路径与产出如上，PM 可复跑核对。

---

## 二、§三-B 反例门槛（3 条，构造 + 输出）

| # | 反例 | 构造方式 | 实测输出 | 判定 |
|---|---|---|---|---|
| **R1** | `--once` 在非交易日跑 | 真实环境即非交易日（2026-11-28 周六），直接跑 `.venv/bin/python scripts/dsde155/dsde155_main.py --once` | `今天=2026-11-28 · 交易日=False` → `[R-5] 非交易日…no-op，未写库`，落 `no_op_20261128_001410.json`；**库内 11-27 行数在此时为 0**（入库前） | ✅ PASS（不写库） |
| **R2** | 交易日但本地产物无新数据 | 入库完成后立即复跑 `--daily`（此时库内已 11-27、本地仍 11-27） | `status=skipped, reason=no_new_data, db_latest=2026-11-27, local_latest=2026-11-27`；**未生成 backup/replica、未写一行** | ✅ PASS（不伪造行） |
| **R3** | 写库失败 | 两种注入，见下 | 见下 | ⚠️ **部分不达标（发现缺陷 F-1）** |

### R3 实测（两条路径，必须分开看）

**R3-a 真实「DB 不可写」**（沙箱拷贝 + `chmod 444`）：

```
[2/6] 副本验证...
[结果] 写库失败（预期）: OperationalError: attempt to write a readonly database
[后置] 沙箱库 {'rows': 14269668, 'max': '2026-11-26', 'rows_1127': 0}
[后置] md5 before == after（same=True）
[判定] 写库失败=是；主库零残留=True → PASS
```

→ **前置校验有效，fail-closed**：库不可写时在副本验证阶段即停，主库零变更、零残留。

**R3-d 主库写入阶段「半提交后失败」**（沙箱拷贝 + 写入原语注入：先提交前 13 行，再抛 `OSError: disk I/O error`）：

```
[3/6] 主库写入...
  [注入] 主库写入：先提交前 13 行，再抛 disk I/O error
[结果] 写库失败（预期）: OSError: disk I/O error (injected at main write, after partial commit)
[后置] 沙箱库 {'rows': 14269681, 'max': '2026-11-27', 'rows_1127': 13}
[后置] 残留 2026-11-27 行 = 13
[判定] R3-d FAIL（存在半完成态，且无自动回滚）
```

→ **发现缺陷 F-1（如实上报，未自行修复）**：`daily_update.run_daily_incremental` 的第 3 步主库写入**没有 try/except 回滚**。若写入过程中已部分提交后失败，库内会残留半批数据；脚本只留下 `backup_<ts>.db`，**需人工恢复**，六步流程本身不会自动回滚到 backup。

**影响面评估**：实际生产中 `upsert_daily_ohlcv` 是单连接、末尾一次 `commit()`，SQLite 单事务遇 I/O 错误通常整体回滚，**真实场景残留概率低**；但这不是代码保证，而是依赖 SQLite 事务语义。按派单 §五「不改业务代码」，本单**不修改** `scripts/dsde155/`，建议 PM 另立单补「第 3 步失败自动从 backup 恢复 + 留痕」。
证据：`data/dsde216/r3_output.txt`、`r3_result.json`、`r3d_output.txt`、`r3d_result.json`。

### 未覆盖场景清单

| # | 场景 | 说明 |
|---|---|---|
| U1 | 真实磁盘满 / I/O 硬件错误 | 未构造；用注入替代 |
| U2 | 主库写入被外部进程长时间锁住（database is locked 超时） | 未构造 |
| U3 | 抓取阶段部分票异常（`no_data` 与异常混合） | 本次 359 票为「无 .day」，非抓取异常；异常分支未单独构造 |
| U4 | 交易日当天 16:30 timer 自动跑（含 R-2/R-3） | 本单只跑 `--daily` + 只读复现 R-4，未验证 R-3 维度刷新写库 |
| U5 | `--once` 在 11-27 当天真实执行的完整链路 | 跨日无法回放（系统时间已到 11-28），已用同路径分步覆盖 |
| U6 | 同步中途文件（.day 写入未完成）被读取 | 未构造 |

---

## 三、证据清单（`data/dsde216/`，不入 git）

| 文件 | 内容 |
|---|---|
| `daily_run_20261128.log` | 正式入库全量日志（六步 + 写后核验） |
| `daily_rerun_20261128.log` | R2 复跑（no_new_data） |
| `r4_detect.py` / `r4_detect_output.txt` | R-4 只读检测复现脚本与输出 |
| `r3_writefail_test.py` / `r3_output.txt` / `r3_result.json` | R3-a 真实只读失败 |
| `r3d_main_write_fail.py` / `r3d_output.txt` / `r3d_result.json` | R3-d 半提交失败（F-1 证据） |

`data/dsde155/` 同步产出（本机证据，不入 git）：`fp_before_20261128_001415.json`、`fp_after_20261128_001415.json`、`fp_diff_20261128_001415.json`、`fingerprint_after_20261128_001415.json`、`no_data_codes_20261128_001415.json`、`replica_20261128_001415.db`、`backup_20261128_001415.db`、`detect_result_20261128_001806.json`、`boundary_mtime_20261128_001806.json`、`no_op_20261128_001410.json`。

---

## 四、必须上报的事故（取证过程中的自伤，已修复）

**事实**：R3-b 测试版用**硬链接**（`os.link`）把生产备份 `data/dsde155/backup_20261128_001415.db` 链入 /tmp 沙箱。SQLite 的 WAL 检查点把沙箱内提交的 26 行写回了**共享 inode**，导致该备份文件被污染（行数 14269668→14269694，MAX 2026-11-26→2026-11-27）。

**影响与修复**：

- **生产库未被污染**：`data/fusiontrader.db` 独立文件，全程只经正式六步写入；复核为 `14,274,887 行 / MAX=2026-11-27 / 11-27 行 5219（全 post_close+tdx_local）` ✅。
- 备份文件已修复：删除注入的 26 行 + `wal_checkpoint(TRUNCATE)` → 恢复为 `14,269,668 行 / MAX=2026-11-26 / 11-27 行 0`，与「入库前状态」语义一致；但**物理字节 md5 已由 `3fd144cd…` 变为 `242a2529…`**（原始 md5 记录在 `daily_run.log`）。
- 教训已落实：R3-c/R3-d 改为真实拷贝沙箱 + 结束 `rmtree`；`/tmp/dsde216_r3*` 已清理。

> 若 PM 需要「入库前原始备份」的字节级证据，可从 `data/dsde155/replica_20261128_001415.db` 或该备份的逻辑状态（14,269,668/2026-11-26）核对；R7 层面本次已如实登记，不掩盖。

---

## 五、ps1 默认值（未完成，需用户在 Windows 侧执行）

**事实**：全机检索无 `sync_tdx_to_ubuntu.ps1`（`/home/super` 下 0 命中），仓库中仅文档引用。该文件在 **Windows 本机**，Ubuntu 侧无法读写，按派单 §六「用户在 Windows 侧确认」处理。

**待用户在 Windows 执行**（在 ps1 所在目录）：

```powershell
# 1) 定位两个默认值所在行
Select-String -Path .\sync_tdx_to_ubuntu.ps1 -Pattern 'kelvin'

# 2) 备份后替换全部 kelvin → super（仅该文件内）
Copy-Item .\sync_tdx_to_ubuntu.ps1 .\sync_tdx_to_ubuntu.ps1.bak
(Get-Content .\sync_tdx_to_ubuntu.ps1 -Raw) -replace 'kelvin', 'super' |
  Set-Content .\sync_tdx_to_ubuntu.ps1 -Encoding UTF8

# 3) 复核：应无 kelvin 残留
Select-String -Path .\sync_tdx_to_ubuntu.ps1 -Pattern 'kelvin'
```

**注意**：若脚本中存在 `C:\Users\kelvin\...` 路径以外的 kelvin 出现，也一并改为 super（派单只要求两个默认值，但同文件内残留路径会同样失败）；改完请回复 PM 确认实际改动行数与内容。

---

## 六、边界自证（派单 §五/§七）

- ❌ 未改业务代码：`scripts/dsde155/` 全部文件**只运行未修改**（mtime 记录在 `boundary_mtime_20261128_001806.json`）。
- ❌ 未装包、未常驻、未起服务、未动任何 timer/unit（未 sudo）。
- ✅ 写库范围：仅 `stock_daily`（`fp_diff.changed=['stock_daily']`、`unexpected=[]`）；未碰 `min_bar` / `realtime_*` / registry。
- ❌ 未造数：359 无数据票如实登记，未填占位；R2 复跑 0 行。
- ❌ 未 `git add`、未提交（交 PM 入库）。
- 未改监控阈值、未动 RealtimePoll/DSDE116/DSDE118/DSDE119。

## 七、数据口径声明（R1）/ 指标来源声明（R4）

- 入库数据全部来自本地 TDX `.day` 原始文件，`vendor=tdx_local`、`source=post_close`、`filled=0`、`adj_factor=NULL`（COALESCE 保留既有值），**未插值、未填充、未推算**。
- 本单不涉及指标计算，未改 `indicators/`。

## 八、未成交/未执行记录

- **应执行未执行**：ps1 默认值修改（文件在 Windows 本机，无访问权限，见 §五）；`--once` 的 R-3 维度刷新未在本次执行（因跨日 no_op，改用只读检测路径，未写 `trade_calendar` 等维度表）。
- 无回测/信号，无未成交记录。

## 九、遗留与风险

1. **F-1（建议另立单）**：六步第 3 步无失败自动回滚，仅留 backup 供人工恢复。
2. **ps1 未改**：需用户 Windows 侧执行并回报。
3. **备份文件字节 md5 变更**：见 §四，逻辑状态正确，已在 R7 登记。
4. 2026-11-28 起 `stock_daily` 已到 11-27；下一个交易日 11-30（周一）需由 timer 正常跑（本轮未动 timer）。

---

## 十、怎么验收（复制即可复跑）

```bash
cd /home/super/workbuddy/fusion-trade

# 1) 库内现状：期望 14274887 / MAX=2026-11-27 / 11-27 行 5219
.venv/bin/python -c "
import sqlite3;c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True)
print(c.execute('SELECT COUNT(*),MAX(trade_date) FROM stock_daily').fetchone())
print(c.execute(\"SELECT COUNT(*) FROM stock_daily WHERE trade_date='2026-11-27' AND source='post_close' AND vendor='tdx_local'\").fetchone())"

# 2) 指纹差异：期望 changed=['stock_daily'], unexpected=[], pass=true
cat data/dsde155/fp_diff_20261128_001415.json

# 3) R2 复跑（无新数据）：期望 skipped / no_new_data
.venv/bin/python scripts/dsde155/dsde155_main.py --daily | tail -6

# 4) R3 证据
cat data/dsde216/r3_result.json data/dsde216/r3d_result.json
```

---

## 附：派单门槛自核

| 门槛 | 结论 |
|---|---|
| §三-A rows_inserted | ✅ 5219 |
| §三-A db_latest | ✅ 2026-11-27，与本地一致 |
| §三-A R-4 判据 | ✅ lag=0 info，无滞后 |
| §三-A ps1 默认值 | ❌ **未完成**（Windows 本机，需用户执行） |
| §三-A 边界 | ✅ 仅写 stock_daily，未装包/常驻/动 timer |
| §三-B R1 | ✅ PASS（真实非交易日 no_op，未写库） |
| §三-B R2 | ✅ PASS（0 行，no_new_data） |
| §三-B R3 | ⚠️ 早期失败 PASS（fail-closed）；半提交场景 **FAIL → F-1 缺陷上报** |

——数据工程 · 2026-11-28 00:35 · DS-DE-216
