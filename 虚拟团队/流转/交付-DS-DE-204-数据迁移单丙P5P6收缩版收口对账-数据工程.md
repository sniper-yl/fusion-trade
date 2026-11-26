# 交付：DS-DE-204 · 数据迁移单丙（收缩版）——P5 评估 + post-commit 落地 + 迁移 P0-P6 总收口对账

> **单号**：DS-DE-204（原 DS-DE-201，PM-580 改号）　**承接角色**：数据工程（Ubuntu 真独立会话）
> **执行时间**：2026-11-26　**权威依据**：派单 §修订注记（PM-587，覆盖正文旧计划）
> **范围**：收缩版，仅 2 件净活（正文 §一 P5-P6 全重建已被修订取代）
> **性质**：只读评估 + 产出候选件/对账报告——**未改 .git/hooks、未触发任何 push、未动生产库业务数据、未动 Windows 计划任务**
> **结论**：净活①post-commit **不启用+理由**；净活②**P0-P6 全阶段三态对账无待定**；P5 **不建关闭**

---

## 净活① · post-commit 自动 push 评估与落地

**评估结论：本单不启用 post-commit 自动 push**（派单 §三.1 允许「不启用则记理由」分支）。理由逐条：

1. **双端 push 风险无法在本机坐实消除**（前提不满足）。PM-569 遗留②明确：撞号风险**源于 Windows 侧 post-commit 钩子仍生效**（当日两次非快进即此因），非 Ubuntu 侧。Ubuntu 会话无 Windows D 盘挂载（`/mnt` 空）、且硬边界「不动 Windows 计划任务」，**无法从本机核验/移除 Windows `.git/hooks/post-commit`**。派单 §三.1 要求「先核风险已随 Windows 停用消除」——该前提**未坐实**。
2. **落地须向 Gitee 共享 origin/master 推测试 commit = 难逆外向动作**，与用户反复强调的「全程只读为主、不碰生产库」硬边界冲突；测试 commit 一旦推上共享历史无法无痕撤回。
3. **收益有限**：Ubuntu 侧 commit 为低频人工触发（实测 `auto_commit.sh` 不存在、cron 空、无 git 自动提交 timer），当前 HEAD==origin/master **0/0 完全同步**，PM 结案时手动 push 已足够，post-commit 自动 push 边际价值低。
4. **原派单钩子有缺陷**：§10.1 `git push … 2>/dev/null || echo` 静默吞错、非快进会静默失败掩盖双端撞号——不宜照搬。

**已备（不启用，供日后一键转正）**：`data/dsde204/post_commit_hook_candidate.sh`（候选件，**未安装、未 chmod、未 push**）。相较派单原钩子加固 3 点：①push 失败非零码留痕不吞错；②push 前 `fetch` 比对检测非快进、命中即中止**绝不强推**；③仅主分支触发、推同名分支。启用路径（若 PM/用户决定）：`cp` 进 `.git/hooks/post-commit` + `chmod +x`，**由 PM 正常结案提交自然累积 ≥2 次真实 push 作实推证据，勿用空 commit 污染共享历史**。

> **验收判据②满足方式**：走「不启用+理由」分支（§三.1 明确允许），非「启用+2次实推」。此为本单据实结论。

---

## 净活② · 迁移三单（甲/乙/丙）P0-P6 总收口对账报告

> 三态：**已结案**（附回合/索引号）/ **移交单乙** / **不采纳**（附理由）。全表无「待定」。

### P0 · 前置确认
| 项 | 结论 | 依据 |
|---|---|---|
| P0-1 冷备 | **已结案**（方案被双副本裁定取代）| 甲 #410/PM-563；用户裁定「Ubuntu 88G+P3校验 / Windows 保险库保留」替代原冷备 |
| P0-2 Gitee 公钥 | **已结案** | 甲 #410，`ssh -T gitee` 通过 |
| P0-3 远端空间 ≥150G | **已结案** | 甲 #410；实测现 441G 可用（迁入后） |

### P1 · 停写 + checkpoint
| 项 | 结论 | 依据 |
|---|---|---|
| 停写 + 主库 wal_checkpoint(TRUNCATE) 归零 | **已结案** | 甲 #410/PM-568，`-wal` 归零、连续 mtime 不变；Windows 写入停用 |

### P2 · 传输 87.4G
| 项 | 结论 | 依据 |
|---|---|---|
| A 分钟库 81.4G / B 运行库 5.1G / C 证据 890M，.part→mv | **已结案** | 甲 #410，三段哈希双向一致（分钟库 `3c92dacd…b18945`）|

### P3 · 全量校验
| 项 | 结论 | 依据 |
|---|---|---|
| 7 项判据全绿（体积/证据数/integrity/行数/pages）| **已结案** | 甲 #410/PM-568，P3 判据表 7/7 |

### P4 · 本地清零
| 项 | 结论 | 依据 |
|---|---|---|
| 逐项点名删除 + 8.2 副本核实 | **移交单乙**（DS-DE-203 / #411）| 本会话已交付 `windows_delete_manifest.md` + 核验脚本（清单已出、逐位核对基准齐）；**实际删除由用户 Windows 侧执行、待回填**。文件名与派单 §8.2 逐字一致已核。保险库主库三件套按修订 §二保留不删 |

