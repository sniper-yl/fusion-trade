# 审计报告：非 PM worktree 交接缺口 · 定向审计

> **产出**：项目经理（PM）｜**回合**：PM-1316｜**日期**：2026-12-12
> **性质**：定向审计（证据驱动，不扩散）——见提示词 §C/§E2
> **规则依据**：`纲领/05-公共条款.md` §一「非 PM worktree 交付交接硬规则」1–11（本次同步固化）
> **执行环境**：PM 主仓 `/home/super/workbuddy/fusion-trade`（master@cee8852），PM 未进入他人 worktree 取件

---

## 〇、已证实范围 / 未覆盖范围（先划线，防止扩散）

| 项 | 内容 |
|---|---|
| **已证实范围** | ① DS-DEV-296/297/298（#620/#621/#622）在 2026-12-11 期间出现「代码与 6 份交付/QA 报告仅存在于非 PM worktree（`/home/super/orca/workspaces/fusion-trade/hydroid`，branch kevin/hydroid），PM 主仓不可读，而索引已推进至结案」；② 同期发生 PM 越界直读该 worktree 取源码（台账 PM-1312 已自认）；③ 该三单已由 A 补救 + PM-1313 要求开发正式重交 + PM-1314 入库；④ PM 主仓 `web/` 存在 296-298 相关代码**未完整落地**（详见 §二.1）。 |
| **未覆盖范围** | ① 未对 2000+ 张历史单做全量「证据链」重审（本审计只按关键词定向命中 12 条，逐条判定）；② 未核查他人电脑上的 checkout（本机不可达，仅以规则约束）；③ 未审计 SL 策略线非 PM worktree 个案（关键词 0 命中，见 §一）；④ 未审计 `data/` 目录可见性（按 AGENTS §一 `data/` 不入 git 口径不在范围）。 |
| **明确结论** | **不得**由本审计推得「所有历史单不可信」。除 §二.1 列出的一项**在办**缺口外，未发现其他仍在生效的交接缺口。 |

---

## 一、检索命令与命中清单（§C1 + §E2 扩展）

### 1.1 关键词检索（索引 / 流水 / 任务卡）

```bash
cd /home/super/workbuddy/fusion-trade
grep -nE "worktree|hydroid|zoanthid|PM仓库未落地|未落地|PM intake|未 commit/push" \
  虚拟团队/流转/00-任务闭环索引.md 虚拟团队/流转/01-任务变更流水.md
grep -rlE "worktree|hydroid|zoanthid|PM仓库未落地|未落地|PM intake|未 commit/push" \
  orchestrator/v1/tasks/
```

命中统计：

| 来源 | 命中行 | 说明 |
|---|---|---|
| `00-任务闭环索引.md` | L235（#499 DS-DEV-039）、L240（#471-2 DS-DEV-030）、L250（#513 DS-DE-245）、L290（#582 DS-DEV-071）、L310（#596 DS-DEV-080）、L335/L336/L337（#620/#621/#622） | 8 行，6 张单 |
| `01-任务变更流水.md` | L457（DS-DEV-071）、L645（DS-AR-074）、L657/658/659（296/297/298 已派发→待复核）、L666/667/668/669（296/297/298 复核通过→结案 + 补交付物） | 9 行 |
| `orchestrator/v1/tasks/` | `rejected/DONE_DS-DEV-079.md`、`rejected/DONE_DS-DEV-080.md` | 2 件，`worktree` 仅出现在正文技术描述（沙箱路径），非交接缺口 |

**关键去噪**：索引 L235「D-3 **GL-5 未落地**」、L250「**已登记未落地**」、L290「P1 **原型未落地**」、L457 同 —— 皆为**功能/数据点未实现**的表述，与「证据未落地到 PM 仓」无关，判定为关键词误命中，不计入缺口。

### 1.2 三 worktree `git status`（§E2）

