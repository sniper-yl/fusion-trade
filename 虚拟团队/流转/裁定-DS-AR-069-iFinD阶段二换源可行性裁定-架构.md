# 裁定 · DS-AR-069 · iFinD 阶段二换源可行性裁定（架构）

| 项 | 值 |
|---|---|
| 单号 | **DS-AR-069**（索引 #514）｜台账回合 **AR-074**（落盘前 `grep -c '^## 回合 AR-074'` = 0，AR 段前最大 073） |
| 承接 | 架构（单号角色段 AR ✓，公共条款 §八） |
| 性质 | 架构裁定（**四项必答 + 一页唯一结论 + 阶段一零影响**；零改码、零写库、不派 R11、不判 gate） |
| 派单依据 | `派单-DS-AR-069-iFinD阶段二换源可行性裁定-架构.md`（PM-841）§一~§五 |
| 实测时点 | 2026-12-02 00:20~00:53（本会话亲自取证，`data/dsar069/` 三份 log，不入 git） |
| 依据 | 纲领/07 §九（归类三问）、`slde093_gen_tier_schema.py`（档位映射权威）、`dsde120_annotate.py` §22.4、`slde118_independent_verify.py`、`dsde122_monthly_spotcheck.py`、裁定-DS-AR-060、裁定-DS-AR-065、交付-DS-DE-092、交付-DS-DE-092/DS-DE-217 链 |

---

## 【架构判定】

```
任务对应：DS-AR-069（#514）· iFinD 阶段二换源可行性裁定
线别：系统线
判定事项：四项必答（A类独立性/端点可用/字段口径/覆盖成本）+ 唯一结论 + 阶段一零影响 + AR-068边界
R4 自查：不适用——本单零代码，不触 indicators/ 与任何管线计算
R5 自查：不适用（单管线）——iFinD 为核验/抽样侧数据源，不进入主链计算口径
判定结论：阶段二 = 条件推进（唯一结论，三选一）；推进范围＝抽样对拍/互验类，全量主源切换不在本裁定放行范围
数据字典变更：无（不改字段契约；字段白名单见 §二.3，中/小单维持东财单源）
改动文件清单：零代码；本件 + data/dsar069/ 取证 + 台账回合 AR-074（索引 #514 状态行归 PM 回写）
遗留/风险：派单背景两处引用失实（D-1/D-2）、阶段一「在用」实测为兜底态（D-3）——见 §六
```

---

## §零 一页结论（唯一明确）

**阶段二 = 条件推进。**

```
唯一方案：
  前置条件单（数据工程）→ 条件全满足 → 执行单（数据工程·分 2 步）
  ┌─ C0 阶段一架构裁定「是」凭证登记（两阶段派单纪律要求，PM 核对补录）
  ├─ C1 凭证落地：WorkBuddy 会话内跑 scripts/dsde122_export_ifind_creds.py
  │      → config/ifind_connector.json（token 只落本地、.gitignore 已保护、禁入 git）
  ├─ C2 端点连通自测：带 token 实测 ≥1 个 iFinD 接口返回 200+数据
  │      （输出只记 url host + Authorization 前 4 位 ****，禁明文）
  ├─ C3 字段白名单过 §9.1 归类三问（本裁定 §二.3 已预裁，执行单照单落地）
  ├─ C4 并发上限实测登记（台账已知「并发受限仅抽样」，具体数值须实测补录）
  └─ C5 阶段一零影响基线复测（本裁定 §三六条保障逐条复测）
执行归口：前置条件单 + 执行单均归【数据工程】；每步独立验收
放行范围（in）：①主力净流入对拍（唯一可跨源对拍档位）②复权因子抽样互验
              ③流通股本/市值反推抽样 ④财务指标抽样 ⑤实时行情快照参考
排除范围（out，本裁定不放行）：全量主源切换（历史日线行情/fund_flow 全字段/中单/小单）
              ——凭证缺失+并发受限+字段不全三重约束，条件不满足前该部分挂账
```

**一句话**：iFinD 是 A 类独立核验源（已认证），阶段二可以推进——但只推进「抽样对拍/互验」这一档；凭证没落地、并发没实测之前，任何全量换源都不放行。

---

## §二 四项要求逐项作答（各附本会话实测命令+输出）

