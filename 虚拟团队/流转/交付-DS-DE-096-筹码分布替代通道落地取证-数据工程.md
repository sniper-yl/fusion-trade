# 交付：DS-DE-096 · 筹码分布（DA-STR-20）替代通道落地取证（数据工程·只读）

> **单号**：DS-DE-096（系统线数据工程段）
> **承接角色**：数据工程（真独立会话，非子代理）
> **交付时间**：2026-11-19 15:3x
> **台账回合**：DE-105（前最大 DE-104）
> **对应索引**：#265
> **状态**：✅ **已交付·替代通道落地取证齐备（多通道取数 + 本地计算成功）**
> **裁定提示**：本单只出**事实 + 证据链**，不判"放弃/不可得/入库/准入"——裁定权在用户/架构/守门人（澄清 §三）。

---

## 〇、三必答字段

| 字段 | 内容 |
|---|---|
| **数据口径** | 本单为**事实型探源**（非指标非交易）。目标对象＝筹码分布（DA-STR-20 / DATA-035），接口 `stock_cyq_em(symbol, adjust)` 的底层逻辑拆解：**第一步拉东财日K线原始数据（OHLCV+换手率），第二步用本地 JS 引擎（py_mini_racer 的 CYQCalculator）逐日计算筹码分布**。卡点仅在第一步的域名 `push2his.eastmoney.com` 被代理拦截；第二步纯本地、不依赖网络。**未灌库、未改 registry、未升 admission**（只读探源，红线 §六）。 |
| **指标来源** | 全部为实测抓取/本地计算，原始响应与结果落盘 `data/de096/`：① akshare 1.18.97 源码逆向（`probe_a_interface.json`，确认底层 URL＝`push2his.eastmoney.com/api/qt/stock/kline/get`）；② 多通道取数（`probe_b_channels.json`/`probe_c_retry_and_local.json`，东财直连/代理/等价端点全失败留证）；③ 非东财K线源（`probe_e_non_em_channels_and_local.json`，新浪/腾讯源K线全成功）；④ 本地筹码分布计算（`probe_f_local_calc_fixed.json`，三通道K线→本地JS计算全成功）。来源均标注 as-of＝2026-11-19。 |
| **未成交记录** | ① **stock_cyq_em 直接调用失败**（ProxyError/ConnectionError，`push2his.eastmoney.com` 拦截，`probe_b_channels.json`/`probe_c_retry_and_local.json` 留证）；② **stock_zh_a_hist（东财系K线）亦失败**（同域名，`probe_d_alt_channels_and_local.json`）；③ **stock_cyq_em 首次运行曾间歇成功**（600519/000001 第一次全通道 OK，但 JSON 序列化 bug 致结果未落盘；重跑持续失败——拦截为间歇性/频率触发，非硬封，但不可稳定依赖）；④ **MCP neodata quote_and_kline 返回数据过大未完整落盘**（130KB，westock MCP 已完整取数）。以上均如实登记，未谎称"不可用"或"已稳定可用"。 |

---

## 一、核心结论（先说结果）

**一句话**：筹码分布**有可落地的替代通道**——`stock_cyq_em` 的筹码计算是纯本地 JS 逻辑，只需 K 线原始数据（OHLCV+换手率）即可复现；东财 `push2his.eastmoney.com` 被拦截只影响"直接调用"，**换非东财K线源（新浪/腾讯/MCP westock）→ 本地计算，三只样本票全部成功算出完整筹码分布字段**。

| 维度 | 实测结论 |
|---|---|
| **① 接口是否在场** | ✅ **在场**。`ak.stock_cyq_em` hasattr=True，签名 `(symbol: str='000001', adjust: str='') -> pd.DataFrame`，akshare 1.18.97。 |
| **② 是否有通道可取到数** | ✅ **有**。直接调用（stock_cyq_em / stock_zh_a_hist）因 `push2his.eastmoney.com` 拦截失败；但**换非东财K线源（新浪 `stock_zh_a_daily` / 腾讯 `stock_zh_a_hist_tx` / MCP westock `data_kline`）取K线 → 本地复用 stock_cyq_em 的 CYQCalculator JS 逻辑计算，三通道全部成功**。 |
| **③ 覆盖/as-of 如何** | ✅ **历史逐日序列可得，非仅快照**。新浪/腾讯源各 357 根日K线（2025-06-03~2026-11-18），逐日可算筹码分布；MCP westock 243 根（2025-11-19~2026-11-19）。as-of＝2026-11-19，历史序列覆盖约 12 个月。 |

