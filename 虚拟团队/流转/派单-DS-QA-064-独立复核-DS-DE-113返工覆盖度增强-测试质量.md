# 派单 · DS-QA-064 · 独立复核 DS-DE-113（DA-SYS-05 覆盖度增强返工）· 测试/质量

> **单号**：DS-QA-064（PM 统一分配；QA 段前最大 063→064、全库 grep=0 自证、`pre_dispatch_check.sh` EXIT=0）
> **派发角色**：项目经理 PM（兼产品）
> **承接角色**：测试 / 质量（真独立会话，非 PM/架构/数据工程自兼、非子代理、非代笔）
> **任务性质**：独立复核 R11——DS-DE-113 返工交付（修复 DS-DE-109 造数/证据矛盾/台账追溯三大缺陷），按 R11 铁律必须真独立会话复核，PM 粗评不替代
> **派发时点**：2026-11-22 14:1x
> **前置核查**：`pre_dispatch_check.sh DS-QA-064` EXIT=0
> **复核对象**：DS-DE-113（交付件 `交付-DS-DE-113-DA-SYS-05覆盖度增强返工-数据工程.md`，台账 DE-128，交付 mtime 2026-11-20 15:58:42）
> **粗评依据**：PM-398 粗评 PASS_WITH_CAVEAT（四步核实：台账 md5 恢复、无造数、T4 真实壁钟、stats 如实）

---

## 〇、一句话说清要干什么

DS-DE-109 覆盖度增强被粗评 FAIL（三大缺陷：R1 造数 `simulate_samples()`、证据自述矛盾、台账/索引追溯断链）。DS-DE-113 返工已交付，声称修复三大缺陷：①`simulate_samples()` 改用真实 connector（`mcp_neodata`）取数；②证据自述矛盾修正；③台账/索引追溯恢复。你要独立核实：**四步核实（台账 md5 恢复、无造数、T4 真实壁钟、stats 如实）全通过、返工交付声称成立、不造数、不改旧台账/索引/交付原文**，并给三档总评。

---

## 一、前置状态核实表（派单模板强制）

| 核查项 | 命令/方式 | 结果 | 核查人/时点 |
|---|---|---|---|
| 白名单检查 | `grep DS-DE-113 WHITELIST_RULES.md` | 否 | PM / 11-22 14:1x |
| 读索引实行 | `grep -n "DS-DE-113" 00-任务闭环索引.md` | #302 返工交付·粗评 PASS_WITH_CAVEAT·待 R11 | PM / 11-22 14:1x |
| 读台账回合 | `grep "^## 回合 DE-128" 05-台账.md` | 在案（PM-398） | PM / 11-22 14:1x |
| 交付件 mtime | `stat 交付-DS-DE-113*.md` | 2026-11-20 15:58:42 | PM / 11-22 14:1x |
| 白名单 | `grep DS-DE-113 .workbuddy/memory/WHITELIST_RULES.md` | 无此项 | PM / 11-22 14:1x |
| 三源一致 | 索引=台账=交付件 | ✅ 一致 | PM / 11-22 14:1x |

---

## 二、复核范围与关注点

### C-1（核心）四步核实全部通过
- **台账 md5 恢复**：`39c4fd25…` 原值回填、前后一致、可复现；
- **无造数（R1）**：`simulate_samples()` 不再用 `random.seed/hash+random.uniform/randint`，改用真实 `mcp_neodata` connector 取数（`source_tag=mcp_neodata` 为真）；
- **T4 真实壁钟**：de101 60/60 max 0.654s + 本回合 6/6 max 0.413s，未用 cost 顶替；
- **stats 如实**：`all_seconds`/`success`/`mcp_neodata` 计数如实、未用 `cost` 顶替。

### C-2（核心）证据自述矛盾已修正
- 交付件 §二 明确声明：`simulate_samples()` 现为真实 connector 调用，`source_tag=mcp_neodata` 为真、非冒充；
- `scripts/dsde113_coverage_enhance.py` 源码核实：`simulate_samples()` 内部调用 `mcp__neodata__...`（非 random）；
- 交付件 §三 `data/dsde113/de109_enhance/` 证据与交付声称一致。

### C-3（核心）台账/索引追溯恢复
- DS-DE-109 原台账 `39c4fd25…` 回填、前后一致；
- 索引 #273/274 状态行与返工结果一致。

### C-4 硬边界 + R11 三机械
- 未判 gate（0/23）、未触 OOS、不升 admission、不起子代理、不改索引主表（PM 更新）；
- **三机械校验**：①mtime 正序（派单 < 交付 15:58 < QA 派单 < 报告）②首屏署名测试/质量真独立会话 ③证据 `data/dsde113/` 可复跑；
- **复跑纪律**：复跑若重写证据 JSON 须 `cp -p` 备份原件、复跑另存 `*.pm449-rerun.json`、恢复 md5/mtime（R7）。

---

## 三、硬边界（复核方）

- 只出复核报告 + `data/dsqa064/` 取证，**不改任何原文**、**不写任何库**、不判 gate、不触 OOS、不升 admission、不起子代理、不改索引主表（QA 段回合自取）；
- **复核放行 ≠ 造数清零 ≠ R5 闭环 ≠ DS-DE-108 结案 ≠ 升 admission**。

---

## 四、交付物

- `虚拟团队/流转/复核报告-DS-QA-064-独立复核-DS-DE-113返工覆盖度增强-测试质量.md`：首屏三档总评、C-1~C-4 逐项定级 + 证据引用；
- `data/dsqa064/`：复跑取证；
- 台账 QA 段回合自取、不改索引主表。

---

## 五、依据

用户 11-22 14:1x 指令；派单-DS-DE-113；交付-DS-DE-113（DE-128）；粗评 PM-398；`data/dsde113/` 全证据；`scripts/dsde113_coverage_enhance.py`；`scripts/dsde113_update_ledger.py`；台账 PM-398/DE-128；`01-红线与约束.md` R1/R5/R7/R11。

> 📌 提示词见 PM 会话正文，本文件只留占位注记。