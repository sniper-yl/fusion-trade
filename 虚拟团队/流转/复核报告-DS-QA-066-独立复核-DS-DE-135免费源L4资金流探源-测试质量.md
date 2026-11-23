# 复核报告 · DS-QA-066 · 独立复核 DS-DE-135 免费源 L4 资金流探源（测试/质量）

> **产出会话**：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）
> **复核单**：`流转/复核单-DS-QA-066-独立复核-DS-DE-135免费源L4资金流探源-测试质量.md`（mtime 19:5x 后，派发回合 PM-459）
> **复核对象**：`交付-DS-DE-135-免费源L4资金流探源-数据工程.md`（mtime 22:18）+ `data/dsde135/`（compare_summary.json / compare_neodata_vs_westock_50.csv / cross_source_anchors.json / dsde135_evidence.json / feasibility_conclusion.md / field_mapping.md）
> **取证隔离**：`data/dsqa066/`（全程只读，零写库）
> **结论定级**：**PASS_WITH_CAVEAT**

---

## 零、R11 三机械校验自证表

| # | 校验项 | 实测证据 | 结果 |
| --- | --- | --- | --- |
| 1 | mtime 正序 | 派单 19:51 < 交付 22:18，报告（当前）最晚 | ✅ |
| 2 | 首屏产出会话 | 交付件首屏署名「数据工程」 | ✅ |
| 3 | 证据可复跑 | C-2 抽票独立重跑对拍核对 CSV/summary；C-1 独立查库复核 schema | ✅ |

**独立取证命令清单**：
```bash
# C-1 只读查 post_close_daily_factors schema + factor_json 因子键
python data/dsqa066/qa_c1_schema_probe.py
# C-2 抽票重跑对拍（neodata vs westock MCP 直查 2026-11-20）
# C-3/C-4 akshare 重试 + 生产库 md5 + 实时库 ingested_at + registry 核查
python data/dsqa066/qa_c3_c4_probe.py
```

---

## 一、人话版结论（先看这段）

**DS-DE-135 免费源 L4 资金流探源整体合格：边界冲突判定属实、跨源对拍证据真实可复跑、零写库坐实、实质缺口（无独立第二上游）如实上报未隐瞒。放行。**

唯一附注：交付件 §四 三方锚点里的 akshare 数值在证据 JSON 中没有留痕，该分量无法独立复跑——属证据留痕瑕疵，非造假，且不是对拍主证据（对拍是 neodata vs westock，已复跑吻合），不阻断放行。

对「验收口径改写」的独立意见：**边界冲突成立，改写可放行**，但改写后的跨源对拍只是可行性佐证，不是验收达标，遗留缺口必须持续标注。

---

## 二、C-1 边界冲突处置合规性（核心）—— **PASS**

**独立查库坐实**（`data/dsqa066/qa_c1_schema_probe.json`）：

- `post_close_daily_factors`（`data/store_sys_realtime.db`）schema 列为
  `[code, trade_date, factor_json, price_caliber, factor_source, hist_rows, as_of, ingested_at, audit_note, caliber_version]`，与交付件 §一 声明**逐项一致**；
- `factor_json` 内 23 个因子键全部为价量类（ma/macd/rsi/boll/vol/amount/turnover 等），资金流关键字（`main_net_inflow` / `super_large_net_inflow` / `large_net_inflow` / `net_inflow` / `fund_flow` 等）**零命中**；
- 唯一带 "flow" 字样的 `flow_proxy` 确认是**价量代理因子**，非真实资金流。

**判定**：
1. **边界冲突成立**——盘后库确无资金流真值，派单「vs 盘后库误差≤5%」客观不可执行；
2. **未冒充达标**——交付件 §一/§四/§六 均如实标注边界冲突，明确「若以跨源对拍冒充 vs 盘后库≤5% 即 R1 造数」，并以跨源对拍作可行性佐证替代，**未拿跨源对拍冒充「vs 盘后库≤5%达标」**，无 R1 造数；
3. **禁写条款遵守**——交付件全文中「双源交叉验证通过」仅作为**禁写条款**出现（§一 第 30 行），**未作为结论声称**，合规（两侧同上游东财系，属同源互证）。

---

## 三、C-2 跨源对拍证据可复跑—— **PASS**

