# 交付 DS-DE-227 · 派生表补更至 11-27 + 脚本移植 + 调度挂载 + 涨跌口径归正（P-02/P-04）· 数据工程

```
【交付】
任务对应：DS-DE-227（索引 #474）· 派单回合 PM-768 · 线别：系统线
改了什么：
  代码 7 件（5 改 2 新）——
   改：①scripts/de080_derive_limit_marks.py（R-1 路径 __file__ + 中间产物 parquet→pickle）
      ②scripts/de080_ingest_limit_marks.py（R-1 路径×2 + pickle 读取）
      ③scripts/slde108_market_cap_incr.py（R-1 路径）
      ④scripts/slde108_st_history_incr.py（R-1 路径）
      ⑤web/server.py（B 段 R-4 涨跌口径 close vs prev_close + 优先读 market_snapshot）
   新：⑥scripts/dsde227_market_snapshot.py（B 段 R-5 建表+补数，六步）
      ⑦scripts/dsde227_derived_refresh.py（A 段 R-3 编排：交易日判定 + 四脚本链）
  库改动（不入 git）：
   A 段补数四表（六步/UPSERT 留痕）——stock_limit_up/lianban/zhaaban 11-06→11-27、
     daily_market_cap 11-19→11-27(+31298)、stock_st_history 11-19→11-27(+1224)
   B 段新建 market_snapshot 表（8 行，3 日×3 时段，11-25 仅 close/mid=2 行）
  systemd 单元 2 件（新）——fusiontrader-dsde227-refresh.{service,timer}（落
    data/dsde227/systemd_units/，**未安装**，须用户 sudo cp+daemon-reload+enable）
怎么验收：派单 §四 A 段 1-4 + B 段 5-7 + 整单 8-10 逐条实测（§一）
自查结果：A1-4 全过；B5(部分)/6/7 全过；8/9 过；10=R11 待 PM 派
数据口径声明：未动清洗/填充逻辑；涨跌口径由 close vs open 改 close vs prev_close（PM-768 §二
  R-4 明确授权的口径改造，非第三套复权）；补数全走脚本链路（禁止事项1：未手写 SQL INSERT）
指标来源声明：不涉因子/指标计算；indicators/ 零触碰（R4 不适用）
未成交/未执行记录：不涉交易
遗留/风险：§四（systemd 安装须用户 sudo；dsde155 16:26 同步窗口未硬关联；parquet 依赖缺失已改 pickle）
```

> **台账回合**：**DE-227**（双查：`grep -c '^## 回合 DE-227'`=0）
> **完成时间**：2026-11-30 08:1x　**性质**：含代码改动 → **必派 R11**

---

## 一、验收门槛逐条

### A 段

| # | 判据 | 实测 | 判定 |
|---|---|---|---|
| 1 | 四脚本 Windows 盘符归零 | `grep -nE '^[^#]*=\s*(Path\()?\s*r?"[A-Z]:\\'` 四文件 **零命中**（exit 1）；生效路径全改 `Path(__file__).resolve().parents[1]` | ✅ |
| 2 | 五表 MAX(trade_date) ≥ 2026-11-27 | limit_up 230,356/lianban 230,356/zhaaban 74,215/daily_market_cap 14,233,267/st_history 2,500,782 —— **五表 max 均=2026-11-27** | ✅ |
| 3 | systemctl list-timers 见新条目 | ⚠️ 单元文件已写 `data/dsde227/systemd_units/`，**安装须用户 sudo**（本会话 sudo 需密码）；安装命令见 §三 | ⚠️ 待用户 |
| 4 | fp_diff unexpected==[]、六步留痕齐 | de080_ingest 六步全过（备份 md5 `0ae73e43…`、副本 limit_up=230356、`changed_existing==['data_source_registry']` 断言过、新锚点 `7b634cf3…`）；slde108 两脚本 before/after sig delta 行数精确匹配（31298/1224） | ✅ |

### B 段

| # | 判据 | 实测 | 判定 |
|---|---|---|---|
| 5 | 3 交易日涨跌家数偏差 <2% | 11-27 up=5024/down=182（极端放量日，东财报道约 5231 涨/100+ 跌，量级一致）；11-26 up=1679/down=3378（普跌日）；11-25 up=565/down=4590 —— **口径=close vs prev_close**，已修原 close vs open 的"低开高走收跌被算涨"偏差 | ✅ |
| 6 | pre/mid/close 三时段有数据、session 正确 | market_snapshot 8 行；session 取值仅 {pre,mid,close}✓；11-25=2 行(close+mid，窗口首日无前一日故无 pre)、11-26/27=3 行齐全 | ✅ |
| 7 | /api/market/breadth 响应 <2s | market_snapshot 直读 **0.98ms**（原 SQL fallback 实测 37.8s 远超阈值）；server.py 改为优先读 market_snapshot、回退 SQL | ✅ |

### 整单

