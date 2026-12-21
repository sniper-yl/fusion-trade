# 派单：DS-DEV-350 · R11.1 判据根治（mtime 污染型表观倒挂识别）

> **单号**：DS-DEV-350　**索引**：#677　**台账回合**：PM-1499（派单）/ PM-1500（结案预取）
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：新派单（代码改动 + 规则变更，**必派 R11**）　**立单时间**：2026-12-21
> **优先级**：P1　**R11**：适用，预取 **DS-QA-330**
> **关联**：被污染取证单 DS-QA-297（DS-DEV-318 已结案 #646）；两份 recon 已证 FALSE_ALARM

---

## §零 前置状态核实确认（PM 已核）

- [x] 白名单检查：非白名单，常规检查
- [x] 索引实行已读：#677 新单（本行）
- [x] 台账最新回合已读：PM-1498 水位 → 本回合 PM-1499
- [x] 交付件/报告 mtime：新单无历史交付件（正常）
- [x] 三源一致性：一致（pre_dispatch_check rc=0）
- [x] **根因亲自取证**（不采信提交方自述）：`three_read.py:462` `o=max(orders,key=lambda q:q.stat().st_mtime)`、`:464` `item["order_timing"]="ok" if item["epoch"]>=o.stat().st_mtime else "inverted"`、`:550` R11.1 倒挂两向分支——裸 mtime 比较确认属实
- [x] **编号重查**（编制方另一会话水位已过期）：DS-DEV-349→**350**、DS-QA-329→**330**、PM-1498→**1499/1500**、#676→**#677**
- [x] 基线：`orchestrator/v1/three_read.py` 工作区干净（git status 空），sha256 前缀 `e0fbb43485b548f1`，HEAD `56bb000`

> **派单人确认**：核查全过，同意派单。　**派单人/时间**：PM · 2026-12-21

---

## §一 任务目标

`orchestrator/v1/three_read.py` 的 R11.1 时序判据用裸 `stat().st_mtime` 比较复核报告与复核单/派单。工作区复原（git reset）会重写复核单 mtime，使**已入库终稿报告**被判「倒挂」→ 产生**假 hold**（本案 DS-QA-297 每 5min 刷告警）。

**根治**：在倒挂分支增加「mtime 污染识别」——用确定性 git 证据区分「真实未派先核」与「mtime 被污染的表观倒挂」，后者降 warning（报 PM 追核）不 hold。**不改豁免名单、不逐单登记豁免。**

## §二 目标性质（三条，全须满足）

| 性质 | 要求 |
|---|---|
| **P1 真实倒挂仍 hold** | 报告确实早于复核单产生（未派先核，且无 reset 吻合证据）→ 维持原 hold，判据**不得削弱** |
| **P2 污染倒挂不 hold** | 报告 mtime 可信（git 入库 epoch 佐证）而复核单 mtime 系复原重写 → 判污染，降 warning + 报 PM 追核，不 hold |
| **P3 确定性可判** | 只用确定性证据（git 首次入库 epoch、`git status` 跟踪态、`git reflog` reset 时间戳、字节 sha256）；**禁语义推理、禁外部网络服务**；证据取不到 → 从严回退原判据（hold），不得静默放行 |

## §三 判据实现规格（R11 照此复核）

**§三-A 正向门槛（证据字段，确定性取得）**
- [ ] `report_git_epoch`：报告 git 首次入库 epoch（`git log --diff-filter=A --format=%ct -- <相对路径>` 取最早一条；本案 `1797201986` = dea6d1d）
- [ ] `report_sha_matches_git`：报告工作区 sha256 == 首次入库 blob sha256（证明未事后改写）
- [ ] `order_tracked`：复核单/派单是否被 git 跟踪（`git ls-files --error-unmatch` 成功=true；本案复核单 `??`→false）
- [ ] `reset_epochs`：工作区 reset 事件时间集（`git reflog --date=iso` 解析 `reset: moving to` 行；本案含 `2026-12-20 13:15:42`）

**§三-B 判定顺序（在现 `order_timing=="inverted"` 分支内新增，原两向逻辑逐字保留）**
```
若同时满足：
  (a) report_git_epoch 存在 且 report_sha_matches_git == true      # 报告为已入库终稿
  (b) order_tracked == false                                        # 复核单/派单未被 git 跟踪
  (c) 复核单当前 mtime ≈ 某 reset_epoch（建议 ≤300s）              # mtime 系复原重写
则：判 mtime_polluted → warnings（"报告入库终稿在先，复核单 mtime 与 reset 吻合，判元数据污染，非真实倒挂，报 PM 追核"），**不进 reasons，不 hold**
否则：维持原两向处置（名单内 warning / 名单外 hold），一字不改
从严回退：任一证据字段取不到/命令失败/解析异常 → 回退原判据（hold）
```

**§三-C 反例门槛（不得少于 3 条，写成单测）**
| # | 输入 | 期望 |
|---|---|---|
| R1/E1 污染识别 | 报告已入库终稿 + 复核单未跟踪 + mtime≈reset | ok=true，warning 含污染说明，**无 hold** |
| R2/E2 真倒挂保留 | 报告 mtime 早于复核单，但**无** reset 吻合 / 报告未入库 | 仍 inverted → 名单外 **hold**（P1 不削弱） |
| R3/E4 证据缺失回退 | git 命令失败 / reflog 空 / sha 不匹配 | 回退原判据 → **hold**（从严） |
| E3 名单内仍豁免 | 真倒挂且 QA 在名单 | 仍 warning 不 hold（既判通道不变） |
| E5 无倒挂 | 报告 mtime 晚于复核单 | ok=true，无新增 warning |
| E6 零回归 | 全量 pytest | 既有 passed 基线 0 失败 |

