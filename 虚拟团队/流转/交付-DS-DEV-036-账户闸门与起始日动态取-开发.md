# 交付 DS-DEV-036 · 账户双闸门（A-1+A-2）+ 起始日动态取（C-1）

【交付】
任务对应：DS-DEV-036（返工 A-1+A-2+C-1 合并；原 PM-788 误取 DS-DE-232，PM-789 更正为 DS-DEV-036，行号 #491 保留）
线别：系统线（协调线，结案人=PM）
索引：#491　台账回合：PM-788（编号更正 PM-789）；交付回合 **DEV-036**
承接：开发　性质：返工（外部顾问 2026-11-30 出具，承接线=开发；不并入已结案 DS-DEV-034）

**改了什么（git 改动文件清单）**：
1. `scripts/dsdev034/account_snapshot.py` —— 新增 `gate_check()` 双闸门（A-1 有本金 / A-2 持仓日一致），任一不满足即不写 `account_equity_daily`、返回 `total_asset:null` + `reason` + 组件明细；`--force` 仅取证自测用（默认不带）
2. `web/server.py` —— ①新增 `GET /api/account/equity`（双闸门同款判读，返回 null+reason，只读 mode=ro）；②**删除 `FUND_FLOW_DATA_START = "2026-05-11"` 硬编码**，改为 `get_fund_flow_data_start(db_path=None)` 动态查 `MIN(trade_date)`；③`stock_fund_flow`/`selection_results` 改调动态函数
3. `data/fusiontrader_sim.db` —— **清理污染行 1 条**（留痕见 §R-1）
4. 本交付件 + `data/dsdev036/` 取证

**零改动**：`web/src/`（本单零改，工作区现存 3 处 M 属 DS-DEV-035 未结案改动，不属本单）/ `ui-prototype/fusiontrader-prototype.html` / `indicators/` / DS-DE-229、230 记录 / 顾问意见原文 / config yaml / 生产库 PROD（md5 全程一致）。

---

## §R-1 双闸门 + 污染行清理留痕

### 闸门逻辑（脚本 + 接口同口径）

| 闸门 | 条件 | 不满足时行为 |
|---|---|---|
| A-1 有本金 | `account_cash_event` 无 `event_type='deposit'`（event_date<=D） | **不写库** + `total_asset: null` + `reason: "未录入本金"` + `gate: A-1_no_deposit` |
| A-2 持仓日一致 | `position_snapshot` 最新 `snapshot_date != D` | **不写库** + `total_asset: null` + `reason: "持仓数据为 MM-DD，落后 N 个交易日"` + `position_snapshot_date` + `snapshot_lag_days` + `gate: A-2_position_date_mismatch` |

> **实现要点（实测发现）**：`trade_calendar` 在 **SIM 库为 0 行**——lag 计数最初查 SIM 恒得 0（N2 首跑 `snapshot_lag_days=0` 错误）。已修正为 **lag 查 PROD 日历**（开市日计数，禁自然日），修复后 10-30→11-27 = **20 个交易日**，与 sqlite3 直查一致。

### 污染行清理留痕（派单 §R-1 硬要求）

```json
{
  "原值": {
    "trade_date": "2026-11-27",
    "total_asset": 18855.91,
    "cash": -2943.09,
    "market_value": 21799.0,
    "source": "derived",
    "created_at": "2026-11-30T14:09:16"
  },
  "删除时间": "2026-11-30 15:09:40",
  "操作人": "DS-DEV-036（承接：开发）",
  "原因": "持仓日错配（position_snapshot 10-30 ≠ 快照日 11-27，差 20 交易日），闸门未生效期间写入",
  "顾问所见原值（原文如实登记，不改顾问意见文件）": {
    "trade_date": "2026-11-27", "total_asset": -1144.09, "cash": -22943.09, "market_value": 21799.0,
    "说明": "顾问 2026-11-30 06:46 所见（PM-786 录本金前）；PM 录本金后为 18855.91/-2943.09/21799.0。两种值均如实登记。"
  }
}
```
留痕文件：`data/dsdev036/contaminated_row_before_delete.json`

### §R-2 接口 `GET /api/account/equity`（只读，mode=ro）

日期回退链（DS-DEV-036）：请求日 → `equity_daily` 最新行 → PROD `stock_daily` 最新交易日。
> 首版实现的缺陷（自测发现并修复）：`equity_daily` 被清理为空时，`MAX(trade_date)` 为 NULL 直接判「未录入本金」——但实际 deposit 存在。改为回退链后，空表也能落到正确日期再过闸门。

---

## §R-3 C-1 `FUND_FLOW_DATA_START` 动态取

- 删除硬编码常量 `FUND_FLOW_DATA_START = "2026-05-11"`（diff 见 `data/dsdev036/FUND_FLOW_DYNAMIC.diff`）
- 新增 `get_fund_flow_data_start(db_path=None)`：`SELECT MIN(trade_date) FROM stock_l4_fund_flow_eastmoney`（mode=ro），默认 PROD 库
- 接口 `note: "数据起始 YYYY-MM-DD"` / `data_start` 全部改动态

**P2 动态性证据（同一函数、两库不同值 → 证非硬编码）**：
```
P2 证据（同一 get_fund_flow_data_start 函数，两库）:
  PROD    → 2026-05-11
  test_db → 2026-01-05   （测试库仅插一条 2026-01-05 记录）
  断言: v_test==2026-01-05 且 v_prod!=v_test → True
```
接口侧：`date=2026-05-10` → `{"note": "数据起始 2026-05-11", "data_start": "2026-05-11"}`（`data/dsdev036/c1_dynamic_start.json`，值由动态查询得出）

