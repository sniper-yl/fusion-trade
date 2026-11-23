# 派单 · DS-DE-034 · `data_source_registry` 覆盖起止补齐（baostock 补声明值 / candidate 行标注待实测）· 数据工程

> **承接角色**：数据工程（独立执行，`PM-099 §六`）
> **发单**：PM（`PM-143`；外部监督意见 C7 对照核实后，用户 2026-11-12「同意按上述处置立单」）
> **编号**：`DS-DE-034`（DS-DE 派单段实扫最大 `033` → +1；`031` 号已作废并由 `SL-DE-001` 占用）　|　**预计台账回合**：`DE-040`（DE 段实扫最大 `039` → +1）
> **性质**：**数据注册表补齐 + 状态回写**。只碰 `data_source_registry` 一张表、只补/改**声明值与状态词**，不新增库表、不建表、不改字段口径/类型、不接新数据、不碰验证层。
> **依据**：`架构判定-阶段0-轮次02-架构.md` §二 2 + §四 **遗留②**（「新登记 7 源未填起止，属『声明未验证』状态，**须在准入前补齐**」）；约束 **C7 批次与口径标签**；`PM-142` 只读实测（`data_source_registry` **16 行、7 行 `cover_start/cover_end` 为 NULL**）；`数据字典.md` L118（7 列：`name/kind/cover_start/cover_end/frequency/quality_status/notes`）；`PM-088`（系统线加工型单源可入须标单源/派生，**禁写「双源交叉验证通过」**）；`DS-DE-008` 六步写库安全通道。

---

## 一、背景（现状实测，`PM-142`）

`data_source_registry` 共 **16 行**，其中 **7 行 `cover_start/cover_end` 为 NULL**，分两类，**处置方式不同，不得一概而论**：

| 行 | `kind` | `quality_status` | 现状 notes 要点 | 本单处置 |
|---|---|---|---|---|
| `baostock` | **core** | `declared_unverified` | 「覆盖起止=声明值，待实测登记（DEV-003）…原 `quality_status=ok` 系 DEV-008 陈旧登记，改 `declared_unverified`」 | **补声明值**（T1） |
| `DATA-033` | candidate | `declared_unverified` | 实时·10m10 快照 | **不得强填**（T2） |
| `DATA-034` | candidate | `declared_unverified` | 实时·当日快照 | **不得强填**（T2） |
| `DATA-035` | candidate | `declared_unverified` | 实时·T+1（筹码分布，`stock_cyq_em` **实测 7 次全败·环境网络不可达**） | **不得强填**（T2） |
| `DATA-036` | candidate | `declared_unverified` | 实时·T+1（融资融券，`DS-DE-033` 接入在途） | **不得强填**（T2） |
| `DATA-037` | candidate | `declared_unverified` | 季度/月度 | **不得强填**（T2） |
| `DATA-038` | candidate | `declared_unverified` | 季度/月度 | **不得强填**（T2） |

**关键区分（本单存在的主要风险）**：`baostock` 属 core 且 notes 已自述「覆盖起止=声明值」，**应补声明值**；而 `DATA-033~038` 属 candidate，其覆盖区间**依赖各自取数实测才能确定**——**现在强填即违背「未实测不得声明可用」**（`SL-009` 三禁令之一）。因此本单**不是**「把 7 行一次性填齐」，而是「**补 1 行 + 明确标注 6 行待实测**」。

---

## 二、任务

| # | 项 | 要求 |
|---|---|---|
| **T1** | **`baostock`（core）补 `cover_start/cover_end` 声明值** | 据 `数据字典.md` 与 baostock 官方声明范围填**声明值**；`notes` 中**必须显式标注「覆盖起止=声明值·未实测」**，**不得**写成「已实测覆盖」「实测区间」；`quality_status` **维持 `declared_unverified`** 不得升级（未实测前不得改 `ok`）；`frequency` 若原为空亦一并补声明值 |
| **T2** | **`DATA-033~038`（candidate）保持 NULL + 回写状态词** | **禁止强填** `cover_start/cover_end`；改为在 `notes` 中回写明确状态词「**覆盖起止待实测后填（未实测不得声明）**」，使「NULL」成为**有说明的正确状态**而非「遗漏」；`DATA-035` 额外标注「源 `stock_cyq_em` 实测 7 次全败·环境网络不可达，待网络修复后复测」；`DATA-036` 额外标注「接入单 `DS-DE-033` 在途，实测后另填」 |
| **T3** | **写库走 `DS-DE-008` 安全通道** | 虽仅改单表少量行，**仍须**：①备份；②副本验证；③前后逐表指纹（`data/fingerprint_*.json`）；④回滚预案；⑤新指纹锚点声明落 `data/de034/`。**禁止直写主库**（`mode=rw` 须备份先行）。写入后须回读逐行核对，并给出**改动前后 16 行逐行对照**（哪些行改了什么字段、哪些行未动） |
| **T4** | **不碰其余 9 行** | 已填 `cover_start/cover_end` 且 `quality_status=ok` 的 9 行（`stock_daily`/`daily_market_cap`/`trade_calendar`/`share_capital`/`stock_meta`/`stock_st_history`/`stock_st_period`/`universe_snapshot`/`tdx_local`）**一律不改**；本单只动上表 7 行 |

