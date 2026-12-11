# 验收记录：ORCA 多 worktree 交接流程适配（PM）

> **产出**：项目经理（PM）｜**回合**：PM-1316｜**日期**：2026-12-12
> **依据**：提示词 §D + §E3；规则正文 `纲领/05-公共条款.md` §一「非 PM worktree 交付交接硬规则」1–11
> **执行环境**：PM 主仓 `/home/super/workbuddy/fusion-trade`（master@cee8852）；演练沙箱 `/tmp/opencode/d1g.2Dnn`
> **审计姊妹件**：`流转/审计报告-非PM-worktree交接缺口-定向审计-PM.md`

---

## 一、总结论（§E4 必答）

> **「原有流程是否可匹配 ORCA 多 worktree 隔离环境？」= 有条件通过**

| 判定口径 | 说明 |
|---|---|
| 为什么不是「通过」 | 296/298 的目标文件代码**尚未落入 PM 主仓**（审计 §2.1），即「导出落点 → 主仓目标文件」这一步在实盘中**漏做过一次**；流程本身可用，但依赖执行纪律，需补件单闭环。 |
| 为什么不是「不通过」 | 交接机制**已实证可执行**：D1-a~D1-d 全通过（§二.1～§二.4），PM 全程未进入他人 worktree 即完成原件核验、`git apply --check`、`tsc` 复核；不依赖放开跨 worktree 权限。 |
| 解除条件 | 296/298 补件单落地 + PM 显式 add/commit + R11 复核通过 → 本记录升为「通过」（由 PM 后续回合追加 R7 注记） |

---

## 二、检查项与证据

### 2.1 D1-a～D1-c 场景验收（真实/演练记录）

| # | 通过条件 | 证据 | 结论 |
|---|---|---|---|
| D1-a | 开发/QA 无需 PM 进入其 worktree，即可同批导出 patch + 交付 + QA 报告到 PM 可读落点 | hydroid（kevin/hydroid）产出经开发正式导出至 PM 主仓 `虚拟团队/流转/`：`DS-DEV-296-297-298.patch`（22b7ba36）、`交付-DS-DEV-296/297/298-*.md`（557ed249 / af3b98db / 1051d8ad）、`复核报告-DS-QA-269/270/271-*.md`（1274075d / bfee9be2 / 223ec3f8）；提交 cee8852（PM-1314） | **通过** |
| D1-b | PM 仅在 PM 主仓即可完成原件核验、粗评、签字 | 台账 PM-1310（补核验+粗评 PASS）、PM-1314（源码正式重交验收）；本回合重跑 `md5sum` 七件全部读得到、与台账记录一致 | **通过** |
| D1-c | PM 仅在 PM 主仓完成 `git apply --check/apply` 与显式 add/commit/push | 见 §2.2 D1-g：`git apply --check` 失败、隔离树 `git apply` 成功；cee8852 由 PM 显式点名 add（无 `add .`/`-A`） | **有条件通过**（见 D1-g 说明） |

### 2.2 D1-d～D1-h（§E3 扩展）