### 要求 1 · A 类独立性判定 → **A 类独立源（相对东财/通达信/本地分钟线）；相对同花顺网页为同体系 B 类**

判据 = `纲领/07-数据字典.md` §9.1 归类三问（①事实型/加工型 ②独立上游 ③同源不同渠道）：

| 对照对象 | 归类 | 判据 |
|---|---|---|
| 东财 `push2his` | **A 类独立** | 不同公司（同花顺股份 300033 vs 东方财富 300059）；Q1 独立上游=是。加工型对拍实证：主力净流入 iFinD vs tdx 互证差 0.26%（AR-060 项1）、iFinD 600000 主力 140.72M（PM-460 实测） |
| 通达信（`tdx jyds` 云端 / `D:\new_tdx` 本地文件） | **A 类独立** | 不同公司（同花顺 vs 财富趋势）；本地分钟线属通达信落地体系，同判 |
| 同花顺网页 `data.10jqka.com.cn` | **B 类同源（同体系）** | 同属同花顺股份；且字段口径亦不同（iFinD 档位主动买/卖 vs ggzjl 全市场主动买卖非零和）——**同体系+口径差，双重不可直比** |
| 本地自建管道（P1 复权/股本） | 独立于 iFinD | dsde120 §22.4：「P1 自建管道 + iFinD **A 类抽样互验**」——iFinD 恰是被指定的第二独立核验源 |

**加工型双源结论**（§九）：资金流档位 = 加工型（L1→L2 聚合）→ 需两家独立源互验 → iFinD **可作第二独立源**，但受并发限制**仅抽样**（台账 63150：「iFinD：独立（A 类，受并发限抽样）」）。历史背书：SL-AR-021 Q2 已裁定 iFinD A 类独立。

### 要求 2 · 端点可用性 → **当前不可达（凭证缺失）；可达路径为 WorkBuddy 会话内 ifind-mcp；token 无可验证对象**

本会话亲自实测（`data/dsar069/endpoint_creds_probe.log`，00:20:07）：

```bash
$ ls config/ifind_connector.json
ls: 无法访问 'config/ifind_connector.json': 没有那个文件或目录

$ env -u CODEBUDDY_MCP_CONFIG python3 scripts/dsde122_export_ifind_creds.py
FATAL: 会话内无 CODEBUDDY_MCP_CONFIG 环境变量——须在本机 WorkBuddy 会话（ifind-mcp 已连接）中运行

$ [ -n "$CODEBUDDY_MCP_CONFIG" ] && echo 已设置 || echo 未设置
CODEBUDDY_MCP_CONFIG 未设置

$ git log --all --oneline -- config/ifind_connector.json   # （空输出，从未入库）
$ grep -n ifind .gitignore
10: # DS-DE-122 ifind-mcp（同花顺 iFinD）独立进程凭证配置（含 Authorization/MCP-Context，禁止提交）
11: config/ifind_connector.json
```

| 问点 | 结论 |
|---|---|
| 接口当前可达？ | **否**。双通道均断：①独立进程凭证文件不存在 ②本会话 ifind-mcp 未连接（ToolSearch 查询本会话无 ifind MCP 工具） |
| token 验证 | **不可执行——无 token 对象**（凭证从未产生于本会话）。如实登记：非「验证通过」也非「验证失败」，是「无凭证可验」。取证全程仅含 FATAL 文本，**无任何明文凭据** |
| 历史可达证据（非本会话，仅登记） | `slde118_independent_verify.py` L25：「iFinD MCP 实测快照（2026-11-20 收盘，会话内 connector 实查；凭证不落盘）」；台账 62892：「iFinD 技能（密钥未配 401、并发上限）」 |
| 配额/限频 | **并发受限，仅抽样**（台账 63150/63206 双处登记）。**具体上限数值仓库无记载 → C4 前置条件要求执行单实测补录，本单不猜** |

### 要求 3 · 字段口径可比性 → **逐字段映射（权威=`slde093_gen_tier_schema.py`，authority=DS-AR-060 项2/AR-062）**

