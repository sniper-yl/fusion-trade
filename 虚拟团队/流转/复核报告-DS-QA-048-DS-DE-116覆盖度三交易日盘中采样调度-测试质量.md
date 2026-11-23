# 复核报告 · DS-QA-048 · 独立复核 DS-DE-116（DA-SYS-05 覆盖度增强 · 三交易日盘中定时采样调度）（测试/质量）

> **产出会话**：测试/质量真独立会话（非 PM/守门人/架构/开发/数据工程自兼、非编排子代理、不代写交付件/脚本）
> **复核单**：`派单-DS-QA-048-独立复核-DS-DE-116覆盖度三交易日盘中采样调度-测试质量.md`（派单-DS-DE-116 mtime 2026-11-20 16:23:38）
> **复核对象**：`交付-DS-DE-116-DA-SYS-05覆盖度增强三交易日盘中定时采样调度-数据工程.md`（mtime 2026-11-20 16:52:34）+ `scripts/dsde116_live_sampler.py` + `config/neodata_connector.json` + `.gitignore` + `data/dsde116/` 全证据 + Windows 计划任务实况
> **取证隔离**：`data/dsqa048/`（`qa_verify.py` + `qa_evidence.json` + `task_state_measured.json`，全程只读，不改交付件/脚本/计划任务/台账/生产库）
> **结论定级**：**PASS_WITH_CAVEAT（调度链路机械交付真实 · V4 论据措辞坐实为事实性错误 · 端点依赖为首要运行时风险）**

---

## 零、R11 三机械校验自证表

| # | 校验项 | 实测证据 | 结果 |
|---|---|---|---|
| 1 | mtime 正序 | 派单-DS-DE-116 16:23:38 < 脚本/配置/证据 16:47~16:52 < 交付 16:52:34 < 计划任务实跑 16:48:07 < 派单-DS-QA-048 19:5x < 本报告 20:1x | ✅ |
| 2 | 首屏署名「测试/质量真独立会话」 | 本报告首屏署名 | ✅ |
| 3 | 证据可复跑 | `data/dsqa048/qa_verify.py` 一键重跑输出 `qa_evidence.json`；计划任务实况由 PowerShell 独立导出 | ✅ |

**独立重跑命令**：
```bash
PY="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
$PY data/dsqa048/qa_verify.py
# 输出 data/dsqa048/qa_evidence.json
```

**本次取证与交付自述的隔离**：V3 采数证据由我在 2026-11-21 20:08 用**自己的独立子进程**（`subprocess` + 剥除 `CODEBUDDY_MCP_CONFIG`）真实调用产出（`trace_id=eff03104d7614618f0567aed1e920d5b`），未引用交付件 `selftest_*.json`；计划任务实况由 PowerShell 工具独立导出 `task_state_measured.json`，未采信交付件 XML 摘要。

---

## 一、常规五项复核

### 项1 · 调度任务真实注册 —— PASS

| 核查项 | 独立实测（PowerShell 独立导出） | 交付件声称 | 判定 |
|---|---|---|---|
| 任务存在 | `found=true` | 已注册 | ✅ |
| State | `Ready` | Ready | ✅ |
| LastTaskResult | `0` | 0 | ✅ |
| NextRunTime | `2026-11-23 09:30:00` | 同 | ✅ |
| MissedRuns | `0` | 未提（无异常） | ✅ |
| 运行账号 | `SYSTEM` / `ServiceAccount` / `RunLevel=Highest` | SYSTEM 最高权限 | ✅ |
| 触发器 | 2 条 Weekly，`days=14`（周一+二+三）、`T09:30` + `T13:00`、均 Enabled | 周一/二/三 09:30+13:00 | ✅ |
| StartWhenAvailable | `True` | True | ✅ |
| ExecutionTimeLimit | `PT6H`（单次 AM 2h / PM 2h，均未超） | 未提 | ✅ 无风险 |
| 执行路径 | 项目解释器全路径 + 脚本绝对路径 + WorkDir 正确 | 同 | ✅ |