---

## §三 验收门槛（负向用例为主，不接受正向证据）

### §三-A 负向用例（核心，缺一不结案）

| # | 用例 | 期望 | 实测结果 | 判定 |
|---|---|---|---|---|
| **N1** | 无 deposit 记录时跑脚本（/tmp 副本删 deposit） | equity_daily **新增 0 行**；接口 `total_asset:null` + `reason:"未录入本金"` | 脚本：`gated=true, total_asset=null, reason=未录入本金, rows_added=0, 跑后COUNT=0`（`negative_N1.log`）；副本已删 | ✅ |
| **N2** | 持仓日错配（10-30≠11-27）跑脚本/接口 | equity_daily **0 行**；接口 null+reason+position_snapshot_date+snapshot_lag_days | 脚本：`gated=true, reason=持仓数据为 2026-10-30 落后 20 个交易日, rows_added=0, 跑后COUNT=0`（`negative_N2.log`）；接口：`gate=A-2, total_asset=null, position_snapshot_date=2026-10-30, snapshot_lag_days=20`（`negative_N2_api.json`） | ✅ |
| **N3** | 清理后的库 | `SELECT COUNT(*) FROM account_equity_daily` = 0 | `COUNT = 0`（清理留痕 + 终检一致） | ✅ |

### §三-B 正向用例（辅助）

| # | 用例 | 期望 | 实测 | 判定 |
|---|---|---|---|---|
| **P1** | 有本金 + 持仓日一致（/tmp 副本改 snapshot_date=11-27） | 写库 1 行 + 数字 | `COUNT=1, wrote=true, gated=false, total_asset=18855.91, rows_added=1`（`positive_P1.log`；副本已删） | ✅ |
| **P2** | 动态起始日 | 不同库不同值 | PROD 2026-05-11 / test_db 2026-01-05，断言 True（§R-3） | ✅ |

### §三-C 留痕
- [x] 清理污染行留痕（原值/删除时间/操作人/原因，含顾问所见原值两值如实登记）→ `contaminated_row_before_delete.json`
- [x] `FUND_FLOW_DATA_START` 常量删除 diff → `FUND_FLOW_DYNAMIC.diff`（grep 确认：仅注释/文档串提及，无常量定义）
- [x] 原型 sha256 不变 = `b1988677c15c4df2a0fbfb3d69d1d5ec64333d1647a5ddb83e6f7cf73d51675b`（与派单冻结基准一致；首取取证时误用 md5sum 写入 sha256 文件名得 694d3b4f…，已复核为命令笔误并重取，非文件变更）

### 零写与边界
- PROD md5 前后一致 `7cc9f484ce157382bf1b76b2e966a1d2`（`prod_md5_after.txt`）→ **生产库零写**
- `web/src/` 本单零改 ✅（现存 M 属 DS-DEV-035 未结案）
- 不触 indicators/ / gate / OOS / admission / 策略线任务表 / DS-DE-229、230 记录 / 顾问意见原文 / config yaml ✅
- SIM 库写操作：仅清理污染行 1 条 + 测试副本（/tmp，已删）；P1/N1 全在副本上做 ✅

### 自测起服证据
```
INFO: Application startup complete.  (uvicorn 127.0.0.1:8000)
py_compile web/server.py scripts/dsdev034/account_snapshot.py → 语法 OK
```

---

## 三必答

- **数据口径声明**：零清洗/填充改动。双闸门是「不出数」不是「造数」——不满足条件返回 null+reason，禁止 0 冒充；lag 按 `trade_calendar` 开市日计数（禁自然日，修 SIM 空表 bug 后 PROD 直查 20 交易日对齐）；污染行清理留痕含原值/时间/操作人/原因；PROD 全程 `mode=ro` 零写（md5 一致）。
- **指标来源声明**：零指标计算改动，未动 indicators/ 与判据权重；快照算法公式未改（仅前置双闸门拦截）；`FUND_FLOW_DATA_START` 由硬编码改事实查询（`MIN(trade_date)`）。
- **未成交/未执行记录**：无信号/回测改动；N1/N2/P1 测试副本均已删除（/tmp 清理），真库仅留清理动作本身。

## 遗留/风险
1. **A-2 闸门当前恒拦**：position_snapshot 停 10-30（落后 20 交易日），快照将一直 0 行直至持仓日更新——这是**正确行为**（顾问 A-2 要求），修复归持仓快照补数另单。
2. deposit 已存在（PM-786 录 +20000@11-27），A-1 在真库当前不触发；A-1 由 N1 副本取证。
3. `--force` 开关仅取证自测用，交付后建议按需评估是否保留（默认不带，闸门生效）。
4. 接口日期回退链使 equity 空表也能正确落闸门判读——如后续 PM 改口径需同步。

## 产出
本交付件；`scripts/dsdev034/account_snapshot.py`（双闸门）；`web/server.py`（account/equity + C-1 动态取）；`data/dsdev036/` 取证 11 文件；台账 DEV-036。

*开发 · 2026-11-30 · DEV-036 · DS-DEV-036（返工 A-1+A-2+C-1）· 双闸门 N1/N2/N3 全过（负向用例）+ P1/P2 过 · 污染行清理留痕（双值如实登记）· 零写 PROD md5 一致 · 原型 sha256 不变 · 待 PM 粗评 + 必派 R11*
