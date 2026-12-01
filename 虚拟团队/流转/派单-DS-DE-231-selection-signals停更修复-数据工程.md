# 派单：DS-DE-231 · selection/signals 停更修复（postclose pipeline 挂调度）

> **单号**：DS-DE-231
> **索引**：#490
> **台账回合**：PM-786
> **派发角色**：PM　**承接角色**：数据工程
> **任务性质**：新派单（遗留修复）　**立单时间**：2026-11-30
> **优先级**：P2（不卡上线——页面已按「最近一次选股 MM-DD（距今 N 个交易日）」诚实显示，不骗人；gate 后亦可）
> **来源**：QA-149（DS-DEV-034 R11）查明根因 + PM 独立复确认

---

## §零 前置状态核实确认

- [x] 白名单检查通过（非白名单任务）
- [x] 索引实行已读：#481（P-09）暂缓并入 UI 单，本单承接其遗留修复；无同主题在办单
- [x] 台账最新回合已读：PM-785（DS-DE-230 结案）为当前水位
- [x] 根因已由 QA-149 查明 + PM 独立复核确认（见 §一）
- [x] DS-DE-231 三重核查：台账 grep=0 / 索引 grep=0 / 文件 grep=0，无撞号

**派单人确认**：核查完成，三源一致，同意派单。
**派单人/时间**：PM / 2026-11-30

---

## §一 任务目标

### 根因（QA-149 查明 + PM 独立复核确认，不必再排查）

`selection_results` / `signals` 两表停更，**根因是 postclose pipeline 无定时任务调度**：

| 表 | 行数 | 最新日期 |
|---|---|---|
| PROD `selection_results` | 16 | **2026-11-04** |
| PROD `signals` | 14 | **2026-11-02** |
| SIM `postclose_runs` 最新 | — | rebalance_date=11-20、source=simulated（S14 自动模拟） |

- pipeline 入口：`src/selection/pipeline.py`（`python -m src.selection.pipeline`）
- **无任何 systemd timer 覆盖 selection/pipeline/postclose**（PM 已实测 `systemctl list-timers`）
- 当前只有两条写入路径：① S14 自动模拟（写 SIM，source=simulated）② 手动 `python -m src.selection.pipeline`
- **结论：PROD 的 selection_results/signals 自 11-04 后无真实产出，因 pipeline 从未挂调度**

### R-1：为 postclose pipeline 挂调度（本单核心）

1. 确认 pipeline 依赖链就绪：交易日历（`trade_calendar`）、因子权重（ICIR engine）、universe_snapshot 均在位
2. 新增 systemd timer（如 `fusiontrader-postclose.timer`），**每个交易日收盘后**触发（参考 dsde155 20:00 / 建议盘后如 20:30，避开其他任务高峰）
3. ExecStart 调用 `python -m src.selection.pipeline`（生产参数，**非 simulated**）
4. **交易日判定**：非交易日跳过（复用 `trade_calendar` 存在即交易日的判定口径，参照 DS-DE-228 防线）
5. 挂调度 + 手动触发验证跑通

### R-2：验证真实产出（非造数）

1. 手动触发一次，确认 `selection_results` / `signals` 产出**当日真实行**（`date(ts)`=当日、source=post_close 非 simulated）
2. **R1 红线**：pipeline 产出的是基于真实因子/ICIR 的真实计算结果，**不是填充/插值/造数**；若因子池为空或 ICIR 无可用值导致 0 产出，**如实产出 0 行 + 日志说明，不得造数**
3. `postclose_runs` 记录 source=post_close（非 simulated）

### R-3：取证

- `data/dsde231/`：timer 安装证据、手动触发日志、产出行截图/查询、非交易日跳过日志

---

## §三 验收门槛

### §三-A 正向门槛

- [ ] R-1：`systemctl list-timers | grep fusion` 出现 postclose 条目（交易日触发）
- [ ] R-1：手动触发跑通，exit 0
- [ ] R-2：触发后 PROD `selection_results` / `signals` 有当日真实行（`date(ts)`=触发日、source=post_close）
- [ ] R-2：`postclose_runs` 新增 source=post_close 行（非 simulated）
- [ ] R-3：取证 `data/dsde231/` 完整
- [ ] 非交易日试跑：0 行写入 + 跳过日志
- [ ] 原型 sha256 不变（`b1988677…`）、前端零改动
- [ ] 零越权：不改 indicators/、不判 gate/admission/OOS

