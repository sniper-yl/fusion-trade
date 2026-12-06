# 派单：SL-DE-141 · gdhq 派生表增量刷新（12-01 → 12-04，数据保鲜）

> **单号**：SL-DE-141
> **索引**：#5017
> **台账回合**：SL-301
> **派发角色**：策略线守门人　**承接角色**：数据工程
> **任务性质**：新派单（SL-DE-140 链路增量续跑，数据保鲜）　**立单时间**：2026-12-06
> **优先级**：P1

---

## §零 前置状态核实确认（守门人实测，2026-12-06）

- [x] 白名单检查通过（非白名单任务）
- [x] 索引实行已读：策略线任务表末行 #5016（SL-DE-140 结案），无同主题在办单、无撞号
- [x] 台账最新回合已读：SL-300（SL-DE-140 结案）；PM-1091（DS-DE-284 结案，登记 gdhq_factor 刷新归策略线）
- [x] 交付件/报告 mtime：不适用（新立单）
- [x] 三源一致性确认：一致（新立单；生产库直查见 §一）
- [x] hm_map 专项核查：不涉及

> **派单人确认**：我已完成上述所有核查，确认三源一致，同意派单。
> **派单人/时间**：守门人 · 2026-12-06

---

## §一 任务目标与事实基线（守门人只读直查生产库，2026-12-06）

`stock_gdhq_factor`（F-138 增减持强度）滞后源表 3 个交易日：

| 项 | 实测 |
|---|---|
| `stock_gdhq_change`（源表，DS-DE-279 已回补） | MAX=**2026-12-04**，总 71,472 行 |
| `stock_gdhq_factor`（派生表） | MAX=**2026-12-01**，总 71,180 行，12-02 后 0 行 |
| **回补窗口** | 2026-12-02 ~ 2026-12-04，源表 **32 行**（12-02:10 / 12-03:17 / 12-04:5） |

**归口依据**：PM-1091 裁定原文——gdhq **源表**缺口归系统线（已闭环）；**派生表**刷新归策略线（源补齐后守门人处置）。

**性质**：数据保鲜。**不构成 gate 动作、不改变 SL-DE-138 rejected 结论、不消耗试验次数、不新启预注册**（同 SL-DE-140 边界）。本单为 SL-DE-140 已验证链路的增量续跑。

## §二 口径唯一源（硬约束：公式从既有 build 脚本提取，禁自创）

公式唯一源 = `data/slde138/build_gdhq_factor.py`（只读引用，禁改动）：

| 项 | 唯一源 | 口径（照抄） |
|---|---|---|
| `direction` | L108 | `np.sign(change_shares).astype(int)`（+1 增持 / -1 减持 / 0 零变动） |
| `strength_ratio` | L109-111 | `np.where(shares_before.notna() & (shares_before != 0), change_shares / shares_before.replace(0, nan), nan)`（分母 0/NULL → NaN） |
| `strength_amount` | L112 | `change_shares × avg_price`（带符号） |
| `factor_value` | L113 | `strength_ratio` 原值（未截面标准化） |
| `as_of` | L83-86 | `filing_date`（逐行 assert 相等，禁以 change_date 冒充） |
| 异常排除 | L90-103 | `filing_date < change_date` 源异常登记排除（不代修） |
| 常量 | L42-44 | `RATIO_EXT=5.0` / `AMOUNT_EXT=1e9` / `PASSIVE_REASONS` 4 项 |

**执行方式**：优先复用 SL-DE-140 已验证脚本 `scripts/slde140_backfill_factors.py`（QA-118 PASS，公式逐字一致），将窗口参数化至 2026-12-02~12-04；确需新脚本时逐字照抄上述口径并附对照说明。**禁自创、禁第三套口径**（DS-DE-199 教训）。

## §三 验收门槛

### §三-A 正向门槛（必填）

- [ ] **刷新结果**：`stock_gdhq_factor` MAX(change_date)=**2026-12-04**，窗口 12-02~12-04 插入行数 = 源表有效行数（**32**，含按口径跳过/登记行须说明）
- [ ] **公式一致**：刷新行 direction/strength_ratio/strength_amount/factor_value/as_of 五列与 build_gdhq_factor.py 口径逐列一致（脚本对照证据）
- [ ] **既有行零改动**：≤12-01 行数 71,180 与 MIN 日期不变；写前快照逐行对照既有行 equal=true
- [ ] **登记对账**：`shares_before=0/NULL` 置 NULL 并登记；`filing<change` 异常登记；`|strength_ratio|>5` 或金额 ≥1e9 登记——登记数与实际入库数对账
- [ ] **R1 零填充**：分母 0/NULL 如实 NULL，禁插值禁倒推
- [ ] **写库合规**：写前快照走 `scripts/db_snapshot.py`（硬规矩 3，禁裸 cp/copy2）+ md5 前后对照（DIFF 仅本表增量可解释）；commit 后 checkpoint(TRUNCATE)
- [ ] **取证**：`data/slde141/` 逐文件 `wc -c` 非零；三必答齐全（指标来源/数据口径/未成交记录）

### §三-B 反例门槛

- [ ] 禁碰 dzjy 链（SL-DE-140 已闭环）、禁碰源表 `stock_gdhq_change`（只读 mode=ro&immutable=1）、禁碰生产库其他表
- [ ] 禁改 `data/slde138/build_gdhq_factor.py`（只读引用）
- [ ] 禁 DELETE/DROP/REPLACE/UPDATE 既有行（增量 INSERT only）
- [ ] 禁重跑 gate1、禁消耗 OOS、禁改预注册

## §四 禁止事项（红线触碰即退回）

1. 禁自创公式（§二 表之外任何口径变更 = 退回）
2. 禁全量重建（DROP/REBUILD 路径不得触发）
3. 禁静默填充（所有跳过/NULL/异常必须落登记文件）
4. 禁跨线越界（dzjy 链、源表修复均不在本单）

## §五 交付物

1. 交付件：`虚拟团队/流转/交付-SL-DE-141-gdhq派生表增量刷新-数据工程.md`（首行 `# 交付：SL-DE-141 · gdhq 派生表增量刷新`，三必答齐全，§三-A 每项附真实命令+实际输出）
2. 刷新脚本（复用 slde140 参数化或新脚本，入 scripts/ 随结案批提交 git）
3. 取证目录 `data/slde141/`（不入 git）

## §六 流程与后续

交付 → 守门人受理+粗评 → 派 R11 复核单（SL-QA-119 预取，写库变更强制）→ 独立复核报告 → 结案评审 → 守门人 git 提交。

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

| 字段 | 锁定值 |
|---|---|
| ① 归属线 | 策略线（守门人结案提交） |
| ② 编号 | SL-DE-141 / 索引 #5017 / 台账 SL-301 / R11 预取 SL-QA-119 |
| ③ 结案判据 | §三-A 全过 + R11 报告 PASS（或 PASS_WITH_CAVEAT 且 CAVEAT 不涉口径） |
| ④ 交付物边界 | 交付件 1 份 + 刷新脚本（scripts/）+ 取证目录；stock_gdhq_factor 增量行；不含 dzjy 链、不含源表修复、不含 gate 动作 |
