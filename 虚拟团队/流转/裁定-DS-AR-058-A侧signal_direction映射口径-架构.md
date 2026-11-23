# 裁定 · DS-AR-058 · A 侧 signal_direction 映射口径裁定（架构）

> **裁定角色**：架构（真独立会话，非 PM/测试/数据工程自兼、非子代理）
> **裁定时点**：2026-11-22 10:5x
> **线别**：系统线（承接 DS-AR-057 裁定项 2 A 侧修复路径）
> **性质**：口径裁定（仅出裁定，不写库、不改代码、不派单落地代码、不造数、不擅自映射）
> **触发**：DS-AR-057 裁定项 2（A 侧修复路径建议）+ DS-DE-130 `mapping_note.json` 四个待裁定项 + `scripts/r5_realtime_snapshot.py` L217 硬编码 None
> **台账**：架构段自取 **AR-060**（自检：台账 AR 段前最大 AR-059，未撞号）

---

## 一、结论速览（直接可用）

| 待裁定项 | 裁定结果 | 一句话依据 |
|---|---|---|
| **1. A 侧 `signal_direction` 取值域** | **`buy / sell / hold`** 三值枚举 | 与 B 侧 `signals.signal_type` 值域对齐（当前仅 `hold`，未来扩展 `buy/sell` 时同构）；语义表达“信号方向”最准确（买/卖/持有） |
| **2. 取值来源** | **①首选：读 `signals.signal_type` 按 code+trade_date 取**；②兜底：基于 close vs 前一日 close 涨跌判定（涨→buy、跌→sell、平→hold） | B 侧 `signals.signal_type` 是权威信号源（post_close 管道产出）；实时侧应复用同源、同口径信号，保证 A/B 可比；兜底逻辑仅在 B 侧无信号且需实时判定时启用 |
| **3. B→A 映射规则** | **直接值映射**：B 侧 `hold` → A 侧 `hold`；B 侧 `buy` → A 侧 `buy`；B 侧 `sell` → A 侧 `sell`；同值直通 | 值域同构（均为 `buy/sell/hold`），映射为恒等函数，零歧义、零损耗、可自动化验证 |
| **4. 无信号时 NULL 语义** | **当日 `signals` 无该 code 行 → A 侧保持 NULL（禁造数 R1）**；不得填默认值（如 `hold`/`flat`）伪造信号 | R1 禁造数：无信号 ≠ `hold`；`hold` 是明确的“持有/不交易”信号，NULL 才是“当日无信号产生” |

---

## 二、逐项裁定依据

### 1. A 侧 `signal_direction` 取值域：`buy / sell / hold`

**依据：**
- **与 B 侧对齐**：B 侧 `signals.signal_type` 当前值域 `{'hold'}`（DS-AR-057 实测 14 行），未来扩展 `buy/sell` 时同构；直接映射零转换成本
- **语义准确**：`buy/sell/hold` 是金融信号方向的标准三值（买入/卖出/持有），优于 `up/down/flat`（仅表价格涨跌、不含交易意图）或 `long/short/neutral`（含仓位暗示、易混淆）
- **AR-057 裁定项 2 建议**：「`signal_direction` 应表示信号方向（如 `buy/sell/hold` 或 `long/short/neutral`）」
- **脚本注释**（`r5_realtime_snapshot.py` L38-39）：「实时侧信号方向：沿用盘后同口径（收盘价相对昨收涨跌）」——说明意图是复用盘后信号口径，而非另造一套

**枚举定义（TEXT，NOT NULL 约束不加，允许 NULL）：**
```text
取值域：{'buy', 'sell', 'hold'}
语义：
  buy  ── 买入信号（当日建议建仓/加仓）
  sell ── 卖出信号（当日建议减仓/清仓）
  hold ── 持有/观望（当日不建议交易，维持现状）
NULL ── 当日无信号产生（R1 禁造数，不得填默认值）
```

---

### 2. 取值来源：①首选读 `signals.signal_type`，②兜底 close vs prev_close

**依据：**
- **权威性**：`signals.signal_type` 是盘后管道（post_close 管道）按策略产出的权威信号（DS-DE-125/AR-022 规范），A 侧实时侧复用同一源，保证口径一致（R4/R5 双管线同源）
- **同源性**：B 侧 `signals` 表由盘后管道 `compute_signals` 产出，A 侧实时快照作业（`r5_realtime_snapshot.py`）在同一交易日窗口内应读取同一信号源，避免「同策略、双口径」分歧
- **兜底必要性**：当日 `signals` 表尚未写入（如盘后管道延迟）或极少数标的无信号时，需实时判定；规范 §三.2 `adjust.py` 已有 `P_prev`（前收盘价）逻辑，复用 `close > P_prev` → `buy`、`close < P_prev` → `sell`、`close == P_prev` → `hold`

**优先级实现顺序：**
```python
def get_signal_direction(code: str, trade_date: str, close: float, prev_close: float, 
                         signals_conn) -> Optional[str]:
    # ① 首选：读 signals 表
    row = signals_conn.execute(
        "SELECT signal_type FROM signals WHERE code=? AND trade_date=?", (code, trade_date)
    ).fetchone()
    if row and row[0] in ('buy', 'sell', 'hold'):
        return row[0]
    # ② 兜底：基于 close vs prev_close
    if close > prev_close:
        return 'buy'
    elif close < prev_close:
        return 'sell'
    else:
        return 'hold'
```
> 注：若 `prev_close` 缺失（新股/停牌复牌），返回 `None`（不造数），不退化为 `hold`。

