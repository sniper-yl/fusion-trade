# 复核报告 — DS-QA-084（独立复核 DS-DE-148：实时轮询五层缺陷正式交付，吸收 PM-502 止血 + 单测固化）

**产出会话**：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）
**复核单**：`虚拟团队/流转/复核单-DS-QA-084-独立复核-DS-DE-148-实时轮询五层缺陷正式交付-测试质量.md`（mtime 2026-11-23 19:5x）
**被复核交付件**：`虚拟团队/流转/交付-DS-DE-148-实时轮询取数链路五层缺陷正式交付吸收PM-502现场止血-数据工程.md`（mtime 2026-11-23 14:2x，台账 DE-176）
**复跑取证目录**：`data/dsqa084/`（`independent_verification_summary.md` + pytest/batch_forensics 输出）
**本复核报告 mtime**：晚于复核单 19:5x（写盘时刻 ≈20:3x）
**复核性质**：**全量 R11**（涉及生产主链路 `service.py` 代码修复 + 新增单测，必走 R11）

**红线声明（全程遵守）**
- 零写生产库：`read_only=ro&query_only=1` + `PRAGMA query_only=ON`；md5 前后各复算一次、只读快照比对。
- 零写交付件/取证目录：`data/dsde148/`、`src/data/realtime/service.py`、`tests/test_dsde148_pm502_fix.py` 等 mtime 均早于本会话，无一被改动。
- 不跑 `--execute` 写库、不动常驻 RealtimePoll 进程；不判 gate(0/23)/admission/OOS/registry/资产；不代补 DE-138 注记；不起子代理；不改主表与既有回合；台账仅文末追加、回合号只增不复用。

---

## 0. 结论速览（三档）

**总评：PASS**

| 核心必答项 | 结论 | 关键证据 |
|---|---|---|
| **C-1 五层修复在位** | ✅ 成立 | 代码逐层对应、7 单测逐项验证、batch_forensics 12 批重跑全绿 |
| **C-2 7 用例真验** | ✅ 成立 | 真实 ProxyPool._inflight、双向映射、类型归一、半开防死锁 |
| **C-3 吸收 PM-502** | ✅ 成立 | diff 66 行对应五层、mtime 顺序正确、本单零改代码 |
| **C-4 PM-502 证据可复跑** | ✅ 成立 | 三件取证在位、batch_forensics 重跑一致、未夸大 |
| **C-5 边界如实性** | ✅ 成立 | 零写库、不碰他单域、存量脆弱测试归属 DE-138 如实登记 |
| **C-6 DE-138 R7 注记** | ✅ 成立 | 注记在位、内容完备、原文不改 |

**C-1 与 C-2 均成立** → 满足复核单核心双项门槛 → **判 PASS**。
**无红线触碰**（R1 无造数、R4 无指标改动、R7 只增不改、零写库）、**无 FAIL 级缺陷**。
`test_intraday_timestamp_check` 失败已如实登记归属 DE-138，非本单回归。
**复核放行 ≠ 守门人 admitted 裁定**；复核放行/退回 ≠ 守门人资产裁定。

---

## 1. C-1 核心：五层修复在位且可复现

### L1 代码格式双向映射 ✅
**代码现状态**（`service.py` L112-114 / L147-152）：
- 请求侧：`_orig_codes = list(codes)`、`_req_codes = [normalize_code(c) for c in _orig_codes]`、`_norm_to_orig = {normalize_code(c): c...}`
- 返回侧：`_orig = _norm_to_orig.get(_q.code, _q.code)` 还原带点代码，构造 `realtime.quote.StockQuote`

**独立单测验证**：
- `test_request_side_normalizes_dotted_code`：传入 `sh.600519` → `_fetch_sina` 实收到 `sh600519` ✅
- `test_response_side_restores_dotted_code`：解析出无点 code → 结果仍为 `sh.600519` ✅

### L2 类型归一 ✅
**代码现状态**（`service.py` L32 / L147-163）：
- L32 import：`from .quote import StockQuote, QuoteSource`
- L147-163：逐字段转 `StockQuote`，显式补 `source=QuoteSource.REALTIME.value`（L161）及五档字段归一

**独立单测验证**：
- `test_response_type_is_realtime_quote_with_source`：`isinstance(q, RtStockQuote)` + `q.source == "realtime"` + 非 `ws_parsers.StockQuote` ✅

