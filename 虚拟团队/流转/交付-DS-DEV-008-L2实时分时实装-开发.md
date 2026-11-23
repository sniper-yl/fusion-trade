# 交付 · DS-DEV-008 · L2 实时分时实装（增强档回实时 · 开发）

> **执行**：开发会话 · 完成 2026-11-17 17:3x
> **派单**：`虚拟团队/流转/派单-DS-DEV-008-L2实时分时实装-开发.md`（台账 PM-274，索引 #209）
> **依据**：`裁定-DS-AR-037` 裁定 B（部分可行）· 复核报告-DS-DEV-007 的 N-3/N-4
> **性质**：**L2 增强档回实时**（非 S9 主链路、不阻断 S9）

---

## ⚠️ 首屏 · 三条红线声明

1. **L2 仅腾讯单源**——未经第二源交叉验证，**本单不宣称"双源"**（PM-088 系统线口径）；代码 `MinuteSeries.single_source_note` 与本文均显式标注。
2. **不写生产库**——L2 分时仅进程内内存消费/展示，零 SQL 写（取证 V4 机械扫描 realtime 模块 0 命中）。
3. **不改 `src/indicators/`**——指标层归 DS-DEV-009；本单 indicators 7 文件 md5 未变（取证 V4 快照）。

**人话版结论**：原来"分时图"只能盘后看静态，现在交易时段内可以拉真实分时线了——但只用腾讯一家（新浪/百度都没有分时接口，实测拒接）。为防止"源断了一直显示最后一帧、用户以为还在实时"，加了一道"看最后更新到几点"的哨兵：盘中若分时停在 2 分钟前，就明确降级成"盘后静态"并告知；收盘后本来就是静态，也明确标注。创业板、科创板没测过，暂时一律走盘后，不硬凑。

---

## 一、核心实现（派单 §二.1）

### 1.1 新增 `src/data/realtime/minute.py`
| 组件 | 职责 |
|---|---|
| `TENCENT_MINUTE_URL` | `https://web.ifzq.gtimg.cn/appstock/app/minute/query?code={code}` |
| `TencentMinuteParser` | 解析 `data.<code>.data.data[]` 中 `"HHMM 价 累计量 累计额"` 行 |
| `MinutePoint` / `MinuteSeries` | 分时点/序列（含 `source` 三态、`is_approximation`、单源标注） |
| `L2FreshnessSentinel` | **N-5 单调时间戳哨兵**（停帧判定 + 显式降级） |
| `is_l2_supported` / `l2_scope_reason` | 沪/深主板白名单判定（fail-closed） |
| `normalize_code` | `600000.SH`/`600000`/`sh.600000` → `sh600000` |

**频率**：3 秒/次（DS-AR-005 §一.2 L2 分层表 TR-002 口径；节奏由调用方控制，单次请求不 sleep）。

### 1.2 N-5 单调时间戳哨兵（实装前置，派单 §二.1.2）
| 场景 | 判定 | source 标记 |
|---|---|---|
| 交易时段内，最后点落后墙钟 **≥2 tick** | **停帧** → 显式降级 + 告警 | `post_close` |
| 交易时段内，落后 <2 tick | 正常推进 | `realtime` |
| 午休（11:30-13:00） | 冻结态 → 显式告知 | `post_close` |
| 收盘后 / 周末 | 盘后静态态 → 显式告知 | `post_close` |
| 开盘宽容期（09:30-09:33 / 13:00-13:03） | 等待首帧，不判停 | `realtime` |
| 最后点**领先**墙钟 | 时间戳异常 → 保守判断流 | `post_close` |

**裁定原文案例回归**（`test_ar037_regression_case`）：墙钟 15:46 / 最后点 1530 → 收盘后，判 `post_close` 静态态（裁定原文：「收盘后回退盘后静态展示本身即 N-5 显式告知态，非静默」）。
**盘中停帧构造用例**（`test_ar037_stall_variant_intraday`）：墙钟 14:30 / 最后点 11:30 → 落后 150 分钟 → 判停帧、降 `post_close`。

