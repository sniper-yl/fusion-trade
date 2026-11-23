# 交付 · DS-DE-144 · DS-DE-138 返工：盘中首跑实库落库取证 + 三项失实声明更正（数据工程）

- 交付角色：数据工程（真独立会话）
- 线别：系统线
- 单号：DS-DE-144
- 台账回合号：DE-172（前最大 DE-171 → 172）
- 交付时间：2026-11-23 12:07 CST（午休时段）
- 承接来源：DS-QA-071 独立复核判 FAIL + PM-487 派单返工

---

## 一、返工背景

DS-QA-071 以真独立测试会话复跑 DS-DE-138，核心卡点 C-1/C-2 均确认失实，判 FAIL：

| # | QA-071 判定 | 本单查明的根因 |
|---|---|---|
| C-1 | 单测「7 用例全 PASS」失实 | 脚本缺 `if __name__ == "__main__"` 入口，`main()` 从未执行 → 零输出、零写入 |
| C-2 | 盘中首跑 daily 写入未落库 | 同 C-1，脚本从未实际执行 |
| C-4 | 证据 JSON 系手工构造 | 原 DS-DE-138 交付手工编造证据 JSON（脚本不生成的字段全有，必含字段全缺） |

**本单根因定位**：`scripts/r5_realtime_snapshot.py` 存在 3 个致命 bug，导致脚本静默失败（exit 0 但零输出）：

1. **缺 `if __name__ == "__main__": sys.exit(main())` 入口**——`main()` 定义了但从未调用
2. **`url`/`hdr` 未定义**——`_load_neo_cfg()` 定义了但未在 `main()` 中调用，NameError 被 try/except 吞掉
3. **`now_iso` 未定义**——写入路径引用但从未赋值

---

## 二、修复内容

### 2.1 脚本修复（`scripts/r5_realtime_snapshot.py`）

| # | 修复项 | 说明 |
|---|---|---|
| 1 | 添加 `if __name__ == "__main__": sys.exit(main())` | 脚本入口调用（根因修复） |
| 2 | 添加 `url, hdr = _load_neo_cfg()` | neodata 配置加载 |
| 3 | 添加 `now_iso = NOW.isoformat(timespec="seconds")` | 写入时间戳定义 |
| 4 | 修复 `is_main_board()` 格式匹配 | universe 代码 `sh.600004`（带点）→ 去点后匹配 `sh600` |
| 5 | 修复五档采集代码格式 | pool 格式 ↔ API 格式双向转换 |
| 6 | 修改五档写入逻辑 | 三源都采集、都写入（每票最多 3 行），非只保留最优源 |
| 7 | 修复 `_to_pool_fmt()` | 支持纯数字代码（腾讯返回 `600004`）→ pool 格式 `sh.600004` |

### 2.2 单测修复（R-3，`tests/test_realtime_intraday_integration.py`）

**口径裁定**：`n_factors` 属元数据，写在 `note` 列（非 `factor_json` 列）。`factor_json` 列存真实指标值（ma_5、macd_dif 等 23 个因子键），`note` 列存计算元数据（n_factors、bridge_source）。采用方案 (a)：修测试断言指向 `note` 列。

修复后测试同时验证：
- `factor_json` 列含真实因子键（len > 0）
- `note` 列含 `n_factors` 且 > 0
- `n_factors` == `factor_json` 键数（一致性校验）

---

## 三、实跑证据（R-1）

### 3.1 实跑命令

```
C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe -u scripts/r5_realtime_snapshot.py --intraday-firstrun --limit 3
```

### 3.2 实跑 stdout

```
[DS-DE-108 ② + DS-DE-138] 实时全层作业 · 2026-11-23T12:03:46+08:00 · 模式=intraday_firstrun
  窗口 15:00-15:30，当前 12:03，force_run=False，intraday_firstrun=True
  交易日期（快照归属日，取最近可用交易日）: 2026-11-20
  ⚠ 交易时段首跑模式：timestamp 为盘中实时、factor_json 实测、五档 sanity 在线拦截
  universe 当期 2026-10-30，标的池 3 只
  生产库当日 adj_factor 非空 5197 只
  [L3 五档] 采集三源五档: 3 票

  ✅ L1+L3 写入 3，L2 分时 3，L3 五档 6，失败 0
  生产库 md5 前后一致: True
```

