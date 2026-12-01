# 派单：DS-DE-229 · 修 2 个 failed systemd 服务（P-13）

> **单号**：DS-DE-229
> **索引**：#489
> **台账回合**：PM-778
> **派发角色**：PM　**承接角色**：数据工程
> **任务性质**：新派单（第二批）　**立单时间**：2026-11-30
> **优先级**：P1（12-08~12-12 窗口；dsde118-disclosure 是 P-07 风险日历的数据源前置）
> **并入项**：P-13（#485，原并入 DS-INFRA-008，因第二批提前故独立取号）

---

## §零 前置状态核实确认

- [x] 白名单检查通过（非白名单任务）
- [x] 索引实行已读：#485（P-13）暂缓 / #480（DS-INFRA-008）暂缓 / #485-★ R7 更正在位
- [x] 台账最新回合已读：PM-771 R7 注记（dsde116-sampler 已下线，P-13 收窄为 2 个）
- [x] 三源一致性确认：一致（R7 更正与索引行无矛盾）
- [x] DS-DE-229 三重核查：台账 grep=0 / 索引 grep=0 / 文件 grep=0，无撞号

**派单人确认**：核查完成，三源一致，同意派单。
**派单人/时间**：PM / 2026-11-30

---

## §一 任务目标

修复 2 个 failed 的 systemd 服务（PM-771 R7 已收窄，原 3 个中 dsde116-sampler 系已下线非故障，已移除）：

### R-A：`fusiontrader-dsde118-disclosure.service`（周五 16:00 财报披露日程）

**现状**：11-27 17:07 status=1（非零退出）。该服务挂了会直接拖累 P-07 风险日历（披露数据是 5 表之一）。

1. `journalctl -u fusiontrader-dsde118-disclosure.service --since "2026-11-25" --no-pager` 查根因
2. 修复（常见：Python 异常 / 路径变更 / 依赖缺失）
3. 手动 `systemctl start fusiontrader-dsde118-disclosure.service` 验证跑通
4. 确认 timer 仍正常触发（周五 16:00）

### R-B：`fusiontrader-dsde122-monthly.service`（每月 1 日 17:40 月度抽查）

**现状**：11-27 23:37 status=2（INVALIDARGUMENT）。

1. `journalctl -u fusiontrader-dsde122-monthly.service --since "2026-11-25" --no-pager` 查根因
2. status=2 通常是 ExecStart 参数错误（脚本路径/参数不对），修 unit 文件
3. 手动触发验证
4. 确认 timer 仍正常

### 通用要求

- 修完后 `systemctl list-units --failed | grep fusion` 必须为空（或该 unit 已正式废弃并注销）
- 每个服务的修复动作须留痕（journalctl 截取 + 修改前后 diff）
- **不碰** `fusiontrader-dsde116-sampler`（已下线，PM-771 裁定）
- **不碰** `live-sampler-sina`（不是行情源，不派单不修）

---

## §三 验收门槛

### §三-A 正向门槛
- [ ] R-A：`systemctl status fusiontrader-dsde118-disclosure.service` → active (exited) 或 inactive (dead) 非 failed
- [ ] R-A：手动 start 后 journalctl 无异常退出
- [ ] R-B：`systemctl status fusiontrader-dsde122-monthly.service` → 非 failed
- [ ] R-B：手动触发后 journalctl 无 INVALIDARGUMENT
- [ ] `systemctl list-units --failed | grep fusion` 输出为空
- [ ] 取证：journalctl 截取（修前 failed 状态 + 修后成功状态）落 `data/dsde229/`
- [ ] 零写 PROD 库（md5 前后一致）

### §三-B 反例门槛（≥3 条）

| # | 反例输入 | 期望行为 |
|---|---|---|
| R1 | 修完后 `systemctl list-units --failed \| grep fusion` | 输出为空（无 fusion 开头的 failed unit） |
| R2 | 检查 dsde116-sampler 是否被改动 | `systemctl status fusiontrader-dsde116-sampler.timer` 仍为 masked/inactive，未被 enable |
| R3 | 检查 live-sampler-sina 是否被改动 | `systemctl status fusiontrader-live-sampler-sina.timer` 状态不变 |

**判定**：三条全过才算交付完整。

---

## §四 结论分档