**判定**：调度注册真实、参数与交付件逐项一致（`days=14` 为 Weekly 触发器 Monday|Tuesday|Wednesday 的位掩码，2|4|8=14，正确）。

---

### 项2 · 前置改造（`CODEBUDDY_MCP_CONFIG` 会话依赖消除）—— PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 配置文件存在 | `config/neodata_connector.json` 存在 | ✅ |
| 凭证 md5 | `fe0e81b556714f732a04ca1d61e74cba`（与交付件一致） | ✅ |
| 结构完整 | 顶层 `{type, url, headers}`；headers 含 `Authorization` + `X-WorkBuddy-MCP-Context` | ✅ |
| `.gitignore` 保护 | 第 6 行 `config/neodata_connector.json` | ✅ 声明在位 |
| **加载优先级实测**（调真实 `load_cfg()`） | 环境变量注入诱导值 `http://wrong.invalid/mcp` 后，仍返回 `cfg_src=config_file` 且 url = 配置文件值 → **配置文件优先，环境变量不覆盖** | ✅ |
| **两者皆无失败路径** | 重定向 `CONFIG_FILE` 至不存在路径 + 剥环境变量 → `exit code=2`、stderr=`[FATAL] 既无 config/neodata_connector.json 也无 CODEBUDDY_MCP_CONFIG，无法加载 connector 配置`、**无 KeyError** | ✅ 与交付件 V3 描述一致 |

**判定**：会话依赖已消除，三级加载优先级与 FATAL 兜底均按交付件自述真实生效。

**附注（非缺陷）**：本工作区**非 git 仓库**（无 `.git`），故 `.gitignore` 保护目前为**声明性**而非可机检生效性。若未来 `git init`，该行即生效，方向正确、无害。

---

### 项3 · 独立进程实跑 —— PASS（**但证据归属须重排，见 §二**）

#### 3a · V2 独立进程真实采数 —— 我独立复现，PASS

| 核查项 | 独立实测（2026-11-21 20:08，我自己的子进程） |
|---|---|
| 环境变量剥离 | `env_var_stripped=true`（子进程内 `CODEBUDDY_MCP_CONFIG` 不存在） |
| 返回码 | `0` |
| 采回样本数 | **3 条**（600519.SH / 000933.SZ / 603235.SH） |
| `query_time` | `2026-11-21 20:08:17`（秒级打点，三条同批次） |
| `market_status` | `已休市`（周六，如实） |
| `trace_id` | `eff03104d7614618f0567aed1e920d5b`（真实平台返回） |
| 壁钟 | t0 `20:08:18.074` → t1 `20:08:18.271`，往返 197ms |

**结论**：**脱离 WorkBuddy 会话环境、纯配置文件驱动的独立进程，connector 真实可达、真采回 3 条**。这是本单验收硬条件的**唯一有效主证**。

#### 3b · V4 SYSTEM 计划任务实跑 —— 证据强度不足（详见 §二）

| 核查项 | 独立实测 |
|---|---|
| `LastTaskResult=0` / `State=Ready` / `LastRun=11/20/2026 16:48:07` | ✅ 真实（SYSTEM 独立进程确实执行了脚本并 exit 0） |
| V4 日志内容（`sampler_2026-11-20_1648.log`） | 仅两行：`启动 cfg_src=config_file selftest=False` + `NOT_TRADING_DAY: 2026-11-20 不在目标交易日白名单(...)，正确退出、不产样本` |
| 日志是否有采数痕迹（`tick#`/`qt=`/`delta=`/`selftest ok`） | **无**（`v4_log_has_sample_evidence=false`） |
| **代码路径能否证明发过请求** | **不能**。见 §二 拦截实测 |

---

### 项4 · 采样产物口径预埋 —— PASS（附文档描述偏差，见 §三-3）