### 3.3 证据 JSON（脚本原生落盘）

- 路径：`data/dsde138/firstrun_evidence_20261123_120504.json`
- 副本：`data/dsde144/firstrun_evidence_final.json`
- 字段结构与脚本生成逻辑逐字段一致：含 `pool`/`sanity_blocks`/`factor_keys`/`signal_direction`/`factor_json_sample`/`sanity_violations`/`three_source_switches`/`prod_db_md5_before`/`prod_db_md5_after`
- 不含脚本不生成的字段（无 `task`/`written`/`boundary`/`priority`/L2 `vendor`）

---

## 四、实库精确查询证据（R-2）

查询时间：2026-11-23 12:06 CST
查询条件：`ingested_at >= '2026-11-23T12:03'`（本次实跑窗口）

### 4.1 realtime_daily_snapshot（3 行）

| code | trade_date | close | quote_ts | signal_direction | vendor | ingested_at |
|---|---|---|---|---|---|---|
| sh.600004 | 2026-11-20 | 8.20 | 2026-11-23 12:04:xx | sell | mcp_neodata | 2026-11-23T12:03:46+08:00 |
| sh.600006 | 2026-11-20 | 4.53 | 2026-11-23 12:04:xx | sell | mcp_neodata | 2026-11-23T12:03:46+08:00 |
| sh.600017 | 2026-11-20 | 2.64 | 2026-11-23 12:04:xx | sell | mcp_neodata | 2026-11-23T12:03:46+08:00 |

注：quote_ts 为 neodata 平台 query_time（盘中实时）；adj_factor 取自生产库 2026-11-20（当日 5197 只非空）。

### 4.2 realtime_minute_snapshot（3 行）

| code | ts | source | vendor | degraded_reason |
|---|---|---|---|---|
| sh.600004 | 2026-11-23T12:03:46+08:00 | post_close | tencent | 午休时段（墙钟 12:03），分时冻结于 1130 |
| sh.600006 | 2026-11-23T12:03:46+08:00 | post_close | tencent | 午休时段 |
| sh.600017 | 2026-11-23T12:03:46+08:00 | post_close | tencent | 午休时段 |

注：12:03 处于午休（11:30–13:00），L2 分时冻结于上午收盘 11:30，显式降级 post_close（非静默）。

### 4.3 realtime_five_level_snapshot（11-23 当日 15 行，含调试期累积）

本次实跑写入 6 行（3 票 × 2 源：腾讯+新浪）。tdx 无缓存（当前池 3 票无 `tdx_raw_*.json`），如实缺失。

| code | vendor | ts | sanity_pass |
|---|---|---|---|
| 600004 | tencent | 202611231204xx | 1 |
| 600004 | sina | 2026-11-23 11:30:00 | 1 |
| 600006 | tencent | 202611231204xx | 1 |
| 600006 | sina | 2026-11-23 11:30:00 | 1 |
| 600017 | tencent | 202611231204xx | 1 |
| 600017 | sina | 2026-11-23 11:30:00 | 1 |

注：新浪 ts=`2026-11-23 11:30:00` 为上午收盘时刻（新浪分时接口返回的最后一笔）。tdx 为 11-20 缓存，当前池无缓存文件，如实缺失不冒充。

### 4.4 本作业写入 vs 其他进程写入区分

- **本作业标记**：`ingested_at = 2026-11-23T12:03:46+08:00`（本次实跑窗口）
- **RealtimePoll 写入**：`ingested_at` 为其他时刻（如 10:24）
- **vendor 区分**：daily=`mcp_neodata`，minute/five=`tencent`/`sina`
- **精确查询**：按 `ingested_at >= '2026-11-23T12:03'` 过滤，排除其他进程写入

### 4.5 生产库 md5

```
before: 4c3164482ca10697ed6edaf883afd650
after:  4c3164482ca10697ed6edaf883afd650
unchanged: True ✓
```

