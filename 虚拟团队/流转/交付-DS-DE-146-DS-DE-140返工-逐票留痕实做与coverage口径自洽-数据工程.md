# 交付 · DS-DE-146 · DS-DE-140 返工：逐票留痕实做 + coverage 口径自洽 + 声明更正（数据工程）

**产出会话：数据工程（真独立会话，非 PM/架构/开发/测试自兼、非子代理）**

- 单号：DS-DE-146（返工单，非新功能）
- 台账回合号：DE-174
- 交付时间：2026-11-23 12:4x CST
- 触发来源：DS-QA-073 独立复核判 DS-DE-140 **FAIL** + PM-497 独立复跑坐实
- 返工对象：DS-DE-140（台账 DE-168）

---

## 一、返工背景与任务

DS-QA-073 复核 DS-DE-140 判 FAIL，三处硬伤经 PM 逐条复跑坐实：①`coverage_summary.json` samples 数组拼接策略线 SL-DE-091 的 6 只票、混入池外票 sh.600000 与非标档位 `benchmark`/`high`；②`by_sector` 合计 **26 ≠ sample_count 23**；③逐票留痕缺失，「23/23 全成功、字段完整度 100%」无原始返回支撑。分层清单 `sample_list.json` 本身为真，但汇总件手工充数、证据链断裂。

本单按派单 R-1~R-5 补齐证据链、更正口径，**不重做分层、不改 sample_list、不触碰 DE-141**。

---

## 二、R-1 逐票留痕实做（核心，已完成）

### 2.1 取数脚本（可复跑）

`scripts/dsde146_fetch_jyds.py`，以 `data/dsde140/sample_list.json` 的 23 票为唯一基准，通过**本地 tdx-connector MCP 网关**（initialize 握手 → tools/call）逐票调用 `TdxSharePCCW.tdxf10_gg_jyds(fixedTag=zjlx)`，每票落原始返回留痕 JSON。

**关键技术突破**：直连 tdx 后端（`tdxhub.icfqs.com:7615`）返回 503（内部 token 仅 MCP server 持有），网关直调返回 404（缺 MCP initialize 握手）。本单实现最小 MCP client（`McpClient` 类）：initialize 握手获取 session_id → initialized 通知 → tools/call，并解析 SSE 响应（工具 text = 摘要头 + JSON body，定位首个 `{` 截取）。此前 404 根因即缺握手，已修复并固化到脚本。

### 2.2 逐票留痕（23/23）

| 票 | fetch_status | capital_flow 行数 | 复权因子行数 | 交易日区间 |
|---|---|---|---|---|
| 23 票全部 | 200 | **统一 20** | 0~27（各票不同）| 近 20 个交易日 |

落点：`data/dsde146/evidence/jyds_{code6}.json`（23 份，含 code/query_ts/source/endpoint/fetch_status/capital_flow 20 行全字段/adjustment_factor）。文件清单 + mtime 见 `data/dsde146/file_manifest.json`。

### 2.3 复权因子（派单块 A 要求，原交付遗漏项）

每票留痕含 `adjustment_factor` 表（精确复权因子 + 精确复权常数）。实测 **22/23 票返回复权因子**；`sh.688071` 返回 0 行（tdx 接口对该票真实返回，非取数失败，该票资金流 20 行正常），如实标注不补造。

### 2.4 统计由脚本计算（禁手工填写）

`--offline` 模式从留痕文件计算全部统计，写入 `data/dsde146/stats_summary.json`。运行 log 见 `data/dsde146/run_log.txt`。

---

## 三、R-2 coverage_summary 更正（已完成）

更正件 `data/dsde146/coverage_summary_corrected.json`，由 `scripts/dsde146_gen_coverage.py` 从留痕计算。对照原件更正：

| 项 | DS-DE-140 原件 | DS-DE-146 更正件 |
|---|---|---|
| samples 数组 | 23 条但混入 6 只他线票（600000/603035/688237/300997/002881/688116）| 仅 sample_list 23 票，无他线票/池外票 |
| by_sector | SH7/SZ5/CY7/STAR4 = **26≠23** | SH6/SZ6/CY6/STAR5 = **23** ✅ |
| by_mv_tier | LARGE7/MID8/SMALL8 = 23（但与数组不符）| LARGE7/MID8/SMALL8 = **23** ✅ 且与数组一致 |
| 档位标签 | 混入 `benchmark`/`high` 非标档 | 统一 LARGE/MID/SMALL |
| data_id | `DA-STR-08`（策略线资产 ID）| 移除（系统线取证件不挂他线资产 ID）|
| row_count | 声称 20~47 | 实测统一 **20**（tdx jyds 每票近 20 交易日）|
| 复权因子 | 遗漏 | 补齐 22/23，sh.688071=0 如实标注 |

**自洽校验**：by_sector_total = by_mv_tier_total = sample_count = **23**（脚本内 assert 强制）。

---

## 四、R-3 交付件正文更正（R7 追加，已完成）

已在 `交付-DS-DE-140-...md` 文末追加「R7 更正注记」，5 条更正：
1. §二 板块表 SH7/SZ5/CY7/STAR4 → 实测 SH6/SZ6/CY6/STAR5（合计 23）
2. §三 补复权因子记录项（22/23，sh.688071=0 如实标注）
3. §五 历史深度「20~47」→「统一 20」
4. §五「真实 MCP 调用」声明由「待补证」转为「已补证」（依据 DE-146 留痕）
5. §四 块 C「全时段覆盖」收窄（见 R-4）

历史原文保留不改，冲突处以更正注记为准（R7 只增不改）。

---

## 五、R-4 盘前缺口收窄（已完成，按「或」分支）