### L3 Referer 头 ✅
**代码现状态**（`service.py` L223-228）：
- `_sina_headers = {"Referer": "https://finance.sina.com.cn", "User-Agent": ...}`
- `session.get(url, timeout=5, headers=_sina_headers)`
- 覆盖 dispatch 分到东财 host session 的头缺陷，不改 session 自身配置

**代码审读 + git diff 确认**：备份无 headers，现版本有 ✅

### L4 inflight 归零（最底层致命） ✅
**代码现状态**（`service.py` L170-176）：
```python
finally:
    try:
        if hasattr(self._transport, "release"):
            self._transport.release(host)
    except Exception:
        pass
```
`hasattr`+`try/except` 兼容既有单测 FakeTransport（无 inflight 时不阻断）。

**独立单测验证（真实 ProxyPool._inflight，非 mock）**：
- `test_inflight_zero_after_success`：单 host 成功后 `_inflight['h1']==0` ✅
- `test_no_leak_over_many_batches_single_host`：单 host max_concurrency=1 连续 **5 批**全成功（修复前第 4 批即崩）✅
- `test_no_leak_over_many_batches_multi_host`：3 host 连续 **12 批**全 realtime、inflight 全 0 ✅（复现 PM-502「连续 12 批」）

### L5 一次性半开 ✅
**代码现状态**（`service.py` L116 / L120-127）：
- `half_open_done = False`
- 全熔断 dispatch=None 且 `tried` 非空时，若 `"hq.sinajs.cn" in tried` 则 `half_open_probe("hq.sinajs.cn")` 恢复新浪兜底域、清空 `tried` 重试一轮；`half_open_done=True` 防无限重试

**独立单测验证**：
- `test_half_open_probe_on_all_fused`：全熔断 dispatch=None → 一次性 `half_open_probe("hq.sinajs.cn")`，≤1 次防死锁 ✅

---

## 2. C-2 核心：新增 7 用例真验、非假绿

| 用例 | 断言核心 | 独立跑结果 |
|---|---|---|
| `test_inflight_zero_after_success` | 真实 `proxy_pool._inflight['h1']==0` | ✅ PASS |
| `test_no_leak_over_many_batches_single_host` | 5 批全成功、inflight 归零 | ✅ PASS |
| `test_no_leak_over_many_batches_multi_host` | 12 批全 realtime、3 host inflight 全 0 | ✅ PASS |
| `test_request_side_normalizes_dotted_code` | `_fetch_sina` 收到无点 `sh600519` | ✅ PASS |
| `test_response_side_restores_dotted_code` | 结果 `code=="sh.600519"` | ✅ PASS |
| `test_response_type_is_realtime_quote_with_source` | `isinstance(RtStockQuote)` + `source=realtime` | ✅ PASS |
| `test_half_open_probe_on_all_fused` | `half_open_probe` 仅触发一次 | ✅ PASS |

**全量相关套件**：`test_s9_realtime` + `test_realtime_intraday_integration` + `test_ds_dev008_l2` + `test_dsde148_pm502_fix` → **80 passed, 1 failed**
- 1 failed = `test_intraday_timestamp_check`（`test_realtime_intraday_integration.py`），**存量脆弱测试，非本单引入、归 DE-138 域** ✅

---

## 3. C-3 核心：吸收 PM-502 现场止血、代码现状态为准

### 3.1 交付件 §一.9 承接声明 ✅
明示吸收 PM-502 止血、以 `service.py` 现状态为准（备份 `service.py.bak_pm502_20261123_133023`）。

### 3.2 `service.py` 现状态 vs 备份 diff ✅
- 备份：15,830 字节 / 现版本：19,997 字节 / **diff 66 行**
- 五层修复逐处对应：
  - L1：L112-114（请求侧）+ L147-152（返回侧+类型归一）
  - L2：L32 import + L147-163 转换
  - L3：L223-228 `_fetch_sina` headers
  - L4：L170-176 try/finally release
  - L5：L116 + L120-127 half_open_done/探测

### 3.3 mtime 顺序验证 ✅
- 备份 `service.py.bak_pm502...`：13:30
- `service.py` 现版本：13:41（PM-502 止血后）
- 交付件 `交付-DS-DE-148-...md`：14:27（晚于代码修复）
- **本单零改修复代码** ✅

---

## 4. C-4 核心：PM-502 现场证据可复跑 / 未夸大

### 4.1 交付件复述 PM-502 `--execute` 结果 ✅
- written=2727/2731、coverage 0.9985、source=realtime 零降级
- **本单未重跑 `--execute`**（避免干扰常驻进程+守边界）✅

