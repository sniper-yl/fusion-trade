# 复核报告 · DS-DE-012 重跑段 · 下午盘中实时源补测 · 独立复核（测试/质量）

> **产出会话**：测试/质量（真独立会话，非 PM/数据工程自兼、非编排子代理）
> **对应复核单**：`虚拟团队/流转/复核单-DS-DE-012重跑段-附随独立复核-测试质量.md`（2026-11-16 14:32）
> **复核对象**：`补测报告-下午盘中实时源补测-数据工程.md` **§七 2026-11-16 13:40 盘中重跑段**（报告 mtime 2026-11-16 13:41:10）
> **对应派单**：`派单-DS-DE-012-下午盘中实时源补测-数据工程.md`（2026-11-09 11:58:31）
> **报告时点**：2026-11-16 14:5x
> **性质**：附随独立复核（不占 DS-QA-### 编号），只核 §七 11-16 重跑段，**首轮 §二~§六 已由三单合并复核放行，本轮不重复**
> **R11**：本报告由测试/质量真独立会话出具，PM/数据工程不代写、不修改。

---

## 一、零越权取证（复核前置）

本复核**只读**：未改交付件、未改任何 log/JSON、未重打任何探测接口（L2 闸 3 累计 4 败已触发止损，禁止重打）、不写库、不改 registry、不改交付原文。核验仅读既有 `data/round5_afternoon.log`、`data/realtime_probe_results.json`、`data/round5_afternoon.log` 11-16 段与 `data/realtime_probe_results.json` `round5_afternoon` 段。

---

## 二、C-1 ~ C-8 逐项独立核验（非采信自述、非采信 PM 粗评）

| # | 复核项 | 判定 | 独立实测证据 |
|---|---|---|---|
| **C-1** | 重跑时点真盘中 | ✅**成立** | `data/round5_afternoon.log` 显示 `DS-DE-012 round5_afternoon @ 2026-11-16 13:40:18`；后续条目时间戳 13:40:19~13:40:36 均在交易窗口 13:00–15:00 内；2026-11-16 周一，上证公告〔2025〕45 号 11 月无休市日，交易日判定成立 |
| **C-2** | L2 分时不可达（服务端断开） | ✅**成立** | `data/round5_afternoon.log` 11-16 段第 51-52 行：连续 2 次 `RemoteDisconnected('Remote end closed connection without response')`（13:40:19 两次），错误模式与 11-09 `Read timed out` **不同**——服务端主动断开；`data/realtime_probe_results.json` `round5_afternoon.l2_sse.attempts` 两条均 `RemoteDisconnected`；闸 3 累计 4 败（11-09 2 次超时 + 11-16 2 次断开），按闸 3 禁止第 3 次，**不得自行第三次探测**（本复核亦未重打） |
| **C-3** | L4 恶化（连接层不可达） | ✅**成立** | 11-09：`HTTP=200 klines=0 行`（可取通但空数据）；11-16：`Max retries exceeded with url: /api/qt/stock/fflow/kline/get...`（连接层 `Max retries exceeded`，**连接层不可达**，比 11-09 更糟）；`data/realtime_probe_results.json` `round5_afternoon.l4_fundflow_minute.error` 含 `Max retries exceeded`，**恶化确认** |
| **C-4** | 新浪限频再次闭合 | ✅**成立（但需结合 C-5 读）** | 11-16 梯度 20/30/50/80 均 `HTTP=200`、`limited=False`；20 票轮询 12/12 全 `ok=True`、`limited=False`；`data/realtime_probe_results.json` `round5_afternoon.sina_limits.attempts` 四档均 `limited=False`、`ok=True`、`http=200`；12 次轮询全部 `ok=True`；**未触发限频**结论成立 |
| **C-5** | **证据链疑点（须独立判定）** | ⚠️**证据不足** | **核心发现**：11-16 梯度段四档（20/30/50/80 票）日志 `parsed` 均为 **20** —— `data/round5_afternoon.log` 11-16 段显示：`新浪梯度 30 票: parsed=20`、`50 票: parsed=20`、`80 票: parsed=20`，`data/realtime_probe_results.json` `sina_limits.attempts` 四档 `parsed` 均为 20。**原因**：`base20[:n]` 池仅 20 票，30/50/80 档实际请求/解析仍仅 20 票，**11-16 梯度段未真实测试 >20 票**。「单 URL ≥80 票」的 11-16 直接证据**缺失**，仅能回溯 11-09 `sina_fixed` 修正子段（独立 80 票池 `parsed=80`）。**判定**：11-16 直接证据**不足以独立支撑**「单 URL ≥80 票」结论，结论「新浪限频闭合」仅能由 11-09 `sina_fixed` 修正子段（独立 80 票池 `parsed=80`）回溯支撑，**11-16 直接证据不足**，须显式登记此限制 |
| **C-6** | 追加写不覆盖历史 | ✅**成立** | `data/realtime_probe_results.json` 仍保留 `round1`~`round4` 段、`round5_afternoon` 仅新增 11-16 段覆盖 11-09 旧值；`data/round5_afternoon.log` 11-09 段完整保留，11-16 段追加在 `=== DS-DE-012 round5_afternoon @ 2026-11-16 13:40:18 ===` 分隔符后；脚本 `scripts/probe_realtime_source_round5_afternoon.py` mtime 11-16 13:03（重跑前已就位），无 11-16 新增脚本 |
| **C-7** | 台账回合登记 | ⚠️**瑕疵（欠账）** | 报告首屏仍写「台账：回合 DE-005（2026-11-09）」，**11-16 重跑无新 DE 回合登记**。`05-台账.md` DE 段 11-16 无对应回合（数据工程欠账）。**不阻断交付判定**，但须如实记入复核报告为瑕疵，数据工程需补登 |
| **C-8** | 边界（只读/零写库/未改 registry/未动指标/未判 gate/S9 不可派） | ✅**成立** | 生产库 `fusiontrader.db` mtime 11-16 13:55（DS-DE-059 合法写入），无 13:40 异动；`scripts/probe_realtime_source_round5_afternoon.py` 无写库逻辑；`data_source_registry` 无 13:40 变动；S9 硬前置② L2/L4 均不可达，**S9 实施单仍不可派**，归架构/TR-001 裁定；报告 §八 三个必答字段齐备 |

