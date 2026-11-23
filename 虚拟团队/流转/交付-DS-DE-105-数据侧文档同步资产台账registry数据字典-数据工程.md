# 交付：DS-DE-105 · 数据侧文档同步（资产台账/registry/数据字典）（数据工程·文档同步）

> **单号**：DS-DE-105（系统线数据工程段）
> **承接角色**：数据工程（真独立会话，非子代理）
> **交付时间**：2026-11-19 16:4x
> **台账回合**：DE-114（派单写「DE-111（前最大 DE-110）」基于派单前状态；DE-111/112/113 已用于 DS-DE-103/102/104，故据实顺延，不撞号）
> **对应索引**：#285
> **任务性质**：**纯文档同步**（非写库、非探源）——只改资产台账 JSON 的状态/口径字段
> **状态**：✅ **已交付·8 处状态/口径全部同步 · DA-BASE-09 文档基线滞后解除**

---

## 〇、三必答字段

| 字段 | 内容 |
|---|---|
| **数据口径** | 本单**不碰任何库表/数据**。仅同步 `data/底座-数据资产台账.json`（唯一权威资产状态载体，59 项）中 8 个资产项的 `status/health/tiering/admission/note` 字段，使其对齐今日守门人裁定（SL-177 资金流降级、SL-179 五项定档/复签）与数据工程探源/落地结论（DS-DE-096/097/102/104）。**生产库 `data_source_registry` 表未改**（本单非写库单；资金流族 registry 写库同步按 SL-179 归数据工程**另单 DS-DE-008 六步**执行）。 |
| **指标来源** | ①②资金流降级＝`SL-177`（Q2 裁定：`blocked_pending_resume`→`system_line_auxiliary` 终态·不进策略线/验证层/验证库）；③筹码档①＝`DS-DE-096`+`DS-QA-038`（替代通道已证·PASS_WITH_CAVEAT）；④两融 2/5+T+1＝`DS-DE-097`（+`DS-DE-103` 新鲜度口径）；⑤机构持仓档②＝`SL-179` ③定档；⑥席位档②＝`SL-179` ③+`DS-DE-102`；⑦季频股本 admitted＝`SL-179` ①复签+用户拍板 A+`DS-DE-104` registry 写库；⑧基线解除＝本单 1~7 同步完成。as-of＝2026-11-19。 |
| **未成交记录** | ① **生产库 `data_source_registry` 表未改**（本单文档同步，非写库；资金流族 registry 六步写库归另单）；② **`虚拟团队/数据字典.md` 无需改**（实测为字段级契约，无 DA 资产级状态行，资产状态不在其承载范围）；③ **未升 admission**（⑦股本 admitted 是搬运 SL-179 已复签结论+DS-DE-104 已写库事实，非本单新升）；④ **未判 gate、未解锁 DA-SYS-05、未触 OOS/B 族**；⑤ **索引 #285 主表状态行归 PM 改**。 |

---

## 一、核心结论（先说结果）

**一句话**：资产台账 JSON 里 8 个资产项的状态/口径**已全部对齐今日裁定**——资金流两项降级为系统线辅助终态、筹码升档①、两融标 2/5+T+1、机构持仓与龙虎榜席位定档②、季频股本标 admitted、文档基线滞后 DA-BASE-09 解除。**只改文档、未碰数据、未升 admission、未判 gate。**

**唯一权威载体确认**：全仓检索证实 8 个 DA 编号的活跃记载**只在 `data/底座-数据资产台账.json`**（其余命中均为 backup 副本 / 证据目录只读留痕，不动）。`数据字典.md` 是字段级契约、无资产状态行，本单不涉。

---

## 二、8 处同步前后对比表（派单 §三.2）

| # | data_id | 名称 | 字段 | old | new | 依据 |
|---|---|---|---|---|---|---|
| ① | DA-STR-08 | 历史个股资金流因子 | status+health | `blocked` | **`system_line_auxiliary`** | SL-177 资金流降级·终态非悬空 |
| ② | DA-SYS-07 | 实时个股资金流向图 | status+health | `blocked` | **`system_line_auxiliary`** | SL-177 |
| ③ | DA-STR-20 | 筹码分布 | status | `registered_pending_admission` | **`ok`** + `tiering=档①可落地` | DS-DE-096 替代通道已证 + DS-QA-038 PASS_WITH_CAVEAT |
| ④ | DA-SYS-09 | 实时融资融券 | status | `registered_pending_admission` | **`warn`** + `tiering=档②(2/5 接口可落地)` | DS-DE-097 实时两融 2/5 已证 + T+1 日度口径 |
| ⑤ | DA-BASE-11 | 基金/机构持仓 | status | `registered_pending_admission` | **`warn`** + `tiering=档②辅助判断展示层` | SL-179 ③定档 |
| ⑥ | DA-STR-11 | 历史龙虎榜席位 | status | `warn` | `warn` + **`tiering=档②辅助判断展示层`** | SL-179 ③ + DS-DE-102 |
| ⑦ | DA-CMN-05 | 股本/流通股本 | status(保持 ok) | `ok` | `ok` + **`admission=admitted`** + `source=cninfo+eastmoney` | SL-179 ①复签 + 用户拍板 A + DS-DE-104 registry 已写库 |
| ⑧ | DA-BASE-09 | 文档基线滞后 | status+health | `blocked` | **`satisfied_existing`** + health `ok` | 上述 1~7 同步完成后解除 |