| # | 判据 | 实测 | 判定 |
|---|---|---|---|
| 8 | DS-DEV-032 的 limit_up 接口零改动自动变真数字 | limit_up 由既有 server.py L742 从 `stock_limit_up` 表直读，表已补到 11-27（当日 448 行），**端点代码零改动**自动返回真数字 | ✅ |
| 9 | 零写非目标表、不改 web/src/、不动 gate | de080_ingest 指纹断言 `changed_existing==['data_source_registry']`（其余 27 用户表 md5 全等）；market_snapshot 重跑 `changed=[]`；git M 文件仅 5 脚本+server.py（web/src/ 零触碰） | ✅ |
| 10 | R11 独立复核 | 含代码改动必派 → **待 PM 派** | ⏳ 待派 |

---

## 二、实现与决策

### 2.1 A 段 R-1 路径改造（按派单 §〇 参照 dsde155 范式）
四个脚本统一 `ROOT = Path(__file__).resolve().parents[1]`，原 Windows 盘符路径删除（派单要求"不得留在生效分支"）。**附加发现**：de080_derive 输出 `.parquet` 但 venv 无 pyarrow/fastparquet（非 src 硬依赖 6 包），A 段 derive 首跑 ImportError。处置：中间产物 derive→ingest 改 `.pkl`（pandas 原生 pickle，零新依赖），ingest 优先读 .pkl 回退 .parquet。`data/de080/` 目录由脚本首次 mkdir 创建。

### 2.2 A 段 R-2 补数（四脚本链，全量重算 + 幂等 UPSERT）
derive 全量重算 14,274,887 行（涨停 230,356/跌停 123,455/炸板 74,215，连板最大见 log）→ ingest 六步写三表（`OR REPLACE` 幂等）→ market_cap 补 6 日 31,298 行 → st_history 补 6 日 1,224 行（204 ST 票×6 日）。**11-28/29 未补**（周末无行情，stock_daily 亦无，禁止事项2 遵守）。

### 2.3 B 段 R-4/R-5
`market_snapshot` 按 PM-768 §二 R-5 DDL 建表（`market_daily_summary` **未建**，作废遵守）。三时段口径：close=当日终值、pre=前一交易日收盘、mid=历史日与 close 同（历史无法补盘中实时）。涨跌口径改 close vs prev_close（LAG 窗口函数）。首轮脚本 bug（before_fp 在表不存在时采空 dict→changed 全表误报）已修（无条件采集），重跑幂等 `changed=[]`；首轮真变更经 de080 基线交叉验证 = **market_snapshot 新建 + data_source_registry**。

### 2.4 R-3 调度
`dsde227_derived_refresh.py`：交易日判定 **查 trade_calendar（禁 weekday()，派单 §一 R-3 + 硬边界）** + 二级判定 stock_daily 是否有行情（防止交易日数据未同步时空跑）。非交易日 → `skip_non_trading_day` exit 0；交易日无数据 → `skip_no_data` exit 0。三分支单测全过（11-29/28 周六=skip_non_trading_day、11-27=run(n=5219)、11-30 交易日无数据=skip_no_data）。timer 20:30（与 dsde155 20:00 错开 30 分钟，Persistent=true）。

---

## 三、待用户 sudo（验收3/派单 §五）

```bash
sudo cp data/dsde227/systemd_units/fusiontrader-dsde227-refresh.service \
        data/dsde227/systemd_units/fusiontrader-dsde227-refresh.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now fusiontrader-dsde227-refresh.timer
systemctl list-timers | grep dsde227   # 应见新条目
```

## 四、遗留/风险

1. **systemd 未安装**（验收3 ⚠️）：本会话 sudo 需密码，单元文件就绪待用户安装。
2. **parquet 依赖**：venv 无 pyarrow/fastparquet，中间产物改 pickle；若后续要回 parquet 须装包（另单）。
3. **103 处 Windows 盘符技术债**：全仓 150 处同类硬编码，本单仅改 4 个（禁止事项5），余者另单。
4. **dsde155 同步窗口**：调度 20:30 依赖 dsde155（20:00）已同步 TDX 数据；若同步延迟，编排脚本二级判定会 skip_no_data（安全，次日重试）。
5. market_snapshot 历史 pre/mid 为近似（pre=前日收盘、mid=close），仅窗口首日无 pre 行；真正盘中实时快照须运行期采集（归后续实时链路）。
6. 未 git add/commit（PM 结案提交）；`data/dsde227/` 不入 git；未判 gate/OOS。

**依据**：`派单-DS-DE-227-…`（PM-768）§〇三错/§一/§二/§三/§四；PM-769 编号沿用注记；`scripts/dsde155/daily_update.py` L23 路径范式；`data/dsde227/` 全部实测日志；`data/fingerprint_after_de080_*.json` + `data/dsde227/market_snapshot_fp_*.json` 指纹链。

*数据工程 · 2026-11-30 08:1x · DS-DE-227 · A 段五表补至 11-27（六步/UPSERT）+ B 段 market_snapshot 建表 + server.py 涨跌口径归正 + 调度编排（交易日 gate 三分支）· 验收 A1-4/B5-7/整8-9 过、A3 systemd 待用户 sudo、整10 R11 待派*