| 字段族 | 东财（主源） | iFinD | 判定 |
|---|---|---|---|
| **主力净流入** | `main_net_inflow` | `main_net_inflow` | ✅ **可直比**——**唯一可跨源对拍档位**（`cross_source_comparable: True`，差异>10% 告警，AR-060 项2 允许） |
| 超大单 | `super_large_net_inflow`（净流入） | `active_buy_super_large_amount`（主动买入特大单） | ❌ **不可直比**——口径不同（净额 vs 主动买入）+档位阈值不同（600000 实测 tdx 118.73M vs 东财 152.80M 差 -22%） |
| 大单 | `large_net_inflow` | `active_buy_large_amount` | ❌ **不可直比**——600000 实测**符号相反**（tdx +21.62M vs 东财 -22.19M），结构性口径差 |
| 中单 | `medium_net_inflow` | **无**（`available: False`） | ⛔ iFinD 缺失 → 维持**东财单源字段**，本裁定不改 |
| 小单 | `small_net_inflow` | **无**（`available: False`） | ⛔ 同上 |
| 历史日线行情 | `push2his` fflow/kline（历史全） | `security_highfreq_quotes`（**real_time 实时**，slde118 实证） | ⚠️ **用途不同**——iFinD 无历史日线覆盖证据 → **不可替代历史链路**；实时快照仅作独立参考 |
| 复权因子 | 通达信 gbbq / baostock 自建 P1 | iFinD 抽样互验（dsde120 §22.4 指定） | ✅ 抽样互验可行；**全量换源无覆盖证据，不放行** |
| 流通股本 | `share_capital` 自建 | 流通市值÷最新价反推（slde118 实证） | ✅ 抽样互验可行；**月度抽查主源已换交易所官方**（DS-DE-217，见 D-2），iFinD 现为兜底 |
| 财务指标 | — | `get_security_indicators`（dsde122 `SOURCE_TAG_IFIND`） | ✅ 抽样可行 |

**加工型双源结论**：资金流档位为加工型 → 依 §9.1 需两家独立源 → iFinD 满足第二独立源资格（A 类），**但仅主力净流入一档可直比**；超大/大禁对拍、中/小缺失——**iFinD 不具备替代东财 fund_flow 全字段的能力**（与 DS-AR-068 S5 排除结论互为印证）。

### 要求 4 · 覆盖范围与获取成本

| 项 | 结论 |
|---|---|
| **阶段二拟换的数据族**（本裁定依证据界定） | **in**：①主力净流入对拍 ②复权因子抽样 ③流通股本/市值反推抽样 ④财务指标抽样 ⑤实时快照参考。**out**：历史日线行情、fund_flow 全字段、中/小单、任何全量主源切换 |
| 覆盖区间 | **抽样**（并发受限，台账 63150），非全量；凭证就位后单票秒级、批次分钟级（dsde122 月度 11 票批次已实证可跑） |
| 耗时 | 前置条件单：会话内导出+自测，分钟级；执行单步1（对拍链路）：抽样级，小；**全量不可估——并发上限未知（C4）** |
| 失败重试 | dsde122 已有批次重试模式（`batches`/`fetch_errors` 字段，12-01 run `fetch_errors: []`）；凭证过期=401，重导出即可 |
| 对现有链路改动量 | **前置单 0 代码**（只导出凭证+自测）；执行单=新增独立抽样脚本或扩展 dsde122 白名单，**不改东财主链、不改 dsde122 主跑逻辑** |
| 风险 | ①凭证过期（401）②并发限流 ③iFinD 接口改版 ④**撞单**——不碰 DS-DE-244（fundflow 缺口）/DS-DE-245（CNINFO）/DS-DE-246（xlsx） |

---

## §三 执行归口 + 阶段一零影响具体保障

### 执行归口（若条件满足→派单顺序）

```
第 0 步 前置条件单（数据工程）：C0 阶段一裁定「是」凭证核对 + C1 凭证导出 + C2 端点自测（脱敏）
第 1 步 执行单·步1（数据工程）：主力净流入对拍链路（白名单字段，抽样模式）
第 2 步 执行单·步2（数据工程）：复权/股本/财务抽样互验扩展（每步独立验收）
—— 每步验收含 §四 条件复测；任一步不满足即停，回 PM
```

- **改哪些文件**：前置单=0 代码（仅 `config/ifind_connector.json` 落盘，gitignore 保护）；执行单=新增独立抽样脚本（或扩展 `dsde122_monthly_spotcheck.py` 白名单段），**禁改**东财主链与 `slde094_daily_ingest.py`
- **不新立与 244/245/246 撞单的单**；fundflow 缺口回补归 DS-DE-244（DS-AR-068 域）

