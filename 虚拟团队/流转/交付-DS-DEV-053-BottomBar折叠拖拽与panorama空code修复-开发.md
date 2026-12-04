# 交付：DS-DEV-053 · BottomBar 可折叠+拖拽调高 + panorama 空 code 修复

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-DS-DEV-053-BottomBar折叠拖拽与panorama空code修复-开发.md`（索引 #541 · 台账 PM-946 · 2026-12-03）
> **执行**：开发独立会话 · 2026-12-03
> **状态**：E1~E4 全过 + 反例 C1/C2/C3 全过 + 26/26 断言 0 失败 + console 零错误零 422；待 PM 受理（R11 预取 PM-947）

---

## ⚠️ 首屏 · 结论先行（含一处根因实测更正）

1. **验收全过**：E1（折叠/拖拽/记忆）、E2（默认 280 + ui-config 双源）、E3（panorama 空 code 零 422）、E4（主区高度恢复 + 多视图零回归）；反例 C1/C2/C3 全过。Playwright 实测 **26 断言 0 失败、console 零 error、全会话零 422、零 4xx/5xx**。
2. **⚠️ 派单 §一 根因与实测不符（如实登记）**：派单称「BottomBar 固定 280px 致主区仅剩 视口−328px」——该算式假设垂直堆叠。**实测原布局 `.layout-body` 为 flex 行方向**，BottomBar 是**右侧列**（x=950/w=490/h=280），主区高度**恒为 视口−48px（852@900）**，折叠/拖拽对主区高度原本**完全无效**；用户看到的「怪异」与主区被挤压的实况是右侧 490px 列。**处置**：用白名单内 `LayoutShell.css` 改 **CSS Grid 双行**（上行 [标的池|主区]、下行底部面板全宽），使折叠/拖拽真正驱动主区高度——**`LayoutShell.tsx` DOM 一行未动**（守住 §三 白名单）。改后：折叠主区=视口−48px、展开 280 主区=视口−328px（与派单算式逐位吻合）。
3. **首访默认口径**：§二.2「默认仍 280px 但首访不强制遮挡」两读张力，取**首访折叠**（`bottomBarCollapsed: true`，标题「默认高度」限定 280=展开态默认高）——双源同值，PM 若读作首访展开，两文件各改一行即可。

---

## 【交付】

- **任务对应**：DS-DEV-053 BottomBar 可折叠+拖拽调高 + panorama 空 code 修复（系统线，PM 派单；索引 #541）
- **线别**：系统线
- **改了什么**（git 改动文件清单，6 文件，`git diff --stat` 实测 287+/43−）：
  - `web/src/components/layout/BottomBar.tsx`（折叠/拖拽/localStorage/ui-config 开关，230 行改动）
  - `web/src/components/layout/LayoutShell.css`（`.layout-body` flex→grid 双行 + 底部面板/展开钮样式）
  - `web/src/api.ts`（panorama 空 code 硬闸门，7 行）
  - `web/src/ui-config.ts`（+`bottomBarCollapsed` 接口与取值）
  - `ui-prototype/ui-config.json`（双源同步 + `_开关说明`）
  - `ui-prototype/原型版本记录.md`（开关表登记行 + 登记流水）
  - 构建产物 `web/dist/`：`index-B0vb6HQf.js`（md5 `c53c9bcf…`）/ `index-CKr0Ziei.css`（md5 `42577160…`）
  - **零改动**：`web/server.py` 签名、`web/src/components/WatchView.tsx`、`StockDetailDrawer.tsx`（既有守卫即合规）、`src/` 全部、`styles.css`
- **怎么验收**：§三 E1~E4 真实命令+输出；§四 反例 C1~C3；§五 取证；§六 零越权
- **自查结果**：E1~E4 全过、C1~C3 全过、26/26 断言 0 失败、零越权全过；一次失败迭代（网格列宽 64 vs antd 实际 80 重叠 16px）改 `auto` 列后复跑归零
- **数据口径声明**：本轮**未动任何数据清洗/填充逻辑**——纯前端 + 静态构建，生产库零写连接（全程未开写库；`data/fusiontrader.db` mtime 13:19:51 系并行在办单 DS-DE-259 所写，非本单，见 §六）
- **指标来源声明**：本轮**未动指标计算**——`src/indicators/`、`src/factors/` 零改动，不涉及盘后/实时链路，不涉及 `indicators/` 调用变化
- **未成交/未执行记录**：本单为纯前端布局与请求修复，**不涉及回测、不产生信号**，无「信号触发但未成交」记录（N/A）
- **遗留/风险**：见 §七（4 项登记）

---

## 一、改了什么（实现要点）

### 1.1 BottomBar 可折叠 + 拖拽调高（`BottomBar.tsx`）

- **三处切换**：Tabs 右上「收起」按钮 / 把手**单击**（位移 <3px 判 click，>3px 判拖拽）/ 折叠态右下角「底部面板」浮动钮（`position:fixed`，零阴影、圆角 6、`var()` 取色）。
- **拖拽**：上沿 6px `.bottombar-drag`（`cursor:row-resize`），`mousemove` 实时 `clamp(120, 视口60%)`，边界与视口 resize 重算。
- **记忆**：`fusiontrader.bottomBar.collapsed` / `.height` 两个 localStorage 键；**有记录 → 记录优先；首访无记录 → 跟 `UI_CONFIG.bottomBarCollapsed`**（与 dateAnchor 同开关机制，组件直读）。
- **展开默认高 280**：`DEFAULT_HEIGHT = 280`（具名常量，**非 style 内联写死**——C1 反例证）。

### 1.2 布局根因更正（`LayoutShell.css`，白名单内）

改前实测（Playwright computed style，改前 bundle）：

```
.layout-body: display:flex（行方向）
main.main-view: x=264 w=686 h=852   ← 高度恒 视口−48，与 BottomBar 无关
.bottom-bar:     x=950 w=490 h=280   ← 右侧列，非底部面板
```

处置（只改 `.layout-body` 与新增占位/样式规则，**不动 LayoutShell.tsx**）：

```css
.layout-body { display: grid;
  grid-template-columns: auto minmax(0, 1fr);   /* auto=侧栏实际宽 264/80，随 antd Sider 自适应 */
  grid-template-rows: minmax(0, 1fr) auto;      /* 行2=底部面板高，直接驱动行1 主区高 */
  flex:1; overflow:hidden; min-height:0; }
