# 【交付】系统线 · 第一批盘后 MVP 前台点亮（开发）

> 线别：**系统线**（`04-协议格式.md` §8.3 第 1 条）。对应派单 `派单-系统线-第一批盘后MVP前台点亮-开发.md`（PM 2026-11-07 12:30）。
> 开工：开发会话已读单并确认开工，授权生效。**本单不设任何验证线前置**：未等 ④ 独立复核、未等 gate1 预注册/重跑/复裁、未以 gate1 放行为条件（§六 / §8.3 第 2 条）。
> 执行时间：2026-11-07 12:39 ~ 13:10。开发角色**不自审**、不产出任何因子准入结论、不唤醒守门人；交付后交测试/质量会话独立复核（R11）。
> **本单不计轮、不改口径、不改判据与阈值。**

---

## 一、结论（先给可核对的事实）

第一批盘后 MVP 前台**已点亮并跑通闭环**：`成分股列表 → 盘后选股/盯盘 → 操作建议研究参考占位 → 模拟成交回填 → 复盘盈亏` 五个视图均可操作，全部 7 项验收逐条有实测证据。

- 服务：`FastAPI 0.162.0 + Uvicorn`，`http://127.0.0.1:8765/`，健康检查 **200**。
- 生产库 `data/fusiontrader.db`：**22 表 / 7,804,640 行，写前与写后指纹逐表完全一致（零改动）**。
- 模拟成交落**独立新库** `data/fusiontrader_sim.db`（本单新建，159,744 bytes），`source=simulated` + 三态执行状态。
- `src/indicators/` **不存在**（未建、未改）；`src/` 下 7 个现有核心模块 mtime 全部停在 11-02 ~ 11-05，**本轮零改动**。
- 页面每个未验证项均带「**未验证 · 仅供研究参考**」标签；界面禁用词（源码 + 接口渲染值 + 5 份渲染后页面文本）**0 命中**。
- 全量回归 `FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q` → **86 passed / 49.30s**，临时目录 39M 跑完即清。

**一处需要上游知道的口径澄清**：验收 2 的 `DISTINCT code = 3,992` 是**跨 24 个调仓期的累计去重数**；页面当前调仓期（2026-10-30）的 `included=1` 成分是 **2,735** 只。页面同时显示两个数字，成分表按当期分页可浏览全部 2,735 只。未把两者混写。

---

## 二、三个必答字段（`04-协议格式.md` §2）

- **数据口径声明**：**本轮未动任何数据清洗 / 填充 / 插值 / 倒推逻辑，未写入生产库任何一个字节。** 生产库所有直连 SQL 走 `file:...?mode=ro` + `PRAGMA query_only=ON`；现有模块经只读 `SELECT` 调用（`load_hfq` / `compute_factors` / `compute_scores` / `generate_signals`），**未调用任何含 `init_schema` / `INSERT` / `UPDATE` 的写库入口**。写入仅发生在独立新库 `data/fusiontrader_sim.db`（`trade_log` 1 行、`postclose_runs` 2 行）。复权口径未改动：仍由 `src/data/adjust.py::apply_hfq` 单点提供（`load_hfq` → `apply_hfq`）；`rule_version` 保持 `cs_mv_30e_200e_hs_v1` 唯一值，未打新标记、未造数。
  - 如实披露：`compute_scores`（现有模块）内部会读 `factor_pool_scale` / `factor_validation_results` 生成 `pending/admitted` 标签。适配层**把该 label 丢弃、不作任何判定**，页面固定写「未验证 · 仅供研究参考」；`web/server.py` 中旧登记表/旧清单/`is_latest`/`passed=1` 的 grep 为 **0 命中**，旧因子准入结论**未被沿用**。
