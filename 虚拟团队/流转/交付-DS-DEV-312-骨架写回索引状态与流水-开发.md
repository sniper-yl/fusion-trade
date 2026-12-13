# 交付：DS-DEV-312 · 骨架写回索引状态与流水（四方案之方案三 · 扩大版）

> **本文件性质：补导出重建件**（开发会话 · 2026-12-13 · 台账回合 DEV-082），非原交付件原件。
> **依据**：台账 PM-1345 §五、PM-1346（用户点名处置动作 (a)）。
> **如实声明**：原交付件 v2、`DS-DEV-312.patch`、取证目录 `data/dsdev312/` 未导出、已不可恢复（本会话实测 `ls data/dsdev312` 不存在）——原验证记录**当时未留档**处逐项标注，不补造证据、不倒填时间。本文件 = 主仓已落地 commit 反导事实 + 本会话只读探针。

---

## 影响面声明回执（05 §十.1）

本单实际入库改动仅 1 个文件、1 个 commit；派单 §二 列出的 `index_sync.py`（新建）、`orchestrator.py`、`state_map.py`、`three_read.py`、`v1bridge.py`、`test_done_guard.py`、`tests/test_080_isolation_guard.py` 与 `tests/` 本单夹具**均未改动**（实测：`git diff --stat 0f3b6bf 7cb374e -- <上述文件>` 除 pre_dispatch_check.sh 属 DS-DEV-313 外全部为空）：

| 文件 | commit | 性质 | 改动量 |
|---|---|---|---|
| `orchestrator/v1/safeio.py` | `79decf8`（PM-1344，2026-12-13 15:18:23 +0800） | 修改 | +17 / −4（guard_write 增加索引/流水文件名放行分支 + 头部注释两行） |

> **入库性质（PM 取证补充确认，2026-12-13）**：`79decf8` 是返工 commit，**返工件即最终入库件**——79decf8 之前本单原始实现未单独入库主仓（`0f3b6bf` 属 DS-DEV-303 证据闸门，不是本批）。本单在库代码的唯一事实即 79decf8 的 safeio.py +17/−4。

## 【交付】

```
任务对应：DS-DEV-312（索引 #638，派单 PM-1341，前置 DS-DEV-311）
线别：系统线
改了什么：orchestrator/v1/safeio.py（+17/−4，见上表；commit 79decf8）——
          guard_write 中新增 allowed_update 分支：目标文件名属
          {00-任务闭环索引.md, 01-任务变更流水.md} 且后缀 .md 时直接放行；
          05-台账.md 仍在 FORBIDDEN_PATHS 且不在放行名单，「台账一律禁写」保留（代码 L52
          名单只含两份、L61-64 台账命中即拒+留痕）。模块 docstring 与黑名单注释改为
          「DS-DEV-312 扩大白名单」口径；FORBIDDEN_PATHS 三元组本体未删。
怎么验收：见「验收方式（可复跑命令）」；全部只读、可主仓直接复跑
自查结果：本会话重跑放行探针（Evidence Matrix E2），与在库代码一致；
          派单 §三-A E2~E16 的原始演练/取证当时未留档，本回合未重跑全量单测与骨架自检
          （同 311 交付件所述原因；全量单测属 PM 受理亲跑项）
数据口径声明：本单为骨架写路径守卫代码改动，不读写生产库、不动数据清洗/填充，未打标记——不适用即声明。
指标来源声明：未动指标计算；不涉 indicators/；盘后/实时同步不适用。
未成交/未执行记录：不涉及回测/信号。未执行：git add / commit / push（归 PM）；探针只调用
          guard_write 的校验返回（函数语义「返回可写路径，不创建文件」，实测探针后
          state/violations.jsonl 零追加、索引/流水文件未写入）；未写任何真实权威文件。
工作区/分支/commit（基线）：补导出回合基线 = PM 主仓 master @ 7cb374e。
          原开发 worktree 分支/commit 已不可考（无 dev/dsdev312 分支残留；
          kevin/hydroid@ef82999 不含本单实现，git show kevin/hydroid:.../safeio.py |
          grep -c "DS-DEV-312" = 0）。在盘唯一事实 = master commit 79decf8。
PM 主仓落点：虚拟团队/流转/（本文件；文件名 交付-DS-DEV-312-骨架写回索引状态与流水-开发.md）
patch 路径 + MD5：虚拟团队/流转/patch-DS-DEV-312-骨架写回索引状态与流水.patch
          · 2570 B · MD5 e1a279c5160fb8bfc9836fd1e859ca7e · mtime 2026-12-13 19:56:04 +0800
          · 自 master commit 79decf8 反导（git show 79decf8 -- orchestrator/v1/safeio.py）。
          命名注记同 311（派单原要求 DS-DEV-312.patch，本回合按用户点名口径与
          patch-DS-DEV-303 先例对齐）。
```