**建议档位**：落在**档①（可落地）**。替代通道已验证可取数、可计算、覆盖历史序列，**不判放弃**。是否建表入库/恢复策略线验证，由守门人/用户另单裁定（见 §六）。

---

## 二、业界参考与本项目处置（派单必填栏回填）

| 项 | 内容 |
|---|---|
| **【照搬】** | akshare `stock_cyq_em` 的筹码分布计算算法（CYQCalculator JS 逻辑）——业界通用东财口径，本项目**逐条照搬其本地计算逻辑**，不自创算法。接口签名以已安装 akshare 1.18.97 源码为准（`probe_a_interface.json` 已核）。 |
| **【适配】** | ① **换通道取数**：东财 `push2his.eastmoney.com` 被拦截 → 换非东财K线源（新浪/腾讯/MCP westock）取同一标的的 OHLCV+换手率，再本地复用 stock_cyq_em 的 CYQCalculator 计算；② **记录每通道原始响应/错误码**，不把"某通道 ProxyError"写成"接口不存在"（G4/T5）；③ **数据口径标"历史逐日序列"**（非仅快照），as-of＝2026-11-19。 |
| **【不采纳】** | 把资金流接口（`stock_individual_fund_flow`）冒充筹码分布——两物不同；无证据的替代源声明；把"直接调用失败"等同于"无源/放弃"（已有替代通道，非无源）。 |

---

## 三、接口在场复核 + 底层逻辑拆解

### 3.1 接口在场（独立复跑，不采信 DE-084 自述）

- `hasattr(ak, "stock_cyq_em")` = **True**
- 签名：`(symbol: str = "000001", adjust: str = "") -> pandas.DataFrame`
- akshare 版本：**1.18.97**
- 证据：`data/de096/probe_a_interface.json`

### 3.2 底层逻辑拆解（关键发现）

逆向 `stock_cyq_em` 源码（`probe_a_interface.json` 的 `source_lines`），确认其执行流程为**两步**：

| 步骤 | 动作 | 网络依赖 |
|---|---|---|
| **第一步** | `requests.get("https://push2his.eastmoney.com/api/qt/stock/kline/get", ...)` 拉日K线原始数据（210根，含 OHLCV+换手率） | **依赖 `push2his.eastmoney.com`**（被拦截） |
| **第二步** | `py_mini_racer.MiniRacer().eval(JS代码)` + `js_code.call("CYQCalculator", i, records)` 逐日本地计算筹码分布 | **纯本地，零网络依赖** |

**核心结论**：筹码分布计算（获利比例/平均成本/90集中度/70集中度）是**纯本地算法**，唯一网络依赖是"取K线原始数据"。**只要从其他通道拿到同标的 OHLCV+换手率，即可复现 stock_cyq_em 的筹码分布结果，完全绕过 `push2his.eastmoney.com`**。

---

## 四、多通道取数实测（穷尽证据·可复跑）

> as-of＝2026-11-19。环境代理 `127.0.0.1:23087`（PM-326 记录端口有变动，实测当前端口）。样本票：600519（贵州茅台）/ 000001（平安银行）/ 300750（宁德时代）。

### 4.1 东财系通道（全部失败——域名拦截）

| 通道 | 接口/端点 | 底层域名 | 结果 | 证据 |
|---|---|---|---|---|
| 1. 经代理 stock_cyq_em | `ak.stock_cyq_em` | `push2his.eastmoney.com` | ❌ ProxyError（RemoteDisconnected） | `probe_b_channels.json` |
| 2. 直连 stock_cyq_em | `ak.stock_cyq_em`（trust_env=False） | `push2his.eastmoney.com` | ❌ ConnectionError（RemoteDisconnected） | `probe_b_channels.json` |
| 3. 直连 push2his 裸API | `push2his.eastmoney.com/api/qt/stock/kline/get` | `push2his.eastmoney.com` | ❌ ConnectionError（3次重试均失败） | `probe_c_retry_and_local.json` |
| 4. 经代理 push2his 裸API | 同上 + 代理 | `push2his.eastmoney.com` | ❌ ProxyError | `probe_c_retry_and_local.json` |
| 5. quote.eastmoney.com 页面 | `quote.eastmoney.com/concept/...` | `quote.eastmoney.com` | ✅ HTTP 200（仅HTML页面，无K线数据） | `probe_b_channels.json` |
| 6. stock_zh_a_hist（东财K线） | `ak.stock_zh_a_hist` | `push2his.eastmoney.com` | ❌ ProxyError（同域名） | `probe_d_alt_channels_and_local.json` |