### 阶段一零影响具体保障（六条，非一句承诺）

| # | 保障 | 实测基线/判据 |
|---|---|---|
| 1 | **本单零动作** | 已做到：只写 `data/dsar069/` 取证 + 本裁定件 + 台账回合；未碰 `config/`、`scripts/`、systemd、库 |
| 2 | **执行单禁改清单** | `scripts/dsde122_monthly_spotcheck.py`（L618 兜底注记所在）、`scripts/slde118_independent_verify.py`、`scripts/dsde120_annotate.py`、`scripts/dsde122_export_ifind_creds.py` 的既有逻辑——**只增不改** |
| 3 | **systemd 红线** | 禁 `stop/mask/disable fusiontrader-dsde122-monthly.timer/.service`；实测基线：`is-enabled = enabled`、上次运行 `2026-12-01 17:40:08 status=0/SUCCESS`（`phase1_status_probe.log`）。执行后复测须同状态 |
| 4 | **兜底保留（代码级实证）** | `dsde122_monthly_spotcheck.py` L618：`"ifind_note": "iFinD 链路与 config/ifind_connector.json 未删除、未启停；新链路完成一次月度成功实跑前保留兜底"`——执行单须保持该语义 |
| 5 | **凭证只增不删** | 导出写 `config/ifind_connector.json`；轮换须先备份 `.bak-*`（gitignore L12 已保护）；**禁删除或清空** |
| 6 | **成功实跑基线** | 12-01 run：`source_mode=exchange`、`ifind_fallback_retained=true`、`counts.COMPARED=11`、`fetch_errors=[]`——执行后下一月度实跑须维持 `ifind_fallback_retained=true` 且 COMPARED≥11 |

---

## §四 解除条件与复核方式（条件推进的「条件」）

| 条件 | 解除判据（复核方式） |
|---|---|
| C0 阶段一裁定「是」 | PM 核对并登记出处（最接近：SL-AR-021 Q2 / DS-AR-065 均为「是」；若另有所指须补录）——**登记即可，非阻塞** |
| C1 凭证落地 | `test -f config/ifind_connector.json && echo EXISTS`；`.gitignore` 含该路径；`git status` 不出现该文件 |
| C2 端点自测 | 带 token 实测 ≥1 接口 `HTTP=200`+非空数据；输出仅 host+前 4 位 `****`；附命令+输出 |
| C3 字段白名单 | 执行单字段表逐行对 §二.3，**无超范围字段**（中/小单、超大/大直比=越界） |
| C4 并发上限 | 实测数值登记台账（当前仓库无数值）；执行单按实测值设计限速 |
| C5 零影响复测 | §三六条逐条复测（重点：timer enabled、下次月度 SUCCESS、`ifind_fallback_retained=true`） |

**条件全满足 → PM 派执行单；任一不满足 → 维持挂账，回 PM，不自行推进。**

---

## §五 与 DS-AR-068（fund_flow 备源）的边界——两单不重叠

| 维度 | DS-AR-068（已裁定） | DS-AR-069（本单） |
|---|---|---|
| 问题 | **两日缺口补数**选哪个备源 | **阶段二换源**是否可行 |
| 结论 | S1 同源 kline 降级 + S2 兜底；**S5 iFinD 排除**（无凭证+字段不全+撞单） | 条件推进（抽样对拍档） |
| 交集处理 | AR-068 排除 iFinD 补缺口的理由（无凭证/字段不全）与本单 §二.2/§二.3 实测**一致互证**——两单结论不互改 | 本单**不为缺口选源**、不碰 `data/dsde244/`、不碰 `backfill_watch`、不改 AR-068 裁定 |
| 撞单防线 | fundflow 回补执行归 **DS-DE-244** | 阶段二执行**不含 fund_flow 表**；若未来执行单涉该表 → 归 AR-068 裁定域，**回 PM** |

---

## §六 事实差异登记（如实，不推翻派单背景）