> **字段承载设计（说明）**：`status` 用受控枚举，`system_line_auxiliary` 是 SL-177 正式裁定的新合法终态（①②）。档位（③④⑤⑥）以**新增 `tiering` 字段**承载（`档①可落地`/`档②…`），不污染 status 枚举、可追溯；⑦股本以 `admission` 字段标 `admitted`（搬运已复签结论）。

---

## 三、DA-BASE-09 文档基线滞后解除证明（派单 §三.3）

- **旧状态**：`DA-BASE-09 status=blocked`，anchor note「三本账旧措辞」，last_verified 2026-11-09——文档基线落后于今日多项裁定。
- **解除条件**：派单 §一 1~7 项状态/口径同步完成。
- **本单已同步**：①②（资金流 SL-177）③（筹码 DS-DE-096/098）④（两融 DS-DE-097）⑤（持仓 SL-179）⑥（席位 SL-179/102）⑦（股本 SL-179/104）——**7 项全部落账**。
- **解除后**：`DA-BASE-09 status=satisfied_existing`、`health=ok`、note「文档基线滞后已解除·7 项已对齐(DS-DE-105)」、last_verified 2026-11-19。
- **判定**：✅ **DA-BASE-09 文档基线滞后 blocked 解除成立**。

---

## 四、⚠️ 发现一处口径冲突（如实记录·交 PM/守门人裁定）

- **冲突**：`SL-177`（台账 27386行）把 **DA-STR-20** 描述为「实时资金流板池」并归入资金流族降级；但**资产台账权威 JSON 里 DA-STR-20 = 筹码分布数据**（category 筹码、line_ownership strategic），且派单 DS-DE-105 §一 #3 也把 DA-STR-20 当**筹码→档①**处理。
- **本单处置**：**以资产台账权威 JSON + 派单为准**——DA-STR-20 按**筹码档①**同步（非资金流族）。SL-177 中「DA-STR-20=实时资金流板池」疑为**编号笔误**（资金流族板池应为 DA-SYS-07 或另一编号）。
- **不阻断**：资金流降级①②（DA-STR-08/DA-SYS-07）已正确落账；筹码档①③亦正确。冲突仅涉 DA-STR-20 归属表述，**不影响本单 8 处同步的正确执行**，建议守门人后续更正 SL-177 措辞。

---

## 五、零越权自证（派单 §三.4）

| 项 | 自证 |
|---|---|
| 不写生产库 | ✅ `data/fusiontrader.db` 全程未连接写；`data_source_registry` 表未改（本单文档同步） |
| 只改文档状态/口径 | ✅ 仅改 `底座-数据资产台账.json` 8 项字段；数据/行数/schema 零改动 |
| 不升 admission | ✅ ⑦股本 admitted 是搬运 SL-179 已复签 + DS-DE-104 已写库事实，非本单新升 |
| 不判 gate | ✅ 未判；gate1 仍 0/23 |
| 不解锁 DA-SYS-05 | ✅ 仍 lock |
| 不触 OOS / B 族 | ✅ 未触 |
| 不重启抓取 | ✅ 未跑任何抓取脚本 |
| 不改索引主表 / 不起子代理 | ✅ 索引 #285 状态行归 PM；未起子代理 |

---

## 六、交付物清单

| 类别 | 路径 |
|---|---|
| 同步后产物 | `data/底座-数据资产台账.json`（已就地更新） |
| 同步前快照 | `data/de105/资产台账_before.json` |
| 同步后快照 | `data/de105/资产台账_after.json`（JSON 合法校验通过，59 项） |
| 同步前后 diff | `data/de105/同步前后diff.md` |
| 同步脚本 | `data/de105/de105_sync.py` |
| 交付件 | `流转/交付-DS-DE-105-数据侧文档同步资产台账registry数据字典-数据工程.md` |

---

## 七、移交 PM（不在本单）

- **索引 #285 状态行**：请 PM 改「已交付·PM 核验通过·已结案」。
- **DA-STR-20 归属冲突**（§四）：建议守门人后续更正 SL-177「实时资金流板池」措辞（权威台账为筹码分布）。
- **资金流族 registry 写库同步**（DA-STR-08/07/20/westock L4 `blocked_pending_resume`→`system_line_auxiliary`）：SL-179 已派令、**归数据工程另单按 DS-DE-008 六步执行**，不在本文档同步单范围。
- 产品/开发规范同步另见 DS-AR-047（架构段）。

---

> **依据**：派单 DS-DE-105（PM-367，#285）；用户 16:17「对比数据字典/数据底座基线/产品设计文档/开发规范，需要更新的就同步更新」；SL-177（资金流降级 system_line_auxiliary）；SL-179（股本 admitted/席位档②/持仓档②/资金流 system_line_auxiliary）；DS-DE-096+DS-QA-038（筹码档①）；DS-DE-097（实时两融 2/5+T+1）；DS-DE-102（席位档②）；DS-DE-104（季频股本 registry admitted）；`data/底座-数据资产台账.json`。**gate1 仍 0/23，DA-SYS-05 仍 lock。**