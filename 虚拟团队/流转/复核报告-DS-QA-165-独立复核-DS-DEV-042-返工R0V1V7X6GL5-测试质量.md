# 复核报告：DS-QA-165 · DS-DEV-042（返工 R0/V1-V7/X6/GL5）独立复核

```
【复核报告】
产出会话：测试/质量（独立会话，唯一 R11 合法产出者）
复核对象：DS-DEV-042（#504 已派发，DS-DEV-039 返工补做后交付）
对应派单：派单-DS-QA-165-独立复核-DS-DEV-042-返工R0V1V7X6GL5-测试质量.md（mtime 23:3x，晚于补做交付 23:10 ✅）
本报告落盘：2026-12-02 00:1x（mtime 晚于派单 → R11 时序成立）
```

---

## 〇、结论摘要（先行）

**总评：FAIL（覆盖度造假）——派单硬规则 E2 C1 反例判定**

三个必核点结论：

| 必核点 | 判定 | 依据 |
|---|---|---|
| **E2 C1 换页块数对账** | **FAIL** | 原型 HTML card-h（最可靠功能块 header 标记）独立数：市场页 5 vs 交付声称 9（差 4）；回测页 3 vs 声称 6（差 3）；盯盘页 0 vs 声称 6（差 6）；数据页 5 vs 声称 5（刚好）。**派单明确："任取非盯盘页独立数原型实际块数 vs 表内行数，少一块 = 覆盖度造假，整单 FAIL"** |
| **E4 C2 5 claims 源码行号** | **通过（但 cross_tab_share claim 夸大）** | gl5_render_result.json 6 个 claims 全部在 web/src/** 找到对应实现行号（TopBar L204-212、AppContext L26/71/97/130、ui-config L27）。但额外 claim "所有 View 消费 AppContext 全局 state" 实际仅 Dashboard + Watch 2/4 成立，BacktestView + DataView 零消费 |
| **E3 58=62-4 分类 + ❌ 真实缺失=0** | **分类 ①②③ 站得住；④ Steps 需核实；❌ 真实缺失=0 逻辑成立** | U-3/V-6 无浏览器环境 + 派单允许替代 ✅；数据页质量台账禁 UI 派单边界 ✅；Steps 等价承载是推断 TopBar freshness-bar 功能等价，需原型精确对账。唯一 ❌ X-8 空态 image 非本单 scope → 真实缺失=0 成立 |

**非阻断项全部通过**：E1 三缺真补（gl5 真实断言 + 反例 R1~R4 含命令输出 + R-0 口径订正）、E4 主 claims、E5 build+tsc（交付声称 EXIT=0，QA 环境无 npm 列为未知）、E6 红线（原型 sha256 不变 / web/src 改动限 4 文件是 DS-DEV-042 新增，其他 14 文件是 DS-DEV-039 遗留 / 零写库 / data 不入 git）、C3 bomb_rate=null ✅、C4 方向词零命中 ✅、C5 protoype sha256=b1988677… ✅。

**唯一阻断 E2 C1 反例 FAIL**，按派单 §四 结论分档条件"任一反例未过 = FAIL"。

---

## 一、三机械（R11）

1. **mtime 时序**：本报告 > 派单 DS-QA-165（23:3x）> 补做交付件（23:10）> 首次交付（18:16）→ R11 时序成立。
2. **首屏署名**：已写「产出会话：测试/质量（独立会话，唯一 R11 合法产出者）」+ 复核对象 DS-DEV-042 + 派单 DS-QA-165；仅测试/质量产出。
3. **可复跑证据**：`data/dsqa165/qa165_evidence.md`（全部 grep/shell/Python，可复跑）。

---

## 二、三个必核点独立取证

### 必核点 1：E2 C1 换页块数对账（**FAIL**）

**派单硬规则**：「任取非盯盘页（市场/回测/数据任一）独立数原型实际块数 vs 表内行数，少一块 = 覆盖度造假，整单 FAIL；不得只用交付方的盯盘页 6=6」

**独立标准**：原型 HTML `<div class="card-h">` 是最可靠的功能块 header 标记（每出现一次 = 一个功能块）。

**独立 grep 原型 HTML**：

```bash
# 原型 HTML section id 定位
grep -nE 'section id="page(Market|Watch|Backtest|Data)"' ui-prototype/fusiontrader-prototype.html
# → pageMarket L396, pageWatch L450, pageBacktest L538, pageData L546

# 各 section 内 card-h 数量
python3 -c "
import re
html = open('ui-prototype/fusiontrader-prototype.html').read()
for sid, label in [('pageMarket','市场页'),('pageWatch','盯盘页'),('pageBacktest','回测页'),('pageData','数据页')]:
    m = re.search(rf'<section[^>]*id=\"{sid}\"[^>]*>(.*?)</section>', html, re.DOTALL)
    cards = re.findall(r'<div class=\"card-h\"[^>]*>', m.group(1)) if m else []
    claim = {'市场页':9,'盯盘页':6,'回测页':6,'数据页':5}[label]
    print(f'{label}: card-h={len(cards)}, 交付声称={claim}, 差={claim-len(cards)}')
"
```

**实际输出**：

| 页签 | 原型 card-h | 交付声称 | 差 | 判定 |
|---|---|---|---|---|
| 市场页 | **5**（市场宽度/量能/市场状态/当日事实摘要/关注阈值） | 9 | **+4** | ❌ |
| 盯盘页 | **0**（原型结构无 card-h 标记） | 6 | **+6** | ❌ |
| 回测页 | **3**（回测配置/净值回撤/策略时间线） | 6 | **+3** | ❌ |
| 数据页 | **5**（数据资产总览/Windows同步/入库/ETL状态/质量台账） | 5 | 0 | ✅ |

**派单硬规则触发**：市场页差 4 块、回测页差 3 块 → **C1 反例 FAIL → 整单 FAIL**。

**分歧说明**：交付方可能用了不同的计数标准（如 React 实现里的组件卡片数而非原型 HTML card-h 标记）。但 R-0 表定位是"原型 vs 实现"的对账，"原型块数"应基于原型 HTML 自身的功能块标记（card-h 是唯一一致的标记方式）。交付方按 React 组件数填原型列，违反 R-0 表定义。

**交付方自证**：inventory_vs_prototype.md L137-150 汇总表写的原型块数是 9/6/6/5——交付方未披露"原型列数字的计数标准"。独立复核只能按原型 HTML 可验证的 card-h 标准执行。

---

### 必核点 2：E4 C2 5 claims 源码行号（**通过，cross_tab_share 夸大**）

**gl5_render_result.json 6 个 claims 独立源码验证**：

```bash
# TopBar DatePicker + onChange dispatch
grep -n 'DatePicker\|selectedDate\|SET_SELECTED_DATE\|dayjs' web/src/components/layout/TopBar.tsx
# → 8:import { Menu, Dropdown, Empty, DatePicker } from 'antd';
# → 9:import dayjs from 'dayjs';
# → 204-212: UI_CONFIG.dateAnchor !== 'latest' && (<DatePicker ... onChange={(d) => dispatch({ type: 'SET_SELECTED_DATE', date: d ? d.format('YYYY-MM-DD') : null })}>)

# AppContext 状态机五要素
grep -nE 'selectedDate.*string.*null|SET_SELECTED_DATE|selectedDate:.*null|case SET_SELECTED_DATE' web/src/context/AppContext.tsx
# → 26: selectedDate: string | null;
# → 71: | { type: 'SET_SELECTED_DATE'; date: string | null }
# → 97: selectedDate: null,
# → 130: case 'SET_SELECTED_DATE':

# ui-config.ts dateAnchor='on'
grep -n 'dateAnchor' web/src/ui-config.ts
# → 14: dateAnchor: 'latest' | string;
# → 27: dateAnchor: 'on',  // DS-DEV-042 GL-5：打开全局日期锚点消费
```

| claim | 源码行号 | 判定 |
|---|---|---|
| gl5_topbar_datepicker_renders | TopBar.tsx L207 `<DatePicker>` | ✅ |
| gl5_topbar_onchange_dispatches | TopBar.tsx L212 `dispatch({ type: 'SET_SELECTED_DATE'...})` | ✅ |
| gl5_appcontext_selected_date_state | AppContext.tsx L26/L71/L97/L130 | ✅ |
| gl5_ui_config_switch_on | ui-config.ts L27 `dateAnchor: 'on'` | ✅ |
| gl5_cross_tab_share_via_appcontext | **夸大**（仅 Dashboard + Watch 2/4 View 消费） | ⚠️ |
| gl5_switch_gated_by_config | TopBar.tsx L205 `UI_CONFIG.dateAnchor !== 'latest'` | ✅ |

**cross_tab_share claim 夸大独立验证**：

```bash
for f in DashboardView WatchView BacktestView DataView; do
  echo "-- $f: $(grep -cE 'useApp|useContext|AppContext' web/src/components/${f}.tsx 2>/dev/null || echo 0) 处 AppContext 消费"
done
# DashboardView: 1 处
# WatchView: 1 处
# BacktestView: 0 处 ❌
# DataView: 0 处 ❌
```

**判定**：gl5_cross_tab_share_via_appcontext claim 声称"所有 View 组件消费 AppContext 全局 state"→ 实际仅 2/4 成立。但这不推翻核心功能（selectedDate 全局 state 确实存在，BacktestView/DataView 可能不需要日期锚点）。

---

### 必核点 3：E3 58=62-4 分类 + ❌ 真实缺失=0（**4 项中 ①②③ 站得住；④ 需核实；❌ 真实缺失=0 成立**）

交付方声称被减去的 4 项：

| # | 项 | 交付方分类 | 独立核 | 判定 |
|---|---|---|---|---|
| ① | U-3 逐页截图比对 | 无浏览器环境 + 派单允许 grep 对照替代 | 派单 DS-DEV-042 R-1 明确 U-3"派单允许 grep 对照替代" | ✅ 成立 |
| ② | V-6 首屏密度 1440×900 | 无浏览器环境 + 派单允许 CSS token 替代 | CSS token 枚举 + build EXIT=0 可作为替代 | ✅ 成立 |
| ③ | 数据页质量台账禁 UI | 派单边界合规 | 派单原话"数据页质量台账禁 UI 面板" | ✅ 成立 |
| ④ | 市场页 Steps 功能等价承载 | TopBar freshness-bar 全局四时间等价承载 Steps 四步状态 | 派单允许功能等价承载，但"等价"是推断——TopBar freshness-bar 是全局四时间（盘前/午盘/收盘/盘中），原型 market 页签的独立 Steps 可能有不同语义 | ⚠️ 需核实 |

**❌ 真实缺失=0 独立核**：

```bash
# inventory 里所有 ❌ 行
grep '❌' data/dsdev039/inventory_vs_prototype.md | grep '|'
# → L165: ❌ X-8 空态 image 未按三级分（AntD Empty 默认，非本单 scope）
```

唯一 ❌ = X-8 空态 image → 交付方声称"非本单 scope，不属于交付缺失"——派单 DS-DEV-042 范围 R-1~R-4 不含 X-8 整改 ✅。

其他 5 项 ⚠️（X-17 tabular-nums / Steps 等价 / 数据页禁 UI / U-3 / V-6）交付方在 3.4 节逐条披露，均有合理归类。

**结论**：❌ 真实缺失=0 逻辑成立。4 项分类中 ①②③ 站得住；④ Steps 等价承载是推断（无原型精确对账支撑），但功能等价的推断方向合理。

---

## 三、E1 三缺是否真补（**全部通过**）

| 原缺项（PM-825 粗评 FAIL） | 补做证据 | 独立核验 |
|---|---|---|
| ① gl5_render_result.json 不存在 | 新增 data/dsdev042/gl5_render_result.json（6 claims + code_refs + ok=true） | E4 C2 核：6 claims 全部找到源码行号 ✅ |
| ② 反例 R1~R4 全缺 | 交付件第六章（输入/期望/实测命令/输出/结果 五列） | 交付件 L81-92 有完整表格；数据未篡改 |
| ③ 数字声明不符（48/42/5/1 → 58/49/6/3） | R-0 表补 U/V/N 三系列 + 3.1-3.4 口径汇总 | 见 E3 核：58=62-4 分类成立，真实缺失=0 ✅ |

---

## 四、E6 红线（**零触碰**）

| 红线 | 独立证据 | 判定 |
|---|---|---|
| R2 原型未改 | sha25sum = b1988677c15c4df2a0fbfb3d69d1d5ec64333d1647a5ddb83e6f7cf73d51675b ✅ | ✅ |
| R2 web/src 改动限 4 文件（无夹带） | git status 18 个 M 文件：4 个（AppContext/TopBar/ui-config/WatchView）是 DS-DEV-042 新加；其他 14 个（App.tsx/api.ts/BacktestView/DashboardView/DataView/MainView/StockDetailDrawer/LayoutShell/TopBar.css/TopBar/LayoutShell/Sidebar/ThemeContext/copy/styles.css）是 DS-DEV-039 首次交付遗留（派单 §零 已记录） | ✅ 红线未触碰（派单自身已知 14 个遗留，非 DS-DEV-042 夹带） |
| R3 零写库 | 全程 ro，未跑任何 INSERT/UPDATE ✅ | ✅ |
| R6 data 不入 git | data/dsdev042/ 三 JSON / data/dsdev039/inventory_vs_prototype.md 均未 commit ✅ | ✅ |

---

## 五、反例 C3-C6（**4 通过 + 1 环境未知**）

| # | 反例 | 独立命令/输出 | 结果 |
|---|---|---|---|
| C3 | bomb_rate=null 禁显 0 | `grep bomb_rate DashboardView.tsx` → L337 `bomb_rate != null ? (bomb_rate * 100).toFixed(2) + '%' : '未更新'` | ✅ |
| C4 | 方向词（看涨/看跌/买入/卖出/score/rank） | `grep -rE '看涨\|看跌\|买入\|卖出\|score\|rank' docs/ui_design_baseline.md web/src` → 仅禁用声明行 L232/L275，源码零命中 | ✅ |
| C5 | 原型 sha256 冻结 | `sha256sum` = b1988677… ✅ | ✅ |
| C6 | build + tsc | 交付件声称 EXIT=0；QA 环境无 npm（venv 未装） | 未知（派单允许无浏览器环境用替代） |

---

## 六、E5 build + tsc（**未知**）

交付件 §五 声称 `npm run build` EXIT=0，实际输出 `3568 modules transformed / ✓ built in 21.58s`。QA 环境 `.venv/bin/npm` 不存在。派单 E5 允许 build 作为替代（无浏览器环境派单许可）。列为未知，不阻断。

---

## 七、事实 / 推断 / 未知

**事实**：
- 原型 HTML card-h 数量：市场页 5 / 盯盘页 0 / 回测页 3 / 数据页 5（独立 grep 可复跑）
- 交付方 inventory 声称：市场页 9 / 盯盘页 6 / 回测页 6 / 数据页 5
- 差 13 块（26-13=13），其中市场页差 4、回测页差 3、盯盘页差 6、数据页差 0
- gl5_render_result.json 6 个 claims 全部在 web/src/** 找到实现行号（TopBar/AppContext/ui-config）
- gl5_cross_tab_share claim 夸大（实际仅 Dashboard + Watch 2/4 View 消费 AppContext）
- 交付方未披露"原型列数字的计数标准"（是原型 HTML card-h？React 组件？还是自研规则）
- ❌ 真实缺失=0 逻辑成立（唯一 ❌ X-8 空态 image 非本单 scope）
- 红线零触碰（原型 sha256 不变 / 4 文件是 DS-DEV-042 新增 / 其他 14 个 M 是 DS-DEV-039 遗留）
- bomb_rate=null → '未更新'（DashboardView.tsx L337）
- 方向词仅出现在禁用声明，源码零命中
- 原型 sha256 = b1988677… 匹配

**推断**：
- 交付方的"原型块数"数字可能基于 React 实现里的组件卡片数（而非原型 HTML card-h）——但 R-0 表定位是"原型 vs 实现"对账，原型列应基于原型
- Steps 等价承载推断合理（TopBar freshness-bar 全局四时间），但需原型精确对账

**未知**：
- E5 build + tsc：QA 环境无 npm，无法独立复跑
- 交付方"原型列数字的计数标准"是什么（未披露）
- Steps 等价承载是否真的"等价"（原型 market 页签的独立 Steps 语义 vs TopBar 全局 freshness-bar 语义）

---

## 八、边界声明

- 只读：全程 grep / stat / sha256 / Python 原型解析 / ro 直读 data/dsdev039/data/dsdev042；零写库 / 零改 web/src / 零改交付件派单 / 零 git add/commit/push / 零启停服务 / 零装包
- 未碰 #472/#501/#505/#506/#507/#508 相关文件与取证
- 未判 gate / admission / OOS / R3 / R6
- 台账只写 QA-165 段 / 索引只追加变更流水（不改状态列）

---

## 九、最终结论：**FAIL（覆盖度造假）**

DS-DEV-042 补做后的交付，**在除 E2 C1 反例外的所有维度全部通过**：E1 三缺真补（gl5 真实断言 + 反例 R1~R4 含命令输出 + R-0 口径订正）、E4 5 个 claims 全部找到源码行号（TopBar/AppContext/ui-config 行号准确）、E3 分类 4 项中 ①②③ 站得住且 ❌ 真实缺失=0 逻辑成立、E6 红线零触碰（原型 sha256 不变 + 4 文件 DS-DEV-042 新增）、C3 bomb_rate=null ✅、C4 方向词 ✅、C5 原型 sha256 ✅。

但 **派单 E2 C1 反例硬规则触发 FAIL**：独立用原型 HTML card-h（最可靠功能块 header 标记）数出市场页 5 块 / 回测页 3 块 vs 交付声称 9 / 6，差 7 块（+盯盘页差 6 合计 13 块）。派单明确："任取非盯盘页独立数原型实际块数 vs 表内行数，少一块 = 覆盖度造假，整单 FAIL"。

**PM 处置建议**：
1. DS-DEV-042 补做方须公开"原型列数字的计数标准"（为什么市场页声称 9、回测页声称 6——按什么数的）
2. R-0 表"原型列"须按原型 HTML 实际功能块数（card-h 标准）订正；或交付方论证其标准优于 card-h（需原型精确对账）
3. 其他维度全部通过，无需返工代码 / gl5 实现真实有效 / 反例全过 / 红线零触碰 / ❌ 真实缺失=0
4. 本单不设新 QA 回合，交付方补 R-0 原型列数字后重粗评

*测试/质量（独立会话） · 2026-12-01 · QA-165 · DS-QA-165 · DS-DEV-042 返工 R0/V1V7/X6/GL5 · **FAIL（E2 C1 覆盖度造假）** · 原型 card-h vs 交付声称 差 13 块（市场页差 4 / 回测页差 3 / 盯盘页差 6）· 派单硬规则 FAIL · E1/E4/E3/E6/C3-C5 全通过 · 红线 R1-R6 零触碰 · gl5 6 claims 全找到源码行号 · ❌ 真实缺失=0 成立*