**独立抽票重跑**（`data/dsqa066/qa_c2_rerun.json`，neodata + westock MCP 直查 2026-11-20 当日值）：

| 票 | 字段 | neodata 重跑 | westock 重跑 | CSV 记录 | 相对误差 | 判定 |
| --- | --- | --- | --- | --- | --- | --- |
| sh.600000 | 主力净流入 | 130,613,536.69 | 130,613,536.69 | 130,613,536.69 / 130,613,537 | ~2.4e-9 | ✅ |
| sh.600000 | 超大单净流入 | 152,804,294.28 | 152,804,294.28 | 152,804,294.28 / 152,804,294 | ~1.8e-9 | ✅ |
| sh.600000 | 大单净流入 | -22,190,757.59 | -22,190,757.59 | -22,190,757.59 / -22,190,758 | ~1.9e-8 | ✅ |
| sh.600006 | 主力净流入 | -7,519,534.99 | -7,519,534.99 | -7,519,534.99 / -7,519,535 | ~1.3e-9 | ✅ |

（westock CSV 为取整值，与重跑值相对误差均在 1e-9~1e-8 量级，远低于 5% 阈值，吻合。）

**summary 核对**：`compare_summary.json` 记 total_pairs=150、pass=150（含 PASS_ZERO 4）、mismatch=0、pass_rate=100.00%，与 CSV 150 行逐项 verdict 分布一致。

**未误表述为达标**：交付件 §四/§五/§六 均明确「100% 仅证明两个东财系通道返回一致（同源互证），不证明数据真实性，不得据此声称满足 vs 盘后库≤5%」，**未被误表述为验收达标**，定性准确。

---

## 四、C-3 逐源结论事实支撑—— **PASS_WITH_CAVEAT**

**逐源独立核实**：

| 源 | 交付件结论 | 独立核实 | 判定 |
| --- | --- | --- | --- |
| akshare.stock_individual_fund_flow | 间歇不可达（50 票 0 成功） | 证据 JSON akshare 段 success=0/fail=50；**本人独立重试 600000 亦 ProxyError**（push2his.eastmoney.com 被封锁），间歇封锁属实 | ✅ |
| akshare.stock_fund_flow_big_deal | 可用但非按票、覆盖有限 | 证据 JSON ok=true、5000 行×9 字段，非按票属实 | ✅ |
| 东财直连 fflow.kline | 不可达 | 证据 JSON 10 票全失败，不可达属实 | ✅ |
| 新浪 hq.sinajs.cn | 可达但无资金流字段 | 证据 JSON has_fund_flow=false，无资金流字段属实 | ✅ |
| MCP neodata.fund_flow | 稳定可用 | 本人重跑 2 票成功，字段完整，属实 | ✅ |
| MCP westock.data_fund_flow | 稳定可用 | 本人重跑 2 票成功，字段全，属实 | ✅ |

**「免费资金流源全东财系、无独立第二上游」实质缺口核实**：

- 交付件 §二（源 D/E 上游=东财系）、§五（推荐路径明确「neodata 与 westock 同为东财上游」）、§六 遗留 2、feasibility_conclusion.md「实质性缺口」节，**多处一致标注**全部东财系、无独立第二上游、东财封锁时全链路失效；
- **属实，无夸大、无隐瞒**——缺口被明确上报为「实质性缺口」，并给出后续探源建议（同花顺 iFinD 经 ifind-mcp、交易所官方渠道），未把同源互证包装成独立双源。

**Caveat（W-1）**：交付件 §四 三方锚点声称 akshare=130,613,536.69，但 `dsde135_evidence.json` 中 akshare 段 success=0、`fields_observed=[]`，**该 akshare 值无取证留痕**，仅凭「会话早段单票成功」自述，本人当前重试亦无法复现（上游被封锁）。属**证据留痕瑕疵**，非造假——该值不是对拍主证据（对拍为 neodata vs westock，已复跑吻合），且交付件已如实披露 akshare 当轮 0 成功，不阻断放行。建议后续补留痕或注明该值来源时点。

---

## 五、C-4 零写库 + 探源边界—— **PASS**

**独立核查**（`data/dsqa066/qa_c3_c4_probe.json`）：