| 分档 | 条件 |
|---|---|
| **PASS** | 两服务均非 failed + 取证齐 + 零写 PROD + 未碰禁碰项 |
| **PASS_WITH_CAVEAT** | 服务修好但有一个小问题（如 timer 触发时间需微调），不阻断 |
| **FAIL** | 任一服务仍 failed / 碰了禁碰项 / 写了 PROD 库 |

---

## §五 执行约束

- ❌ **禁止碰 `fusiontrader-dsde116-sampler`**（已下线，PM-771 裁定）
- ❌ **禁止碰 `live-sampler-sina`**（不是行情源）
- ❌ **禁止写 PROD 库**（`data/fusiontrader.db` 只读）
- ❌ **禁止改 `ui-prototype/` 下任何文件**
- ❌ **禁止改 `config/dsde155/dsde155_update.yaml`**（分钟线配置归 P-12 守门人裁定）
- ✅ 可改 systemd unit 文件（`/etc/systemd/system/fusiontrader-*.service`）
- ✅ 可改 `scripts/` 下对应脚本（如根因在脚本内）
- ✅ 可 `systemctl daemon-reload` / `restart` / `start`
- **若根因是脚本 bug**：修复后须有单测或手动验证证据
- **若服务应废弃**：须 PM 确认后 `systemctl disable + mask`，不得直接删 unit 文件

---

## §六 交付物与取证

| 交付物 | 落点 |
|---|---|
| 交付件 | `虚拟团队/流转/交付-DS-DE-229-修两个failed服务-数据工程.md` |
| journalctl 取证 | `data/dsde229/journal_*.log`（修前 failed + 修后成功） |
| unit 文件 diff | `data/dsde229/unit_diff.txt`（如有改动） |
| 脚本修复 diff | `data/dsde229/script_diff.txt`（如有改动） |
| 台账回合 | DE-229（数据工程自行追加） |

---

## §七 零越权边界

- 不判 gate / 不触 OOS / 不升 admission
- 不改 `indicators/`（R4）
- 不碰策略线任务表
- 不代写复核报告（R11）
- 不碰 PROD 库
- 不碰分钟线配置（归 P-12）
- 不碰 UI 原型

---

## §八 后续流程

1. 数据工程交付 → PM 受理检查
2. PM 粗评（独立 `systemctl status` 验证）
3. **必派 R11**（涉及 systemd 服务变更 + 可能改脚本 → 适用 R11）
4. 结案评审 → 结案

---

## §九 依据

- 顾问《PM 落地清单-上线前必做-2026-11-30.md》§一 1.3（三个服务是坏的）+ §三 P-13
- 顾问《数据接入对照表-v4.md》§六-14（systemd failed 清单）
- 索引 #485（P-13）+ #485-★（PM-771 R7 收窄为 2 个）
- 用户 2026-11-30 派单指令：「派第二批（UI 单 + P-13 + P-12 只读核查）」

---

## §十 Git 结案提交锁定

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | ☑ 协调线（结案人=PM） |
| 判定依据 | DS-DE-* 系统线数据工程单，运维修复，不触验证层/gate |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | PM-778 |
| 预取结案编号 | PM-780（DS-DEV-034 用 779，本单用 780） |
| 锁定时点 | 2026-11-30 |

### ③ 结案判据
- [ ] 两服务均非 failed（`systemctl list-units --failed | grep fusion` 为空）
- [ ] 取证齐（journalctl 修前+修后）
- [ ] 零写 PROD md5 一致
- [ ] 禁碰项未动（dsde116 / live-sampler-sina / 分钟线 yaml）
- [ ] R11 独立复核：☐ 通过
- **结案判定**：全部通过 → 结案放行提交

### ④ 交付物文件边界
| # | 文件/路径 | 性质 | 归属确认 |
|---|---|---|---|
| 1 | `/etc/systemd/system/fusiontrader-dsde118-disclosure.service` | 修改（如需） | ☐ 属本单 |
| 2 | `/etc/systemd/system/fusiontrader-dsde122-monthly.service` | 修改（如需） | ☐ 属本单 |
| 3 | `scripts/` 下对应脚本 | 修改（如根因在脚本） | ☐ 属本单 |
| 4 | `虚拟团队/流转/交付-DS-DE-229-*.md` | 新增 | ☐ 属本单 |
| 5 | `data/dsde229/` | 新增（取证） | ☐ 属本单 |

> **边界声明**：结案提交仅覆盖上表文件。

---

> 📌 提示词见会话正文

*PM 派单 · 2026-11-30 · DS-DE-229*
