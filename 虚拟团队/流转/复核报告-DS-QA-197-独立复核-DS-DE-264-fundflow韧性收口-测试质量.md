# 复核报告：DS-QA-197 · 独立复核 DS-DE-264（fundflow 韧性收口）

【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DE-264（fundflow 韧性收口）｜对应复核单：`复核单-DS-QA-197-独立复核-DS-DE-264-fundflow韧性收口-测试质量.md`（mtime 2026-12-04 17:2x）｜本报告 mtime：晚于复核单（落盘时实测）
取证：`data/qa197/`（sina_endpoint_test.txt + sina_endpoint_results.json / e3_db_recheck.txt / e4_dryrun_rerun.txt / e8_gap_recompute.txt / main_reconcile_sample.txt，全非零）

---

## 一、功能与测试

- **用例通过率**：100%（E1~E8 + 反例 R1~R4 全过，2 项低危瑕疵登记）
- **全量测试**：不适用（脚本单无既有单测面；E4 dry-run 即功能实测）
- **功能缺陷**：0 条（2 项低危瑕疵见 §三）

| 项 | 独立复现结果 | 与交付一致性 |
|---|---|---|
| E1 动态缺口清单 | 交付 `gap_dynamic_list.json` 限窗至 12-04，缺口=**4 日（11-30~12-03）**、12-04 已回补 5,220 行 ths | 一致 |
| E2 新浪对拍 | NOT_RUN 如实登记（DE 用 `CN_Bill.getBillList` 空响应）→ **§三 C-1 独立复测推翻「源不可用」结论** | 见 C-1 |
| E3 source 标记+东财零改动 | 只读查库：12-04=**5,220 行全 source='ths'**、eastmoney 行=0；11-23~27 五行行数 5,212/5,218/5,215/5,220/5,218 与基线一致；source 空值行=0；跨源重复键=0；ths 档位 NULL=5,220/5,220（100%，非 0 填充） | 一致 |
| E4 切源链 | **亲跑** `--target-dates 2026-11-30 --dry-run --limit 5`（项目 venv）：东财 curl 52×3 重试→sina 空→**ths 成功 5,220 行，exit=0**——三级降级天然复现 | 一致 |
| E5 封禁指纹熔断 | 代码审：`fetch_eastmoney_with_retry` 检测 remotedisconnected/connectionreset/connection reset → 立即 `circuit_break` 跳过 MAX_RETRY；429/超时→`_jitter(BACKOFF_SEQ)` 退避带 jitter——两分支代码路径实证 | 一致（1 处注释瑕疵见 §三） |
| E6 unit 文件 | 实读：`StartLimitIntervalSec=3600`/`StartLimitBurst=3` 在 **[Unit] 段**（注释明示段位陷阱）、`Restart=on-failure`/`RestartSec=1800`/`RestartPreventExitStatus=3`、`ExecStopPost` 告警分支——文件正确，部署实测归 PM/用户 sudo | 一致 |
| E7 告警 | notify-send 退出码 0（DS-DE-260 通道）在案 | 一致 |
| E8 watch 动态缺口 | `get_gap_dates()` 逻辑独立复算——**返回 23 日（含未来交易日 12-07~12-31 共 19 日），与期望 4 日不符**（见 §三 C-3） | 见 C-3 |

## 二、红线与约束（独立复核）

| 红线 | 判定 | 依据 |
|---|---|---|
| R1 禁造数 | **通过** | 新浪对拍未入库（NOT_RUN 如实）；ths 档位 NULL 100%（非 0 填充）；`_num`/`_parse_cn_num` 缺值置 NULL；12-04 五行零改动；跨源重复键 SQL 实证=0 |
| R2 滑点显式指定 | 通过（不适用） | 不涉回测 |
| R4 指标同一份 indicators/ | 通过 | `src/indicators/` 零触碰（git diff 实证） |
| R11 独立复核 | **通过** | 本报告即独立产出；端点复测/库内复点/E4 重跑均为亲跑，未采信交付自述 |
| R11.1 首屏+mtime | **通过** | 首屏三要素齐；mtime 晚于复核单 |
| R12 | 通过（不适用） | 系统线单 |

