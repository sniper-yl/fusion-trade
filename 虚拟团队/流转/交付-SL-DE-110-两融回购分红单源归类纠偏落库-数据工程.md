# 交付 · SL-DE-110 · 两融/回购/分红 单源归类纠偏落库（数据工程）

> **线别**：策略线（dual/双线数据的策略线那一半）
> **性质**：按守门人 SL-196 裁定落库（三项按业界公告披露型单源归类纠偏）
> **承接角色**：数据工程（独立执行会话，非子代理）
> **执行时间**：2026-11-20 14:17~14:18
> **裁定依据**：`裁定-SL-196` §二（逐项裁定）/ §四（统一裁定汇总）/ §五（越权边界 + 闸 4 回看）

---

## 一、⚠️ 与派单的一处重要更正（registry 现状）

**派单第 3 条称「registry 中 DA-CMN-17-validation 行（现 admission: pending）」，实测不符。**

| 项 | 派单假设 | **实测（改前）** | 处置 |
|---|---|---|---|
| DA-CMN-17-validation quality_status | pending | **`admission: admitted`** | **不重复改 admission**（已 admitted），仅追加 SL-196 归类依据到 notes |
| DA-STR-12 / DA-STR-23 registry validation 行 | （未提及） | **无此行** | 仅改资产台账条目，registry 不动 |

**为什么已 admitted**：registry validation 行 notes 显示——**守门人 SL-152 已于 2026-11-19 将 DA-CMN-17 复签为 admitted**（事实型·单源四项校验满足 SL-AR-008）。SL-196 本次是**归类纠偏确认**（按业界公告型单源，与 SL-195 业绩预告同批次），系补充归类依据、非首次复签。

> **如实在案记录**：不假装"完成了 pending→admitted"（那会重复已做的动作、且与事实不符）。真实改动见下。台账条目 idx55 的 status/health/admission 三字段确实仍是 pending，已按裁定改为 active/ok/admitted。

---

## 二、三项改动内容（仅这三项，零越权）

### 项 1 · DA-STR-12 两融明细（台账 idx21）— 归类纠偏
| 字段 | 改前 | 改后 |
|---|---|---|
| ruling | （无 ruling 字段） | 补记 `SL-196按业界交易所披露型单源归类纠偏(原加工型双源口径作废)…` |
| source | `akshare` | `交易所官网主源(权威披露)/东财转引(抽检)` |
| last_verified | 2026-11-18 | 2026-11-20 |
| **status / health** | **`warn` / `warn`** | **保留 warn（不动）** |

> **为何不动 status/health**：两融的 warn 反映的是**真实数据缺口**（anchor 注明"parquet 未入主库、主库 margin 表=0 行"），与归类无关。**不借归类纠偏掩盖数据缺口**——若把 warn 改成 ok 会构成"声明值≠实测值"。归类纠偏与数据入库状态是两件事，后者归另单。

### 项 2 · DA-CMN-17 回购明细（台账 idx55）— pending→admitted
| 字段 | 改前 | 改后 |
|---|---|---|
| status | `pending` | `active` |
| health | `pending` | `ok` |
| admission | `pending` | `admitted` |
| ruling | `SL-115/PM-287/SL-125(维持 pending);补登于 SL-140` | 追加 `SL-152复签admitted; SL-196按业界公告型单源复签(原卡第二数值源口径作废)…` |
| source | `akshare/东财(单源)` | `东财主源(公告型单源)+巨潮/同花顺抽检` |
| last_verified | 2026-11-18 | 2026-11-20 |
| anchor.note | validation=admission: pending… | validation=admission: admitted(SL-152复签+SL-196归类确认,2026-11-20)… |

### 项 3 · DA-STR-23 分红除权除息（台账 idx58）— 归类确认
| 字段 | 改前 | 改后 |
|---|---|---|
| ruling | （无 ruling 字段） | 补记 `SL-196归类确认:事实型/公告型单源(巨潮分红公告PDF一手公开披露)…` |
| last_verified | 2026-11-19 | 2026-11-20 |
| **status** | **`satisfied_existing`** | **维持（不动）** |

> §四裁定：分红 satisfied_existing 维持，仅补单源归类依据，无 admission 阻塞。复权因子（DA-CMN-02）联动但**仍归核心双源，不因本裁定放宽**（已写入 ruling）。

### registry · DA-CMN-17-validation 行
| 字段 | 改前 | 改后 |
|---|---|---|
| quality_status | `admission: admitted`（SL-152 已签） | **不变**（不重复改） |
| notes | 368 字符 | **588 字符**（追加 220 字符 SL-196 归类依据） |

---

## 三、字节级 diff 验证

| 校验项 | 实测 | 判定 |
|---|---|---|
| 变化条目索引（结构化比对全 59 条） | **严格 `[21, 55, 58]`** | ✅ |
| 维持双源 5 项（DA-CMN-01/02/05/15/16） | 字节未变 = True × 5 | ✅ 零改动 |
| registry DA-CMN-17-exhibit（系统线行） | `admission: system_only`、notes 368 字符改前后一致 | ✅ 零改动 |
| 文件行数 | 1183 → 1185（idx55 anchor.note 单行变多行所致，非额外条目变更） | ✅ |
| 台账 md5 | 改前 `ca456fdb64073b54527c708cd35e5d39` → 改后 `75f66db76d83737c575cdb98f2f728ff` | 留痕 |

