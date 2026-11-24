# 复核单 · DS-QA-084 · 独立复核 DS-DE-148（实时轮询五层缺陷正式交付：吸收 PM-502 止血 + 单测固化）

- **派单**：PM-513（项目经理，2026-11-23 19:5x）
- **承接**：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）
- **单号**：DS-QA-084（QA 段前最大 083→084、全库前缀查重=0、`pre_dispatch_check.sh DS-QA-084` 管道 EXIT=0）
- **复核对象**：交付件 `虚拟团队/流转/交付-DS-DE-148-实时轮询取数链路五层缺陷正式交付吸收PM-502现场止血-数据工程.md`（mtime 14:27:54，台账 DE-176）+ `src/data/realtime/service.py`（mtime 13:41:29，PM-502 修复）+ 新增 `tests/test_dsde148_pm502_fix.py`（7 用例）+ 新增 `scripts/dsde148_batch_forensics.py` + `data/dsde148/`（3 文件：pytest_full.txt / batch_forensics×2）
- **派单依据**：派单-DS-DE-148（PM-503）；来源＝PM-502（用户授权现场止血五层缺陷）+ PM-503 粗评无 R11
- **复核性质**：**全量 R11**（涉及生产主链路 service.py 代码修复 + 新增单测，必走 R11）

---

## 一、复核核心目标（必答项）

### C-1（核心）五层修复在位且可复现
- **L1 双向映射**：`service.py` L112-114（请求侧 `normalize_code`）+ L147-152（返回侧 `_norm_to_orig.get`）——独立跑单测 test_request_side_normalizes_dotted_code + test_response_side_restores_dotted_code。
- **L2 类型归一**：`service.py` L32 import + L147-163 转 `realtime.quote.StockQuote` + L161 补 `source=QuoteSource.REALTIME.value`——独立跑 test_response_type_is_realtime_quote_with_source。
- **L3 Referer 头**：`service.py` L223-227 强制 `Referer: https://finance.sina.com.cn`，L228 session.get 带头——代码审读+git diff 核对。
- **L4 inflight 归零（最底层致命）**：`service.py` L170-176 try/finally 配对 release——独立跑 test_inflight_zero_after_success + test_no_leak_over_many_batches_single_host + test_no_leak_over_many_batches_multi_host（12 批全 realtime）。
- **L5 一次性半开**：`service.py` L116 `half_open_done=False` + L120-127 单次半开探测——独立跑 test_half_open_probe_on_all_fused。

### C-2（核心）新增 7 用例真验、非假绿
- 独立跑 `pytest tests/test_dsde148_pm502_fix.py -v`，7 项应**全 PASS**。
- 逐用例读断言：L4 用例须真实驱动 `_inflight` 计数（非 mock 形式）、L1 用例须双向验证（请求归一+返回还原）、L5 用例须防无限重试。

### C-3（核心）吸收 PM-502 现场止血、代码现状态为准
- 交付件 §一.9 承接声明：明示吸收 PM-502 止血、以 `service.py` 现状态为准（备份 `service.py.bak_pm502_20261123_133023`）。
- 独立核 `service.py` 现状态 vs 备份 diff（19997 B vs 15830 B，66 行 diff）：五层修复逐处对应。
- 交付件明示"本单零改修复代码"——独立核交付 mtime（14:27）> service.py mtime（13:41）> 备份 mtime（13:30）。

### C-4（核心）PM-502 现场证据可复跑 / 未夸大
- 交付件 §五复述 PM-502 `--execute` written=2727/2731、coverage 0.9985、source=realtime 零降级——**本单未重跑 `--execute`**（避免干扰常驻进程+守边界）。
- 独立核 `data/pm502/pm502_execute_summary.txt` / `pm502_final_batch.txt` / `pm502_failed_notes.txt` 三件在位、内容与交付件复述一致。
- 独立核 batch_forensics JSON（`data/dsde148/batch_forensics_*.json`）——verdict=PASS、all_realtime=true、inflight_all_zero=true、codes_restored=true，每批 `source=realtime` `errors=[]` `inflight={'82.push2.eastmoney.com': 0}`。

### C-5 边界如实性
- 交付件 §七硬边界：不改 health/router/bridge/解析器/配置、不碰 gateway_discover.py（DE-145 域）/DSDE116 采样器（DE-149 域）/五层修复代码——独立核 git status 或文件 mtime。
- 交付件 §八如实登记存量脆弱测试 `test_intraday_timestamp_check`（非本单引入、DE-138 域）。
- 生产库 md5 复核前后一致（零写入）。

### C-6 DE-138 文末 R7 注记在位（R-4）
- 交付件 §九交付物 5：DE-138 文末 R7 注记追加（R-4）。
- 独立核 `交付-DS-DE-138-实时数据全层接入主作业-数据工程.md` 文末 R7 注记——含本单（DE-148）追加内容。

---

## 二、可复跑命令

```bash
# 1. 新增单测 7 项独立跑（预期 7 passed）
FT_TEST_DB=data/fusiontrader_slim.db "C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe" -m pytest tests/test_dsde148_pm502_fix.py -v

# 2. 全量相关套件（预期 80 passed 1 failed；1 failed = DE-148 §八已登记的存量脆弱用例，非本单引入）
FT_TEST_DB=data/fusiontrader_slim.db "C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe" -m pytest tests/test_s9_realtime.py tests/test_realtime_intraday_integration.py tests/test_ds_dev008_l2.py tests/test_dsde148_pm502_fix.py

# 3. 连续 12 批 dry-run 实测（预期 verdict=PASS all_realtime inflight_all_zero）
"C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe" scripts/dsde148_batch_forensics.py

# 4. service.py vs 备份 diff（五层修复逐处对应）
diff src/data/realtime/service.py src/data/realtime/service.py.bak_pm502_20261123_133023 | head -80

# 5. 生产库 md5（应=7620ac73…）
md5sum data/fusiontrader.db
```

---

## 三、边界声明

- 本复核全程只读（SQL `mode=ro` + `query_only=1`；不跑 `--execute` 写库；不重启/停止常驻 RealtimePoll 进程）。
- 未改代码/单测/证据/交付件/既有报告原文（R7）；未造数（R1）；不代补 DE-138 注记。
- 未判 gate(0/23)、未判 admission、未触 OOS、未升 admission、未改 registry、未重判资产、未起子代理、未改索引主表、未改他人回合。
- **本复核不构成守门人 admitted 裁定**；复核放行/退回 ≠ 守门人资产裁定。

---

## 四、交付物

- 复核报告：`虚拟团队/流转/复核报告-DS-QA-084-独立复核-DS-DE-148-实时轮询五层缺陷正式交付-测试质量.md`（首屏「产出会话：测试/质量」+ 三档总评 PASS / PASS_WITH_CAVEAT / FAIL）
- 取证：`data/dsqa084/`（pytest 输出、batch_forensics 重跑、diff、md5 复算）
- 台账回合：QA 段自取号（落盘前 grep 实际最大，撞号报 PM）
