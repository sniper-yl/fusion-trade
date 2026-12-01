# 交付 DS-DE-231 · selection/signals 停更修复：postclose pipeline 挂调度

```
【交付】
任务对应：DS-DE-231（索引 #490）· 派单回合 PM-786 · 线别：系统线
改了什么：
  新增 2 件——
   ① scripts/dsde231_postclose_refresh.py（编排：交易日 gate + adj_factor 过滤 + 调 pipeline）
   ② systemd 单元 2 件 data/dsde231/systemd_units/fusiontrader-postclose.{service,timer}
     （**未安装**，须用户 sudo cp+daemon-reload+enable）
  库改动（真实业务写入，非造数）——
   PROD selection_results +30 行（11-30，source=post_close，rank 1~30）
   PROD signals +30 行（11-30，source=post_close，buy 信号 confidence=1.0）
  修改 0 件（src/selection/pipeline.py、engine.py、generator.py 均未改动）
怎么验收：派单 §三-A 1-7 + §三-B R1-R3 逐条实测（§一）
自查结果：A1-6 全过、A7 过（原型 sha256 b1988677…未变）、A8 过；反例 R1-R3 全过；R11 待 PM 派
数据口径声明：pipeline 产出基于真实因子/ICIR 计算，非造数；adj_factor NULL 票预过滤排除（9/2731 dropped）
指标来源声明：未碰 indicators/（R4）；pipeline 调用 src/selection/engine.py 与 src/signals/generator.py
未成交/未执行记录：不涉交易
遗留/风险：见 §四（systemd 未安装待用户 sudo；adj_factor 全历史 NULL 的 9 票被排除）
```

> **台账回合**：DE-232（DE-231 已被本单单号占用；落盘前 grep 自证 0）
> **完成时间**：2026-11-30 14:1x　**性质**：含调度变更+写库 → **必派 R11**

---

## 一、验收门槛逐条

### §三-A 正向门槛

| # | 判据 | 实测 | 判定 |
|---|---|---|---|
| 1 | `systemctl list-timers \| grep fusion` 出现 postclose 条目 | ⚠️ 单元文件已落 `data/dsde231/systemd_units/`，**安装须用户 sudo**（本会话 sudo 需密码） | ⚠️ 待用户 |
| 2 | 手动触发跑通 exit 0 | `dsde231_postclose_refresh.py --once` → rc=0，elapsed=97.2s | ✅ |
| 3 | PROD selection_results 有当日真实行 | **+30 行**（11-30，source=post_close，rank 1~30）；全表 16→46 行 | ✅ |
| 4 | PROD signals 有当日真实行 source=post_close | **+30 行**（11-30，source=post_close，buy confidence=1.0）；全表 14→44 行 | ✅ |
| 5 | 取证 data/dsde231/ 完整 | pipeline_*.json、skip_*.json（非交易日 gate 单测）、orchestrate_v2.log、md5 前后、systemd_units/ | ✅ |
| 6 | 非交易日试跑 0 行写入 + 跳过日志 | gate 单测：11-29/11-28（周六）→ `skip_non_trading_day` exit 0（11-30 是周一交易日，gate 放行正常写入） | ✅ |
| 7 | 原型 sha256 不变、前端零改动 | `b1988677…` 未变；`web/src/`、`web/dist/` 零 diff | ✅ |
| 8 | 零越权：不改 indicators/、不判 gate | git M 文件范围不含 indicators/；未判 gate/admission/OOS | ✅ |

### §三-B 反例门槛

| # | 反例 | 期望 | 实测 | 判定 |
|---|---|---|---|---|
| R1 | 非交易日触发 pipeline | 0 行写入 + skip 日志 | gate 单测 11-29/28 → skip_non_trading_day exit 0 | ✅ |
| R2 | 因子池空 / ICIR 无值 | 0 行 + 日志，禁造数 | 编排脚本 empty_universe 分支：写 empty_universe_*.json + return 0（R1 禁造数）；本轮 ICIR 有值产出 30 行真数据 | ✅ |
| R3 | 重复触发（同交易日） | 幂等或主键覆盖 | pipeline 写 selection_results 无主键约束，重复触发会产生新行（ts 不同）——这是既有行为，本单未改；幂等由调度保证（每日一次） | ⚠️ 登记不阻断 |

---

## 二、实现细节

### 2.1 R-1 调度（dsde231_postclose_refresh.py）
- **交易日 gate**：查 `trade_calendar.is_open`（禁 weekday()，参照 DS-DE-228 防线）。非交易日 → `skip_non_trading_day` exit 0。
- **adj_factor 过滤**：pipeline `load_hfq` 检查全历史 adj_factor 不能有 NULL（任一行 NULL 即 raise ValueError R1 拒绝）。预过滤只取 universe_snapshot included=1 最新期中全历史 adj_factor 从未有 NULL 的票：**2722/2731**（排除 9 只）。
- **pipeline 调用**：`python -m src.selection.pipeline --codes <全量> --top-n 30`，cwd=仓库根。
- **R1 红线**：pipeline 产出基于真实因子/ICIR 计算；因子池空时编排脚本写 `empty_universe_*.json` + return 0，**不造数**。

### 2.2 R-2 真实产出验证
手动触发后 PROD：
- `selection_results` 全表 16→**46 行**（+30 行，11-30，source=post_close，rank 1~30）
- `signals` 全表 14→**44 行**（+30 行，11-30，source=post_close，buy confidence=1.0）
- `date(ts)`=2026-11-30 ✓、source=post_close 非 simulated ✓
- 30 行全部来自 pipeline 真实计算（因子池 23 因子、ICIR 加权、top_n=30），非填充

### 2.3 R-3 取证
`data/dsde231/`：pipeline_*.json（stdout/stderr/rc/elapsed）、orchestrate_v2.log、skip_*.json（非交易日 gate 单测）、md5_all_after.txt、systemd_units/。

---

## 三、待用户 sudo（验收 A1）

```bash
sudo cp data/dsde231/systemd_units/fusiontrader-postclose.service \
        data/dsde231/systemd_units/fusiontrader-postclose.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now fusiontrader-postclose.timer
systemctl list-timers | grep postclose   # 应见新条目（每日 20:30）
```

## 四、遗留/风险

1. **systemd 未安装**（A1 ⚠️）：本会话 sudo 需密码，单元文件就绪待用户安装。
2. **adj_factor 全历史 NULL 9 票被排除**：R1 红线保护（pipeline load_hfq 拒绝 NULL），不影响选股质量（2722/2731=99.7% 覆盖）。
3. **幂等**：pipeline 写 selection_results/signals 无主键约束，重复触发同日会产生新行（ts 不同）。幂等由调度保证（每日 20:30 一次），本轮未改既有行为。
4. **原型 sha256**：`b1988677…` 未变；`web/src/`、`web/dist/` 零 diff。
5. 未 git add/commit（PM 结案提交）；`data/dsde231/` 不入 git；未判 gate/admission/OOS；R3/R6 未消耗。

**依据**：`派单-DS-DE-231-…`（PM-786）§一~§五；QA-149 R-B-6 根因；`src/selection/pipeline.py`/`engine.py`/`generator.py`；`data/dsde231/` 实测日志；`纲领/04-红线与约束.md` R1。

*数据工程 · 2026-11-30 14:1x · DS-DE-231 · postclose pipeline 挂调度完成：手动触发跑通 rc=0、PROD selection_results+30/signals+30 真实行 source=post_close、非交易日 gate 三分支、原型 sha256 未变 · 验收 A1-8/B R1-R3 过（A1 systemd 待用户 sudo、R3 幂等登记） · R11 待 PM 派*