### 1.3 降级链三级（派单 §二.1.3）
```
腾讯 L2 分时（realtime）
  ├─ 抓取/解析失败 ──────► 盘后 post_close 静态
  ├─ 哨兵判停帧 ─────────► 盘后 post_close 静态（显式告警）
  ├─ 范围外（创/科创）───► 盘后 post_close（不发请求，R1 不硬凑）
  └─ 兜底末档 ───────────► L1 快照近似（realtime_degraded，is_approximation=True）
```
`fetch_l2_fallback_l1()` 明确标 `is_approximation=True`、`source="realtime_degraded"`，**不冒充真实分时**。

### 1.4 范围限定（派单 §二.1.4）
| 前缀 | L2 支持 | 依据 |
|---|---|---|
| `sh600/601/603/605`、`sz000/001/002/003` | ✅ | ar037 实测 sh600000 + sz000001 各 267 点 |
| `sz30xxxx`（创业板） | ❌ 盘后兜底 | 未实测（`L2_UNVERIFIED_PREFIXES`） |
| `sh68xxxx`（科创板） | ❌ 盘后兜底 | 未实测 |
| 其他（如 `bj430047`） | ❌ 盘后兜底 | fail-closed |

测试：`test_gem_star_goes_post_close_no_request` 验证**不发请求**即判盘后（`called["n"] == 0`）。

---

## 二、真实抓取留证（验收①）

`scripts/probe_l2_tencent.py` → `data/ds-dev008/l2_probe.json`（2026-11-17 17:24 执行）：

| 代码 | L2 支持 | HTTP | 点数 | 首帧 | 末帧 | 延迟 | 哨兵判定 |
|---|---|---|---|---|---|---|---|
| `sh600000` | ✅ | 200 | **267** | 0930 | 1530 | 299.7ms | post_close（17:24 收盘后） |
| `sz000001` | ✅ | 200 | **267** | 0930 | 1530 | 391.9ms | post_close（17:24 收盘后） |
| `sz300750` | ❌ 创业板 | — | — | — | — | — | 范围外，未发请求 |
| `sh688981` | ❌ 科创板 | — | — | — | — | — | 范围外，未发请求 |

**实测响应片段**（sh600000，`raw_head` 原文）：
```
{"code":0,"msg":"","data":{"sh600000":{"data":{"data":["0930 10.78 9402 10135356.00",
"0931 10.75 53293 57513208.54","0932 10.82 63920 68969035.53","0933 10.79 72249 77975398.55",
"0934 10.79 78385 84588557.54","0935 10.79 84415 91096849.54", ...
```

---

## 三、修复 DS-DEV-007 遗留 N-3 / N-4（派单 §二.2）

### 3.1 N-3：单次回退 → 循环穷尽
**原实现**（`service.py` L110 自陈「这里简化：实际应循环重试，示例只做单次回退」）：失败 → 试一个 host → 再失败即判 L2。

**现实现**：
```python
while True:
    host = self._transport.dispatch("realtime")
    if host is None: break                    # 已穷尽全部可用 host
    if host in tried: break                   # 防 dispatch 复现同一 host 死循环
    tried.append(host)
    try:
        ... 成功即 break
    except Exception:
        self._transport.fuse(host, ...)       # 熔断该 host
        continue                              # 继续穷尽下一 host
```
测试：`test_exhausts_all_hosts_before_degrade` 验证 3 个 host **全部被试**（`try_order == ["h1","h2","h3"]`）后才降级；`test_stops_at_first_success` 验证首个成功即停（不无谓穷尽）。

### 3.2 N-4：阈值按 DS-DE-006/053 实测校准（附依据）
新增 `src/data/realtime/calibration.py`，每个阈值绑定可复跑实测依据：