---

### 3. B→A 映射规则：直接值映射（恒等函数）

**依据：**
- **值域同构**：A 侧取值域 `{'buy','sell','hold'}` 与 B 侧 `signals.signal_type` 值域同构（当前 `{'hold'}`，未来扩展同构）
- **零歧义**：映射为恒等函数 `f(x) = x`，无歧义、无信息损失、可自动化验证（`A == B` 即 PASS）
- **可扩展**：B 侧未来新增 `strong_buy`/`strong_sell` 时，A 侧同步扩展取值域，映射仍为恒等

**映射表：**
| B 侧 `signals.signal_type` | A 侧 `signal_direction` | 备注 |
|---|---|---|
| `buy` | `buy` | 直接透传 |
| `sell` | `sell` | 直接透传 |
| `hold` | `hold` | 直接透传（当前唯一值） |
| *其他未来值* | *同值* | 同构扩展 |

> **边界**：B 侧若出现 A 侧取值域外的值（如 `strong_buy`），A 侧同步扩展取值域后再映射，**不得**强行映射到现有三值。

---

### 4. 无信号时 NULL 语义：保持 NULL，禁造数

**依据：**
- **R1 禁造数**：`signals` 表无该 code 行 = 当日策略未对该标的产生信号，**不等于** `hold`（`hold` 是明确的“持有/不交易”信号）；填默认值即伪造信号（R1 违规）
- **DS-AR-057 裁定项 2**：「禁造数：当日无信号时保持 None（不填 'hold' 或其他默认值）」
- **PM-088 双源分层**：实时侧（advice 层）允许 NULL、显式告知降级，不得静默补全
- **de038 第 4 项对拍逻辑**（AR-057 裁定项 2）已定：「NULL/NaN/空串跳过（双侧 NULL 跳过、单侧 NULL not_run）」

**实现：**
```python
# 当 signals 表无该 code+trade_date 行
signal_direction = None  # 明确赋 None，不填 'hold'、不填 'flat'
```
> 存储：`signal_direction` 列 TEXT，允许 NULL（无 NOT NULL 约束），NULL 即“当日无信号”

---

## 三、影响范围

| 裁定项 | 影响范围 |
|---|---|
| **取值域** | `scripts/r5_realtime_snapshot.py` L217 硬编码 `None` 处改为按上述逻辑赋值；`realtime_daily_snapshot.signal_direction` 列允许 NULL、取值域限定为三值 |
| **取值来源** | `r5_realtime_snapshot.py` 主循环中增加读 `signals` 表逻辑（优先）、兜底 close vs prev_close 逻辑 |
| **映射规则** | 无需额外映射代码（恒等函数）；de038 第 4 项对拍直接比较 `A.signal_direction == B.signal_type` |
| **NULL 语义** | de038 第 4 项对拍：双侧 NULL 跳过、单侧 NULL 计 `not_run`；A 侧写入 NULL 不计入 MISMATCH |

---

## 四、实施边界（数据工程 DS-DE-13x 落地单）

| 项目 | 裁定要求 | 落地单自行设计 |
|---|---|---|
| **L217 修复** | 按上述四项逻辑实现 `signal_direction` 赋值 | 具体 SQL/参数化由数据工程设计 |
| **dry-run 验证** | 必须包含：有 B 侧信号时值对齐、无 B 侧信号时 A 侧 NULL、兜底逻辑触发 | 测试用例由数据工程设计 |
| **de038 第 4 项** | A 侧修复后再跑，预期 `NOT_RUN → PASS/MISMATCH` | 跑批时机归 PM 调度 |
| **不含** | 不改裁定/复核/交付件原文、不写库、不改其它代码、不派单、不判 gate、不触 OOS | — |

---

## 五、边界声明

- **只出裁定**：不写库、不改代码、不派单落地代码（数据工程另立单 DS-DE-13x）
- **R7 只增不改**：不改裁定/复核/交付件/报告原文
- **不造数**：无信号时保持 NULL，不得填默认值
- **不擅自映射**：映射规则由架构裁定，数据工程据此落实，不得自行定口径
- **不判 gate（0/23）、不触 OOS、不升 admission**、不起子代理、不改索引主表（PM 更新）
- **裁定 ≠ 可改表 ≠ 放行 ≠ R5 闭环 ≠ de038 出实测 ≠ DS-DE-108 结案 ≠ 升 admission**

---

## 六、依据链

- DS-AR-057 裁定项 1/2/3（NOT_RUN 合规 + A 侧修复路径建议 + B 侧信号覆盖现状）
- `data/dsde130/mapping_note.json` 四个待裁定项（取值域/来源/映射/NULL 语义）
- `scripts/r5_realtime_snapshot.py` L38-39 注释 + L217 硬编码 `None`
- 生产库 `signals` 表（14 行、值域 `{'hold'}`）+ 实时库 `realtime_daily_snapshot`（2728 行全 NULL）
- DS-AR-057 裁定项 1/2/3、DS-QA-055 C-5、DS-DE-127 交付件 §一.4
- `01-红线与约束.md` R1/R5/R7/R11、PM-088（双源分层）

---

*架构独立裁定 · 2026-11-22 10:5x · DS-AR-058 / AR-060 · 仅裁定、不执行、不越权*