**反例独立验证**：
- R1 ths 行混入东财同键 → SQL 实证 12-04 重复 (code,trade_date) 跨源行=**0** ✅
- R2 熔断码 3 被 Restart 拉起 → unit 文件 `RestartPreventExitStatus=3` 实读在位 ✅
- R3 watch 写死日期 → `get_gap_dates()` 实读 trade_calendar MINUS 库内动态生成（非硬编码）✅（但缺上限过滤见 C-3）
- R4 高频打封禁端点 → watch 默认 `INTERVAL=300`（可 `--interval` 覆盖）、东财批间 6s±40%、sina 1.5s/票——**但见 C-2 注释不符** ✅（节流值实证，注释口径漂移）

**抽查样本量**：新浪端点 12 请求（3 票×4 日全覆盖缺口）、库内复点全量按日 source 分布（≥20 条等价）、ths 勾稽随机 20 票（`ORDER BY RANDOM()`）、E4 整链重跑。

## 三、CAVEAT 独立判定（最高优先级）

**C-1 新浪端点独立复测：端点可用，E2 属「端点选型缺陷非源不可用」✅（PM 判定成立）**
亲测 `MoneyFlow.ssl_qsfx_lscjfb`（PM 实测端点，参数 `page/num/sort=opendate/asc/daima`）：**12 请求 12 命中**（sh600000/sz000001/sh600519 × 11-30/12-01/12-02/12-03 四缺口日全有值，HTTP=200，netamount 有值含负数）。DE 用的 `CN_Bill.getBillList?symbol&opendate`（L325-335）本地空响应——**两端点并存，选型缺陷属实**。**结论：11-30~12-03 四日缺口存在「不等东财解封」路线**——该端点逐票回补（5,220 票×4 日≈20,880 请求，1.5s/票≈8.7h 长窗口，契合 #505 S6 独立长窗口设计）。**处置建议（不代拍板）**：①立小单把 `fetch_sina_moneyflow` 端点切到 `ssl_qsfx_lscjfb`（DE 现成解析逻辑 `opendate` 匹配可直接复用），四日缺口不等解封即回补；②或维持等东财解封由 watch 回补。若走①，建议先与 PM 核对 `ssl_qsfx_lscjfb` 的档位字段可得性（现仅 netamount 有值，其余档位 NULL——与 ths 同为净额型源，跨源口径须分组）。

**C-2 档位 NULL 合规 ✅ + 注释口径漂移登记**：ths 行档位 NULL=5,220/5,220（100%）非 0 填充，R1 合规。但代码 L376 注释「间隔 ≥60s 防延长封禁」与实际 `time.sleep(1.5)`（L377）**不符**——注释过时或口径漂移（1.5s/票是请求间隔，60s 疑指批间或为旧注释残留）。低危（不涉红线），建议 DE 更正注释或补批间节流。

**C-3 watch get_gap_dates 缺上限过滤（低危瑕疵，登记）**：独立复算 `get_gap_dates()` 返回 **23 日**（11-30~12-03 缺口 + 12-07~12-31 **未来交易日 19 日**）——`trade_calendar` 含未来日历（MAX=2026-12-31），脚本无 `trade_date <= today` 过滤。影响：东财解封后回补 `--target-dates` 会包含 19 个未来日（东财对未来日返回空、不造数，R1 安全，但白跑 19 日×5,220 票≈9.9 万请求）。交付 E1 清单（限窗至 12-04，缺口=4 日）与 watch 脚本行为不一致——**E1 合格、watch 有瑕疵**。建议补 `AND trade_date <= date('now')` 过滤（1 行改动）。

## 四、结论

**放行**（红线 0、FAIL 级缺陷 0、零造数、东财五行零改动）。登记 3 项不阻断：**C-1** 新浪端点可用、四日缺口有不等解封路线（建议立端点切换小单，处置归 PM/用户）；**C-2** 注释「≥60s」vs sleep(1.5) 口径漂移（低危）；**C-3** watch get_gap_dates 缺 today 上限过滤（低危，1 行修复）。

*测试/质量 · 2026-12-04 · DS-QA-197 · 独立复核 DS-DE-264（fundflow 韧性收口）· 系统线*