## §四 结论分档
- PASS：P1/P2/P3 全满足，R1–R3 + E1–E6 全过，仅改 `three_read.py` + 新单测。
- FAIL：削弱真倒挂防护 / 硬编码豁免 / 证据非确定性 / 改名单或权威件 / 反例未验。

## §五 执行约束（红线）
- ❌ **不改** `config/justified_exceptions.json` 及 `_依据`（豁免名单原样，本案 DS-QA-297 不登记）
- ❌ **不改** `load_exceptions()` 两向逻辑、`read_ledger`/`read_index`/`r11_exempt`/`_is_genuine_rollback` 既有口径
- ❌ **不用** `touch`/改 mtime/改复核单内容「修复」时序（取证报告明令禁止）
- ❌ **不改** 权威三件（索引/台账正文/流水/`state_map.py`）
- ❌ **不手工删 hold**（由下一轮 advance 的 resolve_hold 自动清除）
- 🚫 禁 `git add .`/`add -A`；改动聚焦单文件 + 新单测
- 📏 新增字段须为 `snapshot.artifacts` 附加项，不破坏 board/wakeup/supervise 既有只读消费者

## §六 交付物与取证
- 代码：`orchestrator/v1/three_read.py`（`read_artifacts`/`three_check` 改动 + 辅助函数 + 头 docstring R11.1 说明更新）
- 单测：`orchestrator/v1/tests/test_three_read_350.py`（E1–E6，临时 git 仓库 fixture，不依赖真实 80 工作区状态）
- 交付件：`虚拟团队/流转/交付-DS-DEV-350-R11.1-mtime污染判据根治-开发.md`（含根因审计 462/464/550、§三规格、E1–E6 实测输出、全量测 0 失败、三必答字段）
- patch：`虚拟团队/流转/patch-DS-DEV-350-*.patch`
- 实机：改码后 DS-DEV-318 的 mtime 假 hold 停刷（≥2 tick）实证

## §七 零越权边界
- 仅改 `three_read.py` + 新单测；不动豁免名单/权威三件/orchestrator 其他运行逻辑
- 不判 gate、不写复核报告（R11 由 DS-QA-330 独立承担）

## §八 后续流程
开发交付 → PM 受理检查+粗评（亲跑 E1–E6 反例，不采信自述）→ 派 R11 **DS-QA-330** 独立复核 → 结案评审 → PM 结案提交（PM-1500）。五步不可压缩。

## §九 R11 复核判据（写入复核单，QA 须亲跑）
| 判据 | 通过标准 |
|---|---|
| J1 污染识别 | E1 本案 repro（入库终稿+复核单未跟踪+mtime≈reset）判 warning 不 hold |
| J2 真倒挂不削弱 | E2/E3：无污染证据的真实倒挂仍原两向处置，名单外必 hold |
| J3 确定性 | 全证据来自 git 客观事实+数值比较，无语义推理/网络；失败从严回退 |
| J4 零回归 | 全量测 0 失败；SL-AR-031/032、DS-DEV-345/346/347/348/349 既有判定不变 |
| J5 零级联 | 仅 `three_read.py`+新单测；未改名单/索引/台账正文/流水/state_map |
| J6 实机收敛 | 改码后 318 的 three_read 返回 ok=true、warning 含污染说明；假 hold 被下一轮 advance 自动 resolve；alarm ≥2 tick 停刷 |

## §十 Git 结案提交锁定（派单时预填）
### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | ☑ 协调线（结案人=PM） |
| 判定依据 | 系统线 DS-DEV-350，交付物为 orchestrator 代码 + 流转审计件 |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | PM-1498 |
| 预取结案编号 | **PM-1500** |
| 锁定时点 | 2026-12-21 |

### ③ 结案判据
- [ ] 判据1：P1 真倒挂仍 hold（§三-B R2/E2）
- [ ] 判据2：P2 污染降 warning 不 hold（§三-B R1/E1，含 318 实机收敛 J6）
- [ ] 判据3：P3 确定性 + 从严回退（§三-B R3/E4）
- [ ] 独立复核：DS-QA-330　☐ 通过 / ☐ 不适用
- **结案判定**：☐ 全过 → 放行　☐ 未过 → 不结案

### ④ 交付物文件边界
| # | 文件/路径 | 性质 | 归属 |
|---|---|---|---|
| 1 | orchestrator/v1/three_read.py | 修改 | ☑ 属本单 |
| 2 | orchestrator/v1/tests/test_three_read_350.py | 新增 | ☑ 属本单 |
| 3 | 虚拟团队/流转/交付-DS-DEV-350-*.md | 新增 | ☑ 属本单 |
| 4 | 虚拟团队/流转/patch-DS-DEV-350-*.patch | 新增 | ☑ 属本单 |
| 5 | 虚拟团队/流转/复核报告-DS-QA-330-*.md | 新增（R11） | ☑ 属本单 |
> **边界声明**：结案提交仅覆盖上表；工作区其他未结案改动一律不纳入。

---

*PM 派单 · 2026-12-21 · DS-DEV-350 · 基线 HEAD `56bb000` / three_read.py sha `e0fbb43485b548f1`*
