# 派单 · DS-DE-108 · R5② 跨源对账落地实施（数据工程 · 系统线）

> **单号**：DS-DE-108（DS-DE 段，前最大 DS-DE-107；落盘前 `grep` DS-DE-108=0 自证，只增不复用）
> **编号纠正注记（2026-11-20 14:3x）**：本单派单号原误用台账回合号 `PM-388`，按 `系统线任务派单编号规则.md`（三段 DS- 前缀=派单号、按承接角色分段；PM 无派单号段）纠正为 `DS-DE-108`。台账回合号 `PM-388` 保留不变（两套编号互不占号）。
> **派发角色**：项目经理 PM（兼产品）——系统线派单权唯一持有者（`04-协议格式.md` §0 分工表）
> **承接角色**：数据工程（真独立会话，非子代理）
> **线别**：**系统线**（R5② 服务系统线目标＝在交易池中选到上涨概率更大的股票）
> **性质**：**新派单·实施落地**——按架构裁定 `裁定-DS-AR-049-R5②跨源对账落地契约-架构.md` §二~§五，落地实时快照表、收盘后作业、对账脚本改造。**本单不重新裁定、不改口径、不判 gate、不解锁任何资产**（裁定权已在架构 AR-049 完成）
> **优先级**：P1（R5 死线在途欠账，S9 实时通道放行后须立即启用，且须在跨管线实盘记录产生前落地）
> **派单前 PM 只读核实**：`store_sys_realtime.db` 现有表仅 `min_bar`（分钟表、无指标/信号列、无 quote_ts），`realtime_daily_snapshot` **不存在**；`scripts/de038_parity_check.py` 第 1~4 项跨源对账为静态硬编码 `EXEMPTED_N1`（L56–96 实测），无检测逻辑与切换路径——与裁定 G1/G2/G3 缺口一致。

---

## 一、任务目标
按架构裁定 `裁定-DS-AR-049` §二~§五，完成三件落地：
1. **新建表** `store_sys_realtime.db.realtime_daily_snapshot`（§二 字段契约、主键、保留窗口、数据字典登记条件）
2. **新增收盘后快照作业** `scripts/r5_realtime_snapshot.py`（§三：时点、范围、计算路径、零越权）
3. **改造对账脚本** `scripts/de038_parity_check.py`（§四：数据流、四项阈值直采 R5、状态语义修正、`EXEMPTED_N1` 冻结、调度）

## 二、实施范围（严格照裁定 §二~§四，不得自行增减）

### 2.1 新建表 `realtime_daily_snapshot`
- **库**：`data/store_sys_realtime.db`（现有库，**不新建库、不改生产库**）
- **表名**：`realtime_daily_snapshot`
- **字段契约**（照 §二 表）：`code`/`trade_date`/`open`/`high`/`low`/`close`/`volume`/`amount`/`quote_ts`/`adj_factor`/`factor_json`/`signal_direction`/`source`/`level_tag`/`vendor`/`ingested_at`
- **主键**：`(code, trade_date)`，UPSERT 幂等（当日重跑覆盖，留 `ingested_at` 刷新痕迹）
- **保留窗口**：仅保留**最近 30 个自然日**，超期自动清除（不迁移、不冗余进历史库）
- **数据字典登记**：实现单复核放行后，由架构并入 `虚拟团队/数据字典.md` §一/§六（**实现前不得写成"已存在"**，R1 文档层不造数）

### 2.2 收盘后快照作业 `scripts/r5_realtime_snapshot.py`
- **时点**：每交易日**收盘后 15:00–15:30 窗口内**运行；错过窗口当次即记 `NOT_RUN`，**次日不得用盘后数据补写昨日实时快照**（补写＝拿 post_close 冒充 realtime，R1+R5 双触）
- **范围**：交易标的池（`universe_snapshot` 当期 `included=1`）全量；单票取数失败 → 该票缺行 + `note` 登记原因，**禁以其他源/估算值顶替**（R1）
- **计算路径**：实时快照 → `indicators_bridge.compute_realtime_indicators`（唯一入口，R4；**本作业内零指标公式**，禁止任何旁路计算）→ 落 `realtime_daily_snapshot`
- **零越权**：生产库全程 `mode=ro`；只写 `store_sys_realtime.db`；不改 `src/indicators/`（md5 须前后一致自证）；不判 gate、不触 OOS、不升 admission