代码逐项核验（`scripts/dsde116_live_sampler.py`）：

| 要求 | 代码实测 | 判定 |
|---|---|---|
| 每 120s 一轮 × 3 标的 | `INTERVAL=120`、`SYMBOLS` 三只、`sample_once` 单请求批量 3 码 | ✅ |
| 每条含 `source_tag=mcp_neodata` | L106 硬编码 | ✅ |
| `query_time` / `local_recv_wallclock` / `wallclock_delta_s` | L107~L111 齐备，delta 由真实壁钟差算 | ✅ |
| `market_status` / `trace_id` | L113/L114，取自平台返回 | ✅ |
| **caliber 标"平台口径非交易所 tick"**（PM-326） | L115：`"caliber": "平台口径：query_time=数据平台打点，非交易所 tick"` | ✅ 红线随样本写入 |
| selftest `counted=false` 不混池 | L116 `counted=counted`，selftest 传 `False`；实测 3 份 selftest 凭证全部 `counted=false` | ✅ |
| connector 失败记 ERROR 不补数（R1） | L196~197 `except: log_line(f"ERROR tick#...")`，不写样本、不补默认 | ✅ |
| 无 random/simulate | 全文无 `random`/`simulate` 调用；`cost_ms_ref_only` 仅作参考字段不参与壁钟 | ✅ |

---

### 项5 · 零越权 —— PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 生产库 mtime | `2026-11-20 14:17:57`（未变） | ✅ |
| `src/indicators/` 最大 mtime | `2026-11-13 17:11:30`（未改） | ✅ |
| 正式样本池 | `data/dsde116/samples/` 不存在，`formal_samples_produced=0` | ✅ 零样本入池 |
| selftest 是否混池 | 3 份 selftest 凭证全部 `counted=false` | ✅ 不混池 |
| 未写台账 DA-SYS-05 / 未判 gate / 未触 OOS / 未起子代理 / 未写复核报告 | 交付件 §七声明 + 台账未见 DA-SYS-05 改写 | ✅ |

---

## 二、核心关注点裁定：V4 证据强度 —— **坐实为事实性错误，须以 V2 为主证**

### 交付件原文（两处）

> §一：「真实计划任务以 SYSTEM 身份独立跑了一次，**成功连上 connector 采到数据后**按"今天不是目标日"正确退出（连接了、数据拿到了，只是按规则不入库）」
>
> §四 V4 行：「先加载凭证、再判日退出——**若连不上会在凭证/连接段报错，实际走到交易日判定即通路全通过**」

### 独立证伪

**（1）代码路径不含任何网络调用**

```python
url, hdr, src = load_cfg()        # 仅读 config/neodata_connector.json，无网络
log_line(logp, f"启动 cfg_src={src} ...")
if not selftest:
    ok, today = is_trading_day_today()   # 纯日期字符串比对
    if not ok:
        log_line(logp, f"NOT_TRADING_DAY: ...")
        return                            # ← 在此直接 return，**从未调用 neo_call / sample_once**
```

`sample_once()`（唯一发起 connector 请求的函数）位于 `is_trading_day_today()` 判定**之后**。11-20 不在白名单 → 提前 return → **零网络请求**。

**（2）拦截实测（我做的等价复现）**

将 `neo_call` 替换为计数探针后，以 11-20 场景跑 `main()`：

```
neo_call_invocations = 0
main_output: [启动 cfg_src=config_file selftest=False]
             [NOT_TRADING_DAY: 2026-11-21 不在目标交易日白名单(...)，正确退出、不产样本]
```

→ **`neo_call` 调用次数 = 0，确认未发出任何 connector 请求。**

**（3）日志反证**

`sampler_2026-11-20_1648.log` 仅两行，无 `tick#`/`qt=`/`delta=`/`selftest ok`。若真"采到数据"，按代码 L188/L193 必然留下 `qt=` 日志——**日志形态与"采到数"的代码行为直接矛盾**。

### 裁定