- **指标来源声明**：**本轮未动任何指标计算代码，未改因子 / 判据 / 权重 / 阈值 / 复权逻辑。** 权重口径沿用现有 `src/selection/engine.py::compute_scores` 的「全因子等权 1/N」，未改；`src/indicators/` 未建立、未改动（DEV-018 另案）。本单为**盘后单管线**（`[盘后]`），**未接实时源**，因此不存在「盘后与实时各写一份指标」的口径漂移（R4/R5）；实时接入时另行启用 R5 ②。
  - 只读证据：`src/selection/engine.py`(11-05)、`src/signals/generator.py`(11-02)、`src/factors/pipeline.py`(11-05)、`src/trades/logger.py`(11-03)、`src/trades/is_analysis.py`(11-03)、`src/data/adjust.py`(11-02)、`src/data/storage.py`(11-05) —— mtime 全部早于本单。
- **未成交 / 未执行记录**：本单**无回测、无自动下单、无对外输出的交易信号**（手动模式，产品规范 §168）。模拟成交手动回填 **1 条**（`id=1`, `sh.600004`, `execution_status=按提示执行`, `source=simulated`），`trade_abandoned` **0 行**。按 R7 / R9 / R10 逐条登记**因范围边界而未执行**的动作：
  1. 操作建议区**未输出任何建议或指令**（派单 §五 2，保持占位留白）；
  2. `generate_signals` 产生的 30 条内部记录**明细未落库、未展示**，仅留条数（接口 `module_calls.internal_records=30` / 独立库 `postclose_runs.n_internal_signals=30`）与模块调用事实；
  3. `compute_scores` 的 `score` / `rank` **未对外输出**（响应键精确检查禁用键 0 命中）；
  4. **未跑 gate1、未重跑因子准入、未产出任何因子结论、未代守门人打勾**；
  5. S8「验证引擎后台」只读视图**未启动**（后续 Sprint，派单 §六）。

---

## 三、§三 7 项验收逐条对照（执行方式 + 结果 + 证据路径）

### 验收 1 · 服务可启动 ✅

**执行方式**（项目根）：
```
C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe \
  -m uvicorn web.server:app --host 127.0.0.1 --port 8765 --log-level info
```
**结果原文**：
```
INFO:     Started server process [15956]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8765 (Press CTRL+C to quit)
```
```
HTTP/1.1 200 OK
server: uvicorn
content-type: application/json
{"status":"ok","line":"系统线 · 盘后单管线","service":"FastAPI + Uvicorn","prod_db_mode":"read-only (file:...?mode=ro + query_only)","sim_db":"data/fusiontrader_sim.db","universe_included_rows":67625,"verification_status":"未验证 · 仅供研究参考","timestamp":"2026-11-07T12:54:52"}
```
`GET /` → **200**（静态产物 `web/dist/index.html` 托管成功）。
**证据**：`data/mvp_evidence/01_health.json`；Uvicorn 启动日志（服务后台任务输出）；`web/server.py`。

### 验收 2 · universe 列表 ✅

**执行方式**：`GET /api/universe?limit=20&offset=0`（只读 `universe_snapshot`，`included=1`）。
**结果**：`distinct_included_total=3992`、`period_included=2735`、`returned=20`、`rebalance_dates=24` 期、`rebalance_date=2026-10-30`、`rule_version=["cs_mv_30e_200e_hs_v1"]`。
**页面截图**：`data/mvp_evidence/screenshots/01_universe.png`（101,080 bytes）；渲染文本 `01_universe.txt` 中可见 `3,992` / `2,735` / 20 条成分 / 每行「未验证 · 仅供研究参考」。
**证据**：`data/mvp_evidence/02_universe.json`、截图与 `.txt`。

### 验收 3 · 盘后选股 / 盯盘跑通 ✅

