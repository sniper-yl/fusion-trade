# 复核报告 · DS-QA-041 · 独立复核 DS-DE-105（数据侧文档同步）（测试/质量）

> **产出会话**：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理、不代写交付件）
> **复核单**：`流转/复核单-DS-QA-041-独立复核-DS-DE-105-数据侧文档同步-测试质量.md`（mtime 17:0x）
> **复核对象**：`交付-DS-DE-105-数据侧文档同步资产台账registry数据字典-数据工程.md`（mtime 16:45:02）+ `data/de105/` 5 文件（同步脚本/快照 before/after/diff）+ 当前权威 `data/底座-数据资产台账.json`（只读）
> **取证隔离**：`data/slqa041/`（`qa_verify.py` + `qa_evidence.json`，全程只读，不改 de105）
> **结论定级**：**PASS_WITH_CAVEAT（放行，附一条核心 SL-177 归属笔误附注 J-1）**

---

## 零、R11 三机械校验自证表

| # | 校验项 | 实测证据 | 结果 |
|---|---|---|---|
| 1 | mtime 正序 | 派单 16:28:49 < 交付 16:45:02 < 复核单 17:0x < 本报告（当前） | ✅ |
| 2 | 首屏产出会话 | 本报告首屏署名「测试/质量真独立会话」 | ✅ |
| 3 | 证据可复跑 | `data/slqa041/qa_verify.py` 一键重跑，输出 `qa_evidence.json`；8 项台账状态/口径逐项核验、DA-STR-20 归属冲突、tiering 合规均可独立重算 | ✅ |

**独立重跑命令清单**：
```bash
C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe data/slqa041/qa_verify.py
# 输出 data/slqa041/qa_evidence.json
```

---

## 一、人话版结论（先看这段）

**数据侧文档同步主体合格，8 项台账字段全部对齐今日裁定，放行。**

- **8 项同步全部到位**：①DA-STR-08 system_line_auxiliary / ②DA-SYS-07 system_line_auxiliary / ③DA-STR-20 ok + tiering 档① / ④DA-SYS-09 warn + 档②(2/5) / ⑤DA-BASE-11 warn + 档② / ⑥DA-STR-11 warn + 档② / ⑦DA-CMN-05 ok + admitted / ⑧DA-BASE-09 satisfied_existing + health ok——**逐项吻合**。
- **tiering 字段新增合规**：档位以新增 `tiering` 字段承载（不污染 status 枚举），8 项 tiering 值与裁定一致、无多余无遗漏。
- **DA-STR-20 归属冲突（附注 J-1）**：SL-177 把 DA-STR-20 描述为"实时资金流板池"属**编号笔误**——权威台账里 DA-STR-20 = 筹码分布。**以权威台账为准**（筹码档①），筹码档① vs 资金流族降级**互不影响**。
- **零越权**：未写生产库（mtime 16:36:12 未变）、未改 registry、未升 admission、未判 gate、未解锁 DA-SYS-05、未触 OOS ✅

---

## 二、8 项台账字段逐项核验

当前权威 `data/底座-数据资产台账.json` 实测（本会话独立直查，不采信 after 快照）：

| # | data_id | 名称 | status | health | tiering | admission | 吻合 |
|---|---|---|---|---|---|---|---|
| ① | DA-STR-08 | 历史个股资金流因子 | `system_line_auxiliary` | `system_line_auxiliary` | — | — | ✅ |
| ② | DA-SYS-07 | 实时个股资金流向图 | `system_line_auxiliary` | `system_line_auxiliary` | — | — | ✅ |
| ③ | DA-STR-20 | 筹码分布 | `ok` | 非机检 | `档①可落地` | — | ✅ |
| ④ | DA-SYS-09 | 实时融资融券 | `warn` | 非机检 | `档②部分可用(2/5 接口可落地)` | — | ✅ |
| ⑤ | DA-BASE-11 | 基金/机构持仓变动 | `warn` | 非机检 | `档②辅助判断展示层` | — | ✅ |
| ⑥ | DA-STR-11 | 历史龙虎榜席位 | `warn` | `warn` | `档②辅助判断展示层` | — | ✅ |
| ⑦ | DA-CMN-05 | 股本/流通股本 | `ok` | `ok` | — | `admitted` | ✅ |
| ⑧ | DA-BASE-09 | 文档基线滞后 | `satisfied_existing` | `ok` | — | — | ✅ |

