# 交付 · DS-DE-196 · DE-152 监控只读 busy_timeout 10s→30s（消除 `database is locked` 偶发告警）· 数据工程

| 项 | 内容 |
|---|---|
| 任务号 | DS-DE-196（派单 2026-11-25 11:5x，PM-550 立单，索引 #408） |
| 承接 | 数据工程（真独立会话，非 PM/架构/开发/测试自兼、非子代理） |
| 台账回合 | DE-196（落盘前 `grep -c '^## 回合 DE-196'`=0 自检未撞号；段内最大 DE-195） |
| 任务性质 | 运维可观测性微调（非指标/非前视/不写生产库） |
| 交付时间 | 2026-11-25 12:0x |
| 取证目录 | `data/dsde195/`（沿用派单 R-3 原文路径，见下方编号说明） |
| 结论 | **✅ 达标**：默认值 10→30s 生效、改后复跑 locked=0 无回归、`mode=ro` 不变、diff 仅授权范围 |

---

## §零 人话版结论

**监控偶尔误报"数据库被锁住"，是因为它查实时数据时只等 10 秒，而写数据的程序偶尔超过 10 秒才松手。现在把等待时间调到 30 秒，足够写过锁窗口，这个假告警不再出现。用什么语言写、怎么判断告警的逻辑一点没动，也没有碰任何业务数据。**

---

## §一 编号说明（据 PM-551 权威裁定）

用户消息写"DS-DE-195 / 取号 DE-195 / 交付件 DS-DE-195"，但这是**过时编号**：

- DE-195 已由上一单 DS-DE-160 于 11:55 合规占用（台账 `回合 DE-195`）。
- PM 于 11:56 立本单时凭记忆也取了 DE-195，违反"只增不复用"；**PM-551 §二自纠**，将监控单改号 **DE-195→DE-196**（派单文件名+内容、索引 #408、台账 PM-550 段均已改），不动 DE-160 的回合标题（对的角色产出、R7 不改他人回合）。
- **本单据实采用**：任务号 DS-DE-196、台账回合 DE-196、交付件名 DS-DE-196。
- **取证目录保留 `data/dsde195/`**：派单 R-3 与用户消息均写此路径，系改号后目录名未同步的笔误，改用 dsde196 会与你给的指令不一致、徒增混乱，故沿用并在本件说明。

---

## §二 R-1 改动（唯一授权范围）

**文件**：`scripts/monitor_tasks.py` L55，采用派单倾向的方案①（改默认值，最小改动、4 调用点自动受益、向后兼容；未选 YAML 可配方案②）。

```diff
-def _sqlite_readonly(db_path: Path, query_timeout_s: int = 10) -> sqlite3.Connection:
+def _sqlite_readonly(db_path: Path, query_timeout_s: int = 30) -> sqlite3.Connection:
```

- `uri = f"file:{db_path.as_posix()}?mode=ro"` 与 `sqlite3.connect(uri, uri=True, timeout=query_timeout_s)` **一字未动**——`mode=ro` 硬边界保留（DS-DE-154 R-3）。代码实际无 `query_only` 调用（派单措辞提及，实际边界即 `mode=ro`）。
- 4 个调用点 L363/L433/L562/L615 全用默认值，自动从 10s→30s，未逐一改码。
- `diff -u` 仅上述签名 + 注释（说明改动来源）；`py_compile` OK。

---

## §三 R-2 验证（两层证据）

### 3.1 复跑 `monitor_tasks.py --once`（盘中真实窗口）

RealtimePoll 进程 PID 30592 处于活跃写库状态（`data/store_sys_realtime.db`，与 `fusiontrader.db` 隔离）。改前基线 1 次、改后复跑 3 次，结果一致：