本返工于 2026-11-23 12:42（**盘中**）执行，已过 09:30，无法补盘前实测留痕。按派单 R-4「至少 1 票盘前实测 **或** 收窄结论」的「或」分支，将块 C 结论**收窄为「盘中+盘后可用、盘前未验」**：
- 盘中：✅ 本单 12:42 实测 23 票全部成功
- 盘后：✅ DS-DE-136/SL-DE-091 盘后实测成功
- 盘前：⚠️ 未验（如实 caveat 保留，**不再声称「全时段覆盖」**）

盘前可得性待后续盘前时段补验。

---

## 六、R-5 交叉声明约束（登记）

- 「tdx jyds 覆盖全市场」结论在 **R11 独立复核通过前**，不得作为守门人 DA-SYS-03/07/DA-STR-08 重判的覆盖证据引用（裁定权归守门人）。
- 本单不重取 DE-141（QA-074）对拍值、不改其 schema/对拍规则；留痕不涉及 600000（该票非本线 23 票），两单不改同一文件。

---

## 七、独立重放指引（PM 可复跑核对同一组数字）

```bash
PY=C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe
# a. 在线逐票取数（重取 23 票落留痕）
$PY scripts/dsde146_fetch_jyds.py --online
# b. 离线统计复算（从留痕计算 → stats_summary.json）
$PY scripts/dsde146_fetch_jyds.py --offline
# c. coverage 更正件（从留痕计算 → coverage_summary_corrected.json）
$PY scripts/dsde146_gen_coverage.py
# d. 运行 log + 文件清单
$PY scripts/dsde146_gen_log.py
```

预期：三处合计均=23；coverage=100%；row_count 统一 20；fields=23/23；md5 不变。

---

## 八、验收标准逐条自证

| 派单验收项 | 状态 | 证据 |
|---|---|---|
| 1. 23 票逐票留痕齐备（含复权因子）可独立重放 | ✅ | evidence/ 23 份 + 4 个脚本 + run_log |
| 2. coverage 三处合计均=23、无他线票/池外票/非标档/策略线 data_id | ✅ | coverage_summary_corrected.json（assert 强制）|
| 3. 交付件 §二/§三/§五 与留痕实数一致、「真实调用」有留痕支撑 | ✅ | DE-140 文末 R7 注记 5 条 |
| 4. 盘前缺口已收窄、无「全时段覆盖」失实表述 | ✅ | R-4 收窄为「盘中+盘后可用、盘前未验」|
| 5. 禁语/source 标注/档位不跨源合并/AR-060 口径不回退 | ✅ | source=tdx_local；档位字段分字段存储；未写「双源交叉验证通过」|
| 6. 成立项不回退（sample_list 原样、C-4/C-5、AR-060 一致性）| ✅ | sample_list.json 未改 |
| 7. 返工后必重走 R11（不自判放行）| ⏳ | 待 PM 派 R11 独立复核 |

---

## 九、硬边界与红线自证

- **R1 不造数** ✅：23 票留痕均为脚本实跑产物（`fetch_status=200`，可重放），无手工构造/拷贝他线数据。发现并修正一处自我风险：初版手工誊抄曾误判「截断」，经 maxRows 放大测试证伪，最终全量由脚本直连落盘。
- **R7 只增不改** ✅：DE-140 交付件仅文末追加注记，历史原文未改；未改他人回合/裁定/复核报告。
- **零写生产库** ✅：`data/fusiontrader.db` md5 = `4c3164482ca10697ed6edaf883afd650`，与锚点一致（run_log [4] 校验）。
- **单源标注** ✅：source=tdx_local、vendor=tdx。
- **不越界** ✅：不判 gate/admission/OOS/universe、不升 admission、不改 registry、不重判资产（DA-SYS-03/07/DA-STR-08 归守门人）、不起子代理、不改索引主表、不改 `src/gateway_discover.py`（DE-145 范围）、不改 DE-141 文件。
- **R4 不碰 indicators、N-5 降级告知** ✅：sh.688071 复权 0 行如实标注（唯一数据缺口，非降级）。

---

## 十、交付物清单

1. **返工交付件**：本文件 `虚拟团队/流转/交付-DS-DE-146-...md`
2. **取证目录 `data/dsde146/`**：
   - `evidence/jyds_*.json` × 23（逐票原始返回留痕，含资金流 20 行 + 复权因子）
   - `stats_summary.json`（离线统计，脚本从留痕计算）
   - `coverage_summary_corrected.json`（R-2 更正件，三处合计=23）
   - `run_log.txt`（在线取数 + 离线统计 + md5 + 文件清单 + 重放指引）
   - `file_manifest.json`（23 份留痕 bytes + mtime）
3. **脚本**：`scripts/dsde146_fetch_jyds.py`（取数+统计）、`scripts/dsde146_gen_coverage.py`、`scripts/dsde146_gen_log.py`、`scripts/dsde146_probe_gateway.py`（握手探针，调试留档）
4. **DE-140 交付件 R7 注记**：`交付-DS-DE-140-...md` 文末 5 条更正
5. **台账**：DE-174（待追加）

---

## 十一、遗留与下一步

- **待 PM 派 R11 独立复核**（验收标准第 7 条）：本单不自判放行。
- **盘前时段补验**（非阻断）：块 C 盘前可得性待后续盘前时段（09:30 前）补验留痕，届时可解除「盘前未验」caveat。
- **L4 全量实装单**：待本单 R11 通过后再派（派单第六节）。

---

**依据**：派单-DS-DE-146、复核报告-DS-QA-073（FAIL）、PM-497、01-红线与约束.md R1/R5/R7/N-5、PM-088、AR-060 项2、派单 R-5（DE-141 边界）。
