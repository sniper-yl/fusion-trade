# 交付 DS-DEV-026 · 前端 MVP 启动：环境配置 + 服务启动 + 页面验证

【交付】
任务对应：DS-DEV-026（索引 #456，PM-698 派单）——把已完成的 React 前端 + FastAPI 后端跑起来并验证产品第一批 [盘后] MVP 核心页面
线别：系统线

## 一、改了什么（git 改动文件清单，零代码改动）

| 文件 | 性质 | 说明 |
|---|---|---|
| `requirements.txt` | 修改（+4 行） | 补登 web 层依赖 3 行：`fastapi>=0.110`、`uvicorn[standard]>=0.29`、`pydantic>=2.7`（L8-10）+ 来源注记 1 行（L13） |
| `scripts/start_web.sh` | 新增 | 可选交付（派单 §五.3）：封装启动检查（uvicorn/dist 缺失时给出修复命令）+ 从仓库根拉起 uvicorn |
| `web/dist/` | 重建 | `npm run build` 产物；**与 QA-030 复核记录的产物 hash 逐字节一致**（`index-Bj3HhQHg.js` / `index-CfN4y5mt.css`），git 零 diff |
| `.venv/`（不入 git） | 环境安装 | uv pip 装入 fastapi==0.165.0 / pydantic==2.14.4 / uvicorn==0.54.0 及传递依赖（starlette/uvloop/websockets/watchfiles 等） |
| `web/node_modules/`（不入 git） | 环境安装 | `npm install` 178 包 |
| `data/dsdev026/`（不入 git） | 取证 | 15 件：9 张页面截图 + 3 张空白页签取证截图 + uvicorn 启动日志 + 截图脚本 shot.js/shot2.js |

**零代码改动实证**：`git status` 显示 `web/server.py`、`web/src/*`、`src/**` 均无改动（派单禁止事项 1 遵守）。环境注记：`.venv` 由 uv 管理（pyvenv.cfg `uv = 0.13.10`）**无 pip**，安装走 `uv pip install --python .venv/bin/python`——`start_web.sh` 已内置该提示。

## 二、怎么验收（可运行、可点击、可复核）

1. **一键启动**：仓库根执行 `./scripts/start_web.sh` → 浏览器打开 `http://127.0.0.1:8000`
2. **健康检查**：`curl http://127.0.0.1:8000/api/health` → HTTP 200，返回（19:51:22 实测）：
   ```json
   {"status":"ok","line":"系统线 · 盘后单管线","service":"FastAPI + Uvicorn","prod_db_mode":"read-only (file:...?mode=ro + query_only)","sim_db":"data/fusiontrader_sim.db","universe_included_rows":320619,"verification_status":"未验证 · 仅供研究参考","timestamp":"2026-11-28T19:51:22"}
   ```
   注：派单 §2.3 示例写 `"service":"fusiontrader-mvp"`，实际代码返回 `"service":"FastAPI + Uvicorn"`、`"line":"系统线 · 盘后单管线"`——以 `web/server.py` L88-99 实际为准（本单不改码），关键字段 `status=ok` + HTTP 200 达标。
3. **页面**：7 页签逐个点开，对照派单 §2.3 清单（结果见 §三）
4. **复核取证**：`data/dsdev026/`——截图 12 张（01~10 命名见目录）、`uvicorn_startup.log`、复跑脚本 `shot.js`/`shot2.js`（需 `NODE_PATH` 指向装有 playwright-core 的目录 + chromium headless shell）

## 三、自查结果（7 页签实测 vs 派单 §2.3 验收清单）

| # | 页面 | 派单预期 | 实测结果 | 判定 |
|---|---|---|---|---|
| 1 | 标的池（成分股列表） | 全市场列表 + 市值筛选可用 | 调仓期 2026-11-20、股票池累计去重 **4,612**、本调仓期成分 **2,731**、分页每页 20；`cs_mv_30e_200e_hs_v1`（30亿-200亿规则）列在场；调仓期下拉 + 按代码检索可用 | ✅（数字偏差见 §五.3） |
| 2 | 盘后选股 | 点按钮返回 run_id / n_codes / n_factors | **实跑成功**：run_id=`PC-20261128195759`、数据截止日 2026-11-27、参与标的 30、因子项数 23、权重口径「全因子等权 1/N」；原始因子值表格渲染正常 | ✅ |
| 3 | 建议页 | 显示最新选股结果（16 条历史） | **页签空白**：仅菜单+页脚，0 次组件渲染 | ❌ 缺陷 F-1（§五.1） |
| 4 | 模拟交易 | 可录入成交、查看持仓（18 条历史） | **页签空白**（同 F-1）；API 层独立验证 `/api/sim/trades` → 200、count=**61** 条真实成交记录 | ❌ UI 缺 F-1；API ✅ |
| 5 | 复盘/IS | 显示 IS 四分解 | **页签空白**（同 F-1）；API 层独立验证 `/api/review` → 200、n_trades=61、含 delay/execution/fixed/opportunity 四成本字段 | ❌ UI 缺 F-1；API ✅ |
| 6 | 标的全景 | 输入代码显示 K线+基本面+因子值 | `?code=sh.600519` 接收正常、五块布局齐（K线/分时/因子卡片/事件族/执行入口）渲染正常；**但数据为前端 mock 占位**（28.50 元价位明显非 sh.600519 真实值；点击后 0 次 API 调用证实数据内嵌前端） | ⚠️ 渲染 ✅ / 数据 mock（QA-030 A-1 已知限制延续） |
| 7 | 健康检查 | 返回约定 JSON | HTTP 200 + JSON（见 §二.2） | ✅ |

