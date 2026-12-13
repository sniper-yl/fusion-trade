# 交付：DS-DEV-307 · DS-DEV-297 补件（板块 5 日动量表落地主仓）

> **产出会话**：开发（PM 主仓 `/home/super/workbuddy/fusion-trade`，非 worktree）
> **派单**：`虚拟团队/流转/派单-DS-DEV-307-DS-DEV-297补件-板块5日动量表落地主仓-开发.md`（索引 #631 · 立单 PM-1339 · 2026-12-13）
> **执行**：开发 · 2026-12-13 · 台账回合 **DEV-076**
> **结论**：**PASS_WITH_CAVEAT** — 表已接 `/api/sector/quad` 真数据（31 行 = 接口 count），「5日」列 31/31 逐行与 `ret_5d` 一致，两列排序升/降/三击还原全过，「趋势/相位」全「—」未补造，旧失实文案清零，请求数未增加；CAVEAT 1 条（空态未 live 触发）。

---

## 一、影响面声明回执（05 §十.1，与派单 §二逐项对照）

| # | 派单 §二 允许文件 | 实际改动 | 与声明一致 |
|---|---|---|---|
| 1 | `web/src/components/DashboardView.tsx` | **仅 2 个 hunk**：①`txtSort` 本地辅助函数（+13 行，HEAD 无此函数，patch 依赖它）；②「板块 5 日动量」卡整块（L579-595） | ✅ |

**禁止触碰清单零 diff 实测**：
- `web/server.py`、`web/src/api.ts` 本单**零改动**（`git diff` 中 api.ts 的 +22 行属 **DS-DEV-306** 的 `backtestParameterGrid()`，已在 DEV-075 交付待受理，非本单改动；本单对 api.ts 无任何 hunk）
- `src/`、`scripts/`、`data/`、`common/*`、`layout/*`、`views/*`、`styles.css`、`package.json`/lock 未触碰
- 同文件其它区块（情绪雷达 / 涨跌停细节 / 连板天梯 / 板块资金流 TOP / 概念热度榜 / 自选盯盘 / 三视图）**零改动**；工作区里 DashboardView 的其余 hunk 属在途 DS-DEV-304（评分位与广度说明）

**本单自身 hunk（`data/dsdev307/own_hunks.txt`）**：
```
@@ -57,2 +57,15 @@   + txtSort（文本序，缺失排最后，localeCompare zh-CN）
@@ -545,15 +579,17 @@  板块 5 日动量卡：dataSource []→quadItems；extra 加「· N 行业」；
                      四列改 quadName/quadRet5d 渲染 + 两列 sorter；趋势/相位保持 DSH；Note 新增
```

## 二、与原 patch（`流转/DS-DEV-296-297-298.patch` L175-199）的异同

| 项 | 原 patch | 本次落地 | 说明 |
|---|---|---|---|
| `dataSource` | `quadItems` | `quadItems` | 一致；复用象限图同一次请求，未新增 api 调用 |
| `rowKey` | `String(r?.industry ?? r?.name ?? r?.k ?? i ?? '')` | 同 | 一致 |
| `scroll` | `{ y: 230 }` | 同 | 一致 |
| 「行业」排序 | `txtSort(['industry','name'])` | 同 | **`txtSort` HEAD 没有，本单补齐**（模块级辅助函数，置于 `quadRet5d` 之后） |
| 「5日」排序 | 内联数值比较，null 排最后 | 同 | 一致 |
| 「趋势/相位」 | `render: () => DSH` + 注释「后端未提供，不补造」 | 同 | 一致 |
| 卡 extra | `斜率=加速度 · {quadItems.length} 行业` | 同 | 一致 |
| 表下 Note | patch 写 `ret_5d+fund_flow…` | 写 `ret_5d…`（不含 fund_flow） | 四列中没有资金流列，Note 只声明实际展示的字段，避免读者误以为表内含资金流；数据源端点名保留 |
| 旧空态文案 | 删除 | 删除（源码 grep 0 命中） | 一致 |
| 296 / 298 hunk | — | **未带入** | 按派单 R4 只落 297 这一段 |

## 三、验收证据（`data/dsdev307/`，全非零）

### E1 影响面
`diff_stat.txt` / `own_hunks.txt`：本单仅 `DashboardView.tsx` 2 个 hunk；`server.py` 零 diff；`api.ts` 无本单 hunk（+22 行属 306）。