---

## 三、交付物

1. 生产库 `data_source_registry` 更新到位（T1 补 1 行声明值、T2 回写 6 行状态词），**只读回读核对通过**。
2. `data/de034/`：备份、前后逐表指纹、回读核对结果、逐行对照表、新锚点声明。
3. 台账回合 `DE-040` 登记；PM 独立复核（不采信自述）。

---

## 四、边界（零越权硬约束）

- **只碰 `data_source_registry` 一张表、只动上表 7 行**；不新增库表、不改字段口径/类型/来源标记、不接新数据、不碰 `stock_daily` 等数据表、不碰验证层。
- **不碰策略线 / 验证层 / gate / 样本外**；不触发 `AD-023` 双源互验；不改产品规范与红线原文；不烧策略线 R6 试错额度。
- **声明值 ≠ 实测值**：任何填入的覆盖区间若非实测所得，**必须在 `notes` 标「声明值·未实测」**，且 `quality_status` 不得升级为 `ok`（`PM-088`、`SL-009` 三禁令）。
- 交付 mtime 须晚于本派单 mtime（R11）；`src/` + `web/src/` mtime 须保持早于本派单（零越权）；**探测/回填脚本落 `scripts/`，不得落 `src/`**。

---

## 五、验收（PM 独立复核，不采信自述）

1. **`baostock` 行**：`cover_start/cover_end` 已填**声明值**，`notes` 含「声明值·未实测」字样，`quality_status` **仍为 `declared_unverified`**（未被升级为 `ok`）。
2. **`DATA-033~038` 六行**：`cover_start/cover_end` **仍为 NULL（未被强填）**，`notes` 含「待实测后填」状态词；`DATA-035`/`DATA-036` 各自附实测/在途备注。
3. **其余 9 行零改动**：逐行对照表可证。
4. **安全通道齐全**：`data/de034/` 下备份 + 前后逐表指纹 + 回读核对 + 新锚点声明到位；指纹仅 `data_source_registry` 一表变化，其余表未动。
5. **零越权**：`src/`、`web/src/` mtime 早于本派单；脚本未落 `src/`；未碰策略线/gate/样本外。
6. R11 时序：交付 mtime > 派单 mtime（本派单 2026-11-12 09:5x）。

---

## 六、派单提示词（转发给数据工程角色，会话正文）

> 你是数据工程角色，独立执行 `DS-DE-034`（台账预计 `DE-040`）。**先读依据**：`流转/架构判定-阶段0-轮次02-架构.md` §四 遗留② + `数据字典.md` L118 + `DS-DE-008` 六步安全通道。
> **任务就一件事，但有个关键区分别搞错**：`data_source_registry` 16 行里 7 行覆盖起止为空——**只有 `baostock`（core）补「声明值」并在 notes 写明「声明值·未实测」、`quality_status` 维持 `declared_unverified` 不得升 `ok`**；而 **`DATA-033~038`（candidate）6 行一律禁止强填**，只在 notes 回写「覆盖起止待实测后填」状态词（未实测不得声明可用）。另 9 行零改动。
> 写库走 `DS-DE-008` 六步（备份 + 副本验证 + 前后逐表指纹 + 回滚预案 + 新锚点），证据落 `data/de034/`，并给出 16 行改动前后逐行对照。脚本落 `scripts/` 不落 `src/`。交付后 PM 独立复核、不采信自述。

---

*本派单由 PM 依用户 2026-11-12 批准处置立下。外部监督意见 C7（registry cover 标签）经 `PM-142` 只读实测核实**仍有效**：16 行、7 行 NULL 未消。本单对 7 行**细分处置**（core 补声明值 / candidate 标待实测），不采用「一次填齐」的错误做法。*