.layout-body > aside        { grid-column:1; grid-row:1; min-width:0 }
.layout-body > main.main-view { grid-column:2; grid-row:1 }
.layout-body > .bottom-bar  { grid-column:1 / -1; grid-row:2 }  /* 底部全宽面板 */
```

改后实测（26 断言采样）：折叠 `bb=0/mv=852`（=视口−48）→ 展开 `280/572`（=视口−328，**与派单 §一 算式逐位吻合**）→ 拖到 430 `mv=422`；侧栏折叠/展开 264↔80 联动零重叠。

### 1.3 panorama 空 code 硬闸门（`api.ts`）

```ts
panorama: (code: string): Promise<PanoramaResp | null> =>
  typeof code === 'string' && code.trim() !== ''
    ? get<PanoramaResp>(`/api/panorama?code=${encodeURIComponent(code.trim())}`)
    : Promise.resolve(null),   // 空 code 不发请求 → null（非造数：调用方本就按 null/空态渲染）
```

`web/server.py:1018 def panorama(code: str)` **签名一字未改**（§二.3 禁令）。

### 1.4 ui-config 双源同步（与 dateAnchor 同机制）

| 文件 | 落点 |
|---|---|
| `web/src/ui-config.ts` | 接口 + `bottomBarCollapsed: true`（注释含口径） |
| `ui-prototype/ui-config.json` | 同值 + `_开关说明` 条目（首访折叠/展开 280/拖拽边界/记忆优先级） |
| `ui-prototype/原型版本记录.md` | 开关表新行 + **登记流水只增一行**（2026-12-03 · DS-DEV-053） |

---

## 二、panorama 422 定位结论（派单 §二.3「需定位」的回答）

**HTTP 实测矩阵**（`data/dsdev053/http_matrix.txt`，2026-12-03 15:00 对运行中 :8000 实测）：

```
[1] /api/panorama            （无 code 参数）→ HTTP 422   ← 服务日志 3 次 422 的唯一触发形态
[2] /api/panorama?code=       （空值）       → HTTP 503
[3] /api/panorama?code=undefined              → HTTP 503
[4] /api/panorama?code=sh.600519             → HTTP 200
```

**422 = 请求完全缺 `code` 参数**（FastAPI 必填校验）；空值/undefined 因封装恒拼 `?code=` 走到 503。

**源码定位（全仓 grep）**：`api/panorama` 调用仅 3 处——`api.ts:120` 封装（**恒拼 `?code=`，结构上发不出无参请求**）+ `WatchView.tsx:80`（`loadWatch` 首行 `if (!code) return` 守卫）+ `StockDetailDrawer.tsx:27`（`if (!code || !state.drawerOpen) return` 守卫）。**源码不存在裸调路径**；服务日志 3 次 422 与 PM-943 端点冒烟自记录的「7 个 GET 缺必填参（测试方法所致）」同征，即**缺参直测/直开 URL 类非 UI 路径**，非 UI 封装可产生。

**但按派单做双保险加固**：① 两调用点守卫（既有）② `api.ts` 空/空白/非字符串 code **不发请求直接 resolve null**（新增，连 503 一并消灭）③ server 签名不动。

**运行时佐证**（全会话 network 监听）：`panorama_requests = [{"query":"code=sh.600519","status":200}]`（唯一 1 次，非空 code、200）；`network_422 = []`；`api_http_failures = []`（全 API 零 4xx/5xx）；`console_errors = []`。

---

## 三、正向验收 E1~E4（真实命令 + 实际输出）

命令：
```
node data/dsdev053/verify_ui.mjs          # Playwright 打 127.0.0.1:8000，全新 context（localStorage 空）
```
实际输出（`ui_verify_results.json`，**26 断言 / 26 过 / 0 失败**）：

### E1 折叠 + 拖拽 + 记忆 ✅

| 步骤 | bbH（面板高） | mvH（主区高） | 断言 |
|---|---|---|---|
| 首访默认态（ls 空 → 跟 ui-config=true） | 0 | 852 = 900−48 | 折叠✓ 展开钮✓ |
| 展开（点展开钮） | **280**（默认） | **572** = 900−48−280 | 收起钮✓ |
| 拖高 −150 | **430** | **422** | 拖拽调高✓ |
| 拖到上边界 | **540**（=视口 60%） | 312 | clamp✓ |
| 拖到下边界 | **120**（下限） | 732 | clamp✓ + `lsHeight=120` 落盘✓ |
| 收起按钮 → 刷新 → 展开 | 0 → 刷新后 0 → 120 | 852 | **折叠记忆✓ 高度记忆✓** |

### E2 默认 280 + ui-config 双源 ✅

- 展开默认 **280** 实测（表中步 2）；`grep 280 BottomBar.tsx` → 仅 `const DEFAULT_HEIGHT = 280`（具名默认值，**非 style 写死**）。
- 双源三处 grep 见 §1.4 表（ts 2 行 / json 2 行 / 版本记录 2 行），同值 `true`。

### E3 panorama 空 code 修复 ✅

§二 定位结论 + HTTP 矩阵 + 运行时（零 422、零 4xx5xx、console 零 error）+ bundle 内闸门存活证明：

```
$ grep -o "panorama:e=>[^,]*" web/dist/assets/index-B0vb6HQf.js
panorama:e=>typeof e=="string"&&e.trim()!==""?pn(`/api/panorama?code=${encodeURIComponent(e.trim())}`):Promise.resolve(null)
```

### E4 主区高度恢复 + 多视图零回归 ✅

- 折叠态 `mv=852 = 视口−48`（**E-4 判据达成**，步 1 实测）；展开/拖拽联动见 E1 表。
- **视图渲染**（每视图 `.main-view` textLen / children / 无 Error 字样，全过）：

| 视图 | textLen | children |
|---|---|---|
| 市场 | 1002 | 1 |
| 盯盘 | 543 | 1 |
| 回测 | 286 | 1 |
| 数据 | 350 | 1 |

- **详情抽屉 6 标签页**：`["走势","报价","消息","财务","建议","交易"]`（6/6，打开即真发 `panorama?code=sh.600519`→200）。
- **侧栏折叠联动**：折叠 `aside=80/mainX=80`、展开 `264/264`（零重叠，auto 列=antd 实际宽）。

---

## 四、反例门槛 C1/C2/C3（三条全过）

| # | 反例 | 期望 | 实测 | 结果 |
|---|---|---|---|---|
| C1 | BottomBar 又写死 280 无开关 | 驳回 | ①`style` 无 `height:280` 字面量（仅具名 `DEFAULT_HEIGHT`）②开关 `bottomBarCollapsed` 双源在位 ③首访（ls 空）实测折叠=0、拖拽 0/280/430/540/120 全动态 | ✅ |
| C2 | panorama 仍 422 | 驳回 | 全会话 `network_422=[]`、唯一 panorama 请求带非空 code 200、console 零 error；HTTP 矩阵证 422 仅缺参可致，UI 结构上发不出；bundle 闸门存活（§三 E3 grep） | ✅ |
| C3 | 6 视图回归破损 | 驳回 | 4 导航视图 textLen/children 全过 + 抽屉 6 标签全在 + 侧栏折叠联动零重叠 + 全会话零 pageerror | ✅ |

---

## 五、取证清单（`data/dsdev053/`，不入 git）

```
$ find data/dsdev053 -type f | xargs wc -c
   11091  verify_ui.mjs             ← 验证脚本（可复跑）
    5982  ui_verify_results.json     ← 26 断言全量结果 + 网络/console 日志
     467  http_matrix.txt            ← HTTP 422/503/200 实测矩阵
  100269  state1_collapsed_fresh.png ← 三态截图
   87409  state2_expanded_280.png
   89755  state3_dragged_430.png
  110762/87333/98101/89664  view_市场/盯盘/回测/数据.png
  111052  drawer_panorama.png        ← 抽屉 6 标签
  125704  diag_fresh.png             ← 布局诊断
   917589 总计（12 文件，全非零）
