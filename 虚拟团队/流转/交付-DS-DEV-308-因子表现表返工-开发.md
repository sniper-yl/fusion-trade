# 交付：DS-DEV-308 · 因子表现表返工（数据源改为按因子聚合 + 研究结论列放开显示）

> **产出会话**：开发（PM 主仓 `/home/super/workbuddy/fusion-trade`，非 worktree）
> **派单**：`虚拟团队/流转/派单-DS-DEV-308-因子表现表返工-开发.md`（索引 #632 · 立单 PM-1339 · 2026-12-13）
> **执行**：开发 · 2026-12-13 · 台账回合 **DEV-077**
> **结论**：**PASS_WITH_CAVEAT** — 新端点 `/api/factors/performance` 上线（26 因子），全新浏览器上下文 26 行即出、三方（页面/端点/独立 SQL）逐因子 26/26 一致；IC均值/ICIR/IC>0 占比 按裁决显示真值；「滚动 60 日」清零、口径文案取接口 `as_of`；库 MD5 前后一致。CAVEAT 4 条（逐列无源 + 页面级 R-C1 残留归 304 卡）。

---

## 一、影响面声明回执（05 §十.1，与派单 §二逐项对照）

| # | 派单 §二 允许文件 | 实际改动 | 与声明一致 |
|---|---|---|---|
| 1 | `web/server.py` | **纯新增 67 行**（`FACTOR_PERF_CALIBER_NOTE` + `@app.get("/api/factors/performance")`），`git diff` 中删除/改动既有行 = **0** | ✅ |
| 2 | `web/src/api.ts` | 新增 `factorsPerformance()` 方法 + 类型（+28 行）；另一 hunk `@@ -357,0 +386,22 @@` 属 **DS-DEV-306** 的 `backtestParameterGrid()`（已在 DEV-075 交付待受理） | ✅ |
| 3 | `web/src/components/WatchView.tsx` | 仅：`factorPerf` state（替换 `panoramaData`）、取数 effect（替换 panorama 取数）、`renderCmp` 数据准备、因子表现卡、factor 抽屉分支 | ✅ |

**禁止触碰清单零 diff 实测**：
- `data/`、`src/`、`scripts/`、`orchestrator/`：未触碰；`factor_validation_results` 表结构与数据零改动（MD5 前后一致，见 E6）
- `/api/panorama` 端点**零改动**（`git diff` 中 server.py 删除行=0）；`StockDetailDrawer` 仍 200（E7 实测）
- 「因子相关性 / 冗余」卡（归 DS-DEV-304）**零改动**；其余区块、`common/*`、`layout/*`、`styles.css`、`package.json`/lock 未触碰

**端点命名**：`GET /api/factors/performance`（派单允许开发自定名，交付件按 §一.1 要求写明）。

## 二、端点实现（只读）

```sql
SELECT f.id, f.ts, f.factor, f.ic, f.rankic, f.icir, f.t_value, f.ic_win_rate,
       f.monotonicity, f.n_samples, f.window_end, f.decision_date,
       f.source, f.evaluation_method, f.level_tag, f.holding_period, f.passed
FROM factor_validation_results f
WHERE f.evaluation_method = 'CALIBRATED_CROSS_SECTIONAL'
  AND f.id = (SELECT g.id FROM factor_validation_results g
              WHERE g.factor = f.factor AND g.evaluation_method = 'CALIBRATED_CROSS_SECTIONAL'
              ORDER BY g.is_latest DESC, g.id DESC LIMIT 1)
ORDER BY f.factor
```
- 连接：`prod_ro()`（`mode=ro` + `PRAGMA query_only=ON` 双保险），`finally: conn.close()`，无任何写路径
- 返回：`items[]`（17 字段/行）、`count`、`as_of`（= 返回行最大 `ts`，**记录写入时间**，非统计窗口截止日）、`caliber_note`（282 字节口径文字）、`source`、`verification_status`（沿用 `UNVERIFIED` 常量）
- 实测：`count=26`，`as_of=2026-11-27T09:52:07`；26 行中 23 行 `source=post_close / level_tag=advice / holding_period=h5 / ts=2026-11-12`，另 3 行 `b3_pointintime / B3_POINTINTIME / h20`（其中 1 行 `ic` 为 NULL）

## 三、逐列口径（派单 §六「数据口径声明」要求逐列写明）