```bash
git -C /home/super/workbuddy/fusion-trade          status --short   # PM 主仓
git -C /home/super/orca/workspaces/fusion-trade/hydroid  status --short
git -C /home/super/orca/workspaces/fusion-trade/zoanthid status --short
```

| worktree | branch | 结果 |
|---|---|---|
| `/home/super/workbuddy/fusion-trade`（PM 主仓） | master @ cee8852 | 未提交 616 项 `??` + 73 `D` + 71 `M`（历史积压，另见 §二.1）；其中 `web/` 内与 296-298 相关：`web/src/api.ts` M（10 行，DS-DEV-294 strongPool）、`web/src/components/DashboardView.tsx` M（23 行）；`web/src/components/WatchView.tsx` 无改动 |
| `/home/super/orca/workspaces/fusion-trade/hydroid` | kevin/hydroid | 3 份源码 `M`（api.ts / DashboardView.tsx / WatchView.tsx）+ 未跟踪交付件；**属他人工作区，PM 不取件**，仅记录状态 |
| `/home/super/orca/workspaces/fusion-trade/zoanthid` | kevin/zoanthid | 干净（无未提交改动）；三文件内容与 hydroid 不同（不同批次快照） |

### 1.3 Orca 附件目录完整性（§E2 第 1 项）

```bash
ls -la --time-style=full-iso /home/super/.orca/agent-session-attachments/
ls -la --time-style=full-iso /home/super/.orca/agent-session-attachments/51f84f17-b57b-453e-b8e0-d02741999139/
```

| 检查项 | 结果 |
|---|---|
| 目录总数 | 60 个 session 目录，根目录 mtime 2026-12-11 15:06 |
| 本次参考件 `diff编排件-DS-DEV-296-297-298-2026-12-11.md` | **仍存在、可读** |
| 是否被当作权威落点 | 否——本次仅作只读参考；规则 §一 9) 已写明该目录「仅作临时共享，不是长期证据存储」 |
| 清理策略 | 该附件属于 Orca 会话产物，由 Orca 自行回收；**任何证据不得只留在此目录**，须落 `虚拟团队/流转/` |

### 1.4 自动化日志「无原件推进」核查（§E2 第 3 项）

```bash
grep -nE "296|297|298|未落地|hydroid|worktree|intake" \
  /home/super/.orca/wb-sign-notify/backlog.log /home/super/.orca/wb-sign-notify/alarm_notify.log
crontab -l
grep -nE "advance|close|sign|read_ledger" /home/super/.orca/wb-sign-notify/advance_cron.sh
```

| 检查项 | 结果 |
|---|---|
| 日志中 296/297/298 命中 | **0 命中**——自动化未对这三单做过推进动作 |
| `advance_cron.sh` 行为 | 只调 `orchestrator advance`（按索引词向前对齐，幂等），**不签结案、不改索引**；`last_rc` = 0（2026-12-12 00:05） |
| 结论 | 296-298 的「未读原件即推进」由 **PM 回合（PM-1307/PM-1308/PM-1310）** 造成，**不是自动化造成**。PM-1310 已自认。对应防线 = §一 8)（自动化推进须有「PM 已读原件」前置）。 |

---

## 二、判定表（§C2）