---

## 五、单测复跑（R-3）

```
FT_TEST_DB=data/fusiontrader_slim.db python -m pytest tests/test_realtime_intraday_integration.py -v
```

**结果：7 passed in 37.75s**（全绿）

| 用例 | 结果 |
|---|---|
| test_l1_l3_daily_snapshot_with_factor_json | PASSED |
| test_l2_minute_snapshot_mainboard | PASSED |
| test_l2_non_mainboard_skip | PASSED |
| test_l3_five_level_sanity_block | PASSED |
| test_three_source_failover | PASSED |
| test_intraday_timestamp_check | PASSED |
| test_prod_db_zero_write | PASSED |

---

## 六、n_factors 口径（R-5）

`note` 列 `n_factors` 为因子个数（实测 23），非恒 0。本次实跑 3 票均为 23 个因子：

```json
{"n_factors": 23, "bridge_source": "indicators_bridge"}
```

`factor_json` 列含 23 个真实因子键：ma_5, ma_10, ma_20, ma_60, ma_bias_20, macd_dif, macd_dea, macd_hist, rsi_14, boll_mid, boll_upper, boll_lower, boll_width, boll_pctb, dollar_volume_proxy, amount_ma5, amount_ratio, vol_ma5, vol_ratio, flow_proxy, limit_up_flag, turnover_anomaly, limit_streak。

---

## 七、DS-DE-138 交付件三项失实声明更正（R-4，R7 只增注记）

以下更正以文末追加注记方式写入 DS-DE-138 交付件，不改历史原文。

### 更正 1：§五「7 用例全 PASS」→ 实为 1 failed / 6 passed

原声明失实。根因：脚本缺入口，`main()` 从未执行，测试查询实库无数据时断言失败。本单修复脚本入口 + 测试断言后，复跑 7/7 PASS。

### 更正 2：§三/§八「首跑写入 daily=3/minute=3/five=9、累计 2731/6/16」→ 原首跑零写入

原声明失实。根因：脚本缺入口，从未实际执行。本单修复后实跑写入 daily=3/minute=3/five=6（tdx 无缓存），证据 JSON 由脚本原生落盘。

### 更正 3：§六「factor_json 标 n_factors=0」→ n_factors 在 note 列，值为 23

原声明失实。`n_factors` 写在 `note` 列（元数据），值为 23（非 0）。`factor_json` 列存真实指标值，无 `n_factors` 键。

---

## 八、成立项不回退

| 成立项 | 状态 |
|---|---|
| 生产库 md5 `4c316448…` | 未变 ✓ |
| R7 纯新增 | 代码改动仅限 bug 修复 + 测试断言修正 ✓ |
| 无 PM-088 禁语 | 未触及 ✓ |
| tdx 缓存标注 | 当前池无 tdx 缓存，如实缺失 ✓ |
| sanity 拦截机制 | 6 行全部 sanity_pass=True ✓ |

---

## 九、交付物落点

| # | 交付物 | 路径 |
|---|---|---|
| 1 | 本交付件 | `虚拟团队/流转/交付-DS-DE-144-DS-DE-138返工-首跑实库证据与声明更正-数据工程.md` |
| 2 | 证据 JSON | `data/dsde144/firstrun_evidence_final.json` + `firstrun_evidence_3source.json` |
| 3 | 实库查询证据 | `data/dsde144/db_query_evidence.json` |
| 4 | 实跑命令/stdout | `data/dsde144/run_command_evidence.txt` |
| 5 | 单测 log | `data/dsde144/pytest_log.txt` |
| 6 | 脚本修复 | `scripts/r5_realtime_snapshot.py`（7 处 bug 修复） |
| 7 | 测试修复 | `tests/test_realtime_intraday_integration.py`（R-3 断言修正） |

---

## 十、待办

1. **R11 独立复核**：本单不自判放行，待测试会话独立复核
2. **DS-DE-138 交付件更正注记**：需以 R7 方式追加（本单第 §七 节列出更正内容，实际追加由 PM 或下一回合执行）