> 字节级保真：原文件 indent=1 + CRLF，写回严格 round-trip（仅三项条目内容变化反映到字节层，其余条目字节零改动）。

---

## 四、禁写字样校验（PM-088）

四段新增文本（三项 ruling + registry notes 追加段）**均未肯定使用「双源交叉验证通过」**。如实标注：
- 两融：「交易所披露单源/东财系转引；禁写『双源交叉验证通过』（同源转引不算双源）」
- 回购：「东财主源+巨潮/同花顺抽检；禁写『双源交叉验证通过』」
- 分红：「事实型/公告型单源（巨潮一手）」

> **自检逻辑更正（如实记录）**：首版断言用"是否含该字样"粗判，被"禁写「双源交叉验证通过」"这类**否定语境**误报；已改为识别否定语境（禁写/不算双源/非双源/不作双源），只拦"肯定使用"。修正后校验通过——这本身不是数据问题，是自检脚本逻辑精确化。

---

## 五、留痕

| 项 | 路径 / 值 |
|---|---|
| 资产台账备份 | `data/slde110/资产台账_backup_slde110_20261120_141529.json` |
| 备份 md5（=改前） | `ca456fdb64073b54527c708cd35e5d39` |
| 改后 md5 | `75f66db76d83737c575cdb98f2f728ff` |
| diff 留痕 JSON | `data/slde110/diff_slde110_20261120_141757.json` |
| 落库脚本 | `scripts/slde110_margin_buyback_dividend_reclass.py`（dry-run→apply，含变化范围断言 + exhibit 零改动断言 + 否定语境感知的禁写校验） |

---

## 六、零越权 / 边界声明

- **仅改这三项相关行**：资产台账仅 idx21/55/58 + registry 仅 DA-CMN-17-validation（追加归类依据）；其余 56 个资产条目字节零改动。
- **未动维持双源项**：DA-CMN-01 日线 / DA-CMN-02 复权因子 / DA-CMN-05 股本 / DA-CMN-15 股东人数 / DA-CMN-16 限售解禁，五项字节未变（抽查确认）。
- **未动系统线 exhibit 行**：DA-CMN-17-exhibit 改前后完全一致（脚本断言）；系统线 exhibit 归 PM+架构另单。
- **未写生产库业务表**：仅改 `data_source_registry` 元数据表 + 资产台账 JSON；stock_daily / daily_market_cap / margin / repurchase 等业务表零改动。
- **不改 src/**：未触任何因子/指标模块。
- **不判 gate / 不触 OOS**：无。
- **不起子代理**：全程单会话。
- **不创建/修改 `复核报告-*.md`**（R11）：无。
- **admission 变更系执行守门人裁定**：DA-CMN-17 admission 改动系执行 SL-196（registry 侧 SL-152 已先复签 admitted），数据工程仅照裁落库，非自行升 admission。

---

## 七、闸 4 回看登记（SL-196 §5.2，转交守门人）

SL-196 系放宽自创过严归类、对齐业界，须登记每 10 回合对照四问：
1. 两融/回购/分红改单源后，是否出现因单源错误导致因子/选股失真？
2. 业界是否出现真独立第二数值源（非转引），可重新升级为双源互验？
3. 原始披露优先 + 公告锚点 as-of 是否落实（防转引延迟/未来函数）？
4. SL-195 + SL-196 同批单源归类，是否有第五/第六项同类误判待审？

> 此登记属守门人职责，本单仅转交提示，未代为登记。

---

## 八、遗留 / 风险

- **DA-STR-12 两融数据缺口未解**：归类已纠偏为单源，但两融数据仍未入主库（margin 表 0 行、parquet 6,177,493 行未入库），status 仍 warn——**这是真实缺口，归另单处理**，本单归类纠偏不掩盖。
- **DA-STR-23 复权因子联动**：分红除权除息联动复权因子（DA-CMN-02），后者维持核心双源，本裁定未放宽。

---

## 九、依据链

- `裁定-SL-196`（§二逐项裁定 / §四统一汇总 / §五越权边界+闸4回看）；
- `data/底座-数据资产台账.json` DA-STR-12（idx21）/ DA-CMN-17（idx55, DATA-053）/ DA-STR-23（idx58）；
- 生产库 `data_source_registry` DA-CMN-17-validation（SL-152 已签 admitted）/ -exhibit（改前实测）；
- 台账 SL-196（裁定缘由：业界分层原则 + PM-015 三问 + SL-195 先例）；
- `01-红线与约束.md` R2 / R6 / R11；PM-088（禁写「双源交叉验证通过」）；
- 留痕：`data/slde110/`（备份 + diff JSON）；`scripts/slde110_margin_buyback_dividend_reclass.py`。