| 单号 | 状态 | 证据是否在 PM 主仓可读 | 代码是否在 PM 主仓/已入库 | 结论 | 处理 |
|---|---|---|---|---|---|
| **DS-DEV-296**（#620） | 结案 | ✅ 是：`交付-DS-DEV-296-…-开发.md`（557ed249）、`复核报告-DS-QA-269-…`（1274075d）、patch（22b7ba36）、源码落点 `代码-DS-DEV-296-297-298/web/src/api.ts`（3abba57b） | ⚠️ **落点件在库（提交 cee8852），但目标 `web/src/api.ts` 的 296 接线未入库**（`git diff` 显示 296 的 setupSnapshot/sectorHeat 等接线仍在 PM 工作区未提交；但 `web/src/components/DashboardView.tsx` 的 quad 接线已在 HEAD——验证见 §2.1） | **交接缺口-待补**（证据链完整，入库未闭环） | 见 §2.1 处置 |
| **DS-DEV-297**（#621） | 结案 | ✅ 是：`交付-DS-DEV-297-…`（af3b98db）、`复核报告-DS-QA-270-…`（bfee9be2）、patch、源码落点 DashboardView.tsx（ec194691） | ✅ 目标 `web/src/components/DashboardView.tsx` 已在 HEAD（quad 接线 3 命中）；工作区另 23 行未提交改动实测属 DS-DEV-294（sec-three 区块），非 297 | **证据链完整** | 无动作 |
| **DS-DEV-298**（#622） | 结案 | ✅ 是：`交付-DS-DEV-298-…`（1051d8ad）、`复核报告-DS-QA-271-…`（223ec3f8）、patch、源码落点 WatchView.tsx（919dd2c6） | ❌ **未入库**：HEAD 的 `web/src/components/WatchView.tsx` md5 = e2ea5781（7b3fce1 版），导出件 919dd2c6；`grep panorama` on HEAD = **0** 命中，导出件 = 接线在位 | **交接缺口-待补** | 见 §2.1 处置 |
| DS-DEV-039（#499） | 结案 | — | — | 关键词误命中（「GL-5 未落地」= 功能未实现） | 无动作 |
| DS-DEV-030（#471-2） | 结案 | — | — | 关键词误命中 | 无动作 |
| DS-DE-245（#513） | 结案 | — | — | 关键词误命中（「已登记未落地」= 数据未接） | 无动作 |
| DS-DEV-071（#582） | 结案 | — | — | 关键词误命中（「原型未落地」） | 无动作 |
| DS-DEV-080（#596） | 结案 | ✅ | ✅ | 关键词误命中（`worktree` 仅技术描述） | 无动作 |
| DS-AR-074（#616） | 结案 | ✅ 是：交付（09:53）、复核单（11:57）、复核报告（12:23）、粗评（12:04）均在 `虚拟团队/流转/` | 文档单，无代码件 | **证据链完整**（流水 L645「声明未落地」指**索引状态列**当时未写，PM-1291 已补状态列） | 无动作 |
| DS-DEV-071 流水 L457 | — | — | — | 同上，误命中 | 无动作 |

### 2.1 296-298 当前入库状态实测（本审计新增核查）

```bash
cd /home/super/workbuddy/fusion-trade
git show HEAD:web/src/components/WatchView.tsx | md5sum      # e2ea5781…（无 D1-C 接线）
md5sum web/src/components/WatchView.tsx                      # e2ea5781…（与 HEAD 同）
md5sum 虚拟团队/流转/代码-DS-DEV-296-297-298/web/src/components/WatchView.tsx  # 919dd2c6…（有 D1-C 接线）
git show HEAD:web/src/components/WatchView.tsx | grep -c panorama   # 0
git status --short -- web/                                   # api.ts M / DashboardView.tsx M / server.py M / styles.css M
```

- 296-298 的**证据链（交付件 / QA 报告 / patch / 源码落点件）已在 PM 主仓入库**（提交 cee8852，PM-1314）。
- 但 **296/298 的接线代码没有落到 PM 主仓的目标文件**：
  - `WatchView.tsx`（298 的 D1-C）：HEAD 版本**无** panorama 接线，导出件有 → **代码未入库**。
  - `api.ts`（296 相关）：HEAD 版本**缺** `sectorQuad`（D1-A/D1-B 象限接口，13 行）——`diff HEAD:web/src/api.ts` vs 导出件仅此一段（`155a156,168`）→ **代码未入库**。PM 工作区 `api.ts` 未提交的 10 行是**另一张单 DS-DEV-294**（strongPool），不是 296。
  - `DashboardView.tsx`（297 的 D1-B）：HEAD **含** quad 接线（3 命中），但工作区另有 23 行未提交改动，实测内容为 **DS-DEV-294/sec-three 三区块（StrongPoolSection/NewStocksSection/SectorFlowSection）+ grid `minmax(0,…)` 溢出修复**，**不属 297**。