### §三-B 反例门槛（≥3 条）

| # | 反例输入 | 期望行为 |
|---|---|---|
| R1 | 非交易日触发 pipeline | 0 行写入 selection_results/signals + 跳过日志，不写脏行 |
| R2 | 因子池为空 / ICIR 无可用值 | 产出 0 行 + 日志说明，**不得造数填充**（R1 红线） |
| R3 | 重复触发（同交易日） | 幂等：不产生重复行，或按主键覆盖（参照 dsde155 主键幂等口径） |

**判定**：三条全过才算交付完整。

---

## §五 执行约束

- ❌ **禁止造数**（R1）：pipeline 产出必须是真实计算；0 产出如实登记，禁填充
- ❌ **禁止改前端 v5**（sha256 `b1988677…`）
- ❌ **禁止碰 indicators/**（R4）、不判 gate/admission/OOS
- ❌ **禁止碰 live-sampler-sina**、分钟线 yaml
- ❌ **禁止改 S14 自动模拟逻辑**（它是独立链路，本单只补 PROD post_close 调度）
- ✅ 可写 PROD（selection_results/signals/postclose_runs 走六步写库规范）
- ✅ 可新增 systemd timer / service 单元
- ❌ **禁止用「N/N 通过」代替范围声明**

---

## §六 交付物与取证

| 交付物 | 落点 |
|---|---|
| 交付件 | `虚拟团队/流转/交付-DS-DE-231-selection-signals停更修复-数据工程.md` |
| timer/service | `/etc/systemd/system/fusiontrader-postclose.*` |
| 取证 | `data/dsde231/`（timer 安装 + 触发日志 + 产出查询 + 非交易日跳过） |
| 台账回合 | DE-231（数据工程自行追加） |

---

## §七 零越权边界

- 不判 gate / 不触 OOS / 不升 admission
- 不改 indicators/（R4）
- 不碰前端/原型
- 不碰策略线任务表
- 不代写复核报告（R11）
- 不碰 S14 自动模拟链路

---

## §八 后续流程

1. 数据工程交付 → PM 受理检查
2. PM 粗评（独立实测 timer + 触发 + 产出）
3. **必派 R11**（含调度变更 + 写库 → 适用 R11）
4. 结案评审 → 结案

---

## §九 依据

- QA-149（DS-DEV-034 R11）B 段 R-B-6：停更根因 = pipeline 无调度，仅 S14/手动写入
- PM 独立复核：PROD selection_results 16 行/11-04、signals 14 行/11-02、无 timer 覆盖 pipeline
- 顾问《PM 落地清单》§三 P-09（「本单只查不修，另立单」）—— 本单即那个另立单
- 用户 2026-11-30 指令：「selection/signals 停更（pipeline 无调度，QA-149 已查明根因）另立修复单」

---

## §十 Git 结案提交锁定

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | ☑ 协调线（结案人=PM） |
| 判定依据 | DS-DE-* 系统线数据工程单，调度+写库，不触验证层/gate |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | PM-786 |
| 预取结案编号 | PM-787（最大号+1，只增不复用） |
| 锁定时点 | 2026-11-30 |

### ③ 结案判据
- [ ] postclose timer 在位 + 交易日触发 + 手动跑通
- [ ] PROD 有当日真实产出行（source=post_close）
- [ ] 非交易日 0 行 + 反例三条全过（含 R1 不造数）
- [ ] 原型 sha256 不变 + 前端零改
- [ ] R11 独立复核：☐ 通过
- **结案判定**：全部通过 → 结案放行提交

### ④ 交付物文件边界
| # | 文件/路径 | 性质 | 归属确认 |
|---|---|---|---|
| 1 | `/etc/systemd/system/fusiontrader-postclose.*` | 新增 | ☐ 属本单 |
| 2 | `data/fusiontrader.db`（selection_results/signals/postclose_runs） | 修改（真实业务写入） | ☐ 属本单 |
| 3 | `虚拟团队/流转/交付-DS-DE-231-*.md` | 新增 | ☐ 属本单 |
| 4 | `data/dsde231/` | 新增（取证） | ☐ 属本单 |

> **边界声明**：结案提交仅覆盖上表文件。

---

> 📌 提示词见会话正文

*PM 派单 · 2026-11-30 · DS-DE-231*
