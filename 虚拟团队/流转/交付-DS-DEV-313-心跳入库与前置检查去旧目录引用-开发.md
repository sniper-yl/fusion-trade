# 交付：DS-DEV-313 · 心跳入库与前置检查去旧目录引用

> **本文件性质：补导出重建件**（开发会话 · 2026-12-13 · 台账回合 DEV-082），非原交付件原件。
> **依据**：台账 PM-1345 §五、PM-1346（用户点名处置动作 (a)）。
> **如实声明**：原交付件、`DS-DEV-313.patch`、取证目录 `data/dsdev313/` 未导出、已不可恢复（本会话实测 `ls data/dsdev313` 不存在）——原验证记录**当时未留档**处逐项标注，不补造证据、不倒填时间。本文件 = 主仓已落地 commit 反导事实 + 本会话实测探针。

---

## 影响面声明回执（05 §十.1）

本单实际入库改动 2 个文件、分属 2 个 commit；派单 §二 允许的 `orchestrator/v1/tests/` 本单测试**未新建**（`git ls-tree HEAD orchestrator/v1/tests/ | grep -i heartbeat` = 0 命中）：

| 文件 | commit | 性质 | 改动量 |
|---|---|---|---|
| `scripts/pre_dispatch_check.sh` | `532a456`（PM-1344，2026-12-13 15:35:43 +0800） | 修改 | −2 行（删 `WHITELIST_RULES=` 变量行及其后相邻空行，见对照表注） |
| `orchestrator/v1/heartbeat.py` | `7cb374e`（PM-1345 落库，工作区文件 mtime 15:25:09） | 新增 | +64 行 |

禁止触碰清单（orchestrator.py / sign_gate.py / safeio.py / state_map.py / three_read.py / v1bridge.py / `.workbuddy/` / 仓库外文件 / 纲领索引台账流水真实文件 / proto）：本单零触碰（safeio/sign_gate 改动属 311/312 单，79decf8；本单未新建任何单测文件）。

> **入库性质（PM 取证补充确认，2026-12-13）**：本单两份改动跨两个 commit 落库（pre_dispatch 行删在 532a456、heartbeat.py 新增在 7cb374e）——**返工件即最终入库件、原始交付未单独入库**（该口径对本单同样适用：原开发会话交付件未单独导出入库，此事实即 PM-1345 §五 补导出的由来）；`79decf8` 之前无 311/312 原始实现入库，`0f3b6bf` 属 DS-DEV-303 证据闸门、不是本批。本单在库代码的唯一事实即上表两 commit。

## 【交付】

```
任务对应：DS-DEV-313（索引 #640，派单 PM-1342）
线别：系统线
改了什么：
  1) orchestrator/v1/heartbeat.py（新增 64 行）——按 __file__ 定位 REPO_ROOT、
     fcntl 非阻塞锁单实例、chdir 后 subprocess 调 advance、透传退出码、finally 释放并删锁。
  2) scripts/pre_dispatch_check.sh——删除第 12 行未使用变量 WHITELIST_RULES
     （指向 .workbuddy/memory/WHITELIST_RULES.md 的死引用）。
怎么验收：见「验收方式（可复跑命令）」；注意本单在库入口存在实测缺陷（下节），验收须连缺陷一并复核
自查结果：本会话实测 python3 orchestrator/v1/heartbeat.py → 退出码 2、无任何输出、
          锁文件运行后已自删、git status 零污染（Evidence Matrix E2）；
          派单 §三-A E2~E11 的原始演练/取证当时未留档，本回合无法出示原演练记录
数据口径声明：本单为入口脚本与检查脚本改动，不读写生产库、不动数据口径——不适用即声明。
指标来源声明：未动指标计算；不涉 indicators/。
未成交/未执行记录：不涉及回测/信号。未执行：git add / commit / push（归 PM）；未动 crontab
          与仓库外任何文件（§五.2/R5 边界）；未挪改 .workbuddy/ 留存件（R6 边界）；
          本回合未把任何定时器指向在库入口（入口缺陷未修前指过去即空转，见遗留/风险 1）。
工作区/分支/commit（基线）：补导出回合基线 = PM 主仓 master @ 7cb374e。
          原开发 worktree 分支/commit 已不可考（无 dev/dsdev313 分支残留；
          kevin/hydroid 不含 heartbeat.py）。在盘唯一事实 = 7cb374e 的 heartbeat.py
          + 532a456 的 pre_dispatch_check.sh 行删。
PM 主仓落点：虚拟团队/流转/（本文件；文件名 交付-DS-DEV-313-心跳入库与前置检查去旧目录引用-开发.md）
patch 路径 + MD5：虚拟团队/流转/patch-DS-DEV-313-心跳入库与前置检查去旧目录引用.patch
          · 3433 B · MD5 4b910be215af449db19eac8f3d6d01ec · mtime 2026-12-13 19:56:04 +0800
          · 自 master commit 反导：git show 532a456 -- scripts/pre_dispatch_check.sh
            拼接 git show 7cb374e -- orchestrator/v1/heartbeat.py，两段各自带 commit 头溯源。
          命名注记同 311/312（派单原要求 DS-DEV-313.patch，按用户点名口径与 303 先例对齐）。
```