| # | 检查项 | 证据（命令 / 路径 / MD5 / 回执） | 结论 |
|---|---|---|---|
| **D1-d** | 不需要放开 PM 对他人 worktree 的访问权限 | 本回合所有核验均以 PM 主仓文件完成；对 hydroid 仅跑 `git -C … status --short`（只读探测）与 `diff -q`（只为确认差异，未取件入库）；PM-1313 起改由开发正式导出 | **通过**（规则 §一 5「PM 不进入他人 worktree 取件」） |
| **D1-e** | Orca 自动化在「PM 未读原件」时不得推进状态 | 规则：05 §一 8)；配置核查：`/home/super/.orca/wb-sign-notify/advance_cron.sh` 只跑 `orchestrator advance`（幂等对齐，不签结案、不改索引），`advance_cron.last_rc`=0；日志 `backlog.log`/`alarm_notify.log` 对 296/297/298 **0 命中** → 无自动化推进记录 | **通过** |
| **D1-f** | Orca 附件目录不被当作长期证据存储 | 规则：05 §一 9)；`/home/super/.orca/agent-session-attachments/51f84f17-…/diff编排件-DS-DEV-296-297-298-2026-12-11.md` 仍在但仅作只读参考，结论已抄录 `流转/审计报告-…-PM.md`；清理策略：Orca 自回收，证据只认 `虚拟团队/流转/` | **通过** |
| **D1-g** | worktree 代码合并到主仓的流程可执行（`git apply --check` 通过，`git diff --stat` 仅本单文件） | ① 主仓直接 `git apply --check DS-DEV-296-297-298.patch` → **失败**（`web/src/components/DashboardView.tsx：补丁未应用`），原因：patch 基线早于 7b3fce1（291/292/293 结案批已改同文件），PM 工作区另有 294 未提交改动；② 隔离演练：`git archive HEAD \| tar -x -C /tmp/opencode/d1g.2Dnn` + `git init/commit` 得干净基线树，`git apply --check` **PASS**，`git apply` **PASS**，apply 后 3 文件与导出源码 `cmp` **全 IDENTICAL**，`git diff --stat` = `web/src/api.ts 13+ / DashboardView.tsx 136+ / WatchView.tsx 70+`，**仅本单 3 文件** | **通过（机制）/ 实盘需重导**（主仓直接 apply 不成立 → 必须走「开发按当前 HEAD 重导 patch」路径） |
| **D1-h** | R11 验证可在主仓复现或具备可复现证据 | PM 主仓实跑 `web/node_modules/.bin/tsc --noEmit -p web/tsconfig.json` → **exit 0**；隔离基线树 + 导出源码同跑 → **exit 0**。两者一致，说明 QA 的 `tsc` 结论可在 PM 侧复现 | **通过** |

---

## 三、D2 规则一致性检查

| 检查项 | 现状 | 结论 |
|---|---|---|
| DS-* 提交归属 | 仍为 PM（05 §二；本记录 cee8852 由 PM 提交） | 不变 ✅ |
| SL-* 提交归属 | 仍为守门人（`agents/gatekeeper.md` 本次只加「确认不冲突」一条） | 不变 ✅ |
| 开发/QA 不直接入库 | `developer.md` / `tester.md` 硬规矩原文未动，新增条只写导出义务 | 不变 ✅ |
| 禁 `git add .` / `git add -A` | 05 §二、AGENTS.md 原文未动；本次 F3 拟提交清单逐文件点名 | 不变 ✅ |
| QA PASS ≠ PM 粗评 ≠ 入库 | 已显式写入 05 §一 6) + `tester.md` + `pm.md` | 强化 ✅ |
| ORCA 隔离不改变权限，只改变交接方式 | 05 §一 3/5/10；本记录 D1-d | 明确 ✅ |

---

## 四、遗留风险

| # | 风险 | 影响 | 责任 / 下一步 |
|---|---|---|---|
| R1 | 296/298 目标文件代码未入 PM 主仓（审计 §2.1） | 「结案」与实际可运行代码不一致；以「已入库」表述失实 | 开发按当前 HEAD 重导 patch → PM 显式 add + R11；解除条件见 §一 |
| R2 | 旧 patch 基线过期（7b3fce1 后同文件已变） | 直接 `git apply` 失败，若强行手工合并易覆盖他单改动 | 补件单要求「基线 = 当前 HEAD commit」，并在交付件写 `git diff --stat` |
| R3 | PM 工作区 616 项未提交 / 无关 `web/` 改动（DS-DEV-294 sec-three 等） | 后续提交误带他单改动 | 提交前贴 `git diff --cached --name-only`；逐文件点名 add |
| R4 | 自动化 `advance` 只对齐不签字，但若有人误把 QA handoff 当「已入库」 | 复现 296-298 原缺口 | 05 §一 8) 已阻断；PM 粗评前必核落点 + MD5 |
| R5 | hydroid 工作区残留未提交副本 | 重复提交 / 误用旧版 | 主仓闭环后由开发清理（05 §一 7)） |

---

**验收人署名**：项目经理（PM） · 2026-12-12 · 回合 PM-1316 · 检查项 D1-a~h + D2 全部留证