**执行方式**：`POST /api/postclose/run`，请求体 `{"n_codes": 30, "rebalance_date": "2026-10-30"}`（不带任何验证线参数）。
只读链路：`universe_snapshot(included=1) ∩ stock_daily(复权因子齐备)` → `src.selection.engine._load_latest_factor_values`（`load_hfq` + `compute_factors`）→ `src.selection.engine.compute_scores`（现有等权口径）→ `src.signals.generator.generate_signals`。**未调用** `selection.run()` / `signals.persist()`（两者会写生产库）。

**结果**（`data/mvp_evidence/03_postclose_run.json`）：
```
http_status=200  elapsed=5.07 s
run_id=PC-20261107125534  rebalance_date=2026-10-30  asof=2026-10-30
n_codes=30  n_factors=23  module_calls.internal_records=30
weights_mode=全因子等权 1/N（现有模块口径，未改动）
items[0].keys = ['asof','code','factors','verification_status']
```
盯盘：`GET /api/watch?code=sh.600004&days=60` → **60 个前复权收盘价点**（`apply_hfq` 单点，`data/mvp_evidence/04_watch.json`）。
**页面可见结果**：截图 `screenshots/02_postclose.png`（97,750 bytes）真实点击「运行一次盘后计算」后截取，显示运行标识、30 只标的、23 因子项数、6 列原始因子值、每行标签、以及 `盯盘 · 前复权收盘价 · sh.600004` 曲线。

> **主动收敛说明（派单 §五 2）**：页面**不展示评分、排序、排名、信号方向**，只展示参与计算的标的清单与原始因子值。这是为遵守「不得把未验证因子包装成信号 / 推荐 / 评分排名等形似结论」，不是漏做。后端确已调用两个模块，证据为 `module_calls` + 独立库 `postclose_runs` 留证 + 接口响应精确键检查（禁用键 0 命中）。

### 验收 4 · ⭐ 未验证标注 ✅

**标签文案**：`未验证 · 仅供研究参考`（`web/src/copy.ts` 的 `UNVERIFIED`，全局唯一来源）。
**渲染点**：`web/src/App.tsx` 中 `<StatusTag />` 共 **11 处**（页头 / 每视图卡片 / 每张表的「验证状态」列）；顶部全局 caption「本页所有内容与数值均未经严格验证，不构成任何操作依据，仅供研究参考。」
**渲染后页面文本中的标签计数**（`data/mvp_evidence/08_ui_copy_audit.json`）：
```
01_universe.txt: 22   02_postclose.txt: 12   03_advice.txt: 3
04_sim.txt: 3         05_review.txt: 3
```
**每个未验证项**：成分股每行、盘后计算每行、盯盘曲线 caption、操作建议占位、模拟成交每行、复盘统计与逐笔表 —— 全部带标签。**默认策略**：无法判定验证状态一律打「未验证」，不默认当作已验证（派单 §四第 3 行收口）。
**证据**：5 张 `screenshots/*.png` + 5 份 `*.txt` + `08_ui_copy_audit.json`。

### 验收 5 · 成交回填 / 复盘盈亏 ✅

**执行方式**：`GET /api/sim/trades` → `POST /api/sim/trades`（手动录入一条模拟成交）→ `GET /api/sim/trades` → `GET /api/review`。
**前后对照**（`data/mvp_evidence/05_sim_trade_before_after.json`）：
```
before.count = 0  →  POST 200, id=1  →  after.count = 1
record: code=sh.600004  execution_status=按提示执行  source=simulated
        entry_price=10.00  exit_price=10.50  quantity=100  cost=5.00
```
**复盘**（`data/mvp_evidence/06_review.json`，调用 `src.trades.is_analysis.is_decompose`）：
```
n_trades=1  n_abandoned=0  total_net_pnl=45.00
execution_gap: delay_cost=0.00  execution_cost=5.00  fixed_cost=0.00  opportunity_cost=0.00  total_is=5.00
```
**页面截图**：`screenshots/04_sim.png`（表单 + 已回填记录 45.00）、`screenshots/05_review.png`（累计净盈亏 45.00、曲线、逐笔盈亏、执行落差分解）。
**独立新库核验**：`data/fusiontrader_sim.db` 23 表（`init_schema` 模板 22 张 + 本单 `postclose_runs`），`trade_log=1` / `trade_abandoned=0` / `postclose_runs=2`；生产库未被写入。