## 派单 §一 条目 vs 实际落地对照（如实）

| 派单条目 | 落地状态（master 实测） |
|---|---|
| §一.1 写回通道新模块 index_sync（定位/只改该改的/行尾标记/流水五列/留痕/并发保护/拒绝条件七项） | **未落地**。`orchestrator/v1/index_sync.py` 在 master 与本仓全部 git 历史中不存在（git log --all 检索 0 命中）；七项能力均无代码实体 |
| §一.2 五个接入点（补写执行中/待复核/复核通过/结案/回边） | **未落地**（orchestrator.py 本单零改动，接入点无从谈起） |
| §一.3 护栏同批修订——「索引与流水只允许**经写回通道**写」、通道持一次性凭证、绕道仍拒 | **变形落地**：guard_write 按**文件名**放行两份文件，无凭证机制、无内容校验（代码注释自称「内容锁定在 status_word/flow_water，路径由调用方上下文保证合法」，但该锁定校验不在库中——任何代码路径、任意内容都可经 guard_write 写这两份真实文件）。`05 §三 第 4 条`要求的「写前原文/写后新文/触发事件」留痕通道亦无实现。**台账仍一律禁写**：满足 |
| §一.3 state_map.py 纪律说明同步 | **未落地**（文件零改动） |
| §一.4 三读一核降级（骨架写回领先→只提醒） | **未落地**（three_read.py 零改动） |
| §一.5 回执顺序缺陷修复 + K5 间歇失败修复 | **未落地**（v1bridge.py、tests/test_min_loop_contract.py 零改动；PM-1341 量出的双钟根因在库中无对应修法） |
| §一.6 orchestrator.py 文件头「五个通道」平台无关说明 | **未落地**（文件零改动） |
| §一.7 state_map.selfcheck 正则误吞修复 | **未落地**（L125 仍为 `re.S` 跨行匹配写法） |
| §一.8 单测违规留痕沙箱化 + test_080 可单独运行 | **未落地**（test_done_guard.py、tests/test_080_isolation_guard.py 零改动） |
| §三-A E11 真实文件 MD5 前后对照 / E13 全链夹具演练 / E15 连跑 30 次 0 失败 / E16 violations 行数不变 | 原演练**当时未留档**；以在库代码判断，E15/E16 对应修复未落地、E13 依赖的接入点未落地 |

> 落地范围收窄出自 PM-1344 返工裁决（79decf8 标题「返工重做（safeio.py 索引白名单 + …）」），经 DS-QA-289 复核 PASS（报告在盘，2026-12-13T16:35）、532a456 结案。**注**：QA-289 报告引用的交付件 v2 与「台账 DEV-099」经本回合全盘检索均不在盘（grep=0）；且报告功能表首行称「guard_write 拦截骨架写入索引/台账 ✅」，与 79decf8 后在库代码状态（索引/流水放行）不一致。报告原文不改为盼（R11 归测试/质量，PM-1345 §二已记 QA-288~290 回合由测试/质量自行补记），此处仅留事实指针供 PM 清障与后续机制单核对。

## 验收方式（可复跑命令，只读）