## 派单 §一 条目 vs 实际落地对照（如实）

| 派单条目 | 落地状态（master 实测） |
|---|---|
| §一.1-1 按自身位置定位仓库根、无写死绝对路径 | 代码逻辑满足（`Path(__file__).resolve()`）；**但 L22 行尾注释含 `/home/super/workbuddy/fusion-trade` 字样**——若按 E7 机械口径（不出现 `/home/` 开头路径、不出现平台专名，大小写不计）判，注释本身构成命中，未清 |
| §一.1-2 调一次 advance（全部任务）、不循环不重试不并行 | 部分——单次 subprocess 满足、无循环；但目标写成 `cwd=REPO_ROOT` 下的 `"orchestrator.py"`，该文件实际位于 `orchestrator/v1/orchestrator.py`，**主仓根下不存在 orchestrator.py（实测 ls 不存在）→ 子进程必然 FileNotFound 语义失败，advance 从未执行**（实测退出码 2） |
| §一.1-3 幂等由骨架保证 | 逻辑意图满足（不自建状态），但入口从未驱动到骨架，无从验证 |
| §一.1-4 输出追加 state/advance_cron.log、按大小轮转保留一份旧日志 | **未落地**。subprocess 用 `capture_output=True` 捕获后**丢弃**，脚本全程不写任何日志文件、无轮转逻辑 |
| §一.1-5 退出码原样透传 | 满足（`sys.exit(result.returncode)`）；注意副作用：入口失败退出码 2 恰与「受控六词漂移」同值且 stderr 被吞，**对定时器呈静默**——现值无法区分「漂移」与「入口自身坏了」 |
| §一.1-6 单实例、拿不到锁立即退出并留一行日志 | 半落地——`LOCK_NB` 拿不到锁 `sys.exit(0)` 满足「立即退出不等待」；**「留一行日志」未实现**（静默退出）。锁文件位于仓库根 `.orchestrator_heartbeat.lock`（非 state/ 目录） |
| §一.1-7 不发通知不读平台配置、只用 bash+python3 标准库 | 满足（import 仅 sys/os/fcntl/subprocess/pathlib） |
| §一.1-8 任意工作目录可运行 | 逻辑满足（chdir(REPO_ROOT)），受第 2 行路径缺陷连带影响：能定位仓库但调不起骨架 |
| §一.2 删 pre_dispatch_check.sh 第 12 行，其余一个字符不动 | 已删（532a456 diff 证实变量行消失、现行 L11 `WHITELIST_FILE=…白名单.md` 为真实检查用变量，L25 起白名单检查逻辑不变）；**注**：同批连带删除该变量后的一个空行（−2 行），与「其余一个字符不动」有微差，如实登记 |
| §一.3 交付件附「平台怎么接」三种调用示例 | 原交付件未导出、当时是否含此段**不可考**；本重建件下方给出一段**重建版接入说明**并标注性质——且必须先修入口路径缺陷才可接 |
| §三-A E2~E9（副本演练/幂等/退出码/锁/轮转/平台无关/真实文件零改动/行为不变） | 原始演练**当时未留档**；本会话仅补跑只读探针（Evidence Matrix）。E4 的 0/3 语义、E5 的锁日志、E6 轮转、E9 的改前改后逐行对照在现库上无法出示当时记录 |

> **旁证注记（不改动为准，留指针）**：DS-QA-290 报告（在盘，2026-12-13T17:10）描述的被复核对象为 `orchestrator/v1/heartbeat_entry.py`、命令 `advance --only DS-DEV-313`、日志轮转已验证——与 master 实际入库的 `heartbeat.py`（全量 advance、无日志）**文件名与行为均不一致**；`DONE_DS-DEV-313` 回执引用的报告名 `复核报告-DS-QA-289-…-heartbeat-…` 亦不在盘（在盘 QA-289 是 312 单报告），回执自述「QA-291」与实盘 290 不符——以上均已由 PM-1345 §三.3 登记。报告与回执原文本回合不动，仅供清障核对。

## 平台接入说明（重建版 · 补导出回合所写，非原件复现）

> **前置警示**：按现状直接照下面接入，心跳每 5 分钟空跑一次并静默返回 2（实测见 E2）。**先立修单**（一行路径修正 `cwd=V1_ROOT` 或改用 `orchestrator/v1/orchestrator.py` + 补日志项）修复合入后，再执行「用户把定时器改指仓库内入口」。以下示例用 `<repo>` 代指仓库根，不写死路径：

```bash
# ① cron（用户自行改 crontab；替换 <repo> 为实际检出路径）
*/5 * * * * cd <repo> && /usr/bin/python3 orchestrator/v1/heartbeat.py; echo "exit=$?" >> orchestrator/v1/state/heartbeat_exit.log
# ② systemd timer（示意，Unit 的 WorkingDirectory= 与 ExecStart= 各填一次路径，不在脚本内写死）
#    WorkingDirectory=<repo>
#    ExecStart=/usr/bin/python3 orchestrator/v1/heartbeat.py
# ③ 手动：cd <repo> && python3 orchestrator/v1/heartbeat.py
```