| 阈值 | 原默认 | **校准值** | 实测依据 | 变化理由 |
|---|---|---|---|---|
| `FRESH_THRESHOLD_SECONDS` | 3.0 | **5.0** | DS-DE-053：腾讯/新浪时间戳落后墙钟均 3s；DS-DE-007 复核新浪 max 4.8s | 3.0 恰在实测上沿，正常延迟会误判；5.0 = 4.8 + 0.2 余量 |
| `DEGRADED_THRESHOLD_SECONDS` | 60.0 | **15.0** | 实测刷新 3s/次 | 60s = 20 周期静默才降级，违背 N-5 不静默；15s = 5 周期 |
| `HEARTBEAT_FAIL_MAX` | 3 | **2** | 腾讯 10/10、新浪 12/12（100% 成功） | 正常几乎不失败，2 次连败（6s）即判异常 |
| `LATENCY_P90_MS` | 3000 | **1000** | 实测 p90：腾讯 294.2 / 新浪 134.4 / 通达信 66.0 ms | 3000 是实测 10 倍，劣化到 2.9s 仍判健康；1000 = 实测最大值 3.4 倍 |
| `SUCCESS_RATE_MIN` | 0.80 | 0.80（不变） | 腾讯/新浪 100%，东财 80% 且时间戳不推进 | 0.80 恰好把东财类源挡在主链外 |
| `WINDOW_SIZE` | 20 | 20（不变） | 3s/次下约覆盖 1 分钟 | 粒度合适 |
| `L2_STALL_TICKS` | — | **2** | 裁定 DS-AR-037 §1.2 明文 | 照裁定，不自行放宽 |
| `L2_OPENING_GRACE_MINUTES` | — | **3** | 腾讯 13:00 首帧常滞后 1~2 分钟 | 无宽容期会误判停帧 90 分钟（工程实践值，见 §六 偏差） |

**实测数据源**（全部为本项目已结案单留痕）：
- `data/de053/de053_summary.json`（DS-DE-053，11-17 10:45 **交易时段**）：腾讯 10/10 成功、mean 297.1ms、median 261.0ms、p90 294.2ms、max 614.9ms；新浪 134.4ms；东财 4/5=80%。
- `data/de053/timestamp_advancement.json`：腾讯时间戳 10:46:19 抓 → ts 10:46:16（落后 3s）；新浪 10:46:22 抓 → time 10:46:19（落后 3s）。
- `复核报告-DS-DE-007-测试质量.md`：新浪盘中 med 1.8~2.7s、max 4.8s（独立复核）。
- `复核报告-DS-DE-012重跑段-测试质量.md`：新浪 20 票轮询 12/12 成功、未触发限频。

测试：`test_calibration_report_has_evidence`（每阈值必有依据）、`test_calibrated_values_differ_from_framework_defaults`（≥4 个阈值偏离默认，证明真校准非照抄）、`test_default_freshness_uses_calibrated`（服务默认值 = 校准值）。

---

## 四、三态标记防混填（派单 §二.3）

| 标记 | 语义 | 本单落点 |
|---|---|---|
| `realtime` | 真·实时 | L2 盘中正常推进 / L1 正常抓取 |
| `realtime_degraded` | 降级仍属实时家族 | L1 快照近似分时（`is_approximation=True`） |
| `post_close` | 盘后静态 | L2 停帧/范围外/失败/非交易时段 |

测试：`test_three_state_labels_never_mixed` 逐场景断言 `res.source == res.series.source` 且 ∈ 三值；`test_l1_fallback_marks_approximation` 断言近似档必标 `is_approximation=True`。

---

## 五、验收六项对照（派单 §四）

| # | 验收项 | 结果 | 证据 |
|---|---|---|---|
| 1 | 腾讯 L2 抓取+解析真实可用（响应片段+点数） | ✅ | sh600000/sz000001 各 **267 点**、HTTP 200、`data/ds-dev008/l2_probe.json` 含 raw_head |
| 2 | N-5 哨兵可运行 + 单测覆盖停帧判定 | ✅ | `L2FreshnessSentinel` + 13 用例（含 `test_stall_when_last_lags_two_ticks`、`test_ar037_stall_variant_intraday`） |
| 3 | 降级链三级完整、三态不混填 | ✅ | 腾讯→盘后→L1 近似；`test_three_state_labels_never_mixed` |
| 4 | 创/科创未测前缀一律盘后兜底 | ✅ | `L2_UNVERIFIED_PREFIXES` + `test_gem_star_goes_post_close_no_request`（零请求） |
| 5 | N-3 多轮修完 / N-4 阈值实测校准（附依据） | ✅ | `while True` 穷尽 + `calibration.py` 8 阈值全附依据 |
| 6 | 测试全绿（既有 285 不回退）+ 零越界 | ✅ | **333 passed**（285+48）；V1~V5 全 PASS |