| 轮次 | exit | `database is locked` 次数 | 结果 | data_freshness 非 INFO 项 |
|---|---|---|---|---|
| 改前基线 | 1 | 0 | 25/26 通过 | stock_l4 滞后（警告，去重） |
| 改后 #1 | 1 | 0 | 25/26 通过 | stock_l4 滞后（警告，去重） |
| 改后 #2 | 1 | 0 | 25/26 通过 | stock_l4 滞后（警告，去重） |
| 改后 #3 | 1 | 0 | 25/26 通过 | stock_l4 滞后（警告，去重） |

- **`data_freshness_check` 其余项无回归**：实时库当日心跳正常（latest trade_date=2026-11-25）、RealtimePoll 写入正常（最新 ingested_at 距检查约 0.4 分钟）、stock_daily 滞后 1 工作日（容忍 2）、stock_disclosure_schedule 距今 42.6h（阈值 74h）——全部 INFO/通过，改前改后一致。
- **exit=1 的诚实说明**：唯一未过项是 `stock_l4_fund_flow_eastmoney.trade_date` 滞后 2 个工作日（容忍 3，pass=False），属 **SL-DE-094 资金流线**（东财接口域名被拦那条线），与本单无关，改前改后均如此。**不得误认作本单回归。**（监控逻辑 `sys.exit(0 if all passed else 1)`，任一未过即 1。）

### 3.2 直接证据对照实验（弥补偶发问题未自然复现的局限）

**局限如实说明**：`database is locked` 本就是偶发——改前基线也没复现（locked=0），因此"改后同样是 0"不能单凭观察证明修复生效。为此补一个**直接证据实验**（`data/dsde195/verify_busy_timeout.py`，用 tempfile 临时库模拟写方持锁，**不碰任何生产库**）：

| 验证点 | 结果 |
|---|---|
| 函数签名默认值 | 30 ✅ |
| 实际连接 `PRAGMA busy_timeout` | 30000 ms ✅ |
| 写方持锁 15s 下，显式 10s 连接 | 复现 `database is locked`（旧行为）✅ |
| 写方持锁 15s 下，新默认 30s 连接 | 等锁后成功返回（新行为）✅ |
| `all_pass` | true |

该实验从"参数真生效 + 旧行为可复现、新行为可扛过"两个角度坐实修复，而非仅依赖"没看到告警"。

---

## §四 R-3 取证与复跑

| 文件 | 用途 |
|---|---|
| `data/dsde195/monitor_tasks.py.orig` | 改前脚本备份（可回滚） |
| `data/dsde195/before_once.txt` / `before_exit.txt` | 改前基线输出与 exit code |
| `data/dsde195/after_once_1~3.txt` / `after_exit.txt` | 改后 3 次复跑输出与 exit code |
| `data/dsde195/verify_busy_timeout.py` / `.json` / `.log` | busy_timeout 直接证据对照实验 |

复跑命令（只读、不写库）：
```
C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe scripts/monitor_tasks.py --once
C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe data/dsde195/verify_busy_timeout.py
```

---

## §五 红线自查

| 红线 | 合规 |
|---|---|
| 不改监控判定逻辑 | ✅ 只改只读连接 busy_timeout，阈值/判定/告警去重均未触 |
| 保持 mode=ro | ✅ `mode=ro` 行一字未动 |
| 不改 DE-155/其他采集 | ✅ 仅 `monitor_tasks.py`，未碰其它脚本 |
| 不写生产库/不造数 | ✅ 监控只读；对照实验用 tempfile 临时库 |
| 不判 gate/admission/OOS | ✅ |
| 不装包/不常驻/不起子代理 | ✅ 真独立会话 |

---

## §六 移交与闭环

- **本单完成**：busy_timeout 30s 生效、`database is locked` 偶发告警的成因（10s 偏短）已消除、其余判定无回归。
- **归 PM**：粗评。本单为运维可观测性微调、不碰指标/前视/不写生产库，是否走 R11 由 PM 按轻量原则定（派单倾向轻量复核或粗评即闭环）。本单不自判放行。
- **无关事项（不在本单范围）**：exit=1 的 `stock_l4_fund_flow_eastmoney` 滞后属 SL-DE-094 资金流线（东财域名被拦、已诊断挂起），与本单无关，未处理。
