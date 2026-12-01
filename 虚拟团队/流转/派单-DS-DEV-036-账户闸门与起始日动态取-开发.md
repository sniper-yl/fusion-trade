# 派单：DS-DEV-036 · 账户闸门（无本金/持仓日错配不写库）+ 起始日动态取（返工：A-1+A-2+C-1 合并）

> **单号**：DS-DEV-036
> **索引**：#491
> **台账回合**：PM-788（编号更正 PM-789）
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：**返工**（外部顾问 2026-11-30 出具，承接线=开发；不并入已结案 DS-DEV-034）
> **顾问意见**：返工意见-DS-DEV-034-UI第二批-2026-11-30.md（A-1+A-2+C-1 合并）
> **优先级**：P1（A-1 是顾问判「必须」，A-2 是核心算法错误）
> **硬约束（用户拍板）**：**不改 fusiontrader-prototype.html**（sha256 `b1988677…` 为冻结基准）

> ⚠️ **R7 编号更正注记（2026-11-30 PM-789，用户纠错，原文不删）**：本单原按 PM-788 误取 **DS-DE-232**，`DE` 段位**与承接角色矛盾**——`*DE-*` 唯一承接=数据工程，开发不得执行（单号归属，公共条款 §八）；返工单承接线=开发，应用 `DEV` 段位。用户当场纠错。本单更正为 **DS-DEV-036**（DEV 段水位 035→036，三重核查 0 撞号，pre_dispatch EXIT=0），行号 #491 保留。索引/流水同步更正，原始 PM-788 误取留痕于本注记。

---

## §一 返工背景与库状态时间差

### 顾问所见（2026-11-30 06:46 前后）
- `account_cash_event` **0 条**（无本金）
- `account_equity_daily` 1 行 **-1144.09 / cash=-22943.09 / market_value=21799.0**（总资产为负，会计不成立）
- `position_snapshot` 最新 2026-10-30（30 只）

### 当前状态（PM 2026-11-30 14:3x 实测，**与顾问所见已不同**）
- `account_cash_event` **1 条**（PM-786 用户指令录入：deposit +20000@11-27）
- `account_equity_daily` 1 行 **18855.91 / cash=-2943.09 / market_value=21799.0**
- `position_snapshot` **仍是 2026-10-30（30 只）** ← **A-2 完全适用，未修**

### 判断（PM 独立裁定）
1. **A-1 闸门逻辑仍未实现**：脚本当前"有本金就写"是因 PM-786 碰巧录了 deposit，**不是闸门生效**。顾问核心观点（无本金时必须 0 行 + 返回"未录入本金"）**依然成立且未修**。A-1「清理污染行」子项因 PM-786 录入已部分缓解，但**闸门代码仍缺**——必须实现。
2. **A-2 完全适用且未修**：position_snapshot 仍停 10-30，与快照日 11-27 差 20 个交易日，**当前脚本照样用 10-30 持仓数量配 11-27 价格算出市值**——这是顾问指的核心算法错误，**仍然存在**。
3. A-1 与 A-2 同一次修改：**两个前置条件（有本金 + 持仓日与快照日一致）任一不满足，一律不写库、不出数、给出原因**。

---

## §二 返工要求（A-1 + A-2 闸门 + C-1 起始日动态取）

### R-1（A-1+A-2）：账户双闸门

**闸门规则**：脚本 `scripts/dsdev034/account_snapshot.py` 在写 `account_equity_daily` 前，必须检查两个前置条件，**任一不满足即不写库、接口返回 null + reason，不得写任何数字**：

| 条件 | 不满足时的行为 |
|---|---|
| **有本金** | `account_cash_event` 中无 `event_type='deposit'` 记录 → 不写库 + 接口 `total_asset: null` + `reason: "未录入本金"` |
| **持仓日一致** | `position_snapshot` 最新 `snapshot_date != D`（快照日）→ 不写库 + 接口 `total_asset: null` + `reason: "持仓数据为 MM-DD，落后 N 个交易日"` + 组件明细含 `position_snapshot_date` + `snapshot_lag_days` |

**清理已污染行**（顾问 §二A-1判据 3）：当前库已有 1 行（18855.91），但该行是在**闸门未生效、持仓日错配**的情况下写入的，属污染数据。删除时**必须在交付件留痕**：
```
原值：trade_date=2026-11-27, total_asset=18855.91, cash=-2943.09, market_value=21799.0
删除时间：YYYY-MM-DD HH:MM:SS
操作人：DS-DEV-036（承接：开发）
原因：持仓日错配（position_snapshot 10-30 ≠ 快照日 11-27，差 20 交易日），闸门未生效期间写入
```

> ⚠️ 顾问原文引用的原值是 -1144.09 / -22943.09 / 21799.0（PM-786 录本金前的污染值）。实际当前值为 18855.91 / -2943.09 / 21799.0（PM-786 录本金后）。**两种值都如实登记，不删原文、不改顾问意见文件。**

### R-2（A-1 判据 2）：接口无本金/持仓日错配时返回 null + reason

接口（`GET /api/account/equity` 或同等端点）：
- 无本金 → `total_asset: null` + `reason: "未录入本金"`
- 持仓日错配 → `total_asset: null` + `reason: "持仓数据为 MM-DD，落后 N 个交易日"` + 组件明细含 `position_snapshot_date` + `snapshot_lag_days`
- **不得返回任何数字**（禁 `total_asset: -1144.09` 或 `18855.91`）

### R-3（C-1）：`FUND_FLOW_DATA_START` 改动态取值