| # | 问题 | 裁定 |
|---|---|---|
| ① | 交付件措辞「连上 connector 采到数据后退出」是否证据不足？ | **不是"证据不足"，是"事实错误"**。不是缺日志、不是日志模糊，而是 V4 实际执行的代码分支**在设计上就不含网络调用**。该措辞与代码、与日志双重矛盾。 |
| ② | §四「若连不上会在凭证/连接段报错，实际走到交易日判定即通路全通过」是否成立？ | **不成立**。凭证段只做**文件读取**（`json.loads`），连接段在判定之后。走到交易日判定只能证明"配置文件可读 + 白名单逻辑正确"，**完全不能推出"通路全通过"**。 |
| ③ | 是否须以 V2 为主证？ | **必须**。V2（独立进程 + 剥环境变量 + 真实采回 3 条）是验收硬条件的唯一有效证据。我已在 11-21 20:08 **独立复现**（3 条、`trace_id=eff03104…`）。 |
| ④ | V4 究竟证明了什么（应如何正确表述）？ | V4 证明**三件有价值的事**：a) SYSTEM 身份独立进程能启动脚本（脱离 WorkBuddy 进程树、无需用户登录态）；b) 凭证配置文件在 SYSTEM 上下文可读（`cfg_src=config_file`）；c) 交易日白名单拦截正确生效、零产物污染。**但"connector 连通性"不在这三项之内。** |

### 性质判定：**表述错误，非造假**

- 底层能力**真实存在且已独立证明**（V2 成立，我复现通过）→ 不存在"编造能力"
- 交付件 V5 行还主动披露了 PsExec 未执行、并诚实说明理由 → 整体披露态度诚实
- 该错误属**论据归因错误**（把"能启动+能读配置"误述为"能采数"），非虚构证据

→ 按派单 §四"若坐实为表述错误但不改变内核结论 → PASS_WITH_CAVEAT 附更正建议"处理。

### 更正建议（建议交付方按 R7 追加更正注记，不删原文）

- §一 改为：「真实计划任务以 SYSTEM 身份独立跑了一次，**成功加载配置文件（`cfg_src=config_file`）**、并因 11-20 不在目标交易日白名单而正确退出（**未发起 connector 请求**、零产物）。**connector 连通性由 V2 独立进程 selftest 证明**（剥离会话变量、纯配置文件驱动、真采回 3 条样本、`query_time` 秒级打点）。」
- §四 V4 行「若连不上会在凭证/连接段报错…通路全通过」应删除或改为：「V4 证明 SYSTEM 进程可启动脚本、配置文件在 SYSTEM 上下文可读、白名单拦截生效；**不证明 connector 连通性**。」
- 验收硬条件判定改为：「V2 满足（独立进程真实采数）；V4 为**补充证据**（SYSTEM 通道可运行），非连通性证据。」

---

## 三、复核新增发现（交付件与 PM 粗评均未覆盖）

### 3-1 · 【重要】connector 端点为本地 WorkBuddy MCP 代理，SYSTEM 计划任务存在强依赖

**实测**：
- `config/neodata_connector.json` 的 `url` = `http://127.0.0.1:24675/01fe583d8ba57fea4c4e11f8fe01311e/mcp`
- `netstat`：`127.0.0.1:24675 LISTENING`，PID `10816` = **`WorkBuddy.exe`**
- 即：该 connector **不是公网/交易所直连，而是转发到本机 WorkBuddy 进程内的 MCP 代理**

**风险**：
计划任务以 SYSTEM 在 11-23 09:30 拉起。若届时 **WorkBuddy.exe 未运行**（或该代理端口未监听），`neo_call` 将连接失败 → 代码走 `PROBE_FAIL` → `sys.exit(3)` → **当日零样本，且不会自动重试**（`MultipleInstances` 空=IgnoreNew，单次触发仅一次机会）。