### 验收 6 · 界面信息边界 ✅

**审计脚本**：`python scripts/check_ui_copy.py`（可复跑），扫描 3 类用户可见文案 + 5 份渲染后页面文本 + 构建产物。
```
可见文案条数 copy.ts=76  App.tsx=6  接口渲染值=81
可见文案禁用词命中: 0 []
验收4: PASS | 验收6: PASS
```
禁用词表（`08_ui_copy_audit.json` 内）：`IC值 / IC / RankIC / ICIR / 门槛 / 通过率 / walk-forward / 胜率 / 告警 / 降级 / 数据源通断 / 推荐 / 评分 / 排名 / 买入 / 卖出 / 建议仓位 / 买卖指令 / 置信度 / 信号类型 / 目标价 / 止损 / 加仓 / 减仓 / 运维 / 样本外 / 准入通过 / admitted / passed / gates / Bonferroni / signal_type / position_suggestion / confidence`。
**页面文案清单**：`web/src/copy.ts`（全部 76 条集中文案）+ `08_ui_copy_audit.json::visible_copy_list` + 5 份 `screenshots/*.txt`（实际渲染文本）。表单字段统一用「开仓价 / 平仓价」，不出现「买入 / 卖出」字样。
**两处构建产物命中（如实披露，非页面文案）**：`web/dist/assets/index-CLH29Jc7.js` 中 `\bIC\b` 命中第三方 UA 设备识别正则片段（`devi|dica|dmob...`），`passed` 命中 React 内部报错文本 `"...but you passed "+e`。二者均为第三方库内部字符串，不渲染到页面；5 份渲染后页面文本中禁用词 **0 命中**。
**响应键精确检查**（递归收集 `03_postclose_run.json` 全部键名）：`score / rank / signal_type / position_suggestion / confidence / passed / gates / ic / rankic / icir / admitted` 等禁用键 **0 命中**。

### 验收 7 · 必答字段 ✅

见本交付 §二，三项齐全（数据口径声明 / 指标来源声明 / 未成交·未执行记录）。

---

## 四、§五 禁止事项逐条对照

| # | 禁止事项 | 本单做法 / 证据 |
|---|---|---|
| 1 | 不得挂验证线前置 | 交付与页面均未出现「待 ④ 复核 / gate1 放行 / 守门人复裁」等条件；未以任何策略线节点为开工或验收条件 |
| 2 | 不得伪装成熟结论 | 所有未验证项打标签；不输出评分/排序/信号方向（响应键精确检查 0 命中）；操作建议区仅占位，无任何买卖指令 |
| 3 | 不得口径漂移 | `src/indicators/` 不存在；`src/` 7 个核心模块零改动；单管线、未接实时源；权重沿用现有等权 1/N |
| 4 | 不得碰生产库 / 旧结论 | 22 表指纹 before/after **完全一致**；`web/server.py` 旧登记表/旧清单 grep **0 命中** |
| 5 | 不得越线 | 未接实时源、未自动下单、未跑 gate、未产因子准入结论、未代守门人打勾、未唤醒守门人 |
| 6 | AD-025 三闸 | 未拿自身结果自证（结论均由接口响应 + 渲染文本 + 指纹 diff 交叉给出）；未硬造不可得证据；截图通道受阻时改用本机 Chromium 真实渲染后落盘，**不把不可达写成不合格** |

### §8.1 三栏自检表复核（AD-025 闸 1）