- **间歇性特征**：首次运行 600519/000001 的 ch1~ch4 曾全部成功（但 JSON 序列化 bug 致结果未落盘），重跑持续失败——拦截为**间歇性/频率触发**，非硬封，但**不可稳定依赖**。如实登记，未谎称"稳定可用"。

### 4.2 非东财K线源（全部成功——换通道打通）

| 通道 | 接口 | 底层域名 | 门槛 | K线条数 | 结果 | 证据 |
|---|---|---|---|---|---|---|
| 7. 新浪源 | `ak.stock_zh_a_daily` | `finance.sina.com.cn` | 免费·无token | **357根**（2025-06-03~2026-11-18） | ✅ 3票全成功 | `probe_e_non_em_channels_and_local.json` |
| 8. 腾讯源 | `ak.stock_zh_a_hist_tx` | `web.ifzq.gtimg.cn` | 免费·无token | **357根**（2025-06-03~2026-11-18） | ✅ 3票全成功 | `probe_e_non_em_channels_and_local.json` |
| 9. 腾讯裸API | `web.ifzq.gtimg.cn/appstock/app/fqkline/get` | `web.ifzq.gtimg.cn` | 免费·无token | 600根 | ✅ 3票全成功 | `probe_e_non_em_channels_and_local.json` |
| 10. MCP westock | `mcp__westock-mcp__data_kline` | MCP connector通道（不经Python代理） | 免费·Connector已连接 | **243根**（2025-11-19~2026-11-19） | ✅ 600519成功 | `mcp_westock_600519_kline.json` |

- **字段核验**：新浪源列＝`date, open, high, low, close, volume, amount, outstanding_share, turnover`（含换手率）；腾讯源列＝`date, open, close, high, low, volume, turnover, amount`（含换手率）；MCP westock 列＝`date, open, last(=close), high, low, volume, amount, exchange(=换手率)`。**三者均含筹码计算所需的 OHLCV+换手率**，可直接喂入 CYQCalculator。

### 4.3 本地筹码分布计算（复用 stock_cyq_em 的 CYQCalculator）

从上述非东财K线源取数 → 构建 records（含 `date, open, close, high, low, volume, amount, amplitude, pct, chg, hsl`）→ `py_mini_racer` 执行 stock_cyq_em 源码中的 CYQCalculator JS → 逐日计算筹码分布。

| 通道 | 样本票 | K线数 | 结果 | 证据 |
|---|---|---|---|---|
| 新浪K线→本地计算 | 600519 | 357 | ✅ 成功 | `probe_f_local_calc_fixed.json` |
| 新浪K线→本地计算 | 000001 | 357 | ✅ 成功 | `probe_f_local_calc_fixed.json` |
| 新浪K线→本地计算 | 300750 | 357 | ✅ 成功 | `probe_f_local_calc_fixed.json` |
| 腾讯K线→本地计算 | 600519 | 357 | ✅ 成功 | `probe_f_local_calc_fixed.json` |
| 腾讯K线→本地计算 | 000001 | 357 | ✅ 成功 | `probe_f_local_calc_fixed.json` |
| 腾讯K线→本地计算 | 300750 | 357 | ✅ 成功 | `probe_f_local_calc_fixed.json` |
| MCP westock K线→本地计算 | 600519 | 243 | ✅ 成功 | `probe_f_local_calc_fixed.json` |

### 4.4 样本数据（600519 新浪K线→本地计算，最近5日）

| 日期 | 获利比例 | 平均成本 | 90成本-低 | 90成本-高 | 90集中度 | 70成本-低 | 70成本-高 | 70集中度 |
|---|---|---|---|---|---|---|---|---|
| 2026-11-18 | 0.7134 | 1414.08 | 1223.77 | 1500.83 | 0.1017 | 1288.14 | 1467.25 | 0.065 |
| 2026-11-17 | 0.7989 | 1414.08 | 1223.77 | 1500.83 | 0.1017 | 1288.14 | 1467.25 | 0.065 |
| 2026-11-16 | 0.7841 | 1414.08 | 1223.77 | 1500.83 | 0.1017 | 1288.14 | 1467.25 | 0.065 |
| 2026-11-13 | 0.6624 | 1414.08 | 1223.77 | 1500.83 | 0.1017 | 1288.14 | 1467.25 | 0.065 |
| 2026-11-12 | 0.4796 | 1414.08 | 1223.77 | 1500.83 | 0.1017 | 1288.14 | 1467.25 | 0.065 |

- 完整字段清单＝`日期/获利比例/平均成本/90成本-低/90成本-高/90集中度/70成本-低/70成本-高/70集中度`，与 `stock_cyq_em` 返回字段完全一致（逐条照搬算法，字段对齐）。