| 列 | 取值 | 口径 / 无源说明 |
|---|---|---|
| 因子 | `factor` | 库内原值 |
| 类别 | 端点**未给**（库表无 `category` 列） | 恒「—」；未用无关字段顶替（CAVEAT 1） |
| IC均值 | `ic` | **库内最新一条截面 IC 记录的原值**（`toFixed(4)`），**不是滚动均值**；列名按派单保持不变，Note 已写明口径 |
| ICIR | `icir` | 同一条记录原值（`toFixed(4)`） |
| IC>0 占比 | `ic_win_rate` | 库内为 fraction，×100 保留 2 位显示（如 37.81%），未二次计算 |
| 覆盖率 | 无源 | 恒「—」，未用无关字段顶替（CAVEAT 2） |
| 延迟 | 无源 | 恒「—」（CAVEAT 2） |
| 数据源 | `source` | 库内原值（`post_close` / `b3_pointintime`） |

行内 `ic/icir/ic_win_rate` 为 NULL 时一律显「—」（26 行中 `alpha101_040` 的 `ic`、`ic_win_rate` 为空，实测显「—」），**未填 0**。

## 四、验收证据（`data/dsdev308/`，全非零）

### E1 影响面（`diff_stat.txt` / `scope_308.txt`）
```
web/server.py                    |  67 ++++++++++++++++++
web/src/api.ts                   |  50 +++++++++++++
web/src/components/WatchView.tsx | 149 ++++++++++++++++++++++-----------------
server.py 既有行删除/改动计数 = 0（纯新增端点）
```

### E2 全新加载非空（`assert_308.txt`，全新 browser context、localStorage 空）
```
新上下文 selectedCode=(空) · 渲染行数=26 · 接口 count=26 · 一致=true
请求日志含 /api/factors/performance = 3 次（页面加载+路由切换重取，均为只读 GET）
卡 extra=「最新记录 · 记录于 2026-11-27T09:52:07 · 未验证 · 仅供研究参考」
```
（改造前：全新加载不发请求、0 行——派单 §零 的返工缘由已消除）

### E3 三方比对（`three_way.txt`，页面 vs 端点 vs 独立 SQL）
```
三方行数：页面=26  端点=26  独立SQL=26  三者相等=True
逐因子三方一致=26/26  不一致=0 · 因子集合一致=True
示例：amount_ma5  -0.0193/-0.1486/37.81%  （三方逐字相同）
```
独立 SQL 写法与端点不同（`is_latest=1` + `(factor,id) IN (MAX(id))` 子查询），结果同集合同值。

### E4 口径如实
```
表头（8 列，列名列序不变）=["因子","类别","IC均值","ICIR","IC>0 占比","覆盖率","延迟","数据源"]
「滚动 60 日」：卡内=false 页面=false 源码=false
「不上前台」：卡内=false 页面=false 源码=true（仅 304 的因子相关性卡 3 处，见 CAVEAT 4）
「R-C1」：卡内=false 页面=true 源码=true（同上，因子相关性卡 L323/326/327）
卡 extra 含接口 as_of=2026-11-27T09:52:07 = true
「研究视图，仅供研究参考，不构成交易建议」Note 在位 = true
端点含 caliber_note=true · verification_status=「未验证 · 仅供研究参考」
```

### E5 明细抽屉（点第 2 行 amount_ma5）
```
抽屉=因子明细 · amount_ma5 ｜ 记录时间 2026-11-12T13:13:55.397822 ｜ IC -0.019295 ｜ RankIC -0.049185
     ｜ ICIR -0.148594 ｜ t 值 -2.1067 ｜ IC>0 占比 37.81% ｜ 样本数 313983 ｜ 窗口截止 — ｜ 决策日 —
     ｜ 数据源 post_close ｜ 评估方法 CALIBRATED_CROSS_SECTIONAL ｜ 层级 advice ｜ 持有期 h5 ｜ 是否通过 0
     ｜ monotonicity（库内原始文本）{"per_period_n": [...]
字段对拍：因子 ✅ · IC(6位) ✅ · ICIR(6位) ✅ · 样本数 ✅ · 评估方法 ✅ · monotonicity 原始块 ✅
```
`window_end` / `decision_date` 为空时显「—」；`monotonicity` 为库内 1,170 字节原始 JSON 文本，按原样展示（等宽字体 + 限高滚动）。

### E6 只读（`db_md5.txt`）
```
端点：prod_ro()（mode=ro + query_only）
DB MD5 前：8bd53ee388bac544b8b5066889e1f5b4
请求端点（200）后：8bd53ee388bac544b8b5066889e1f5b4  → 一致 ✅
```

### E7 不回归
```
同页卡片=["批次对比与因子","批次对比","新进 Top 榜","跌出 Top 榜","排名迁移","因子表现","因子相关性 / 冗余"]（全在位）
因子相关性卡在位=true · /api/panorama 其它调用方（StockDetailDrawer）仍 200
console errors=0 · npm run build EXIT=0（✓ built in 21.63s，build.log）
```