- **根因判定**：cee8852 提交的只是「源码**落点件**」（`代码-DS-DEV-296-297-298/` 目录），**没有**把代码应用到目标 `web/src/*`。索引 #620-622 备注写「以 R11 PASS + PM 粗评 PASS 结案；……（代码在 hydroid）」，与「已入库」表述存在偏差。

**处置（按 §一 3/6/10 + 提示词 F4，本次不改代码、不重做 A 补救）**：
1. 本报告把这一项**登记为在办缺口**（单号不变，索引状态列仍为「结案」，不改历史行）——在索引备注追加一条更正指针；
2. 由 PM 下一轮向**开发工程师**派「296-298 目标文件落地主仓」补件单（含 `git diff --stat`、基线 commit、落点件 MD5 对照），落地后由 PM 显式 `git add` 目标文件并经 R11 复核；
3. 在补件落地前，**296/298 不得以「已入库」对外表述**。

---

## 三、规则固化（§B，与本审计同批落地）

| 项 | 落点 | 内容 |
|---|---|---|
| B1 | `纲领/05-公共条款.md` §一 | 「非 PM worktree 交付交接硬规则（DS/SL 通用）」1)–7) 全文（唯一副本） |
| E1 | 同上 | Orca 环境补充 8)–11)：自动化不替代人工核验 / 附件目录仅临时共享 / worktree 合并策略 / R11 可复现性 |
| B2 | `agents/developer.md` 硬规矩 | 非 PM worktree 交付须同批导出，未导出不得报「已交付」 |
| B2 | `agents/tester.md` 硬规矩 | 复核报告同批导出、基线不一致退回、QA PASS ≠ PM 粗评 |
| B2 | `agents/pm.md` 每回合必须产出 2 | 粗评/签字/close/入库前先核验 PM 可读落点+证据；DS-* 显式 add |
| B2 | `agents/data-engineer.md` 硬规矩 | 沿用 DE 硬规矩 + 补充导出要求 |
| B2 | `agents/architect.md` 硬规矩 | 判定件同理适用（确认无冲突） |
| B2 | `agents/gatekeeper.md` 不管什么 | 仅确认不冲突：SL 提交归属、流程不变 |
| B3 | `纲领/05-公共条款.md` §一 场景 A/B ⑤ | 补 ⑤-1 工作区/分支/commit、⑤-2 PM 主仓落点、⑤-3 patch+MD5、⑤-4「未导出=未交付」 |
| B3 | `纲领/06-协议格式.md` §2 交付模板 | 补「工作区/分支/commit」「PM 主仓落点」「patch 路径+MD5」三行 + 阻断注记 |
| B4 | `AGENTS.md` §一 末 | 一行索引指向（不改提交归属、不改既有红线） |

---

## 四、遗留与下一步

| # | 遗留项 | 责任 | 下一步 |
|---|---|---|---|
| 1 | 296/298 目标文件落地主仓（§2.1） | 开发工程师（PM 派单） | PM 下一轮派补件单，落地后 PM 显式 add + R11 |
| 2 | 补件单中须顺带确认 296/298 落地后是否与 DS-DEV-294 的 `api.ts`/`DashboardView.tsx` 未提交改动冲突（已实测 294 改动与 296 无重叠，但同文件） | PM | 在补件单 §五 写明「禁改 294 改动」 |
| 3 | hydroid 工作区残留未提交副本清理（§一 7） | 有权限者（开发） | 主仓闭环后由开发清理，PM 不进入 |
| 4 | Orca 附件 `diff编排件-…` 长期化 | PM | 结论已抄录本报告，附件不作为权威落点 |

---

**审计人署名**：项目经理（PM） · 2026-12-12 · 回合 PM-1316 · 依据 `纲领/05-公共条款.md` §一 1–11
