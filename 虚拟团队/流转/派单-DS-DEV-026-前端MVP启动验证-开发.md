# 派单 DS-DEV-026 · 前端 MVP 启动：环境配置 + 服务启动 + 页面验证

| 项 | 值 |
|---|---|
| 单号 | **DS-DEV-026** |
| 索引条目 | **#456**（PM 派单后回写主表） |
| 台账回合 | PM-698（本派单回合） |
| 派发角色 | PM（系统线） |
| 承接角色 | 开发 |
| 性质 | **新单**（环境配置 + 服务启动 + 页面验证，零代码改动） |
| 前置 | `pre_dispatch_check.sh DS-DEV-026` → 新单无历史（索引无记录/无交付件属正常），人工判定三源一致 ✅ |
| 派单依据 | 用户 2026-11-28 拍板「选 A · 把前端跑起来」 |

---

## 一、任务目标（一句话）

**把已完成的 React 前端 + FastAPI 后端跑起来，浏览器打开 `http://localhost:<port>` 能看到选股建议、行情数据、复盘 IS 等产品第一批 [盘后] MVP 核心页面。**

**核心问题（三处）**：
1. **前端 `node_modules` 未安装**：`web/` 下无 `node_modules/`，无法编译
2. **后端 `fastapi/uvicorn/pydantic` 未安装**：`.venv` 只有数据层包（pandas/numpy/scipy/pytdx/baostock/akshare），web 层缺失，`server.py` 启动即报 `ModuleNotFoundError`
3. **`requirements.txt` 漏登 web 层依赖**：仅登记了 pandas/numpy/scipy/baostock/mootdx/pytdx/akshare，未包含 fastapi/uvicorn/pydantic

---

## 二、执行范围（限本节）

### 2.1 环境配置

| 动作 | 命令/位置 | 说明 |
|---|---|---|
| 安装前端依赖 | `cd web && npm install` | 生成 `node_modules/`（React 18 + antd 5.22 + echarts + pro-components） |
| 安装后端依赖 | `.venv/bin/pip install fastapi uvicorn pydantic[all]` | 装入 `.venv`（生产库路径不变，无代码改动） |
| 更新 `requirements.txt` | 追加 `fastapi>=0.110` / `uvicorn[standard]>=0.29` / `pydantic>=2.7` | 补登 web 层依赖，防环境重建再漏 |

### 2.2 服务启动

| 动作 | 命令/位置 | 验收 |
|---|---|---|
| 启动后端 | **仓库根**执行 `.venv/bin/uvicorn web.server:app --host 127.0.0.1 --port 8000`（模块路径 `web.server`，须从仓库根跑；server 内部 `DIST_DIR="web/dist"` 相对根目录） | `curl http://127.0.0.1:8000/api/health` 返回 200 |
| 构建前端 | `cd web && npm run build` → 生成 `web/dist/`，被后端 `StaticFiles` 挂载在 `/` | `web/dist/index.html` 重新生成（React 已就绪，vite 编译应无错） |
| 访问页面 | 浏览器打开 `http://127.0.0.1:8000`（prod，后端直接 serve dist） | 标的池页显示数据、盘后选股按钮可点、复盘 IS 页有历史交易记录 |
| 前端热更（可选，联调时） | `cd web && npm run dev`（vite 默认 5173，无代理配置——直连后端 8000 需自行加 proxy 或用 prod 模式） | 开发联调用，验收以 prod 模式 8000 为准 |

### 2.3 验证清单（浏览器实测）

| # | 页面 | 验收点 |
|---|---|---|
| 1 | **标的池** | 显示全市场股票列表（5563 只），市值区间 `[30亿, 200亿]` 筛选可用 |
| 2 | **盘后选股** | 点「运行盘后选股」按钮，后端返回 run_id、前端显示 n_codes/n_factors |
| 3 | **建议页** | 显示最新选股结果（16 条历史） |
| 4 | **模拟交易** | 可录入成交、查看持仓列表（trade_log 18 条历史） |
| 5 | **复盘/IS** | 显示 IS 四分解（延迟/成交/机会/固定成本） |
| 6 | **标的全景** | 输入股票代码（如 sh.600519），显示 K 线 + 基本面 + 因子值 |
| 7 | **健康检查** | `/api/health` 返回 `{"status":"ok","line":"system","service":"fusiontrader-mvp"}` |

---

## 三、验收门槛

| # | 判据 | 方法 |
|---|---|---|
| 1 | 前端可编译 | `npm run build` 成功、`dist/` 生成 |
| 2 | 后端可启动 | `uvicorn` 启动无报错、`/api/health` 返回 200 |
| 3 | 页面可打开 | 浏览器访问首页无白屏、标的池/建议/复盘等至少 5 个页面显示真实数据 |
| 4 | 生产库只读 | 全程 `file:...?mode=ro`，无写操作（`server.py` 已内置 `prod_ro()`，须确认未被绕过） |
| 5 | `requirements.txt` 补全 | `cat requirements.txt \| grep -E "fastapi\|uvicorn\|pydantic"` 三行存在 |

---

## 四、禁止事项

1. **不改前端/后端代码**：本单只做环境配置与服务启动，`web/server.py`、`web/src/*.tsx`、`src/selection/signals/trades/*.py` 一律不动（代码已完成，只缺环境）
2. **不写生产库**：`data/fusiontrader.db` 全程只读，模拟成交落 `data/fusiontrader_sim.db`（`server.py` 已内置）
3. **不碰策略线 gate / OOS**：本单纯系统线展示层，与 SL-AR-026 / SL-QA-106 无关
4. **不删/不改 `web/demo/`**：历史 demo 文件保留，本单只跑主页面
5. **不新增因子/指标/信号逻辑**：仅验证现有选股引擎输出，不改判据/权重

---

## 五、产出物

1. **服务可访问**：本地端口（8000/5173）可打开，截图 ≥3 个页面（标的池/建议/复盘）
2. **`requirements.txt` 更新**：追加 fastapi/uvicorn/pydantic 三行
3. **启动脚本**（可选）：`scripts/start_web.sh`（封装 venv/bin/uvicorn + npm run dev）
4. **交付件**：`虚拟团队/流转/交付-DS-DEV-026-前端MVP启动验证-开发.md`（含启动命令、端口、截图、`/api/health` 输出）
5. **台账回合**：DEV 段自取号（DEV-026）

---

## 六、时点

- 本单须在 **2026-11-29（周六）24:00 前**完成（给用户周末周末验证留窗口）
- 若 npm 安装超时/依赖冲突，立即报 PM，不得自行更换框架（如把 antd 改成 element-ui）
- 若 fastapi 安装报 Python 3.14 兼容性错，报 PM 裁决（可能需降级到 3.12 或升级 fastapi 版本）

---

## 七、参考（产品定义）

- 产品目标：沪深小盘股短线，持有 2–5 日，目标收益 10–15%
- 本单对应：产品定义 `纲领/02-产品定义.md` §3.4 可视化交易终端 [盘后] 第一批 MVP
- 数据就绪：stock_daily 最新 11-27、selection_results 16 条、trade_log 18 条、factor_validation_results 1941 条