`web/server.py` 中 `FUND_FLOW_DATA_START = "2026-05-11"` 硬编码常量**删除**，改为：
```python
# web/server.py 或同等位置
def get_fund_flow_data_start():
    con = sqlite3.connect("file:data/fusiontrader.db?mode=ro", uri=True)
    r = con.execute("SELECT MIN(trade_date) FROM stock_l4_fund_flow_eastmoney").fetchone()
    con.close()
    return r[0] if r and r[0] else None
```
**判据**：接口返回 `note: "数据起始 YYYY-MM-DD"` 的日期改为动态值（如库内有 2026-01-05 的数据，返回 `"数据起始 2026-01-05"`）。

---

## §三 验收门槛（**以负向用例为主**，不接受正向证据）

> **顾问 §六 明确**：本次三处问题的共同特征是「写了、跑通了、被判成立了，但结果不对」。**复核不再以「脚本退出码 0 / 新增 1 行 / JSON 字段齐全」为判据**，改以**负向用例**为主。

### §三-A **负向用例**（**核心判据，缺一不结案**）

| # | 用例 | 期望行为 |
|---|---|---|
| **N1** | `account_cash_event` 无 deposit 记录时跑脚本 | `account_equity_daily` **新增 0 行**（`COUNT(*)` 重跑前后不变）；接口 `total_asset: null` + `reason: "未录入本金"` |
| **N2** | `position_snapshot` 停留在旧日期（如 10-30）时跑脚本 | `account_equity_daily` **新增 0 行**；接口 `total_asset: null` + `reason: "持仓数据为 MM-DD，落后 N 个交易日"` |
| **N3** | 清理后的库（0 行 equity_daily） | `SELECT COUNT(*) FROM account_equity_daily` = **0**（顾问 A-1 判据 4） |

### §三-B 正向用例（辅助，仅两条件都满足时才写库）

| # | 用例 | 期望 |
|---|---|---|
| **P1** | 有本金 + 持仓日与快照日一致（需新快照触发） | 写库 1 行 + 接口返回数字 |
| **P2** | `FUND_FLOW_DATA_START` 动态取 | 测试副本插入 `2026-01-05` 记录后，查询 `date=2026-02-01` → `note: "数据起始 2026-01-05"` |

### §三-C 留痕

- [ ] 清理污染行时交付件留痕（原值/删除时间/操作人/原因）
- [ ] `FUND_FLOW_DATA_START` 常量删除 diff 留痕
- [ ] 原型 sha256 不变（`b1988677…`）

---

## §五 执行约束

- ❌ **禁止改 `ui-prototype/fusiontrader-prototype.html`**（sha256 `b1988677…` 为冻结基准，用户拍板硬约束）
- ❌ **禁止改顾问意见文件原文**（`返工意见-DS-DEV-034-UI第二批-2026-11-30.md`）
- ❌ **禁止触碰 DS-DE-229 / DS-DE-230 的既有记录**（顾问未复核，不构成判断）
- ❌ **禁止以「退出码 0 / 新增 1 行 / 字段齐全」作为闸门生效证据**（顾问 §六明确）
- ❌ **禁止碰 indicators/**（R4）、不判 gate/admission/OOS
- ❌ 不改 R-B 相关（A-3 归 PM，见索引 #493）
- ✅ 可改 `scripts/dsdev034/account_snapshot.py`（闸门逻辑）
- ✅ 可改 `web/server.py`（接口 null+reason、C-1 动态取）
- ✅ 可写 SIM 库（清理污染行 + 测试副本）

---

## §六 交付物与取证

| 交付物 | 落点 |
|---|---|
| 交付件 | `虚拟团队/流转/交付-DS-DEV-036-账户闸门与起始日动态取-开发.md` |
| 闸门 diff | `data/dsde232/`（gate_logic.diff + FUND_FLOW_DYNAMIC.diff） |
| 污染行清理留痕 | 交付件 §R-1（原值/删除时间/操作人/原因） |
| 负向用例取证 | `data/dsde232/negative_N1.log / N2.log`（脚本输出 + DB COUNT 前后对比） |
| 台账回合 | DEV-233（开发自行追加） |

---

## §十 Git 结案提交锁定

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | ☑ 协调线（结案人=PM） |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | PM-788 |
| 预取结案编号 | PM-789（最大号+1，只增不复用） |
| 锁定时点 | 2026-11-30 |

### ③ 结案判据
- [ ] **N1 负向用例过**：无本金 → equity_daily 0 行 + 接口 null+reason
- [ ] **N2 负向用例过**：持仓日错配 → equity_daily 0 行 + 接口 null+reason+position_snapshot_date+snapshot_lag_days
- [ ] **N3 负向用例过**：清理后 equity_daily COUNT(*)=0
- [ ] **P2 过**：FUND_FLOW_DATA_START 动态取
- [ ] **污染行清理留痕**（原值/删除时间/操作人/原因）
- [ ] **原型 sha256 不变**（`b1988677…`）
- [ ] R11 独立复核：☐ 通过
- **结案判定**：N1+N2+N3 全过 + P2 + 留痕 + 原型不变 → 结案放行提交

### ④ 交付物文件边界
| # | 文件/路径 | 性质 | 归属确认 |
|---|---|---|---|
| 1 | `scripts/dsdev034/account_snapshot.py` | 修改（闸门逻辑） | ☐ 属本单 |
| 2 | `web/server.py` | 修改（接口 null+reason + C-1 动态取） | ☐ 属本单 |
| 3 | `data/fusiontrader_sim.db` | 修改（清理污染行） | ☐ 属本单 |
| 4 | `虚拟团队/流转/交付-DS-DEV-036-*.md` | 新增 | ☐ 属本单 |
| 5 | `data/dsde232/` | 新增（取证） | ☐ 属本单 |

---

> 📌 提示词见会话正文

*PM 派单 · 2026-11-30 · DS-DEV-036（返工 A-1+A-2+C-1 合并）*