**派单验收门槛 §三 对照**：①前端可编译 ✅（`tsc --noEmit` 过 + vite 4593 模块 20.05s）；②后端可启动 ✅（uvicorn 零报错、/api/health 200）；③**至少 5 个页面显示真实数据——未达（3/7）**：真实数据页面 = 标的池、盘后选股、（健康检查）；s14 页签框架渲染但未触发运行（该按钮会写模拟库，本轮按最小写入原则未点）；建议/模拟交易/复盘三页签因缺陷 F-1 空白；④生产库只读 ✅（见 §四）；⑤requirements.txt 三行 ✅（grep 实测 L8-10）。

## 四、数据口径声明 ← 必答

本轮**未动任何数据清洗/填充逻辑**，无 filled 标记涉及。写库事实如实登记：
- **生产库 `data/fusiontrader.db`：全程零写**。证据：库 mtime `2026-11-28 17:21:53` 早于本回合 uvicorn 启动（19:47）；浏览器全程网络取证 15 次 API 调用全为 GET + 1 次 POST（只读计算）；`server.py` 生产库路径全部经 `prod_ro()`（mode=ro + query_only），未绕过。
- **模拟库 `data/fusiontrader_sim.db`：1 行按设计写入**——`/api/postclose/run` 运行留证机制（server.py L216-231 注释「运行留证落独立模拟库（不写生产库）」）在 `postclose_runs` 表插入 run_id=`PC-20261128195759` 一行（source=simulated）。此为点击「运行一次盘后计算」按钮的设计行为，非生产库写入。

## 五、指标来源声明 ← 必答

本轮**未动指标计算**：未改 `indicators/`、未改 `src/factors/`、未改选股引擎判据/权重。页面展示的因子原始值来自现有 `src.selection.engine`（indicators/ 统一指标层产物，R4 合规）；前端为只读展示层，postclose 响应不含 score/rank/方向（派单 §五2 与 server.py §五2 一致）。盘后/实时双管线：本轮只涉盘后展示（单管线现状，R5 N-1 豁免口径不变）。

## 六、未成交/未执行记录 ← 必答

本轮**无新信号产生、无成交假设**：postclose 实跑返回 30 只标的的原始因子快照（内部信号 30 条按 server.py §五2 未对外输出、未生成计划单、未录入成交）；S14 自动模拟按钮未触发（会写模拟库，超出验证必需）；模拟库既有 61 笔历史成交（S14-20261107 等自动运行累计）与 5 次历史运行记录只读未碰。派单 §2.3-4「可录入成交」因 F-1 空白无法 UI 实测，录入 API（POST /api/sim/trades）未调用。

## 七、遗留/风险

1. **F-1 前端页签 key 不匹配缺陷（建议另立单修复，本单未改码）**：菜单 keys（`web/src/copy.ts` L10-18：`advice/sim/review`）与渲染开关（`web/src/App.tsx` L910-917：判 `monitor/trade/pnl`）不匹配 → 「操作建议 / 模拟成交回填 / 复盘盈亏」三页签点击后无任何组件挂载（浏览器取证：0 次渲染、0 次 API 调用）。`MonitorView`/`TradeView`/`ReviewView` 组件已实现但不可达；`App.tsx` 另有无菜单入口的 `quant` 分支。修复最小方案 = 两侧 key 对齐（改 copy.ts 或改 switch，二选一，归 PM 裁定派单）。
2. **标的全景数据为 mock**（QA-030 A-1 已知限制延续）：页面框架/交互完整，`?code=` 参数生效，但 K线/事件族/入选依据数字为前端内嵌占位，须数据端点单补齐（与 DS-AR-046 端点清单衔接）。
3. **`/panorama?code=xxx` 独立路径 404**：`App.tsx` L168/L416 `window.open('/panorama?code=…')` 打开的路径 server.py 未挂路由（实测 HTTP 404）；SPA 内页签路径可用。修复归属同 F-1 单（或 server 加 SPA fallback）。
4. **派单预期数字偏差登记（非缺陷，数据为真）**：①标的池「5563 只」实测为累计去重 4,612 / 本期 2,731（快照口径）；②trade_log「18 条」实测 61 条（11-07 S14 自动运行累计增量）。
5. vite 构建警告：bundle 2,010KB > 500KB 分包阈值（信息级，不阻断；优化归后续前端单）。
6. 服务运行态：交付时 uvicorn 仍在 127.0.0.1:8000 运行（PID 465945，日志 `data/dsdev026/uvicorn_startup.log` 零错误）；重启用 `./scripts/start_web.sh`。未注册任何开机自启/计划任务（超出本单范围）。