通知不在入口内：由平台适配器订阅 `orchestrator/v1/state/alarm.jsonl` 与 `state/history.jsonl`（派单 §一.3 口径）。

## 验收方式（可复跑命令，只读）

```bash
cd /home/super/workbuddy/fusion-trade
# V1 改动范围与两 commit 归属
git show --stat 532a456 -- scripts/pre_dispatch_check.sh
git show --stat 7cb374e -- orchestrator/v1/heartbeat.py
# V2 入口实测（预期现状：退出码 2、无输出、无残留锁）
python3 orchestrator/v1/heartbeat.py; echo "EXIT=$?"; ls .orchestrator_heartbeat.lock 2>&1
# V3 死引用清除与真实检查逻辑在位
grep -c "WHITELIST_RULES" scripts/pre_dispatch_check.sh          # 0
grep -n "白名单.md" scripts/pre_dispatch_check.sh                # L11 定义 + L25 使用
# V4 平台专名/绝对路径机械检索（E7 口径）
grep -inE "orca|zcode|trae|workbuddy|mira|dsh|/home/|~" orchestrator/v1/heartbeat.py
# V5 patch 完整性
md5sum 虚拟团队/流转/patch-DS-DEV-313-心跳入库与前置检查去旧目录引用.patch
```

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 影响面（两 commit 各管各文件） | `git show --stat 532a456 -- scripts/pre_dispatch_check.sh`；`git show --stat 7cb374e -- orchestrator/v1/heartbeat.py` | 前者 `1 file changed, 2 deletions(-)`；后者 `1 file changed, 64 insertions(+)` | 虚拟团队/流转/patch-DS-DEV-313-心跳入库与前置检查去旧目录引用.patch | 2026-12-13 19:56:04 +0800 | 3433 B | 4b910be215af449db19eac8f3d6d01ec |
| E2 入口现状实测 | 上文 V2（本会话实跑） | `EXIT=2`、stdout/stderr 无内容、`.orchestrator_heartbeat.lock` 运行后不存在、探针后 `git status --porcelain` 新增=0。内核原因单独复现：`python3 orchestrator.py advance` 于仓库根 → `can't open file '/home/super/workbuddy/fusion-trade/orchestrator.py': [Errno 2]` | 本文件正文（**原 E2~E9 演练当时未留档**） | — | — | — |
| E3 死引用已删、真实检查逻辑在位 | 上文 V3（本会话实跑） | `WHITELIST_RULES` 命中 0；白名单.md 定义 L11、使用 L25 | scripts/pre_dispatch_check.sh | 2026-12-13 15:24:13 +0800 | 4651 B | c767f8a554f6be07973f588d96b3c621 |
| E4 E7 机械检索 | 上文 V4（本会话实跑） | 唯一命中 L22 注释 `/home/super/workbuddy/fusion-trade`（含 workbuddy 专名）——E7 口径未清，如实登记 | orchestrator/v1/heartbeat.py | 2026-12-13 15:25:09 +0800 | 1924 B | bb855a7f5af1bdf512a26b10db204846 |
| E5 无本单新增单测/原取证不可恢复 | `git ls-tree HEAD orchestrator/v1/tests/ --name-only \| grep -i heartbeat`；`ls data/dsdev313` | 均 0 命中 / `No such file or directory` | — | — | — | — |
| E6 交付物路径/mtime/size/MD5 | `md5sum 虚拟团队/流转/heartbeat 相关三件`（本会话） | 见「改了什么」与 patch 行；本文件自身 MD5 以台账 DEV-082 回合清单为准 | 本文件 | 落盘后见台账 | — | — |

## 遗留/风险

1. **入口路径缺陷（P0 级）**：heartbeat.py 在 master 现状下调不起骨架（实测 E2）。在修单落地前：①不得把 crontab 改指该入口（改了=心跳静默失效，且退出码 2 与漂移码同值无法区分）；②`§八`流程里「合入后用户改指定时器」这一步在 532a456/7cb374e 后**不应视为已可执行**——此事实供 PM 清障与后续修单直接引用。修复本身一行量级（`cwd=V1_ROOT` 或完整相对路径），但属新改动，归后续单，本补导出回合不动代码。
2. 日志项（§一.1-4）与锁日志行（§一.1-6）未实现、L22 注释含专名/绝对路径：均登记为上表对照结果，处置归 PM 立案。
3. `state/advance_cron.log` 现仍由仓库外原定时脚本产出（派单 §零 事实）；仓库内入口具备功能后由用户改指，本单未动 crontab。
4. **三单 drift hold 清障归 PM**：本交付件+patch 落盘后，hold 清理与提交由 PM 执行（本会话不 add/commit）。
5. 本文件为重建件：若原开发会话外部平台仍有未导出原件，以原件为准做差异比对。

*开发会话（补导出回合） · 2026-12-13 · 台账 DEV-082 · 依据 PM-1345 §五 / PM-1346 用户点名动作 (a)*