**为何此前未暴露**：V2/V3/V4 全部在 11-20 16:4x~16:5x 执行，当时 WorkBuddy 正在运行、端口在监听；**从未测试"代理不在"的场景**。

**建议**（供 PM/数据工程决策，本复核不代裁）：
1. **11-23 09:30 首日必须人工在场验证**：确认 WorkBuddy 已启动、`netstat` 见 24675 LISTENING、日志出现 `tick#1 qt=... delta=... mkt=交易中`。
2. 增设**开机自启 + 失败告警**：任务失败（`LastTaskResult≠0`）或当日 `samples_*` 文件缺失时主动告警，而非等三日跑完才发现零样本。
3. 长期方向：评估把 connector 改为不经本机代理的直连通道，或在计划任务前置一个"代理存活检查 + 拉起"步骤。

### 3-2 · 交付件 §五/§六 的样本落点与命名描述**与代码不符**，会误导 11-23 人工核对

| 项 | 交付件 §五/§六 | 代码实际（L125） |
|---|---|---|
| 目录 | `data/dsde116/samples/`（子目录） | `data/dsde116/`（**根目录，无 samples/ 子目录**） |
| 文件名 | `sample_<date>_<seg>.jsonl`（按 AM/PM 分段） | `samples_<date>_<symbol>.jsonl`（**按标的分，AM/PM 追加同一文件**） |
| 当日文件数 | 「AM+PM **两文件**」 | **3 个文件**（600519 / 000933 / 603235 各一，AM+PM 混写） |

**影响**：§六「每日盘后核对指引」第 3 步会让人去 `samples/` 目录找 2 个文件，实际应在 `data/dsde116/` 找 3 个文件。**首日核对极易误判为"没采到"**。

**性质**：文档描述错误，非能力缺陷（代码行为本身自洽，模块 docstring L28 写的也是 `samples_<date>_<symbol>.jsonl`，与代码一致——是交付件 §五/§六 这一处写错）。

**建议**：更正 §五/§六，并明确「AM 与 PM 样本追加写入同一标的文件，按 `query_time` 时间戳区分时段」。

### 3-3 · 其他小项（不影响结论）

- `cost_ms_ref_only` 字段命名已含 `ref_only`，明确不参与壁钟判定 → 与 T4「禁 cost_ms 顶替」要求一致，**命名规范良好**，值得保留。
- V5 PsExec 未执行且如实说明理由（未安装 + V4 即真实 SYSTEM）→ 披露诚实，认可。
- selftest 样本 `market_status=已休市/已收盘` 且 `counted=false` → 不会污染覆盖度池，正确。

---

## 四、结论：PASS_WITH_CAVEAT

### 逐项汇总

| # | 复核项 | 判定 | 关键依据 |
|---|---|---|---|
| 1 | 调度任务真实注册 | **PASS** | State=Ready / LastResult=0 / NextRun=11-23 09:30 / SYSTEM+Highest / 触发器 2×Weekly(days=14)=周一~三 09:30+13:00 / StartWhenAvailable=True |
| 2 | 前置改造（会话依赖消除） | **PASS** | 凭证 md5 `fe0e81b5…` 一致；实测配置文件优先于环境变量；两者皆无 → exit 2 + FATAL（非 KeyError） |
| 3 | 独立进程实跑 | **PASS**（V2 主证） | 我独立复现：剥 env + 纯配置文件 → 3 条真实样本、`trace_id=eff03104…`、`query_time` 秒级 |
| 4 | 采样产物口径预埋 | **PASS** | 120s×3 标的 / source_tag / query_time / wallclock / market_status / trace_id / caliber(PM-326) / counted=false / ERROR 不补数 全部在位 |
| 5 | 零越权 | **PASS** | 生产库 mtime 未变 / src 未改 / 零正式样本入池 / selftest 全 counted=false |

### CAVEAT 三条

