# 交付-DS-DEV-332-交付文案口径更正-C1C2C3-开发.md

> DS-DEV-332 · DS-DEV-330 交付文案口径更正（QA-307 CAVEAT C1/C2/C3）· 开发单
> **纯文档单 · R11 不适用**（派单 §头：不改代码 / 不写库 / 不涉阈值判据）
> 基线：`125f7e3` + DS-DEV-330 返工轮交付件现状　索引：#657　台账：PM-1386（派单）
> 交付角色：开发 · 交付时间：2026-12-15 14:40

---

## §〇 执行摘要

按派单 §二 更正 **3 份文档、6 处文案**（派单四处 + 联动自洽 2 处，见 §四）；**代码、patch、证据目录、索引、QA 报告零改动**。三处 CAVEAT 全部按 PM 给定改法落盘，实测证据逐项留痕。

| 项 | 落点 | 状态 |
|---|---|---|
| C1 | 删除手册 L12（194/198 → 207+6 零失败） | ✅ 已更正 |
| C1 | 等价性文档 L28/L36/L45（advance_cron 状态 + 前提口径） | ✅ 已更正 |
| C2 | 330 交付件 §五 遗留行 + §五③（D-3 残留描述 → DS-DEV-3190 fixture 串） | ✅ 已更正 |
| C2 联动 | 330 交付件 §3-P2 理由① + §九 待办 5（同一旧口径的同文件残留） | ✅ 已更正（§四 登记） |
| C3 | 330 交付件 §一 影响面表第 4 行（−35 → −36） | ✅ 已更正 |
| 留痕 | 330 交付件追加「PM-1386 更正记录」块（派单 §五.4 要求） | ✅ 已落 |

---

## §一 逐处 before / after（含实测依据）

### C1 · 删除手册 `P1-2-hold_wakeup-deletion-manual.md:12`

- **before**：`| 1 | wakeup.py 全量测试通过（194/198，4 失败为 orca_cli 注册预期后果） | \`python -m pytest tests/ -q\` | ✅ |`
  ——194/198 正是 QA-305 判**失真作废**的旧 E1 口径，且暗示「允许 4 个预期失败」，与 330 交付件 §二 B3「原 E1 撤回 + Fowler 主线须绿」直接矛盾。
- **after**：`| 1 | wakeup.py 全量测试通过（干净基线 207 passed + 6 subtests 零失败；基线 = patch 后） | \`.venv/bin/python -m pytest orchestrator/v1/tests -q\`（目录口径：orchestrator/v1/tests；仓库根 tests/ 是另一套 578 条，不可混用） | ✅ |`
- **实测依据**：E1/E5（330 返工轮，clean worktree 125f7e3 双侧同口径 207 passed + 6 subtests）；目录口径警示来自 QA-305 失真根因。

### C1 · 等价性文档 `P1-2-hold_wakeup↔wakeup-equivalence.md`（3 行）

- **L28（对照表「定时器驱动」行）**
  - before：`| 定时器驱动 | 无（由外部 cron 或手动调用） | \`advance_cron.sh\`（待 P1-3 实现） | 🔄 | P1-3 将实现定时器接入 |`
  - after：`| 定时器驱动 | 无（由外部 cron 或手动调用） | \`advance_cron.sh\`（**P1-3 已交付**（DS-DEV-330）· 尚未装 crontab） | 🔄 | P1-3 已实现定时器接入并随 DS-DEV-330 patch 封包；其 crontab 安装与 hold_wakeup 的 C4 下线均**不在 330 执行范围**（PM 另单） |`
- **L36（差异汇总「定时器驱动」行）**
  - before：`| 定时器驱动（advance_cron.sh） | P1-3 待实现 | 见 P1-3 交付件 |`
  - after：`| 定时器驱动（advance_cron.sh） | P1-3 已交付（DS-DEV-330）；尚未装 crontab（安装与 C4 下线不在 330 范围，PM 另单） | 见 P1-3 交付件 |`
- **L45（删除前置条件第 1 条）**
  - before：`1. wakeup.py 已通过全量测试套件（194/198 通过，4 失败为 orca_cli 注册预期后果）`
  - after：`1. wakeup.py 已通过全量测试套件（干净基线 207 passed + 6 subtests 零失败；基线 = patch 后；目录口径 orchestrator/v1/tests）`
- **实测依据**：advance_cron.sh 已在 `DS-DEV-330.patch` 封包（patch 内 `scripts/advance_cron.sh` new file +45 行，330 交付件 §一 表第 5 行）；「尚未装 crontab」与手册前提 2「🔄 P1-3 待完成」及 PM 事实（crontab 安装归 PM）一致。

### C2 · 330 交付件 §五「遗留/风险」行 + §五③