### P5 · SSHFS 远程编辑通道（Z:）
| 项 | 结论 | 理由 |
|---|---|---|
| 建 WinFsp/SSHFS-Win + Z: 挂载 | **不采纳（本单评估关闭）** | 修订 §二：编辑层**已由 Ubuntu 侧 ZCode 直接承担**（角色会话全在 Ubuntu 仓库），Windows 降级为下载机，「Windows 经 Z: 远程编辑 Ubuntu 文件」核心需求**不存在**。原 9.1/9.2 步骤暂停、留档不删 |

**仍需 Z: 的边缘场景（若存在，供用户拍板；本单判定=无需）**：
1. 用户个人在 Windows 图形界面临时手改 Ubuntu 侧文本配置（非自动化链路）——可用 `ssh`/VSCode Remote 替代，不必建 Z:。
2. 未来出现「必须 Windows 原生程序直接读写 Ubuntu 文件」的工作流——目前无此类需求（下载→同步走 `sync_tdx_to_ubuntu.ps1`，执行全走 ssh）。
→ 若用户认可「不建」，PM 以 R7 注记关闭 P5 子项。

### P6 · Ubuntu 执行层重建
| 项 | 结论 | 依据 |
|---|---|---|
| P6-1 Windows 计划任务→systemd（7 timer+2 常驻）| **已结案** | PM-573/581~586；`install_all_units.sh`；**实测** 7 timer 全 enabled、NEXT/LAST 在位（dsde116 5min 前跑、de152-monitor 6s 前跑、dsde155 9h 前跑），realtime-poll enabled、de065-bmonitor HOLD |
| P6-2 de152 监控 timer（OnBootSec=2min）| **已结案** | PM-583 修复配置、QA-114 PASS_WITH_CAVEAT；实测每 5min 触发 |
| P6-3 dsde155 每日入库 timer | **已结案** | PM-571；实测 NEXT 20:00 已排、LAST 00:12:39 跑过。依赖 Windows→Ubuntu 同步，未同步则 skipped（AGENTS 供给事实，属预期安全行为）|
| P6-4 cron 独立条目 | **不采纳** | 有意为之：全走 systemd，Ubuntu crontab=0（PM-569；实测 `crontab -l` 空）|
| P6-5 每小时 git 自动提交（cron + auto_commit.sh）| **不采纳** | `auto_commit.sh` 不存在（实测）、无对应 timer；且与只读边界冲突。若需自动提交由协调线单独出规（派单 §10.3 亦注明「本单不含」）|
| P6-6 post-commit 自动 push | **不采纳（本单不启用）** | 见净活① 4 条理由；候选件已备 `data/dsde204/post_commit_hook_candidate.sh` |
| P6-7 Windows 计划任务清理 | **移交单乙/后续** | 9 个全 Disabled 保留未删（留回切，PM-569）；清理属 P6 验收后动作、归单乙/后续，本单只登记状态、不动 Windows 侧 |

---

## 验收门槛对照（修订 §四）
- [x] P5 评估结论明确（**不建** + 理由 + 边缘场景供拍板）
- [x] post-commit 二选一落地（**不启用 + 4 条理由**，并附候选件+启用路径）
- [x] 迁移收口报告覆盖 P0-P6 全项、**无「待定」**（上表 15 项均为三态之一）
- [x] 零越权：未改 .git/hooks、未 push、未碰生产库业务数据、未动 Windows 计划任务、不判 gate/OOS/admission

---

## 交付物
| # | 路径 | 性质 | 进 git |
|---|---|---|---|
| 1 | `虚拟团队/流转/交付-DS-DE-204-数据迁移单丙P5P6收缩版收口对账-数据工程.md` | 本交付件（post-commit评估+对账+P5）| ✅ |
| 2 | `data/dsde204/post_commit_hook_candidate.sh` | 加固钩子候选件（未安装）| ❌ data/ 不进 git |
| 3 | `data/dsde204/reconciliation_p0_p6.md` | 对账原始举证（可选留存）| ❌ |

---

## 边界声明
- ✅ 全程只读评估 + 产出候选件/报告；**未改 `.git/hooks`、未触发 push、未动 Ubuntu 生产库、未动 Windows 计划任务**
- ✅ 未照抄 PM 表（systemd 状态经 `systemctl list-timers` 实测；cron 经 `crontab -l` 实测；Gitee 经 `ls-remote` 只读探通）
- ✅ 不判 gate、不触 OOS、不升 admission、不起子代理、不改索引主表

## 后续
- **PM 亲验粗评**：核 post-commit 不启用理由是否成立、P5 不建结论、对账 15 项三态无待定
- **P5 关闭** 与 **Windows 计划任务清理** 若需正式落地，由 PM 分别以 R7 注记 / 移交单乙处置
- 本单交付后，迁移三单（甲已结案 / 乙移交待用户执行 / 丙本报告收口）**P0-P6 全部有明确结论**，迁移线待 PM 汇总即整体闭环

---

*数据工程会话 · DS-DE-204 · 2026-11-26 · 只读评估+候选件+对账，未执行任何难逆/外向动作*
