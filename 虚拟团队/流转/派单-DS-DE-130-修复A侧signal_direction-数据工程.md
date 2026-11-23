# 派单 · DS-DE-130 · 修复 A 侧 realtime_daily_snapshot.signal_direction（承接 DS-AR-057 裁定项 2）· 数据工程

> **编号**：DS-DE-130（系统线·数据工程段）
> **承接角色**：数据工程（真独立会话）
> **派单回合**：PM-436（台账）
> **前置自证**：DE 段前最大 DS-DE-129 → 130，全库 `grep 'DS-DE-130'`=0、`pre_dispatch_check.sh DS-DE-130` EXIT=0；**编号由 PM 统一分配**（§五.2）
> **依据**：`裁定-DS-AR-057-de038第4项NOT_SAME_SEMANTIC口径裁定-架构.md`（裁定项 2 A 侧修复路径建议）；DS-DE-127（DE-153）交付件 §一.4 NOT_SAME_SEMANTIC 停下报 PM；`scripts/r5_realtime_snapshot.py` L217 硬编码 None；台账 PM-436、AR-059；`01-红线与约束.md` R1/R5/R7/R11。

---

## 〇、一句话说清要干什么

按 DS-AR-057 裁定项 2，修复 `scripts/r5_realtime_snapshot.py` L217 硬编码 `signal_direction = None` 的问题——让 A 侧 `realtime_daily_snapshot.signal_direction` 有值（与 B 侧 `signals.signal_type` 对齐或至少可比对），为 de038 第 4 项跨源信号对拍铺路。**当前 A 侧 2728 行全 NULL、de038 第 4 项 NOT_RUN 合规但无实质对拍结论**。本单修复后，A 侧当日有信号则有值、无信号保持 None（**禁造数 R1**）。

---

## 一、前置状态核实表（必填）

| 项 | 当前状态（PM 核实） |
|---|---|
| A 侧 | `store_sys_realtime.db.realtime_daily_snapshot.signal_direction`：2728 行全 NULL（`r5_realtime_snapshot.py` L217 硬编码 None） |
| B 侧 | `fusiontrader.db.signals.signal_type`：14 行全 11-02、值域 `{'hold'}`、覆盖 sz.000001/sh.600000 |
| de038 第 4 项 | NOT_RUN 合规（DS-AR-057 裁定项 1），A 侧修复后再跑 |
| 生产库 | `fusiontrader.db` mtime=00:24:40 未变；`signals` 表 8 列（id/ts/code/signal_type/confidence/trigger_factor/position_suggestion/source） |
| 实时库 | `store_sys_realtime.db` mtime=09:0x（DS-DE-129 未写、DS-DE-125 块 B 写过 11-20 因子行） |

---

## 二、任务块

### 块 A（必做·改脚本）：修复 r5_realtime_snapshot.py L217 硬编码 None

**当前代码**（L217）：
```python
signal_direction = None  # 硬编码 None
rconn.execute(
    """INSERT INTO realtime_daily_snapshot
       (code, trade_date, ..., signal_direction, ...)
       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) ..."""
)
```

**修复方向**（**须先明确 signal_direction 应该是什么，再落地**）：

1. **明确 signal_direction 取值域**：
   - **选项 1**：从 `signals.signal_type` 读当日信号（如 11-02 的 hold），当日无信号保持 None；
   - **选项 2**：定义方向判定逻辑（如基于 close vs 前一日 close 的涨跌，涨→`buy`/`long`、跌→`sell`/`short`、平→`hold`/`neutral`）；
   - **选项 3**：从因子推导（如动量因子 > 0 → `buy`、< 0 → `sell`）。
   - **须先回答**：`signal_direction` 应该是什么取值域？与 B 侧 `signal_type` 如何映射（如 `hold` 对应 A 侧哪个值）？**须停下报 PM/架构确认，不得自行猜映射**。

2. **改代码**：
   - 替换 L217 硬编码 None，改为从 signals 表读、或调用方向判定逻辑；
   - **禁造数**：当日无信号（signals 表无该 code/ts 的行）时保持 None（不填 `'hold'` 或其他默认值）；
   - **保持兼容**：不破坏现有 INSERT/UPDATE 逻辑、不改其他列。