| 验收条目 | ① 依据出处 | ② 证据现在从哪拿 | ③ 四问自检 | 做不到时如何合规收口 |
|---|---|---|---|---|
| 服务启动 / universe | 派单 §四（第 1 层基线，非自定义） | `01_health.json` / `02_universe.json` / `01_universe.png` | 跟库内 `included=1` 比（3,992 累计 / 2,735 当期）；证据在项目内；只读不写，非自证 | 库不可读 → 接口 503 STOP，不造数（代码已内置该分支） |
| 盘后选股 / 盯盘 | 派单 §四 | `03_postclose_run.json` / `04_watch.json` / `02_postclose.png` | 输入输出同类可比；跟库内盘后数据比；只读调用不重算因子 | `n_codes < 2` 时 503 如实登记，不虚构结果（代码已内置） |
| 未验证标注 / 信息边界 | 派单 §四 | `08_ui_copy_audit.json` + 5 份渲染 txt | 文案类无单位问题；跟「是否出现数值结论」比；证据为页面本身 | 无法判定验证状态 → 一律默认打「未验证」 |
| 模拟成交 / 复盘 | 派单 §四 | `05_sim_trade_before_after.json` / `06_review.json` / 独立库 SQL | 记录条数同类可比（0→1）；跟录入内容比（45.00）；证据在独立表 | 独立表建不了 → 登记不可达，不写生产库 |
| ~~首批因子通过/不通过~~ | — | ⛔ **本单未引用任何因子准入结论** | — | ✅ 按 §8.3 第 2 条：不作前台闸口 |

---

## 五、生产库只读零改动证据（硬约束）

| 项 | 写前 `ft_mvp_before.json` | 写后 `ft_mvp_final.json` |
|---|---|---|
| 用户表数 | 22 | 22 |
| 总行数 | 7,804,640 | 7,804,640 |
| `factor_validation_results` md5 | `eb61deb300c298a804dad7083a3d423b` | 同左 |
| `stock_daily` md5 | `54b3d511aac231a48763fe872dc6bd4c` | 同左 |
| 逐表 diff | — | **`changed tables: []` / `IDENTICAL 22 表零改动: True`** |

- 指纹工具：`scripts/db_fingerprint.py`（整表逐行 md5，无剔除例外行）；**服务启动前**采集 `ft_mvp_before.json`，**所有操作完成后**采集 `ft_mvp_final.json`，两次独立执行。
- 中途另取一次 `ft_mvp_after.json`，同样 `changed tables: []`（三次结果一致）。
- 位置：`C:/Users/Administrator/AppData/Local/Temp/ft_mvp_{before,after,final}.json`（可 `diff` 复现）。
- 代码层双保险：`web/server.py:50` `sqlite3.connect("file:data/fusiontrader.db?mode=ro", uri=True)` + `:52` `PRAGMA query_only=ON`；`storage.init_schema()` 唯一调用点为 `ensure_sim_tables()`，实参恒为 `SIM_DB`。

---

## 六、技术栈与偏离 / 遗留登记（如实，R7）

**已落地**（C1）：React 18 + TypeScript（`tsc --noEmit` 通过）+ Ant Design 5 / `@ant-design/pro-components`（Ant Design Pro 组件 `ProCard`）+ ECharts；后端 Python FastAPI 0.162.0 + Uvicorn；数据库 SQLite；**Redis 未启用**（默认不启用，未安装、未引入依赖）。前端构建 `npm run build` → `web/dist/`（JS 2,070,199 bytes / CSS 3,193 bytes），由 FastAPI `StaticFiles` 托管。

**工具通道偏离（已解决，不影响结果）**：内置浏览器截图通道返回 `Browser screenshot exceeds the 10 MiB image limit`（且不支持 fullPage），`dom_cua_get_visible_dom` 返回空。改用本机 `C:\Program Files (x86)\Microsoft\EdgeCore\157.0.4341.42\msedge.exe` 经 Playwright 无头渲染，**真实页面截图 5 张全部落盘**。Playwright 自带 Chromium 下载任务超时，随后停止使用，不影响交付。