**8/8 全部吻合今日裁定**（SL-177 资金流降级 + SL-179 五项定档/复签 + DS-DE-096/097/098/099/102/104）。

---

## 三、零越权

| 项 | 实测 | 通过 |
|---|---|---|
| 生产库 mtime | 16:36:12 未变 | ✅ |
| 未写库 | `data_source_registry` 表未改（本单文档同步） | ✅ |
| 未改 registry | registry 47 行不变（DS-DE-102 已落 4 行） | ✅ |
| 未升 admission | ⑦股本 admitted 系搬运 SL-179 已复签结论 | ✅ |
| 未判 gate | gate1 仍 0/23 | ✅ |
| 未解锁 DA-SYS-05 | 仍 lock | ✅ |
| 未触 OOS | 未触 | ✅ |
| 未起子代理 | 未起 | ✅ |

---

## 四、2 关注点独立裁定

### J-1（核心）：DA-STR-20 归属冲突 → **SL-177 编号笔误，筹码档① vs 资金流降级互不影响**

**实测证据链**：
1. **SL-177 原文**（台账 27378/27386 行）明确写：
   > **裁定：资金流数据族（DA-STR-08 / DA-SYS-07 / DA-STR-20）不进策略线、不进验证层**……| DA-STR-20（**实时资金流板池**） | `blocked_pending_resume` | `system_line_auxiliary` |

   SL-177 原文**确实**把 DA-STR-20 描述为"实时资金流板池"，非交付方误读。

2. **权威台账** `data/底座-数据资产台账.json`（data_id="DA-STR-20"）：
   - `name` = **"筹码分布数据（筹码集中度、获利盘比例）"**
   - `category` = "筹码"
   - 与 SL-177 "实时资金流板池" **完全不同物**

3. **SL-177 编号笔误判定**：SL-177 把"实时资金流板池"挂在 DA-STR-20 编号下，但资产台账里"实时资金流板池"应为 **DA-SYS-07**（实时个股资金流向图）。**SL-177 §资金流族三成员（DA-STR-08/DA-SYS-07/DA-STR-20）中，DA-STR-20 应改为另一编号**（如 DA-SYS-08 或其他实时资金流族），或 SL-177 §资金流族中 "DA-STR-20" 实为笔误，原意应指另一编号。

4. **筹码档① vs 资金流族降级互不影响**：
   - 交付 §二 已按权威台账**以 DA-STR-20=筹码** 同步（status=ok + tiering=档①可落地）；
   - 交付 §二 ①② 已按 SL-177 **以 DA-STR-08/DA-SYS-07=资金流** 降级（status=system_line_auxiliary）；
   - 两组动作**目标不同**：筹码档① 是基于 DS-DE-096/QA-038 替代通道已证；资金流降级是基于 SL-177 Q2 裁定。
   - **互不影响**：两组分别操作不同 DA 编号（筹码 DA-STR-20 vs 资金流 DA-STR-08/DA-SYS-07），**无交叉影响**。

**独立判定**：**SL-177 编号笔误成立**，非交付方误读。权威台账 DA-STR-20=筹码，按筹码档①同步为正确处置。**筹码档① vs 资金流族降级互不影响**（不同 DA 编号、不同依据、不同动作）。建议守门人后续更正 SL-177 措辞（DA-STR-20 "实时资金流板池" 应为另一编号）。**不阻断本单放行**。

### J-2：tiering 字段新增是否合规 → **合规**