---

## 六、口径偏差与边界（如实登记）

1. **`L2_OPENING_GRACE_MINUTES=3` 是工程实践值**，非产品规范阈值——用于吸收腾讯开盘首帧滞后（实测 13:00 后 1~2 分钟才出 1301）。如后续有更精确实测可再校准。
2. **本单留证为非交易时段（17:24）**——证明抓取/解析链路可用（267 点完整）与哨兵"收盘后→post_close"判定正确；**盘中停帧告警路径由单测构造用例覆盖**（`test_ar037_stall_variant_intraday`），未在真实盘中触发验证。R11 前置纪律要求盘中复测须先跑 `probe_realtime_source.py`，本单未做盘中实测（非派单要求项）。
3. **L2 单源无 SLA**：腾讯免费接口，限频未文档化（DS-AR-006 §1.5）；已挂健康度监控 + 盘后兜底，且 L2 非 S9 阻断项。
4. **新浪 L2 端点盘中待验证**（裁定 §五.3 遗留）：本单未接新浪作 L2（其分时端点实测 403 拒接），仅作 L1 次源。
5. **L1 侧仍用新浪单 parser 分支**：`fetch_l1_l3` 当前实现对每个 host 均调新浪端点，未按 host 分派不同源（N-3 只修"回退穷尽"，未扩多源适配）——如实登记，属后续增强项。

---

## 七、零越权自证（V1~V5，`data/ds-dev008/verify_zero_write.json`）

| 项 | 判定 |
|---|---|
| V1 L2 实装完整性 | ✅ minute.py + calibration.py + 真抓取 267 点 |
| V2 N-5 哨兵 | ✅ 停帧阈值 + 显式降级 + 13 单测 |
| V3 N-3/N-4 | ✅ 循环穷尽 + 8 阈值附实测依据 |
| V4 零越权 | ✅ realtime 模块 SQL 写 **0 命中**、indicators 无重算实现、单源标注 |
| V5 测试 | ✅ 333 passed（285 基线不回退 + 48 新增） |

**indicators 未改佐证**（md5 快照，供复核比对）：
`__init__.py 18907718d365` / `contract.py e57097b735c5` / `custom_eval.py e997212e6529` / `flow.py 911c3eed3f03` / `fundamental.py 4d853f228ca9` / `sentiment.py dee3464eadea` / `technical.py 854b3b713106`

---

## 八、产物清单

| 路径 | 说明 |
|---|---|
| `src/data/realtime/minute.py` | **新增** L2 分时（端点/解析/哨兵/范围） |
| `src/data/realtime/calibration.py` | **新增** 阈值校准（8 阈值附实测依据） |
| `src/data/realtime/service.py` | **重写** N-3 循环穷尽 + L2 接入 + N-4 校准值 |
| `src/data/realtime/__init__.py` | 导出扩展 |
| `tests/test_ds_dev008_l2.py` | **新增** 48 用例 |
| `scripts/probe_l2_tencent.py` | **新增** 真实抓取留证脚本 |
| `data/ds-dev008/l2_probe.json` | 真实抓取留证（267 点 × 2 标的） |
| `data/ds-dev008/verify_zero_write.py` / `.json` | 零越权取证 |

---

## 九、交回

按 R11，**独立复核由真独立测试/质量会话执行**，本会话未代写任何复核报告。请守门人粗评 → 派测试/质量真独立会话附随复核，报告未到账不结案（派单 §四）。

**建议复核重点**：①哨兵在真实盘中的停帧路径（需盘中复测，本单仅单测覆盖）；②`L2_OPENING_GRACE_MINUTES` 工程实践值是否需走规范修订；③N-4 的 5.0s/15.0s 是否需随更多盘中样本再校准。