3. **验证**：
   - dry-run：生成一个交易日（如 11-02 或最新交易日）的快照，检查 signal_direction 是否有值；
   - 若当日 signals 无数据，signal_direction 应保持 None（不造数）；
   - 若当日 signals 有数据，signal_direction 应有对应值（如 `hold`）。

**验收**：
- 修改后 `scripts/r5_realtime_snapshot.py` L217 不再硬编码 None；
- dry-run 留痕 `data/dsde130/blockA_dryrun.json`（含 signal_direction 有值/无值样本、来源说明）；
- 原脚本 md5 留痕（改前/改后）；
- 不写实时库（只改脚本 + dry-run 验证）。

### 块 B（必做·验证）：dry-run 验证 + 单测

1. **dry-run 验证**：
   - 选一个交易日（如 11-02，signals 有数据）+ 一个 code（如 sz.000001），跑 r5_realtime_snapshot.py dry-run；
   - 检查生成的 realtime_daily_snapshot 行 signal_direction 是否有值（如 `hold`）；
   - 选一个 signals 无数据的交易日，检查 signal_direction 是否保持 None（禁造数）；
   - 留痕 `data/dsde130/blockA_dryrun.json`。

2. **单测**：
   - `data/dsde130/test_signal_direction.py`，覆盖：
     - 当日 signals 有数据 → signal_direction 有值；
     - 当日 signals 无数据 → signal_direction 保持 None；
     - 多标的/多交易日场景；
     - **独立复跑 EXIT=0、全 PASS**。

3. **值域映射口径确认**（必做·不写库）：
   - 若信号方向映射口径未定（如 `hold` 对应 A 侧哪个值），**停下报 PM/架构**，不得自行猜映射；
   - 映射口径确认后写入 `data/dsde130/mapping_note.json`（供后续 de038 第 4 项参考）。

### 块 C（不做·边界声明）

- 本单**不写实时库**（只改脚本 + dry-run 验证）；
- **不改 de038_parity_check.py**（那是 DS-DE-127 事，已修好）；
- **不写生产业务库**（fusiontrader.db 全程 mode=ro）；
- 不改裁定/复核报告原文（R7）；
- 不判 gate（0/23）、不触 OOS、不升 admission、不起子代理、不改索引主表（DE 段回合自取）。

---

## 三、硬边界

- **零写实时库**：仅 dry-run 验证、不写 store_sys_realtime.db；
- **零写生产库**：fusiontrader.db 全程 mode=ro；
- **R7 只增不改**：脚本新增 signal_direction 逻辑、原有逻辑不删不改；
- **不造数（R1）**：当日无信号保持 None、不填默认值；
- **值域不同义停下报 PM/架构**：映射口径未定时不自行猜映射、不硬编码 CASE WHEN；
- 不判 gate（0/23）、不触 OOS、不升 admission、不起子代理、不改索引主表（DE 段回合自取，前最大 DE-155 → 156）。

---

## 四、交付物与落点

1. `虚拟团队/流转/交付-DS-DE-130-修复A侧signal_direction-数据工程.md`：代码差异（L217 前后对比）、值域映射口径（含 `data/dsde130/mapping_note.json`）、dry-run 验证留痕、单测结果、md5 前后。
2. `data/dsde130/`：`blockA_dryrun.json` / `test_signal_direction.py` + 结果 / `mapping_note.json` / 修改后脚本副本。
3. 台账 DE 段自取回合号（前最大 DE-155 → 156），**不改索引主表**。

---

## 五、验收口径（PM 粗评，两段分开验）

- **数据到位**：L217 不再硬编码 None、dry-run 验证 signal_direction 有值/无值符合预期、单测全 PASS、原脚本 md5 留痕、实时库未动；
- **下游可用**：A 侧 signal_direction 有值后 de038 第 4 项可跑（需 B 侧信号覆盖面扩大后才能真正对拍）、值域映射口径已定（或已停下报 PM 定口径）。

> 📌 可直接复制转发的提示词见 PM 会话正文，本文件只留占位注记；承接角色按会话正文提示词执行。