| # | data_id | tiering 值 | 依据裁定 | 合规 |
|---|---|---|---|---|
| ③ | DA-STR-20 | `档①可落地` | DS-DE-096 替代通道已证 + DS-QA-038 PASS_WITH_CAVEAT | ✅ |
| ④ | DA-SYS-09 | `档②部分可用(2/5 接口可落地)` | DS-DE-097 实时两融 2/5 + T+1 | ✅ |
| ⑤ | DA-BASE-11 | `档②辅助判断展示层` | SL-179 ③ | ✅ |
| ⑥ | DA-STR-11 | `档②辅助判断展示层` | SL-179 ③ + DS-DE-102 | ✅ |

- **8 项中 4 项有 tiering 字段**（③④⑤⑥），其余 4 项（①②⑦⑧）无 tiering（分别用 `system_line_auxiliary` 终态、`admitted` admission、`satisfied_existing` 解除）。
- **无多余**：4 项 tiering 均与裁定一致。
- **无遗漏**：派单 8 项中应带 tiering 的 4 项全部带、不应带的 4 项全部不带。
- **不污染 status 枚举**：tiering 独立字段承载档位，status 保持受控枚举（ok/warn/satisfied_existing/system_line_auxiliary）。
- **PASS**

---

## 五、三必答字段

| 字段 | 交付内容 | 核验 |
|---|---|---|
| **数据口径** | 本单不碰任何库表/数据。仅同步 `data/底座-数据资产台账.json`（59 项）中 8 个资产项的 `status/health/tiering/admission/note` 字段。生产库 `data_source_registry` 表未改。 | ✅ |
| **指标来源** | ①②资金流降级=SL-177；③筹码档①=DS-DE-096+QA-038；④两融 2/5+T+1=DS-DE-097+DS-DE-103；⑤机构持仓档②=SL-179 ③；⑥席位档②=SL-179 ③+DS-DE-102；⑦股本 admitted=SL-179 ①+DS-DE-104；⑧基线解除=本单 1~7 同步完成。as-of=2026-11-19。 | ✅ |
| **未成交记录** | ① 生产库 `data_source_registry` 未改；② 数据字典.md 无需改（字段级契约、无资产状态行）；③ 未升 admission（股本 admitted 系搬运）；④ 未判 gate/解锁/OOS/B 族；⑤ 索引 #285 主表归 PM 改。 | ✅ |

---

## 六、边界声明（红线）

- 本复核**只判工程交付质量**：**不判 gate、不升 admission、不解锁 DA-SYS-05、不触 OOS、不改交付件、不改源码**。
- 未写生产库、未改 registry、未改 `data/de105/`、未起子代理、未代写复核报告、未改索引主表（交 PM 回写）。
- 复核放行 ≠ admission 复签：文档同步是搬运已裁定事实，admission 本身归守门人；本单结论仅供参考。

---

## 七、依据

`派单-DS-DE-105`（#285，16:28:49）；`交付-DS-DE-105`（16:45:02）；`粗评-DS-DE-105-PM`；`复核单-DS-QA-041`（17:0x）；`data/de105/`（before/after/diff/sync.py）；当前权威 `data/底座-数据资产台账.json`（只读直查）；`虚拟团队/05-台账.md`（SL-177/SL-179 原文）；`01-红线与约束.md` R1/R7/R11；`SL-177/SL-179`；`DS-DE-096/QA-038/097/098/099/102/104`。

---

*测试/质量独立复核 · 2026-11-19 · DS-QA-041 · 结论 PASS_WITH_CAVEAT（附注 J-1：SL-177 编号笔误 DA-STR-20"实时资金流板池"应为另一编号，权威台账 DA-STR-20=筹码分布，筹码档① vs 资金流族降级互不影响，建议守门人更正 SL-177 措辞）· 8 项台账逐项核验全吻合、J-2 tiering 合规、零越权、R11 三机械校验过、证据可复跑*