# 复核报告 · DS-QA-122 · 独立复核 DS-DE-211 续令②（sina 采样器 + L2 接管）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-QA-122 / DS-DE-211 续令② ｜ 对应复核单：复核单-DS-QA-122-独立复核-DS-DE-211-sina采样器与L2接管-测试质量.md（mtime 2026-11-27 21:04）｜ 本报告 mtime：2026-11-27 21:08 (+0800)
```

> **结论：FAIL**（核心口径项全部 PASS；**1 条阻断级功能缺陷**：失败轮会把 `ok=false` 行写进 L2 契约文件，导致总故障被监控判为"正常"）

---

## §零 三必答

**1. 这份交付能直接用吗？——不能，有条件。**
核心口径（`sample_ts` 接收时刻、`query_time` 恒 null、`caliber`、`market_status`、日历 fail-closed、unit 模板、边界）全部实测通过；但 F-1 缺陷会在网络/源站全失败时向 `data/dsde116/samples_*` 写入 3 行 `ok=false` 记录，而 L2 监控只数行数不读 `ok`，**总故障会显示"单轮样本正常 3 行、覆盖率 3/3"**。修掉 F-1 即可用。

**2. 口径有没有偷换？——没有。**
- `sample_ts`：独立 mock 请求耗时 0.25s → 逐票 `lag=0.250s`；真实 selftest `lag=1.502s`；`sample_ts ≠ request_ts`（`data/dsqa122/B_probe.txt` P1；`data/dsde211/selftest_20261127_210640.json`）。
- `query_time`：3/3 全为 `None`；`caliber=sina_local_rtt`；未冒充平台打点。
- `market_status`：`derive_market_status()` 五条规则纯推导，5 组用例实测正确；无硬编码日期（`grep -nE "2026-1[0-2]-[0-9]{2}|2027-"` 仅命中 docstring 第 27 行注释）。
- `trade_date`：取接收日 `received_at`，实测 `trade_date == sample_ts[:10]`。

**3. 有没有越界改动或伪造证据？——无。**
- 越界：`git show --name-only c5ddcee | grep -E "src/data/realtime/service.py|src/parsers/ws_parsers.py|monitor_tasks.py|config/monitor_tasks.yaml|dsde116_live_sampler"` → 无输出（未触碰）。
- 伪造：全程 `attempts` 逐条留痕，`ok=false` 如实标注，失败不伪造 `ok=true`。
- 观察（不扣分）：`c5ddcee` 夹带 `scripts/dsde118_disclosure_scheduler.py` 1 行改动（`git show --stat` 可见）。PM 已在台账 PM-646 自报、并在 DS-QA-124 主动申报，与本单无关。

---

## §一 A 存在性（三机械）

| 项 | 命令 / 证据 | 结果 |
|---|---|---|
| A1 报告 mtime 晚于复核单 | 本报告 21:08 > 复核单 21:04 | ✅ |
| A2 首屏署名 | 本文件首屏「产出会话：测试/质量（独立会话，首次）」 | ✅ |
| A3 结论可复跑 | 全部结论附 `data/dsqa122/*.txt` 命令输出 | ✅ |

## §二 B 代码级

| 项 | 命令 | 实测输出 | 判定 |
|---|---|---|---|
| B1 编译 | `.venv/bin/python -m py_compile scripts/live_sampler_sina.py` | `PY_COMPILE_OK exit=0` | ✅ PASS |
| B2 单测（独立执行，非只读断言） | `.venv/bin/python scripts/dsde211/test_sample_ts_receive_time.py` | `5/5 passed  EXIT=0` | ✅ PASS |
| B3 sample_ts 取值点 | 本会话注入 fetch（耗时 0.25s） | 3 票 `lag=0.250s`、`sample_ts≠request_ts`、`sample_ts≤now` | ✅ PASS |
| B4 query_time / caliber | selftest JSON 逐票核 | `query_time=None`、`caliber=sina_local_rtt`、`source_tag=sina_hq` | ✅ PASS |
| B5 market_status 判据 | `derive_market_status` 5 组用例 + 硬编码 grep | 5/5 正确；硬编码 0 命中 | ✅ PASS |
| B6 host 回退 | 本会话注入两 attempt 全失败 | `attempts` 2 条全留痕、无未捕获异常、`ok=false` 未伪造 | ✅ PASS（但见 F-1） |

## §三 C 边界级

| 项 | 命令 | 结果 |
|---|---|---|
| C1 关键文件未被修改 | `git show --name-only c5ddcee` 过滤 6 路径 | **0 命中** ✅ |
| C2 交付过程未写契约样本 | selftest 前后 `ls data/dsde116/samples_*.jsonl | wc -l` | **0 → 0** ✅ |
| C3 未写库 | 代码仅 `mode=ro`+`PRAGMA query_only=ON` 读 `trade_calendar`（L118-119）；本会话未执行任何写库路径 | ✅ |

## §四 D systemd 接管

| 项 | 判定 | 依据 |
|---|---|---|
| D1 `Type=oneshot` 与"拉完即退" | ✅ | service L8；脚本 `--once`/窗口循环到点自退 |
| D2 09:30/13:00 + `Persistent=false` | ✅（附认知项） | timer L7-9；主机宕机恢复后**不补采**，当日漏采一次，属可接受设计，须在运维认知中明确 |
| D3 与 dsde116 unit 同构 | ✅ | Unit/Service 段落逐项对照；`data/systemd/` 已存在（11-27 18:30）；`.venv/bin/python` 在盘 |
| D4 旧 oneshot entry 仍指旧 timer | ✅（已知遗留） | `config/monitor_tasks.yaml` L40-42 仍为 `fusiontrader-dsde116-sampler`；属 **DS-DEV-023**，按复核单 §二 D4 **不计扣分**，列入遗留 |

## §五 E 口径一致性

| 项 | 判定 | 依据 |
|---|---|---|
| E1 `trade_date` 跟接收日 | ✅ | P1 逐票 `trade_date == sample_ts[:10]`；与现有 de152 文件名契约 `samples_<date>_<code>` 一致 |
| E2 `counted` 语义 | ✅（附提示） | 正常 `true` / selftest `false`；`grep -c counted scripts/monitor_tasks.py` = **0**，当前无消费方，不冲突；未来新增消费方须显式过滤 |

## §六 F 新发现

### F-1【阻断】失败轮 / 部分缺票仍写 L2 契约文件，掩盖监控

复跑证据（`data/dsqa122/B_probe.txt`）：

```
P2 两 attempt 全失败 → build_samples 产出 ok=[False,False,False] → append 写入 3 文件 3 行
P3 3 只只回 2 只 → 行数 3，ok=[True,True,False] → 写 3 文件各 1 行（含缺票行）
```

监控侧（`scripts/monitor_tasks.py` L598-651）：只按文件名/行数统计——`rows = 行数`、`day_files = 文件数`；`grep -c '"ok"' scripts/monitor_tasks.py` = **0**、`counted` = **0**、`market_status` = **0**。
→ 源站全挂时：`l2:dsde116_zero_sample` 判"正常 3 行"、`l2:dsde116_coverage` 判 3/3，**整条采集链故障对监控完全隐形**。
对照旧采样器 `scripts/dsde116_live_sampler.py` L124-145：请求失败抛异常 → **零样本**，故本行为属**回归**。

### F-2【非阻断】采样节拍非 120s
`live_sampler_sina.py` L422：`INTERVAL - (datetime.now().second % INTERVAL)`，秒数取值 0–59 → 实际 sleep **61–120s**（均值≈90s），与"每 120s 一轮"不符，采样密度约为设计的 1.33 倍。

### F-3【非阻断】落盘耐久与死参
- L322-329 只 `flush()` 未 `os.fsync()`，断电可能丢尾行；
- L135 `_fetch_once(host, ...)` 的 `host` 参数未参与请求（URL 由常量 `SINA_URL` 拼），属死参。

### F-4【非阻断】`is_open=0` 分支不可达
DB 实测：`trade_calendar` 4128 行、`is_open` 全为 1（`SELECT is_open,COUNT(*) ...` → `[(1,4128)]`）。节假日无行 → 落入 `missing`，主流程记 `CALENDAR_MISSING` 并 **exit 3**，而非交付件 §二 所述 `NOT_TRADING_DAY exit 0`。行为仍 fail-closed（不产样本），但归类与文档不符，且节假日会被判为"日历异常"。

## §七 返工清单（FAIL 必附）

| # | 级别 | 动作 | 验收标准 |
|---|---|---|---|
| 1 | **阻断** | `data/dsde116/samples_*` 只允许写 `ok=true` 行；`ok=false` 与缺票改写 `data/dsde211/failures_<ts>.jsonl`（或仅日志） | 复跑 P2 全失败 → 契约 **0 行**；P3 缺 1 票 → 契约 **2 文件 2 行**，缺票只出现在 failures；`l2:dsde116_zero_sample` 在总失败时能真报警 |
| 2 | 建议 | 节拍改 `120 - int(time.time()) % 120` 或 monotonic 累加 | 实测连续 tick 间隔 ≈120s |
| 3 | 建议 | 写后 `os.fsync`；`_fetch_once` 的 `host` 要么用于请求要么删除 | 静态核 |
| 4 | 建议 | 日历续期单（DS-DE-213）补 `is_open=0` 行，或交付件写明"不在日历 → exit 3" | 文档/数据一致 |

> 修完后请 PM 重新派复核（QA-123 或复用，由 PM 定；QA 号只增不复用）。

## §八 遗留（不属本单扣分）

1. **旧 oneshot 心跳仍 CRITICAL**（DS-DEV-023 预留）：`monitor_tasks.yaml` L40-42 未改指，新 timer 安装后不会自动清零。
2. **`trade_calendar` 上限 2026-12-31**：2027-01-04 起 exit 3，须在年底前续期（DS-DE-213）。
3. **次日 09:30 真实盘中样本未验**：本次 21:06 真实 selftest `market_status=closed`、`counted=false`，盘中 `counted=true` 待 PM 外部验收，本报告不冒充。
4. **`c5ddcee` 夹带 dsde118 1 行**：PM-646 已自报，QA-124 专项核，本单不重复计分。

## §九 本会话改动与边界

- 新增：本报告、`data/dsqa122/`（`A_git.txt` / `B_probe.txt` / `C0_samples_before.txt` / `D_monitor_ok_usage.txt`）、`data/dsde211/selftest_20261127_210640.json`（脚本自产证据）、台账 QA-112 回合。
- 未改：被复核的 5 个对象、索引主表、生产库、任何 systemd 安装态；未 `git add`、未 sudo、未起子代理、未装包。
- `data/` 证据永不入 git；`/tmp/qa122_probe.py` 为临时探针，可复跑亦可删。

---

*测试/质量 · 2026-11-27 21:08 · DS-QA-122 · 结论 FAIL（阻断项 F-1）*