- **生产库 md5**：`data/fusiontrader.db` = `4c3164482ca10697ed6edaf883afd650`，与历史快照**完全一致**，零写库坐实；
- **实时库**：`post_close_daily_factors` ingested_at 最大 `2026-11-22T00:30:19`，交付时段（22:10~22:18）**无写入**，行数 5456 未变；
- **registry**：生产库 `data_source_registry` 47 行，**无资金流相关新增**、cover 未改；
- **抽样数据**仅落 `data/dsde135/`，未入库。

---

## 六、C-5 R11 三机械校验—— **PASS**

见「零」节自证表：mtime 正序（派单 19:51 < 交付 22:18）、首屏署名数据工程、证据可复跑（C-2 重跑 + C-1 查库）。交付件未写复核报告（复核归本会话），R11 归属正确。

---

## 七、C-6 硬边界 + 未越权—— **PASS**

- **脚本**：`scripts/dsde135_probe_free_fundflow.py`、`dsde135_compare_50.py`、`dsde135_cross_source_compare.py` 为探源/对拍脚本，属本单范围；
- **fetch_l4_fund_flow 未实装**：`src/data/realtime/service.py:287` 的 `fetch_l4_fund_flow` 为 **11-17 已存在的接口位留置**（返回 errors 占位「增强档未实装（DS-AR-034）」），文件 mtime 11-17 早于本单，**非本单改动、未实装**；
- 未判 gate（0/23）、未触 OOS、未升 admission、未起子代理、未写复核报告。

---

## 八、对「验收口径改写」的独立意见

1. **边界冲突成立，改写可放行**：盘后库 `post_close_daily_factors` 确无资金流字段（C-1 独立查库坐实），派单「vs 盘后库≤5%」字面要求客观不可执行。交付件以跨源对拍作可行性佐证替代，并全程如实标注，**改写处置合规，不构成 R1 造数**。
2. **改写后的定位必须锁定为「可行性佐证」而非「验收达标」**：跨源对拍 100% 仅证明两个东财系通道返回一致（同源互证），不证明数据真实性，不得据此声称满足原派单的 vs 盘后库≤5%。交付件已如此标注，予以确认。
3. **遗留缺口必须持续标注、不得淡化**：「免费资金流源全东财系、无独立第二上游」是实质性缺口，东财封锁时全链路失效。该缺口已如实上报，建议 PM/架构在验收口径改写裁定中**显式登记**此缺口，并在实装决策时将其作为前置风险（是否引入非东财系第二上游）。
4. **W-1 留痕瑕疵建议补正（非阻断）**：§四 三方锚点 akshare 值无取证留痕，建议数据工程后续补留痕或注明来源时点，避免锚点分量不可复跑。

---

## 九、三档总评

**PASS_WITH_CAVEAT**

- **PASS 项**：C-1 边界冲突成立且未冒充达标、C-2 对拍真实可复跑、C-4 零写库坐实、C-5 R11 三机械通过、C-6 未越权；
- **Caveat（不阻断）**：C-3 W-1——§四 三方锚点 akshare 值无取证留痕，该分量无法独立复跑，属证据留痕瑕疵非造假，且非对拍主证据；
- **实质缺口（已如实上报，非本单缺陷）**：免费资金流源全东财系、无独立第二上游，建议纳入验收口径裁定的前置风险登记。

**边界**：本报告为测试/质量真独立会话产出；全程只读零写库；未改交付件/复核单/证据原文（R7）；未判 gate（0/23）、未触 OOS、未升 admission、未起子代理、未改索引主表（台账 QA 段自取 QA-067，任务号 DS-QA-066 与台账回合 QA-067 双轨注记）。

---

## 十、取证清单

| 文件 | 内容 |
| --- | --- |
| `data/dsqa066/qa_c1_schema_probe.py` / `.json` | C-1 只读查 post_close_daily_factors schema + 因子键 + 资金流关键字扫描 |
| `data/dsqa066/qa_c2_rerun.json` | C-2 抽票独立重跑对拍核对 CSV/summary |
| `data/dsqa066/qa_c3_c4_probe.py` / `.json` | C-3 akshare 重试 + C-4 生产库 md5/实时库 ingested_at/registry 核查 |
| `data/dsqa066/qa_evidence_dsqa066.json` | 全量独立取证汇总 |

> 测试/质量 · 真独立会话 · DS-QA-066 / 台账 QA-067
