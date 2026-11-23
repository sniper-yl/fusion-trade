# 交付 · DS-DE-134 · QA-064 W-1 留痕字段瑕疵清尾（数据工程）

- 交付角色：数据工程
- 线别：系统线
- 单号：DS-DE-134（清尾单）
- 交付时间：2026-11-22T22:3x+08:00
- 承接来源：DS-QA-064 复核 W-1 + PM-452 决策（方案 A：纳入清尾单，统一承接 R7 追加注记）
- 触发：DS-DEV-011（#350）已闭环，触发条件满足；用户直接指令执行

---

## 一、任务范围

PM-452 预含 DS-DE-134 = QA-064 W-1（`diff_rollback_ledger_*.json` 的 before/after md5
字段瑕疵，before 应为 `8217bda6` 但实记 `39c4fd25`），R7 追加注记订正；其他遗留（如有）合并。

**范围确认**：复核 QA-064 共 W-1~W-4 四个观察点——
- **W-1**（留痕字段瑕疵）→ 本单订正对象
- W-2（当前 md5 差异说明）/ W-4（复核背景）→ 说明性观察点，无动作项
- W-3（表述 caveat）→ DS-QA-046 已裁定"表述错误、内核成立"，沿用前次口径，无动作项

→ DS-DE-134 实际动作项 **仅 W-1**，无其他遗留需合并。

---

## 二、W-1 独立复算（实证坐实，可复跑）

订正对象：`data/de113_enhance/diff_rollback_ledger_20261120_153405.json`

| 字段 | diff JSON 现记 | 独立复算正确值 | 判定 |
| --- | --- | --- | --- |
| `ledger_md5_before` | `39c4fd25...` | `8217bda64d78d629910179c159bf7f13` | ❌ 错记 |
| `ledger_md5_after` | `39c4fd25...` | `39c4fd25...` | ✅ |
| `target_md5` | `39c4fd25...` | `39c4fd25...` | ✅ |

复算方法：Python `hashlib.md5` 对文件字节流全量读取（证据 `data/dsde134/md5_evidence.json`）：
- 回退**前**污染态备份（含虚假 v2 文案）= `8217bda6...` ← before 应取此值
- 回退**后**干净基线（de389 备份）= `39c4fd25...` ← diff JSON 错把这个"回退后"值记成 before

**判定**：W-1 CONFIRMED。`ledger_md5_before` 应为 `8217bda6`，现误记 `39c4fd25`。
**实质回退成立**（after 与 target_md5 均为 `39c4fd25`，回退目标达成、污染态已清除），
**仅 before 留痕字段测量时机有误、不影响回退实质有效性**——与 DS-QA-064「PASS_WITH_CAVEAT（W-1 非阻断）」一致。

---

## 三、根因（已定位到行，仅 dsde113 有此 bug）

`scripts/dsde113_rollback_anchor.py`：
- L79 `LEDGER.write_bytes(dump_ledger(d))` —— **先覆盖写**回退台账
- L87 `"ledger_md5_before": md5(LEDGER)` —— **再取 md5**，文件已被 L79 覆盖，
  故捕获到"回退后"干净值 `39c4fd25`，非回退前污染值 `8217bda6`

正确的 before 值 L68 `actual_md5 = md5(BACKUP)` 已算出（打印为"改前备份 md5"），但 L87 未采用。

**对照坐实**：兄弟脚本 `dsde107`(L86)/`dsde109`(L74)/`slde110`(L167) 均正确写 `md5(BACKUP)`，
唯 `dsde113_rollback_anchor.py` 写成 `md5(LEDGER)`。

---

## 四、R7 处置（只增不改）

- **原 diff JSON 一字未动**（保留 `ledger_md5_before=39c4fd25` 原貌），订正以新增注记为准。
- 新增 `data/dsde134/R7订正注记-W1-diff留痕md5字段瑕疵.md`，引用该 diff 须带本注记。
- **唯一性核验**：全库 `diff_rollback_ledger_*.json` **仅 1 个**，无重复留痕需连带订正。
- **未擅改历史脚本**：`dsde113_rollback_anchor.py` 是"当时实际跑了什么"的历史留痕，本单不改其原文。

---

## 五、三必答字段

- **数据口径声明**：未动数据清洗/填充逻辑；未改原 diff JSON、未改资产台账主文件
  `底座-数据资产台账.json`（md5 `99053cb7` 含回退后合法后续修改 = QA-064 W-2，非本瑕疵对象、本单不碰）、
  未改 `data_source_registry`、未写任何库。产出仅 `data/dsde134/`。
- **指标来源声明**：未动指标计算，未触发盘后/实时同步。
- **未成交/未执行记录**：清尾单无信号、无回测、无成交。

---

## 六、边界

零写生产库/实时库、R7 只增不改、不造数（R1）、不判 gate（0/23）、不触 OOS、
不升 admission、不起子代理、不改索引主表（#状态归 PM 回写）、未写复核报告（R11 归测试/质量）。
**本单 = 留痕字段订正，不改变 QA-064 复核结论，不改变 DS-DE-113 返工实质有效性。**

---

## 七、遗留/建议（供 PM 裁定，不在本清尾单执行）

`dsde113_rollback_anchor.py` L87 的 `md5(LEDGER)` → `md5(BACKUP)` 修复属"防未来同型脚本
复制此错"（该脚本为一次性历史回滚、不会重跑）。是否纳入归 PM 裁定，本单按 R7 未动。

---

## 八、交付物

- `data/dsde134/md5_evidence.json`（独立复算证据，可复跑）
- `data/dsde134/R7订正注记-W1-diff留痕md5字段瑕疵.md`（R7 追加订正）
- `虚拟团队/流转/交付-DS-DE-134-W1留痕md5字段瑕疵清尾-数据工程.md`（本文件）
- 台账：DE-162（资金流探源补录）+ DE-163（本单）追加回合