| # | 派单表述 | 实测 | 处理 |
|---|---|---|---|
| **D-1** | §一/§七：「DS-DE-243 `§九-1` 明记 iFinD 阶段二既有挂账」 | `grep -c -i ifind 派单-DS-DE-243-*.md` = **0**；该文件 §九 仅 3 条依据，无 iFinD 字样 | **引用不成立**；阶段二待裁事实由用户指令+本派单本身确立，**不影响裁定实质**；请 PM 更正引用 |
| **D-2** | §一：「DS-DE-122 换源改造：两阶段派单」 | 全流转/台账/归档 `换源改造` **0 命中**（除本派单）；实测 DS-DE-122 派单=「DS-QA-053 复核遗留 S-1 证据闭环」。最接近两阶段链=**DS-AR-065（阶段一裁定「是」，结案）→ DS-DE-217（阶段二实装，结案）**：流通股本抽查 iFinD→交易所官方，12-01 run `source_mode=exchange` SUCCESS | 引用无法在仓库定位（疑工作区迁移丢失或编号记忆偏差）；**两阶段纪律本身本单遵守**（本单=阶段二裁定，不并行实施）；请 PM 核对补录 |
| **D-3** | §一：「阶段一 iFinD 行情/复权/财务接入链路**在用**」 | 链路实体在（slde118 会话快照 / dsde120 复权互验 / dsde122 `SOURCE_TAG_IFIND`），**但** `config/ifind_connector.json` 缺失+本会话无 MCP → iFinD 腿当前不活跃；月度作业主跑交易所源、iFinD 兜底保留（`ifind_fallback_retained=true`） | 准确表述=「**链路保留未切断（兜底态），凭证缺失致当前不活跃**」；「不得切断」红线本单遵守（§三六条） |

---

## §七 边界与红线自查

| 项 | 判定 |
|---|---|
| 不判 gate / admission / OOS / R3 / R6 | ✅ 纯可行性口径裁定 |
| 不改代码 / 不改配置 / 不写库 / 不碰 systemd | ✅ 全程只读取证（curl/env/ls/grep/systemctl is-enabled 均只读） |
| 不切断、不停用、不改现有 iFinD 链路 | ✅ §三六条保障 + 本单零动作 |
| 不自行推进阶段二实施 | ✅ 只出裁定，执行归后续派单 |
| 不与 DS-AR-068 撞单 | ✅ §五边界表 |
| token 脱敏、全文无明文凭据 | ✅ 取证仅 FATAL 文本/host；**无 token 对象可泄露**（§二.2 如实登记） |
| 不写 `复核报告-*.md` | ✅ |
| 取证落 `data/dsar069/`（不入 git） | ✅ endpoint_creds_probe.log / field_and_phase1_evidence.log / phase1_status_probe.log |
| 取号 | ✅ AR-074（落盘前 grep=0 两次自证）；索引 #514 状态行归 PM 回写 |

**依据**：`派单-DS-AR-069`（PM-841）§一~§五；`纲领/07` §九/§22.4；`纲领/05` §三/§四/§八；`scripts/slde093_gen_tier_schema.py`（authority=DS-AR-060 项2）；`scripts/dsde120_annotate.py` L8-14；`scripts/slde118_independent_verify.py` L12/L25；`scripts/dsde122_monthly_spotcheck.py` L64/L235/L618；`scripts/dsde122_export_ifind_creds.py` L60；`data/dsde122/run_20261201_174003.json`；裁定-DS-AR-060 项1/项2；裁定-DS-AR-065 v2；交付-DS-DE-092 §一；台账 62892/63150/63206；本会话实测 `data/dsar069/*.log`（00:20~00:53）。

*架构 · 2026-12-02 00:5x · AR-074 · DS-AR-069：**条件推进**（唯一结论）· 放行=抽样对拍/互验五族、排除=全量主源切换 · 端点当前不可达（无凭证可验，如实登记）· 阶段一零影响六条保障（基线 12-01 SUCCESS）· 与 AR-068 边界不重叠 · 事实差异 D-1/D-2/D-3 登记 · 零改码零写库 · 不判 gate · 不派 R11*

---

> **2026-12-02 用户裁定（PM-869 记录）**：**iFinD 兜底与 iFinD 阶段二抽样即日起废止，不再使用**；交易所官方为唯一流通股本抽查源。确需备用源时另行立项裁定。执行归口：DS-DE-251（#526）。