### E2 落地（`assert_307.txt`）
```
卡 extra=「斜率=加速度 · 31 行业」 · 接口 count=31 · 渲染行数=31 · 一致=true
表头=["行业","5日","趋势","相位"]（列名列序与改造前逐字一致）
```

### E3 文案
```
源码 grep「板块指数无点位序列」= 0 命中（已删除）
新空态「暂无板块 5 日动量真实数据——如实空态（禁 mock）」源码在位=L586
数据源 Note 在位=L594（页面 innerText 命中=true）
```

### E4 数值逐行断言（脚本，非截图）
```
逐行一致=31/31
首 3 行=[["电子","-3.94%"],["通信","-3.83%"],["机械设备","-2.17%"]]
```
比对口径：行内「5日」文本 === `fmtPct(item.ret_5d)`（`ret_5d` 为 fraction，×100 保留 2 位、带符号），逐行按行业名反查接口 item。

### E5 排序（两列 × 升/降/还原）
```
5日：原序 -3.94%/-2.24% → 升序 -3.94%/+5.11%（单调升 ✅）→ 降序 +5.11%/-3.94%（单调降 ✅）→ 三击还原 ✅
行业：升序首3=["传媒","电力设备","电子"]（zh-CN 单调 ✅）→ 降序首3=["综合","有色金属","银行"]（单调 ✅）→ 三击还原 ✅
```

### E6 不补造
```
31 行 趋势/相位 全部为「—」=true · 任一行非空=0
```

### E7 不回归
```
/api/sector/quad 页面请求次数=1（象限图与动量表共用同一次；取证脚本自读 1 次不计）
同页 canvas 数=2（热力图 + 象限图均在位）· console errors=0
npm run build EXIT=0（✓ built in 20.76s，build.log）
```
（截图 `sec_page.png`，1920 视口「板块与自选」页）

## 四、反例自查（R1~R5）

| # | 反例 | 自查 |
|---|---|---|
| R1 为「趋势/相位」编造数值 | 两列恒 `DSH`（「—」），31 行全空实测 | ✅ |
| R2 改后端/加字段 | `server.py`、`api.ts` 本单零 hunk | ✅ |
| R3 顺手改同文件其它卡片 | 本单仅 2 个 hunk（见 §一） | ✅ |
| R4 带入 296/298 或别的 hunk | `own_hunks.txt` 只有 txtSort + 该卡两块 | ✅ |
| R5 改表头列名列序 | 表头实测 `["行业","5日","趋势","相位"]` 与改造前一致 | ✅ |

## 五、三必答

- **数据口径声明**：未动任何数据清洗/填充逻辑；未写库；未新增请求（复用象限图那一次）；`ret_5d` 为 fraction，按既有 `fmtPct` 口径 ×100 展示；缺失一律「—」，**未填 0**。
- **指标来源声明**：全部来自 `/api/sector/quad`（`stock_daily close D/D-5 + stock_industry.sw_l1`，接口自带 `verification_status=未验证 · 仅供研究参考`）；未接 `indicators/`，未改盘后/实时口径，未引入第三套复权口径。
- **未成交/未执行记录**：纯前端只读展示，不涉信号/回测，无未成交记录（N/A）。

## 六、CAVEAT（如实登记）

1. **新空态文案未 live 触发**：接口当前恒返回 31 行业，页面不会进入空态；新文案已落源码（L586）且旧文案已删，QA 可在接口返回空 items 时复验（未造数、未拦截响应）。
2. **「5日」排序的 null 分支未 live 触发**：31 行 `ret_5d` 均有值；`null` 排最后的比较分支已实现但无真实缺值样本，未造数验证。
3. **`scroll={{ y: 230 }}` 为固定表体高度**（沿用原 patch 设计），31 行需内部滚动；如需与密度变量联动可在后续单调整，本单按 patch 原样落地。

## 七、交付物与取证清单

- 代码：`web/src/components/DashboardView.tsx`（2 hunk，+26/−15 区域内）
- 取证 `data/dsdev307/`：`assert_307.txt`、`own_hunks.txt`、`diff_stat.txt`、`hunks.txt`、`grep_text.txt`、`build.log`、`sec_page.png`（191,453 B）
- 台账：回合 **DEV-076**
- R11 预取：DS-QA-282；结案预取：PM-1343

*开发 · 2026-12-13 · DEV-076 · DS-DEV-307 交付（PASS_WITH_CAVEAT · 空态/null 分支未 live 触发已登记）*