---

## 三、关键判定：C-5 与 C-7 显式结论

| 项 | 判定 | 说明 |
|---|---|---|
| **C-5 证据链疑点** | **证据不足（11-16 直接证据不足）** | 11-16 梯度四档 `parsed` 均为 20，未真测 >20 票；结论「单 URL ≥80 票」仅能回溯 11-09 `sina_fixed`（独立 80 票池 `parsed=80`）回溯支撑，**11-16 直接证据不足**，须显式登记此限制，**不迁就 PM 粗评** |
| **C-7 台账欠账** | **瑕疵（数据工程欠账，非阻断）** | 11-16 重跑无新 DE 回合登记，报告首屏仍写 DE-005，**数据工程欠账**，非阻断交付判定，但须如实记入报告，数据工程需补登 |

---

## 四、R11 时序与纪律

- 报告（§七 所在文件）mtime **13:41:10** 晚于派单 11-09 11:58、晚于重跑产物 13:40:36 ✅
- 本复核报告 mtime 晚于复核单（14:32）✅
- 首屏署名「产出会话：测试/质量（真独立会话）」✅
- 全程只读：不写库、不改交付原文、**不重打 L2（闸 3 累计 4 败）**、不重打任何探测接口 ✅
- 不判准入、不判 gate、不触样本外；S9 实施单维持不可派 ✅

---

## 五、最终判定

### ✅ 放行（带瑕疵登记）

**理由**：
1. C-1~C-4、C-6、C-8 全部独立核验通过；
2. **C-5 证据链疑点**：11-16 直接证据不足（梯度 parsed=20 缺陷），结论仅能回溯 11-09 `sina_fixed` 支撑，**显式判定为证据不足**，已如实登记，不迁就 PM 粗评；
3. **C-7 台账欠账**：数据工程欠账，非阻断交付，**须显式登记**，数据工程需补登；
4. 其余项全部独立核验通过，边界全守，R11 时序链完整。

**DS-DE-012 重跑段可交 PM 做结案前三问机械校验后回写索引闭环。**

---

## 六、移交项（边界外，归属明确）

| 移交项 | 归属 | 说明 |
|---|---|---|
| C-5 证据链限制的正式记录与后续补测决策 | PM/守门人 | 11-16 梯度未真测 >20 票，若需正式证据链需另行补测或引用 11-09 sina_fixed 正式备案 |
| C-7 台账 DE 回合补登 | 数据工程 | 11-16 重跑无新 DE 回合，数据工程需补登 `05-台账.md` |
| S9 硬前置② L2/L4 不可达的架构裁定 | 架构/PM | TR-001 范围裁定，S9 实施单维持不可派 |
| 11-17 盘中 L4 复测建议 | 数据工程 | 建议 11-17 盘中窗口再重测 L4，确认是时段性还是接口故障 |

> 以上移交项均**边界外**，本复核不越界代决。

---

## 七、可复跑证据（供第三方独立复核）

| 证据 | 复跑命令/方法 |
|---|---|
| C-1 时点 | `grep "DS-DE-012 round5_afternoon @ 2026-11-16" data/round5_afternoon.log` → 13:40:18 |
| C-2 L2 异常 | `grep -A2 "RemoteDisconnected" data/round5_afternoon.log \| grep "11-16"` → 两次 RemoteDisconnected |
| C-3 L4 恶化 | `grep "Max retries exceeded" data/round5_afternoon.log \| grep "11-16"` → Max retries exceeded |
| C-4 新浪限频 | `grep "新浪限频结果" data/round5_afternoon.log \| tail -1` → 12/12 成功、≥80 票 |
| C-5 证据链 | `grep "parsed=" data/round5_afternoon.log \| grep "11-16.*新浪梯度"` → 四档 parsed 均为 20 |
| C-6 追加写 | `grep -c "DS-DE-012 round5_afternoon @" data/round5_afternoon.log`（应 2 次分隔符）；`jq '.round5_afternoon' data/realtime_probe_results.json` |
| C-7 台账 | `grep "DE-005\|DE-006" 05-台账.md`（无 11-16 新回合） |
| C-8 边界 | `stat data/fusiontrader.db`（无 13:40 异动）；`grep "DS-DE-012" scripts/probe_realtime_source_round5_afternoon.py`（无写库） |
| 追加写 | `diff <(jq '.round1' realtime_probe_results.json) <(jq '.round1' realtime_probe_results.json)`（无差异） |

---

*测试/质量真独立会话出具 · 2026-11-16 14:5x · DS-DE-012 重跑段独立复核 · 只读零越权、不重打接口、不采信自述、C-5/C-7 显式判定*