**遗留 / 风险**：
1. 前端单包 2.07 MB（Vite 提示 >500 kB），未做代码分割 —— 非功能项，不影响本批跑通；如需优化另立系统线单。
2. `data/fusiontrader_sim.db` 内 22 张空表是 `init_schema` 建的 schema 模板，非数据；本单实际数据仅 `trade_log` 1 行 + `postclose_runs` 2 行。
3. 服务当前以本地后台进程运行于 `127.0.0.1:8765`；会话结束后若进程退出，按 §三 验收 1 的命令重启即可（不需要重建任何数据）。
4. **数据状态时间线**：11-06 gate1 重跑发生在复权回填**之前**（当时 `adj_factor` 几乎全 NULL、被 R1 拒读）；11-07 01:18 全量回填后，生产库现有 3,984 只票全序列复权因子齐备，末期 2,735 只成分中 2,728 只可读 —— 本单据此跑通盘后计算。**但 gate1 尚未在回填后重跑**，本单不引用、也不更新任何 gate1 结论。
5. 所有「未验证 · 仅供研究参考」是**状态标签**，不代表任何验证通过或失败的结论；页面不提供任何可据以买卖的信息（符合用户长期界面偏好）。
6. 策略线 ④→⑤→⑥→⑦ 与本单**同时推进、互不阻塞**；策略线结论到达后只作后台权重优化输入，不回头阻断前台。S8 后台只读视图属后续 Sprint，本单未做。

---

## 七、证据落盘清单

| 文件 | 内容 |
|---|---|
| `data/mvp_evidence/01_health.json` | 健康检查原始响应 + HTTP 状态 |
| `data/mvp_evidence/02_universe.json` | universe 接口原始响应（3,992 / 2,735 / 24 期） |
| `data/mvp_evidence/03_postclose_run.json` | 一次盘后运行的**请求 + 耗时 + 完整响应**（30 票 / 23 因子） |
| `data/mvp_evidence/04_watch.json` | 盯盘 60 点前复权收盘价 |
| `data/mvp_evidence/05_sim_trade_before_after.json` | 模拟成交录入前后对照（0→1） |
| `data/mvp_evidence/06_review.json` | 复盘盈亏 + IS 执行落差分解 |
| `data/mvp_evidence/07_sim_runs.json` | 独立库运行留证 |
| `data/mvp_evidence/08_ui_copy_audit.json` | 标签文案清单 + 界面文案清单 + 禁用词 0 命中 |
| `data/mvp_evidence/screenshots/01..05_*.png` | 5 个视图真实页面截图 |
| `data/mvp_evidence/screenshots/01..05_*.txt` | 5 个视图渲染后可见文本（可机械核对） |

**新增 / 改动文件**（均为本单新建，未改动任何现有 `src/` 文件）：
```
web/package.json, web/vite.config.ts, web/tsconfig.json, web/index.html
web/src/{main.tsx,App.tsx,api.ts,copy.ts,styles.css}
web/server.py                         # FastAPI 只读接线层
web/dist/                             # 构建产物
scripts/mvp_smoke.py                  # 端到端留证（可复跑）
scripts/mvp_screenshot.py             # 截图 + 渲染文本（可复跑）
scripts/check_ui_copy.py              # 界面文案审计（可复跑）
data/fusiontrader_sim.db              # 独立模拟库（新建）
data/mvp_evidence/**                  # 全部证据
虚拟团队/流转/交付-系统线-第一批盘后MVP前台点亮-开发.md   # 本文件
```

---

## 八、流转

- 复核：交**测试/质量会话**独立复核，产出 `复核报告-*.md`（创建时间须晚于本派单，R11 时序铁律）。开发不自审。
- 本单与策略线并行，不等待、不阻断；后续 Sprint：S8「验证引擎后台」只读视图。
- **本单不计轮、不改口径、不改判据与阈值；PM 不代写交付。**
