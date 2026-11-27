# 交付 · DS-DE-211 · sina 源 live 采样器重写 + L2 接管（续令② 整体重交）

> **交付完成时间戳：2026-11-27 21:05（+0800）**
> 任务对应：DS-DE-211 续令②（索引 #442；不新增编号）　台账回合：**PM-643**
> 性质：返工（整体重交，非新增功能）　线别：**系统线**
> 依据：派单-DS-DE-211-续令2-交付物整体重交与交付即入库-数据工程.md（PM-634）

---

## 【交付】

**任务对应**：DS-DE-211 续令②（#442）。上一轮交付物随 2026-11-26 22:53 工作区迁移（kelvin→super）整体丢失、从未入库（DS-QA-121 FAIL）。本件为**按派单 §一 七项的整体重交**，代码与证据全部重新生成并当场实测。

**线别**：系统线（协调线）

**改了什么**（7 项，路径与 §一 完全一致）：

| # | 对象 | 落点 | 入 git |
|---|---|---|---|
| 1 | sina 源 live 采样器 | `scripts/live_sampler_sina.py`（新建，19.1 KB） | ✅ 待 PM 提交 |
| 2 | `sample_ts` 接收时刻单测 | `scripts/dsde211/test_sample_ts_receive_time.py`（新建，4.9 KB） | ✅ 待 PM 提交 |
| 3 | 采样器 service | `scripts/systemd/fusiontrader-live-sampler-sina.service`（新建） | ✅ 待 PM 提交 |
| 4 | 采样器 timer | `scripts/systemd/fusiontrader-live-sampler-sina.timer`（新建） | ✅ 待 PM 提交 |
| 5 | 本交付件 | `虚拟团队/流转/交付-DS-DE-211-sina源live采样器重写与L2接管-数据工程.md` | ✅ 待 PM 提交 |
| 6 | DE-209 §1.6 R7 更正 | [交付-DS-DE-209-…](file:///home/super/workbuddy/fusion-trade/虚拟团队/流转/交付-DS-DE-209-dsde116处置与de152禁用原因核查-数据工程.md) 原句保留 + 追加两条 R7 注记 | ✅ 待 PM 提交 |
| 7 | 证据目录 | `data/dsde211/`（selftest / mock / unit verify / once 输出） | ❌ `data/` 永不入 git |

**未改**（边界自证）：`src/data/realtime/service.py`、`src/parsers/ws_parsers.py`、rt-poll、`scripts/dsde116_live_sampler.py`（仅保留 R7 下线注记）、`monitor_tasks.py`、`config/monitor_tasks.yaml`、生产库、任何 unit 系统安装状态。未 sudo、未启停 unit、未装包、未 `git add`/`commit`。

---

## 一、设计选型（派单 §二 R-1 允许的两种落点，选前者）

- **落点**：`scripts/live_sampler_sina.py`（单文件，非 `scripts/dsde211/live_sampler_sina.py`），与旧采样器同级，方便 unit 与人工调用路径稳定。
- **复用方式**：只读复用 `config/proxy_pool.yaml` 的 `hq.sinajs.cn` 域配置（headers / trust_env / min_interval_ms），经 `src.proxy.config_loader.load_pool` 读取；**不 import `service.py`**（避免采样器与生产实时链生命周期耦合）。
- **解析**：最小复制新浪字段拆分（`src/parsers/ws_parsers.py` 的 `SinaQuoteParser` 只留 date、丢 time，无法推导 `market_status`）。文件头已注明「来源与同步责任」：字段布局变更时两处须同步，另单处理。
- **host 容错**：① 按域配置（pool）→ ② 直连（direct，`trust_env=False`）两档，每次尝试写入 `attempts` 数组，绝无未捕获异常。

---

## 二、字段口径（诚实口径，逐字段可核）

| 字段 | 值 / 口径 | 说明 |
|---|---|---|
| `source_tag` | `sina_hq` | 真实新浪行情源 |
| `code` | `600519` / `000933` / `603235` | 统一 6 位（与 de152 `expected_stocks=3` 计文件数一致） |
| `trade_date` | `sample_ts` 的日期部分 | 跟随**接收日**，非请求日 |
| `sample_ts` | **本地接收时刻**（`fetch` 返回后 `datetime.now()`） | 续令① R-1 修正口径，毫秒精度 |
| `request_ts` | 请求开始时刻 | **仅诊断**，不冒充 `sample_ts` |
| `host` | `hq.sinajs.cn` | 实际命中的域 |
| `ok` | 布尔 | 解析成功且拿到该 code |
| `rtt_ms` | 本地往返毫秒（perf_counter） | 客户端 RTT，非服务端延迟 |
| `cost_ms` | 本地解析耗时毫秒 | — |
| `caliber` | `sina_local_rtt` | **明确不是平台 query_time** |
| `market_status` | `trading` / `closed` / `unknown` | 仅由「行情自带时间戳 + 本地时钟窗口 + 价格非 0」推导，规则见代码 `derive_market_status()` 五条；无法可靠推导一律 `unknown`，**不硬编码、不猜** |
| `quote_ts` | 新浪自带行情时间（`fields[30] fields[31]`） | 供核对，不改写 |
| `query_time` | **恒为 `null`** | 新浪无平台打点字段，禁止冒充 |
| `counted` | 正常采集 `true`；`--selftest` `false` | — |

另附诊断键：`attempts`（host 回退留痕）、`name/price/open/high/low/prev_close/volume/amount`（真实行情数值，人工核对用，不参与口径判定）。

**交易日判定**：动态读 `data/fusiontrader.db` → `trade_calendar`，三态——`is_open=1` 采集 / `is_open=0` 记 `NOT_TRADING_DAY` 并 exit 0 不产样本 / 当日不在日历覆盖内记 `CALENDAR_EXPIRED` exit 3（fail-closed）。代码内**零硬编码交易日白名单**（`grep` 命中 0，见 §四 第 6 条）。

---

## 三、怎么验收（复制即可复跑）

```bash
cd /home/super/workbuddy/fusion-trade

# 1) 单测（mock，0.3s 请求耗时 → 断言 sample_ts - request_ts ≥ 0.2s、字段卫生、容错留痕、market_status 不猜）
.venv/bin/python scripts/dsde211/test_sample_ts_receive_time.py         # 期望 5/5 passed, EXIT=0

# 2) 真实 selftest（3 只票各真请求，counted=false，不写 samples_*）
.venv/bin/python scripts/live_sampler_sina.py --selftest                # 期望 ok=3/3, EXIT=0
cat data/dsde211/selftest_<ts>.json | head -40

# 3) 盘后 --once（期望 OUT_OF_WINDOW, EXIT=0）
.venv/bin/python scripts/live_sampler_sina.py --once                    # 期望 EXIT=0

# 4) 两个 unit 语法校验
systemd-analyze verify scripts/systemd/fusiontrader-live-sampler-sina.service \
                        scripts/systemd/fusiontrader-live-sampler-sina.timer   # 期望 EXIT=0

# 5) 契约样本未被 selftest 污染（期望 0）
ls data/dsde116/samples_*.jsonl 2>/dev/null | wc -l

# 6) 无硬编码交易日白名单（期望 0）
grep -rn "TRADING_DAYS_TARGET" scripts/live_sampler_sina.py scripts/dsde211/ | wc -l
```

**本次实测结果（2026-11-27 21:00–21:01，真实跑出，原始输出见 `data/dsde211/`）**：

| 项 | 实测 | 证据文件 |
|---|---|---|
| 单测 | **5/5 PASS，EXIT=0** | `02_mock_unit.txt` |
| 真实 selftest | **ok=3/3**，`counted=false`，`market_status=closed`，`query_time=null`，`caliber=sina_local_rtt` | `selftest_20261127_210025.json` |
| `--once` 盘后 | `OUT_OF_WINDOW: 21:00`，**EXIT=0** | `03_once_out_of_window.txt` |
| unit verify | **EXIT=0**（无输出即通过） | `01_unit_verify.txt` |
| 契约样本数 | **0**（selftest 未写 `data/dsde116/`） | 实测 |
| 硬编码白名单 grep | **0 命中** | 实测 |
| sample_ts 实证 | `request_ts=21:00:23.944` → `sample_ts=21:00:25.558`（Δ=1.614s，含 DNS/首连） | selftest 证据 |

---

## 四、数据口径声明（R1 / R5）

- 本轮**未写生产库**（全程只读，`mode=ro` 读 `trade_calendar`），未造任一数值；样本仅 `--selftest` 落 `data/dsde211/` 证据文件，正常模式才追加 `data/dsde116/samples_*.jsonl`（本次盘后未产）。
- 无填充/复权逻辑引入，不触碰 `adj_factor`/`level_tag`，无第三套口径。
- `market_status` 全部来自行情自带时间戳推导：本次 21:00 盘后取到 `quote_ts=2026-11-27 15:34:59` → 判 `closed`，与事实一致。

## 五、指标来源声明（R4）

本轮不涉及指标计算，未改 `indicators/` 任何代码，实时/盘后共用口径未变。

## 六、未成交/未执行记录

- 无回测、无信号、无交易产出，故无未成交记录。
- **应执行未执行**：无。旧 `dsde116_live_sampler.py` 按既定边界保留不删（仅 R7 注记），退役动作在首跑通过后由 PM 定。
- 未安装/未启停 unit（按 §五 禁止事项，交用户执行）。

---

## 七、遗留与风险

1. **交易日历上限**：`trade_calendar` 覆盖至 **2026-12-31**。2027-01-04 起采样器按 fail-closed 记 `CALENDAR_EXPIRED` 并 exit 3，**不产样本**。须在 2026-12-31 前续期（PM-640 已立 DS-DE-213 处理，不并入本单）。
2. **旧 oneshot 心跳仍 CRITICAL**：`systemd_unit_heartbeat` 盯旧 `fusiontrader-dsde116-sampler.timer`，新 timer 接管样本后此条**不会自动清零**，须另立监控配置单改指 `fusiontrader-live-sampler-sina.timer`（DS-DEV-023 仅预留）。**不得声称「安装新 timer 后所有 dsde116 告警自动清零」**。
3. **`l2:dsde116_stale`**：新采样器每个交易日 09:30 触发并写当日样本后自然消除；首跑前仍会 CRITICAL。
4. **首次真实盘中样本未取**：本件完成于盘后（21:0x），3/3 为真实请求但 `market_status=closed`、`counted=false`。**盘中 `counted=true` 样本待次日 09:30 首跑**，由 PM 亲验。
5. **RTT 观察值**：本次 selftest `rtt_ms=1080`（含首次 DNS/连接建立），高于 DE-206 的 230–241ms；常驻按 120s 间隔复用时连接复用度低，属正常范围，若连续超阈再另单排查。
6. **`proxy_pool.yaml` 读取失败时**：用内置默认域配置（Referer/UA、`trust_env=false`），并在日志留 `WARN`，不静默降级。

---

## 八、用户安装命令（sudo 由用户执行，数据工程不代跑）

```bash
# 1) 停用旧 dsde116 采样 timer（已判 A=下线，服务文件保留）
sudo systemctl disable --now fusiontrader-dsde116-sampler.timer

# 2) 安装新 unit
cd /home/super/workbuddy/fusion-trade
sudo cp scripts/systemd/fusiontrader-live-sampler-sina.service \
        scripts/systemd/fusiontrader-live-sampler-sina.timer /etc/systemd/system/
sudo systemctl daemon-reload

# 3) 启用并立即装载（下次 09:30 / 13:00 自动触发）
sudo systemctl enable --now fusiontrader-live-sampler-sina.timer

# 4) 核验
systemctl list-timers | grep live-sampler-sina
```

安装后次日 09:30 由 PM 亲验：`data/dsde116/samples_2026-11-28_*.jsonl` 存在 3 只 + de152 `--once` 的 `l2:dsde116_stale` 清零。

---

## 九、R7 留痕（DE-209 §1.6，原文未删）

已在 [交付-DS-DE-209-…](file:///home/super/workbuddy/fusion-trade/虚拟团队/流转/交付-DS-DE-209-dsde116处置与de152禁用原因核查-数据工程.md) §1.6 原句「下线后监控不再告警」之后追加两条（本件 mtime 晚于派单）：

1. **R7 更正（PM-621，重交补回）**：「下线后监控不再告警」仅对进程检查成立；`l2:dsde116_stale` 每交易日 09:31 后仍 CRITICAL，需 DE-211 新采样器接管后方消除。
2. **R7 更正（PM-626，重交补回）**：`systemd_unit_heartbeat` 仍以旧 timer 为 oneshot 判据，disable 后 `LastTrigger/NextElapse` 为空、PM 实测已 CRITICAL；新采样器接管后不会自动清零，须另立监控配置单。

---

## 十、交付即入库（派单 §二）

- 本件与第 1–4、6 项已落盘，**尚未 `git add`**（角色边界：数据工程不自行提交）。
- **已在此通知 PM**：请于当日逐个点名 `git add` 后 commit，message 标注「DS-DE-211 未复核·待 R11」。
- 若 PM 在 **交付后 4 小时内（即 2026-11-28 01:05 前）**未提交，本会话保留 §二 第 4 项兜底授权（`[自保提交·未复核]`），届时执行并告知 PM。

——数据工程 · 2026-11-27 21:05 · DS-DE-211 续令②

---

# 续令③ 更正注记（DS-QA-122 FAIL 返工）

> **交付完成时间戳：2026-11-27 21:18（+0800）**
> 派单：`派单-DS-DE-211-续令3-L2契约失败样本隔离与节拍修正-数据工程.md`（PM-647）
> 依据：`复核报告-DS-QA-122-…-测试质量.md` §六 F-1~F-4、§七返工清单；`粗评-DS-DE-211-QA-122-PM.md`
> 台账回合：**PM-650**　单号：DS-DE-211 续令③（索引 #442，不新增）
> **本注记只追加，上文原文（含 21:05 交付内容）一字未删。**

## 一、改了什么（4 项，对应派单 §二）

| 项 | 修复内容 | 代码位置 |
|---|---|---|
| **R-1【阻断】契约只写成功样本** | 新增 `split_samples()`；`append_samples()` 只接受 `ok=true` 行（收到非成功行直接 `ValueError`），全失败时**返回空、零文件**；失败/缺票改由 `append_failures()` 写 `data/dsde211/failures_<ts>.jsonl`（含 `code`/`trade_date`/`sample_ts`/`reason`/`attempts`） | `live_sampler_sina.py` `split_samples` / `append_samples` / `append_failures` |
| **R-2 节拍修正** | 删除 `INTERVAL - now().second % INTERVAL`（实为 61–120s）；改为 `wait_next_tick()`：按 `monotonic` 的「上一 tick 到期时刻 + INTERVAL」累加，间隔恒 120s，不受本轮耗时影响；日志新增 `interval=` 实测值 | `wait_next_tick()` + main 循环 |
| **R-3 耐久 + 死参** | 契约与 failures 写入均 `flush()` 后 `os.fsync()`；`_fetch_once(host, …)` 的 `host` 改为真正参与 URL 拼接（`http://{host}/list=…`），删除常量 `SINA_URL` | `_fetch_once()` / `append_samples()` / `append_failures()` |
| **R-4 文档说明（不改代码）** | `trade_calendar` 表内只存开市日（实测 4,128 行 `is_open` 全为 1），**「is_open=0」分支实际不可达**；当天不在日历 → `trading_calendar_state()` 返回 `missing/beyond` → 主流程记 `CALENDAR_*` 并 **exit 3**（fail-closed，不产样本），而非 `NOT_TRADING_DAY exit 0`。**未为让该分支可达而插入 `is_open=0` 行**（与 DS-DE-213 §四 冲突） | 文档说明 |

## 二、怎么验收（复制即可复跑）

```bash
cd /home/super/workbuddy/fusion-trade
.venv/bin/python -m py_compile scripts/live_sampler_sina.py scripts/dsde211/test_l2_contract.py
.venv/bin/python scripts/dsde211/test_l2_contract.py          # 期望 8/8 passed, EXIT=0
.venv/bin/python scripts/dsde211/test_sample_ts_receive_time.py  # 期望 5/5 passed（原断言未回退）
.venv/bin/python scripts/live_sampler_sina.py --selftest       # 期望 ok=3/3、EXIT=0、契约不增
.venv/bin/python scripts/live_sampler_sina.py --once           # 盘后期望 OUT_OF_WINDOW、EXIT=0
```

**本轮实测结果**（原始输出全部落 `data/dsde211/`）：

| 验收点（派单 §四） | 实测 | 证据 |
|---|---|---|
| 两档 host 全失败 → 契约零新增 | 契约 **0 文件**；`failures` **3 条**（字段齐、attempts 2 条） | `04_l2_contract_tests.txt`、`07_monitor_linkage.txt` A |
| 3 只只回 2 只 | 契约 **2 文件各 1 行**；缺票 603235 **无文件**、进 failures（`reason=no_price_in_response`） | 同上 C |
| 监控联动 | 全失败 → `[critical] l2:dsde116_zero_sample`；缺 1 票 → `[warning] l2:dsde116_coverage 2/3`；**对照**旧语义（3 行 ok=false）→ `[info] 正常 3 行 + 3/3` 立即复现 F-1 盲区 | `07_monitor_linkage.txt` A/B/C |
| 节拍 | 注入时钟、每轮耗时 2.3s：连续 4 tick 间隔 **120.000/120.000/120.000/120.000s**（旧实现 61–120s） | `06_pacing_sim.txt` |
| fsync / 死参 | `os.fsync` 调用计数 ≥1（单测断言）；`host` 已参与 URL | `04_l2_contract_tests.txt`、`09_caliber_unchanged.txt` |
| 原 5 条单测 | **5/5 passed** | `05_original_tests.txt` |
| 五项口径未改 | `git diff` 中对五字段**无任何删除/改写行**，仅新增 failures 记录里原样复制字段名 | `09_caliber_unchanged.txt` |
| 真实链路 | `--selftest` ok=3/3、契约样本 0→0；`--once` OUT_OF_WINDOW exit=0 | `08_real_selftest_and_once.txt` |

## 三、口径与边界声明（本续令）

- **五项口径（`sample_ts`/`query_time`/`caliber`/`market_status`/`trade_date`）零改动**：`git diff` 无删除行；`query_time` 仍恒 `null`、`caliber=sina_local_rtt`、`sample_ts` 仍取接收时刻。
- **未改监控侧**：`scripts/monitor_tasks.py` 与 `config/monitor_tasks.yaml` 零改动；监控"只数行数/文件数"的既有语义保持不变——本单是通过"不写失败行"让该语义重新有效。
- **未删既有样本**：`data/dsde116/` 全程 0 个 `samples_*.jsonl`（前 0 / 后 0），未删未改任何文件。
- **未写生产库**：`trade_calendar` 仅 `mode=ro` 只读；无任何 INSERT/UPDATE。
- 未 sudo、未装/启停 unit、未装包、未起子代理、**未 `git add`**。
- 新增文件：`scripts/dsde211/test_l2_contract.py`（8 断言）、`data/dsde211/04~09_*` 证据。

## 四、遗留

1. 旧 oneshot 心跳仍 CRITICAL（DS-DEV-023，R11 通过后派）。
2. `trade_calendar` 上限 2026-12-31（DS-DE-213 在办；本单未越界处理 `is_open=0`）。
3. 次日 09:30 盘中 `counted=true` 真实样本仍待验收，须在 R11 通过后进行（F-1 已修，具备意义）。
4. `failures_*.jsonl` 目前无消费方（仅留痕）；如需纳入监控，另立单（不改 `monitor_tasks.py`）。

——数据工程 · 2026-11-27 21:18 · DS-DE-211 续令③