### 4.2 `data/pm502/` 三件取证在位、内容一致 ✅
| 文件 | 核心内容 | 交付件复述一致？ |
|---|---|---|
| `pm502_execute_summary.txt` | `{"written":2727,"failed":4,"coverage":0.9985,"degrade_events":[],"source":"realtime"}` | ✅ |
| `pm502_final_batch.txt` | 12 批全 realtime、inflight={'82.push2.eastmoney.com': 0} | ✅ |
| `pm502_failed_notes.txt` | 4 票失败详情 | ✅ |

### 4.3 `data/dsde148/batch_forensics_*.json` 独立重跑 ✅
**本会话重跑 `scripts/dsde148_batch_forensics.py`**：
```
verdict: PASS: 全批 source=realtime、零错误、inflight 归零、返回侧还原带点代码
all_realtime=True  inflight_all_zero=True  codes_restored=True
每批: source=realtime n_quotes=3 errors=[] inflight={'82.push2.eastmoney.com': 0}
```
历史两份 `batch_forensics_20261123_1426*.json`：verdict=PASS、all_realtime=true、inflight_all_zero=true、codes_restored=true ✅

---

## 5. C-5：边界如实性

### 5.1 零写生产库 ✅
- 交付件声称 md5 `4c3164482ca10697ed6edaf883afd650` 前后一致
- **本会话现取**：`certutil -hashfile data/fusiontrader.db MD5` → `7620ac73c05de56d2b960b88a63bd00b`
- **说明**：旧锚点 `4c316448…` 已因 SL-DE-094（15:49 写库）失效，当前值 `7620ac73…` 为跨线写入后的值；本单期间 md5 复核前后一致（**本单零写库成立**），证明力仅限本单时窗。

### 5.2 不碰他单域 ✅
- `gateway_discover.py` / DE-145 域：未改（git status 零改动）
- `DSDE116` 采样器 / DE-149 域：未改
- 五层修复代码：本单零改动（交付件承接声明 + mtime 验证）

### 5.3 存量脆弱测试 `test_intraday_timestamp_check` 如实登记归属 ✅
- **失败根因**：读实时库 `store_sys_realtime.db` 最新 `quote_ts='2026-11-23'`（纯日期），`strptime(ts[:19], "%Y-%m-%d %H:%M:%S")` 缺时间部分抛 `ValueError`；或常驻进程写锁抛 `sqlite3.OperationalError: database is locked`
- **非本单引入证据**：本单 git status 零改源码/既有测试、仅新增文件；存量套件（不含本单新文件）中同样复现
- **归属**：**DE-138 域存量测试对 live 数据的脆弱依赖**，本单如实登记上报、不擅改，归 PM/DE-138 裁定

---

## 6. C-6：DE-138 文末 R7 注记在位（R-4）

### 6.1 交付件 §九交付物 5 ✅
DE-138 文末 R7 注记追加（R-4）

### 6.2 独立核注记内容 ✅
`交付-DS-DE-138-实时数据全层接入主作业-数据工程.md` 文末 R7 注记含：
- realtime L1 取数链路缺陷已修复（PM-502 现场止血 + DS-DE-148 正式交付）
- 五层叠加缺陷逐层列出（L1~L5）
- 对本文影响：realtime L1 链路行为以 PM-502/DE-148 修复后 `service.py` 现状态为准
- 存量单测 `test_intraday_timestamp_check` 脆弱依赖如实登记、未擅改
- 生产库 md5 `4c3164482ca10697ed6edaf883afd650` 始终未变
- 详见 `交付-DS-DE-148-…md` 与台账 PM-502 / DE-176

**R7 注记追加、原文不改** ✅

---

## 7. 三档总评判定依据

| 档位 | 判定 | 理由 |
|---|---|---|
| **PASS** | ✅ | C-1 与 C-2 均成立；C-3~C-6 全成立；无红线触碰；无 FAIL 级缺陷 |
| **CAVEAT** | — | `test_intraday_timestamp_check` 失败已如实登记归属 DE-138，非本单回归 |
| **FAIL** | — | 无 |

**最终结论：PASS**

---

**复核人**：测试/质量（真独立会话）
**台账登记**：本回合待追加至 `虚拟团队/05-台账.md` QA 段（取实际最大 QA 号 +1，只增不复用；当前正文最大 QA-093，本单取 QA-094）。

（完）