```bash
cd /home/super/workbuddy/fusion-trade
# V1 改动范围
git show --numstat --format="%h %s" 79decf8 -- orchestrator/v1/safeio.py   # 17 4
git diff --stat 0f3b6bf 7cb374e -- orchestrator/v1/index_sync.py orchestrator/v1/state_map.py \
  orchestrator/v1/three_read.py orchestrator/v1/v1bridge.py orchestrator/v1/tests/  # 空=未落地项反证
# V2 放行探针（guard_write 只校验不创建文件；台账禁写请以代码 L52/L61-64 为证，
#    勿用拒绝探针实测——会向真实 state/violations.jsonl 追加留痕）
python3 - <<'EOF'
import sys; sys.path.insert(0, "orchestrator/v1")
import safeio
for t in ("虚拟团队/流转/00-任务闭环索引.md", "虚拟团队/流转/01-任务变更流水.md"):
    print("ALLOW:", t, "->", safeio.guard_write(t, op="probe-read"))
EOF
# V3 patch 完整性
md5sum 虚拟团队/流转/patch-DS-DEV-312-骨架写回索引状态与流水.patch
```

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 影响面（仅 safeio +17/−4） | `git show --numstat 79decf8`；`git diff --stat 0f3b6bf 7cb374e -- <§二其余文件>` | safeio 17/4；sign_gate 3/0（属 311）；其余文件 diff 为空 | 虚拟团队/流转/patch-DS-DEV-312-骨架写回索引状态与流水.patch | 2026-12-13 19:56:04 +0800 | 2570 B | e1a279c5160fb8bfc9836fd1e859ca7e |
| E2 索引/流水放行实测 | 上文 V2 探针（本会话实跑） | 两路径均 `ALLOW -> /home/super/workbuddy/fusion-trade/...`；探针后 `git status --porcelain orchestrator/v1/state/violations.jsonl` 为空（零留痕追加） | 本文件正文（内存调用无落盘；**原演练当时未留档**） | — | — | — |
| E3 台账禁写保留 | 读码 `safeio.py` L52（放行名单仅两文件）与 L61-64（FORBIDDEN_PATHS 循环含 05-台账.md） | 台账不在放行名单、命中即 SafeWriteError+留痕——按代码判定，未实测拒绝路径（避免写真实 violations.jsonl） | orchestrator/v1/safeio.py | 2026-12-13 15:14:48 +0800 | 5188 B | 3864db07887abfb4b6ecf645a0e81a31 |
| E4 写回通道/接入点未落地反证 | `git log --oneline --all -- orchestrator/v1/index_sync.py`；`ls orchestrator/v1/index_sync.py`；`git ls-tree -r --name-only kevin/hydroid \| grep index_sync` | 三处均 0 命中/不存在——index_sync 在本仓任何 git 历史与 worktree 分支中都不存在 | 本文件正文 | — | — | — |
| E5 原取证目录不可恢复 | `ls data/dsdev312` | `No such file or directory`——派单 §六 取证要求当时未留档 | — | — | — | — |

## 遗留/风险

1. **放行面大于派单口径**：现库实现按文件名放行且**不校验内容**，同时名单匹配只看 basename——任意目录下同名 `.md` 亦放行。骨架「持写入权、不持判定权」的受审计通道（凭证/留痕/并发保护/拒绝条件）尚未建；05 §三 第 4 条「每次写入须留写前原文、写后新文与触发事件」目前无代码兑现。该状态经 79decf8 入库 + QA-289 PASS + 532a456 结案背书，是否补建通道归 PM/用户立案（建议并入 PM-1345 §三 的两条机制偏差一并处置），本回合不自行扩改。
2. **K5 间歇失败与 §一.8 单测污染未修**：全量单测在含 test_done_guard 的现库上仍可能向真实 `state/violations.jsonl` 追加夹具留痕——PM 受理亲跑全量单测前建议先备份该文件行数以自证。
3. **三单 drift hold 清障归 PM**：本交付件+patch 落盘后，hold 清理与提交由 PM 执行（本会话不 add/commit）。
4. 本文件为重建件：若原开发会话外部平台仍有未导出原件，以原件为准做差异比对。

*开发会话（补导出回合） · 2026-12-13 · 台账 DEV-082 · 依据 PM-1345 §五 / PM-1346 用户点名动作 (a)*