1. **V4 论据措辞坐实为事实性错误（须以 V2 为主证）**
   交付件「连上 connector 采到数据后退出」经代码路径分析 + 拦截实测（`neo_call` 调用 0 次）+ 日志形态三重证伪。**性质为论据归因错误，非造假**（底层能力经 V2 独立证明真实）。建议按 R7 追加更正注记：V4 仅证明「SYSTEM 进程可启动脚本 + 配置在 SYSTEM 上下文可读 + 白名单拦截生效」，连通性归 V2。

2. **【首要运行时风险】connector 端点为本地 WorkBuddy MCP 代理（127.0.0.1:24675，PID=WorkBuddy.exe）**
   SYSTEM 计划任务在 11-23 09:30 运行时若 WorkBuddy 未运行 → 连接失败 → `exit 3` → 当日零样本且不自动重试。此风险从未被测试过（V2/V3/V4 均在 WorkBuddy 运行时执行）。**建议 11-23 首日人工在场验证 + 增设失败告警 + 评估直连通道**。

3. **交付件 §五/§六 样本落点描述错误，会误导首日人工核对**
   实际落 `data/dsde116/samples_<date>_<symbol>.jsonl`（根目录、3 文件、AM/PM 混写），非 §五/§六 所称 `data/dsde116/samples/sample_<date>_<seg>.jsonl`（子目录、2 文件）。建议更正，否则首日核对可能误判"没采到"。

### 边界（严格按派单 §四）

- **复核放行 ≠ 覆盖度达标 ≠ DA-SYS-05 状态变更 ≠ DS-DE-113/116 结案**
- **7 门槛（T1_live/T3_live/E1~E5）本单零重算、零判定** —— 须等 11-23/24/25 三天真实盘中样本落地后由盘后统计回答
- **DA-SYS-05 维持 DS-DE-107 解锁基线**（单标的上午），**v2 不登记**，**gate1 仍 0/23**，**OOS 未触**
- 本复核只认证「调度链路机械交付真实 + 独立进程可达」，不认证采样质量、不认证覆盖度
- 未改主表状态行、未写库、未起子代理、未改交付件/脚本/计划任务

---

## 五、依据链

- `派单-DS-QA-048-独立复核-DS-DE-116覆盖度三交易日盘中采样调度-测试质量.md`（§二前置核实 / §三常规五项 / §四边界）
- `交付-DS-DE-116-DA-SYS-05覆盖度增强三交易日盘中定时采样调度-数据工程.md`（mtime 16:52:34）
- `派单-DS-DE-116-DA-SYS-05覆盖度增强三交易日盘中定时采样调度-数据工程.md`（mtime 16:23:38）
- `scripts/dsde116_live_sampler.py`（L56~67 `load_cfg` 三级优先级 / L141~204 `main` 分支顺序 —— V4 证伪核心依据）
- `config/neodata_connector.json`（md5 `fe0e81b556714f732a04ca1d61e74cba`，url=127.0.0.1:24675）
- `.gitignore` 第 6 行
- `data/dsde116/selftest_20261120_164702/164709/164719.json`、`logs/sampler_2026-11-20_{1647,1648,selftest}.log`、`task_export_FusionTrader-DSDE116-Sampler.xml`
- Windows 计划任务实况（PowerShell 独立导出 `data/dsqa048/task_state_measured.json`）
- `netstat` 端口归属实测（24675 LISTENING，PID 10816 = WorkBuddy.exe）
- `data/dsqa048/qa_verify.py` + `qa_evidence.json`（本次独立复核取证全链路）
- `01-红线与约束.md` R1/R7/R11；PM-326（平台口径≠交易所 tick）；`系统线任务派单编号规则.md` §五.2

---

*测试/质量独立复核 · 2026-11-21 20:1x · DS-QA-048 · 结论 PASS_WITH_CAVEAT（调度链路机械交付真实 · V4 措辞坐实事实性错误须以 V2 为主证 · 端点依赖为首要运行时风险）· R11 三机械校验过、证据可复跑、常规五项全 PASS*