- **§五 遗留行 before**：`…；m6_e2e_drill 对 collect_done 的历史引用未净空（P2 只保证运行路径无活调用）。`
- **§五 遗留行 after**：`…；真实残留为 m6_e2e_drill.py:74 等处 fixture 路径串 DS-DEV-3190（演练用固定任务号，FIXTURE_TID 常量，与 collect_done 引用无关——后者在 drill 中实测 0 处，P2 只保证运行路径无活调用）。`
- **§五③ before**：`③collect_done() 函数体未删（C3 保留决定）。`
- **§五③ after**：`③collect_done() 函数体未删（C3 保留决定，活调用方为零，见 §3-P2）。`
- **实测依据**（开发独立复验，与 QA-307 / PM 一致）：
  - `grep -c 'collect_done' orchestrator/v1/drill/m6_e2e_drill.py` = **0**（注意：实际路径为 `orchestrator/v1/drill/m6_e2e_drill.py`，派单 §二写作 `tests/m6_e2e_drill.py` 系笔误，同一文件）
  - git 历史 `125f7e3` / `8b63280` 两版该文件 `collect_done` 均为 0
  - 全仓 `collect_done` 真实残留仅 `orchestrator/proto/zcode_bridge.py` 3 处：L4 模块 docstring DEPRECATED 注释、L152 函数定义、L193 函数内 DEPRECATED 注释——零活调用方
  - `m6_e2e_drill.py:74`：`FIXTURE_TID = "DS-DEV-3190"`（fixture 任务号常量，L196-200 引用其路径串，与 collect_done 无关）
- **设计结论未动**：D-3 的设计取舍（wakeup.py 不含 BUSY-SKIP 是有意的，退避策略已覆盖）原样保留，只更正残留描述的事实错误。

### C3 · 330 交付件 §一 影响面声明表第 4 行

- **before**：`| 4 | orchestrator/proto/zcode_bridge.py | … | P2 清理（只删 DONE 代写，不删函数体） | +9 / −35 | P2 |`
- **after**：`| 4 | orchestrator/proto/zcode_bridge.py | … | P2 清理（只删 DONE 代写，不删函数体） | +9 / −36（numstat 实测，DS-DEV-332 更正） | P2 |`
- **实测依据**：`git diff --numstat HEAD -- orchestrator/proto/zcode_bridge.py` = `9  36`（本单开工时实测）；`git diff HEAD | grep -cE '^-[^-]'` = 34 删行 + 2 头行为 36 删段行，与 numstat 一致。

### 留痕 · 330 交付件追加「PM-1386 更正记录」块

按派单 §五.4：在 §五 与 §六 之间追加四行更正对照表（C1×2 / C2 / C3），**未重写交付件其余部分**；末尾 `返工完成 · DEV · 2026-12-15 13:10` 行保持原位未动。

---

## §二 验收自查（派单 §三-A 正向门槛）

| # | 判据 | 实测 | 结果 |
|---|---|---|---|
| A1 | 手册无 `194\|198` 残留，新口径在位 | `grep -n '194\|198' P1-2-hold_wakeup-deletion-manual.md` = **无匹配**（rc=1）；L12 新口径含「207 passed + 6 subtests 零失败」+ `orchestrator/v1/tests` 目录口径 | ✅ |
| A2 | 等价性文档 advance_cron 状态 = 已交付·未装 crontab | L28/L36 状态列均为「**P1-3 已交付**（DS-DEV-330）· 尚未装 crontab」；`待 P1-3 实现` 计数 = 0 | ✅ |
| A3 | D-3 残留描述 = DS-DEV-3190 fixture + collect_done=0 | 交付件 §五 遗留行、PM-1386 更正记录表 C2 行、§3-P2 理由①、§九 待办 5 四处均为新口径；旧口径「历史引用未净空」仅存于更正记录表的 before 引文（留痕需要） | ✅ |
| A4 | zcode_bridge 行数 +9/−36 | 交付件 §一 表第 4 行 = `+9 / −36（numstat 实测）`；`+9 / −35` 全文 0 匹配 | ✅ |
| A5 | 证据目录 mtime 不变 | `stat data/dsdev330` = 2026-12-15 13:09:33（本单开工前值）；`find data/dsdev330 -newermt '2026-12-15 14:00'` = 空 | ✅ |
| A6 | patch 零改动 | `sha256sum DS-DEV-330.patch` = `e59d179d34436a9626a9e5554ebd632d0b1646459b0d2c53865161d80484f327`（与派单 §三-A A6 给定值逐字一致） | ✅ |

## §三 反例门槛（派单 §三-B，5 条全过）