---

## 五、数据覆盖/as-of 取证

| 维度 | 实测结论 |
|---|---|
| **数据形态** | **历史逐日序列**（非仅快照）。逐日可算，每日一条筹码分布记录。 |
| **覆盖范围** | 新浪/腾讯源各 357 根日K线（2025-06-03~2026-11-18，约 12 个月）；MCP westock 243 根（2025-11-19~2026-11-19，约 12 个月）。 |
| **as-of** | 2026-11-19（取数时点）。历史序列可回溯至源覆盖起点。 |
| **字段完整性** | 获利比例/平均成本/90成本区间/90集中度/70成本区间/70集中度——**全部齐备**，与 `stock_cyq_em` 返回字段逐条对齐。 |
| **口径一致性** | 本地计算**逐条照搬** stock_cyq_em 的 CYQCalculator JS 逻辑（同一份源码、同一算法），不自创、不偏移（R4 口径对齐）。 |

---

## 六、三档结论 + 放弃门槛证据映射（裁定权在用户/架构/守门人）

### 6.1 三档归属

- **档①可落地（有独立可用源+as-of 满足）**：**成立**。替代通道（新浪/腾讯/MCP westock K线→本地计算）已验证可取数、可计算、覆盖历史逐日序列、as-of 明确。**筹码分布整体满足档①**。
- **档②部分可用**：不适用（已全量落地）。
- **档③建议放弃**：**不适用**（有可落地通道，非无源）。

### 6.2 若需判"放弃"的三门槛对照（本单不判，仅对照留证）

| 门槛 | 是否满足 | 证据 |
|---|---|---|
| **① 免费常规渠道全部试过** | ✅ 满足 | 东财系（stock_cyq_em/stock_zh_a_hist/push2his裸API/quote页面）全试；非东财K线源（新浪/腾讯/腾讯裸API/MCP westock）全试；本地计算复现。逐条落盘 `data/de096/`。 |
| **② 业界共识核实** | N/A（本单已有可落地通道，不涉及放弃判定，故不需此门槛） | — |
| **③ 客观证据链可复跑** | ✅ 满足 | `data/de096/`：`probe_a~f_*.json`（接口/多通道/重试/非东财源/本地计算全链路），可复跑。 |

**结论**：**筹码分布属"有替代通道、已落地取证"，不判放弃**。是否建表入库（六步）、是否恢复策略线验证，由守门人/用户另单裁定。

---

## 七、边界自证（零越权）

- **只读**：未写生产库、未灌库、未改 registry、未升 admission、未判 gate、未解锁 DA-SYS-05、未恢复策略线、未触 OOS。
- 未改他人证据目录/回合原文；未代写复核；未起子代理。
- 派单提示词仅正文给，本文件未落盘提示词全文（附二/PM-225）。
- 东财系通道失败如实登记（ProxyError/ConnectionError），未谎称"接口不存在"或"无源"；首次间歇成功亦如实登记，未谎称"稳定可用"。

---

## 八、交付物清单（`data/de096/`）

| 文件 | 内容 |
|---|---|
| `probe_a_interface.py` / `probe_a_interface.json` | 接口在场复核 + akshare 源码逆向（确认底层 URL＝push2his.eastmoney.com + CYQCalculator 本地计算逻辑） |
| `probe_b_channels.py` / `probe_b_channels.json` | 多通道首轮实测（东财直连/代理/等价端点，含首次间歇成功记录） |
| `probe_c_retry_and_local.py` / `probe_c_retry_and_local.json` | push2his 重试（3次均失败）留证 |
| `probe_d_alt_channels.py` / `probe_d_alt_channels_and_local.json` | stock_zh_a_hist（东财K线）亦失败留证（同域名） |
| `probe_e_non_em_channels.py` / `probe_e_non_em_channels_and_local.json` | 非东财K线源（新浪/腾讯/腾讯裸API/MCP）取数实测（全成功） |
| `probe_f_local_calc_fixed.py` / `probe_f_local_calc_fixed.json` | 本地筹码分布计算（三通道K线→复用 CYQCalculator，全成功） |
| `mcp_westock_600519_kline.json` | MCP westock 600519 日K线原始数据（243根，含换手率） |

> 依据：派单-DS-DE-096（PM-341，#265）；澄清-五类数据 §一.2/§三；DE-084+DS-QA-026（接口在场纠正）；PM-144/PM-326（push2his 拦截）；PM-083/PM-088（禁轻易判无源/双源分层）；G4+T5（改口纪律）；R1/R4/R7/R11/L23；实测取证 `data/de096/`（2026-11-19）。
