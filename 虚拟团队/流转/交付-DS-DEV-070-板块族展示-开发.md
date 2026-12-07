# 交付：DS-DEV-070 · 板块族展示（个股所属板块标签 + 板块指数速览）

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-DS-DEV-070-板块族展示-开发.md`（索引 #574 · 台账 PM-1043 · 2026-12-06）
> **执行**：开发独立会话 · 2026-12-06
> **状态**：端点+板块标签 tab+指数列表全闭环；build EXIT=0；**「快照点位」无数据源如实不展示（§六）**；待 PM 受理（R11 预取 DS-QA-222）

---

## ⚠️ 首屏 · 结论先行

1. **后端只读端点**：`web/server.py` 新增 `GET /api/sector?code=&mode=&offset=&limit=`——mode=stock（个股行业 stock_industry tdx/sw 三级路径 + 概念 membership⋈concept_block 全列）/ mode=index（zs_index 880xxx 分页 + total + as_of 如实）；无数据空数组/ null 如实（200 空态不 500）。
2. **个股板块标签**：StockDetailDrawer 新增「板块」tab——行业卡（通达信/申万路径 + source_tag/快照日如实）+ 概念 Tag 全列（hover 可见 code/vendor/source/快照，**不禁截断**）+ 事实口径脚注。
3. **板块指数速览**：新增 `SectorIndexList.tsx`（挂 drawer 板块 tab，派单 §一.2 允许个股页）——604 行分页（20/页）、as_of=2026-12-02 标注禁冒充、命名如实「板块指数」。
4. **实测**：sz.302132 → 行业 装备制造/航空·申万 国防军工/航空装备Ⅱ（source=tdx_local 快照 2026-11-11）、概念 **42 个全列**；index total=604·as_of=12-02·分页5条；R1 sh.601206 概念=0 如实；tab 渲染 5 项全过；build EXIT=0。
5. **真改 4 文件**（server.py / api.ts / StockDetailDrawer.tsx + 新增 SectorIndexList.tsx）全白名单；板块 4 表零触碰、生产库零写。

---

## 【交付】

- **任务对应**：DS-DEV-070 板块族展示（系统线，PM 派单；索引 #574）
- **线别**：系统线
- **改了什么**（git 改动文件清单，3 改 + 1 新增，全白名单）：
  - `web/server.py`：`@app.get("/api/sector")` sector(code, mode, offset, limit)——mode=stock 行业路径（stock_industry tdx/sw 三级）+ 概念 JOIN 全列；mode=index zs_index 分页（offset/limit 钳制 [0,∞)/[1,200]）+ total + MAX(snapshot_date) as_of
  - `web/src/api.ts`：`sector` 方法（industry/concepts/list/total/as_of 类型，模板字面量）
  - `web/src/components/common/StockDetailDrawer.tsx`：sectorData state + 并行拉取 + 新增「板块」tab（行业卡+概念 Tag 全列+脚注）+ 挂载 SectorIndexList
  - `web/src/components/common/SectorIndexList.tsx`（新增）：板块指数分页列表（page state、PAGE_SIZE=20、as_of Tag、事实口径脚注、R1 点位缺数据源注记）
- **怎么验收**：§一 端点实测；§二 tab 渲染；§三 R1~R3；§四 build
- **自查结果**：端点 3 场景全过；tab 渲染 5 项全过；build EXIT=0
- **数据口径声明**：端点仅只读查询；概念全列不禁截断（sz.302132 42 个全显）；source_tag/vendor/snapshot_date 如实标注（tdx_local 等）；行业/概念无数据如实 null/空态
- **指标来源声明**：本轮**未动指标计算**——板块为事实归属关系（membership JOIN），zs_index 仅块名/代码/快照日；**禁板块轮动/资金流向类推断文案**（剥离免责句后 `轮动预测|资金流向解读|看好|建议关注` = 0 命中）
- **未成交/未执行记录**：N/A（展示层功能）
- **遗留/风险**：见 §六（1 项如实登记）

---

## 一、端点实测（data/dsdev070/sector_evidence.txt）

```
stock sz.302132: 行业=装备制造/航空 · 申万 国防军工/航空装备Ⅱ · source=tdx_local 快照=2026-11-11 ✅
概念 42 个（全列）· 样本: 国防军工(880507,tdx_local) | 低空经济(880522,tdx_local) | 商业航天(880548,tdx_local) ✅
index: total=604 · as_of=2026-12-02 · 分页5条 · 首条=880081/轮动趋势 ✅
R1 无概念 sh.601206: industry=true · concepts=0（无概念如实 0）✅
```

## 二、板块标签 tab 渲染实测（截图 sector_tab.png 243583B）

```
tab: 行业=✅ 概念=✅ 指数列表=✅ as_of标注=✅ 无推断文案=✅
摘录：所属行业（source: tdx_local · 快照 2026-11-11）通达信：装备制造 / 航空 申万：国防军工 / 航空装备Ⅱ / 航空装备Ⅲ
      所属概念板块（42 个，全列展示）国防军工 低空经济 商业航天 …（Tag hover 可见 code/vendor/source）
      板块指数速览 2026-12-02（快照）…
```

## 三、反例门槛（实测）

| # | 反例输入 | 期望 | 实测 |
|---|---|---|---|
| R1 | 无概念映射的股票 | 标签区如实空态，禁 mock | sh.601206 → concepts=0，UI「该股无概念映射（如实空态）」✅ |
| R2 | 改 token 值/写库/业务逻辑 | git diff 零命中 | git diff 仅 4 白名单文件；styles.css 零改、板块 4 表零触碰、生产库零写 ✅ |
| R3 | 板块轮动/资金流向推断文案 | 判 FAIL | 剥离两处免责声明句后 `轮动预测\|资金流向解读\|看好\|建议关注` = 0 命中 ✅（首轮误报系免责声明句自含关键词，同 069 自指误报，作用域修正后复核通过） |

## 四、build

`npm run build` EXIT=0

## 五、取证

`data/dsdev070/`：sector_evidence.txt 601B / sector_tab.png 243583B（全非零）

## 六、遗留/风险（1 项如实登记，不阻断）

1. **「快照点位」无数据源**：zs_index 实测仅 4 列（block_code/block_name/source_tag/snapshot_date，604 行全 880xxx、快照统一 2026-12-02），**库内无点位/close 字段**——派单 §一.2 提到的「快照点位」无数据源。按 R1 禁造数，`SectorIndexList.tsx` 如实只呈现板块名/代码/source/as_of，**不编造点位数值**（组件注记 + UI 脚注「库内无点位列，如实不展示点位数值」）。点位字段入库后另行单接。

---

*开发 · 2026-12-06 · DEV-065 · DS-DEV-070 交付（板块族展示）· 待 PM 受理（R11 预取 DS-QA-222）*