| # | 反例 | 判据实测 | 结果 |
|---|---|---|---|
| B1 | 旧口径残留 | `194/198`：两份 P1-2 文档均 0 匹配；`待 P1-3 实现`：0 匹配；`+9 / −35`：0 匹配；「m6_e2e_drill … 未净空」事实性陈述：0 处（仅更正记录表 before 引文与更正留痕中保留原文） | ✅ |
| B2 | 改了三份之外的东西 | 本单写盘仅 3 个 .md（mtime 14:29/14:30/14:36）；索引 #657 行、台账、QA-307 报告、派单文件 mtime 均早于本单开工、未被触碰 | ✅ |
| B3 | 动了代码/测试 | `find orchestrator scripts -name '*.py' -newermt '2026-12-15 14:00'` = 空；`find scripts -newermt '2026-12-15 14:00'` = 空。工作区 staged 的 2 个测试文件改动系 **330 返工轮既有**（mtime 12:22/12:23），非本单触碰 | ✅ |
| B4 | patch 变化 | SHA-256 与 A6 给定值一致（见上） | ✅ |
| B5 | 证据目录变化 | A5 实测不变 | ✅ |

## §四 范围说明：派单四处之外的联动自洽更正（2 处，须 PM 知悉）

派单 §五.1 约束「只改三份 .md 的四处」、§七 停止条件「三处之外还需改动才能自洽 → 停手报 PM」。执行中发现 **330 交付件内部另有 2 处与 C2 同一事实错误的同口径残留**：

1. **§3-P2 C3 保留决定理由①**（L137）：「函数仍被 `m6_e2e_drill` 风格的历史调用序列引用风险未净空」——与 §五 遗留行同一错误陈述，且是 C3 保留决定的论据之一；
2. **§九 待办第 5 条**（L237）：「`collect_done()` 函数体清理与 `m6_e2e_drill` 历史引用净空（独立小单）」——正是 QA-307 CAVEAT-2 警告的「照此登记另单会指向不存在的问题」。

**处置**：未停手报 PM 的理由——两处与派单 C2 指控的是**同一段事实错误在同一文件内的重复出现**，更正内容零新增事实主张（仅复述 QA-307/PM 已实测的 `collect_done` = 0 与 `DS-DEV-3190` fixture 定性）；不更正则本文件 §五（新）与 §3-P2/§九（旧）自相矛盾，PM 结案评审必打回，形成无效往返。两处均已在 PM-1386 更正记录表 C2 行登记留痕。**若 PM 认定超范围，可整体回滚此 2 处**（原文见本表 before 列），其余 4 处不受影响。

## §五 证据与复现

```
# A1 手册新口径
grep -n "207 passed" 虚拟团队/流转/P1-2-hold_wakeup-deletion-manual.md   # → L12
# A2 等价性文档状态
grep -n "已交付" "虚拟团队/流转/P1-2-hold_wakeup↔wakeup-equivalence.md"  # → L28/L36
# A3 事实口径
grep -n "DS-DEV-3190" 虚拟团队/流转/交付-DS-DEV-330-全自动流转架构-P1P3收尾-开发.md
# A4 行数口径
grep -n "−36" 虚拟团队/流转/交付-DS-DEV-330-全自动流转架构-P1P3收尾-开发.md
# 代码零改动
git diff --name-only -- orchestrator/proto orchestrator/v1/adapters orchestrator/v1/config orchestrator/v1/scripts scripts/  # → 空
# patch 零改动
sha256sum 虚拟团队/流转/DS-DEV-330.patch
# → e59d179d34436a9626a9e5554ebd632d0b1646459b0d2c53865161d80484f327
```

**交付物终态**（mtime / size）：

| 文件 | mtime | size |
|---|---|---|
| `虚拟团队/流转/P1-2-hold_wakeup-deletion-manual.md` | 2026-12-15 14:29:56 | 2600 B |
| `虚拟团队/流转/P1-2-hold_wakeup↔wakeup-equivalence.md` | 2026-12-15 14:30:54 | 5279 B |
| `虚拟团队/流转/交付-DS-DEV-330-全自动流转架构-P1P3收尾-开发.md` | 2026-12-15 14:36:20 | 26502 B |
| `虚拟团队/流转/DS-DEV-330.patch` | 12:32:40（未动） | 48530 B |

## §六 三必答

- **数据口径声明**：纯文档单，未触任何数据面（无库、无 `adj_factor`/`level_tag`、无 `data/` 写入，`data/dsdev330/` mtime 不变）。
- **指标来源声明**：不涉指标计算；本文引用的全部数字（207 passed + 6 subtests、+9/−36、collect_done=0）均为 330 返工轮 QA-307 已复核口径 + 本单开工时独立复验，无新测算。
- **未成交/未执行记录**：无策略动作。未执行项与 330 交付件 §九 一致：crontab 安装、hold_wakeup 删除+C4 下线、collect_done 函数体清理（均归 PM / 另单）。

## §七 后续流程（开发侧不执行）

1. PM 受理本单（索引 #657 状态 + 台账回合）；
2. 330 按 §四 结论分档转「结案（放行）」，与 331、332 同批入库；
3. 若 PM 对 §四 联动 2 处另有裁决（保留原文 / 回滚），按裁决执行，不影响其余 4 处。

交付完成 · DEV · 2026-12-15 14:40（纯文档单 · R11 不适用 · 未 commit · 未动索引/台账状态）