### 2.3 对账脚本改造 `scripts/de038_parity_check.py`
- **数据流**：A 侧＝`store_sys_realtime.db.realtime_daily_snapshot`（source=realtime）；B 侧＝生产库 `stock_daily`（post_close）当日 close + `adj_factor`，盘后 `pipeline.compute_factors` 重算因子向量 + 信号方向。逐标的（同 code 同 trade_date）比对。
- **四项跨源阈值直采 R5，不得放宽**：
  | 项 | 阈值 | 比对式 |
  |---|---|---|
  | 收盘价 | 相对差 >0.1% 告警 | `|A.close − B.close| / B.close` |
  | 指标值 | 逐指标相对差 >0.5% 告警 | 仅比 `factor_json` 与盘后因子**共同键**且双侧非 NULL 者；单侧缺失 → 该指标 `NOT_RUN`（**不计 MISMATCH、不补默认**） |
  | 复权一致性 | 相对差 >0.1% 告警 | `|A.close×A.adj_factor − B.close×B.adj_factor| / (B.close×B.adj_factor)`；adj_factor NULL 侧 → `NOT_RUN` |
  | 信号一致性 | 零容忍 | 同标的同日方向不同 → 当日 `MISMATCH` 并逐票列出 |
- **状态语义修正（本单起生效）**：
  - 状态集合 = `PASS` / `MISMATCH` / `NOT_RUN` / `EXPECTED_GAP`（数据管道滞后期如实标注）
  - **`EXEMPTED_N1` 自本单起冻结**：N-1 单管线豁免期已随 S9 实时通道放行退出（索引 #235），不得再产出；既有历史报告（2026-11-13 批次 5 份）存档留痕、不改原文，引用时须带"豁免期历史"限定词
  - 当日 `realtime_daily_snapshot` 无数据（作业未跑/源不可用）→ 4 项跨源对账 = `NOT_RUN`，报告显式写明原因，**禁标 PASS、禁标豁免**
- **既有第 5/6/7 项**（来源标记/交易日对齐/覆盖率）不动，仍按原口径实测
- **调度**：de038 仍为盘后 T+1 批跑、不挂实时链路；快照作业（§三）先行，de038 后行，两者同日完成即当日对账闭环

## 三、执行要求（DS-DE-008 精神）
1. 改前备份相关库/脚本（含 md5）
2. 改后 diff：仅涉及 `realtime_daily_snapshot` 建表、`r5_realtime_snapshot.py` 新增、`de038_parity_check.py` 改造，**其余文件零改动**
3. 留痕：备份路径、改前改后 diff、md5 校验、`src/indicators/` md5 前后一致自证

## 四、验收口径（按裁定 §五 首跑门槛）
- [ ] **≥1 个完整交易日**实测闭环（快照作业跑通 + 对账脚本产出报告）
- [ ] **交易标的池覆盖 ≥90%**（缺行须有原因注记）
- [ ] 四项跨源对账出 `PASS/MISMATCH` 实测值（`NOT_RUN` 项如实列明）
- [ ] `MISMATCH` 如实记录不掩盖，逐票给归因线索（源差异 / 管道滞后 / 口径问题），**不自行定责、不强制 PASS**
- [ ] 状态集合**无 `EXEMPTED_N1` 残留**（仅 `PASS/MISMATCH/NOT_RUN/EXPECTED_GAP`）
- [ ] 生产库 `mode=ro` 全程零写、`src/indicators/` md5 未变、无旁路指标计算
- [ ] 备份 + diff + md5 留痕齐全

## 五、禁止事项
- **生产库只读**（`mode=ro`），不写任何业务表
- **禁补写昨日实时快照**（次日不得用盘后数据补写昨日 realtime，R1+R5）
- **禁指标旁路**（作业内零指标公式，唯一入口 `indicators_bridge.compute_realtime_indicators`，R4）
- **阈值不得放宽**（四项阈值直采 R5，原值硬编码）
- **不判 gate、不触 OOS、不升 admission、不解锁任何资产**
- **不起子代理**
- **不创建/修改任何 `复核报告-*.md`**（R11，交付后由 PM 另立测试/质量独立复核单）
- `EXEMPTED_N1` 禁止再产出，历史报告存档留痕、引用带限定词

## 六、业界参考 + 本项目处置
- **【照搬】** 实时快照表 + 收盘后作业 + 对账脚本的备份→diff→md5 留痕流程，沿用本项目既有 DS-DE-008 六步精神
- **【适配】** 仅改 `store_sys_realtime.db`/`scripts/` 两处、不写生产库，系本项目双管线架构（实时库与生产库物理隔离）决定
- **【适配】** 状态语义 `EXEMPTED_N1→NOT_RUN/EXPECTED_GAP`，系本项目 S9 放行后 N-1 豁免期退出的现实收敛
- 无【原创】内容

## 七、依据链
`裁定-DS-AR-049`（§二~§五 契约全文）；台账 AR-049（架构裁定回合）；`01-红线与约束.md` R1/R4/R5/R11/C7；`04-协议格式.md` §0（系统线派单权归 PM）；`口径定稿-DS-AR-030`（实时库定位）；`裁定-DS-AR-042`（平台口径标注）；`交付-DS-DEV-009`（桥接层能力）；`scripts/de038_parity_check.py` L56–96（静态豁免实测）；`store_sys_realtime.db` 只读实测；索引 #235（S9 放行）。

> 📌 提示词见会话正文，本文件只留占位注记；承接角色按会话正文提示词执行