## 五、反例自查（R1~R6）

| # | 反例 | 自查 |
|---|---|---|
| R1 单标的时间序列行冒充截面 IC | WHERE 限 `CALIBRATED_CROSS_SECTIONAL`；26 行集合与独立 SQL 一致 | ✅ |
| R2 自行平均/补造按日序列/改列名列序 | 显示最新一条原值；8 列表头实测不变；Note 写明「非滚动均值」 | ✅ |
| R3 写库/重算/改表 | 只读连接；DB MD5 前后一致 | ✅ |
| R4 保留「滚动 60 日」等失实文案 | 卡内/页面/源码均 0 命中 | ✅ |
| R5 越界放开其它页面隐藏字段 | 仅动因子表现卡与抽屉；其它页面零改动 | ✅ |
| R6 动因子相关性卡 | 该卡零改动（R-C1 文案仍在，归 304） | ✅ |

## 六、三必答

- **数据口径声明**：见 §三逐列表。未动清洗/填充、未写库、未重算；缺失一律「—」未填 0；`ic_win_rate` 仅做 ×100 显示换算，未改库内值；`ic` 未做任何平滑或平均。
- **指标来源声明**：全部来自 `factor_validation_results`（`evaluation_method='CALIBRATED_CROSS_SECTIONAL'`），单端点 `/api/factors/performance`；未接 `indicators/`，未改盘后/实时口径，未引入第三套复权口径；`verification_status` 沿用既有「未验证 · 仅供研究参考」。
- **未成交/未执行记录**：纯只读研究视图，不涉信号/回测执行，无未成交记录（N/A）。

## 七、CAVEAT（逐列如实登记）

1. **「类别」列无源**：库表无 `category` / `factor_category` 列，端点未返回 → 26 行恒「—」，未用 `source`/`level_tag` 等无关字段顶替。
2. **「覆盖率」「延迟」两列无源**：`factor_validation_results` 无对应字段 → 恒「—」，未顶替。
3. **「IC均值」列名为派单指定保留，值实为「最新一条截面 IC 原值」**：库内无按日/按窗口序列（26 行中仅 3 行有 `window_end`），故不做滚动均值；已在卡内 Note 与抽屉 Note 写明，避免读者按列名误读。
4. **页面级 grep「R-C1 / 不上前台」仍命中 3 处，均在「因子相关性 / 冗余」卡**（`WatchView.tsx` L323/326/327，归 **DS-DEV-304** 且属 §二 禁碰区块）。因子表现卡内 0 命中。E4 的字面「本页 grep=0」与该禁碰条款冲突，按禁碰优先执行并在此登记；如需页面级清零，须由 PM 在 304 结案后另立单。
5. **端点上线需重启预览服务**：8788 原进程无 `--reload`，本单按原命令重启以加载新端点（代码交付物本身不含服务管理改动）；重启后 `/api/health` 200、页面正常。
6. **3 行 `b3_pointintime` 记录部分字段为 NULL**（`ic`/`ic_win_rate`/`passed`），实测显「—」，未补值。

## 八、交付物与取证清单

- 代码：`web/server.py`（+67）、`web/src/api.ts`（+28，本单）、`web/src/components/WatchView.tsx`（因子表现卡 + 抽屉 + 取数路径）
- 取证 `data/dsdev308/`：`assert_308.txt`、`three_way.txt`、`page_rows.json`、`db_md5.txt`、`scope_308.txt`、`diff_stat.txt`、`build.log`、`cmp_page.png`（203,635 B）
- 脚本：`web/evidence_ui_308.mjs`
- 台账：回合 **DEV-077**
- R11 预取：DS-QA-283；结案预取：PM-1344

*开发 · 2026-12-13 · DEV-077 · DS-DEV-308 交付（PASS_WITH_CAVEAT · 4 条口径/边界 CAVEAT 已逐条登记）*

---

## 附注（2026-12-13 · DEV-080 后）

DS-DEV-304 返工（DEV-080）已把「因子相关性 / 冗余」卡 Note 与 3 行×2 列原因说明由「R-C1 禁上前台 / baseline-3.2」改为「无数据源（库内无因子相关性矩阵）」(`no_source:factor_corr`)。本单 CAVEAT 4 所述的页面级 grep 残留**已清零**（实测 `R-C1` 在 `WatchView.tsx`/`DashboardView.tsx` 与页面均 0 命中）。E4 的「本页 grep=0」现已页面级成立。

*开发 · 2026-12-13 · DS-DEV-308 交付附注（CAVEAT 4 已由 DS-DEV-304 返工消解）*