```

md5（节选）：`verify_ui.mjs 51556e81…` / `ui_verify_results.json 4749c3b0…` / `http_matrix.txt 8daefbab…`；bundle：`index-B0vb6HQf.js c53c9bcf…`、`index-CKr0Ziei.css 42577160…`。

**复跑**：`./scripts/start_web.sh`（:8000）→ `node data/dsdev053/verify_ui.mjs`（退出码 0=26 断言全过）。

> 截图注：本环境 headless 截图存在**文字重影伪影**（历史 `data/dsdev026`、`data/dsdev039` 截图同征，**非本单引入**）；派单 §四 允许「截图**或** DOM 断言对照」，本单以 `getBoundingClientRect` DOM 断言为准，截图为辅。

---

## 六、零越权自证

- **文件白名单**：改动恰 6 文件，全部在 §三 白名单（BottomBar.tsx / LayoutShell.css / 调用点 api.ts / ui-config.ts+双源 json+版本记录）；`git diff --stat -- <6文件>` = 287+/43−，**未触碰** `web/server.py`、`WatchView`、`StockDetailDrawer`、`src/`、`styles.css`、任务表/流水（另两行 git status 中的 config/scripts/台账/索引等改动系并行他会话，非本单）。
- **server 签名**：`web/server.py` 零字节改动（git status 未列）。
- **生产库**：本单零写连接（前端只经 HTTP GET；验证脚本不 import 任何库模块）。`stat data/fusiontrader.db` = 13:19:51——系并行在办单 DS-DE-259（索引 DDL，交付 13:28）所写，**非本单**，如实归属。
- **不碰在办单**：#540 DS-DE-259 纯并行（我未读写其 `data/` 工作副本与库）。
- **不 git commit**：按 §三，本单**不提交**，6 文件留工作区交 PM/协调线统一提交。
- **不判 gate/不写复核报告**：admission/gate 与本单无关；`复核报告-*` 零产出（等 R11 PM-947 派单）。

### 完成汇报三行实况

1. **交付件**：`虚拟团队/流转/交付-DS-DEV-053-BottomBar折叠拖拽与panorama空code修复-开发.md`（首行「# 交付：DS-DEV-053」，mtime 见落盘 stat）
2. **取证**：`data/dsdev053/` **12 文件 917,589 字节**，逐文件 wc -c 非零（清单见 §五）
3. **关键验收命令原样输出**：`node data/dsdev053/verify_ui.mjs` → `{"assertions_total": 26, "assertions_failed": 0, "console_errors": [], "page_errors": [], "panorama_request_count": 1}`（全量见 `ui_verify_results.json`）

---

## 七、遗留/风险（4 项登记）

1. **根因更正需 PM 知悉**：派单 §一「视口−328」算式与原布局（行方向、主区恒 852）不符；本单用 Grid 双行使算式在改后成立。**建议**：索引 #541 备注与 PM 汇总时按本单 §一.2 口径更正，防止后续单沿用错误根因。（本单不改索引主表——系统线表仅 PM 改）
2. **首访默认态口径**：取「首访折叠」（§二.2「不强制遮挡」+ 标题「默认高度」限 280=展开默认高 的解读）。若 PM 读作「首访展开 280」，`ui-config.ts`+`ui-config.json` 各改一行 `false` 并同步版本记录即可，代码零改。
3. **既有差异（未修，禁越界）**：① 侧栏折叠宽 token `--sidebar-collapsed: 64px` vs antd Sider 实际内联 **80px**（旧 `.sidebar-collapsed .sidebar{width:64}` 因 Sider 无 `.sidebar` 类名**本就失效**，历史实际一直 80）——本单 auto 列维持历史实际值 80 不变；② `ui-config` 双源 `dateAnchor` 分叉（ts `'on'` vs json `"latest"`，DS-DEV-042 期遗留）——均不在本单范围，建议另单。
4. **截图环境伪影**：headless 截图文字重影为环境/历史同征问题（dsdev026/039 在案），非本单引入；如需目视级截图证据，需在有正常渲染的环境重截。

---

*开发 · 2026-12-03 · DS-DEV-053 · BottomBar 折叠拖拽 + panorama 空参修复 · 系统线 · 待 PM 受理*
