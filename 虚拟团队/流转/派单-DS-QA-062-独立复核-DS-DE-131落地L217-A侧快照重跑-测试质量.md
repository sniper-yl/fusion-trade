# 派单 · DS-QA-062 · 独立复核 DS-DE-131（落地 L217 signal_direction + A 侧快照重跑）· 测试/质量

> **单号**：DS-QA-062（PM 统一分配；QA 段前最大 061→062、全库 grep=0 自证、`pre_dispatch_check.sh` EXIT=0）
> **派发角色**：项目经理 PM（兼产品）
> **承接角色**：测试 / 质量（真独立会话，非 PM/架构/数据工程自兼、非子代理、非代笔）
> **任务性质**：独立复核 R11——DS-DE-131 改源码（`r5_realtime_snapshot.py` 新增函数 + L217 赋值逻辑）+ 写实时库（`realtime_daily_snapshot` UPSERT 2728 行），按 R11 铁律必须真独立会话复核，PM 粗评不替代
> **派发时点**：2026-11-22 12:5x
> **前置核查**：`pre_dispatch_check.sh DS-QA-062` EXIT=0
> **复核对象**：DS-DE-131（交付件 `交付-DS-DE-131-落地L217-A侧快照重跑-数据工程.md`，台账 DE-159，交付 mtime 2026-11-22 10:5x）
> **粗评依据**：PM 独立核实 A 侧 signal_direction 全量填充（sell=2623/buy=97/hold=8）、脚本 md5 改前 `c957a609…` → 改后 `d6fd2800…`、生产库 md5 `4c316448…` 未变（零写入）

---

## 〇、一句话说清要干什么

数据工程按 DS-AR-058 四项口径裁定（取值域 `buy/sell/hold`、首选 `signals`、兜底涨跌、NULL 禁造数），实现 `get_signal_direction()` 函数并替换 L217 硬编码 None，A 侧快照重跑 2728 行（signal_direction 全量填充、adj_factor 2720/2728 填充 8 行合规 NULL）。你要独立核实：**L217 改动按裁定口径落地、单测 6/6 PASS、A 侧快照重跑六步留痕完整、生产库零写入、不造数、值域不擅自映射**，并给三档总评。

---

## 一、前置状态核实表（派单模板强制）

| 核查项 | 命令/方式 | 结果 | 核查人/时点 |
|---|---|---|---|
| 白名单检查 | `grep DS-DE-131 WHITELIST_RULES.md` | 否（非白名单任务） | PM / 11-22 12:5x |
| 读索引实行 | `grep -n "DS-DE-131" 00-任务闭环索引.md` | #345 粗评采信·待 R11 | PM / 11-22 12:5x |
| 读台账最新回合 | `grep "^## 回合 DE-159" 05-台账.md` | 在案 | PM / 11-22 12:5x |
| 交付件 mtime | `stat 交付-DS-DE-131*.md` | 2026-11-22 10:5x | PM / 11-22 12:5x |
| 白名单 | 无此项 | ✅ | PM / 11-22 12:5x |
| 三源一致 | 索引=台账=交付件 | ✅ 一致 | PM / 11-22 12:5x |

---

## 二、复核范围与关注点

### C-1（核心）块 A 代码按裁定口径落地
- `scripts/r5_realtime_snapshot.py` md5 前后：改前 `c957a609…` → 改后 `d6fd2800…`（与交付一致）；
- L217 不再硬编码 None，改为调用 `get_signal_direction()` 函数；
- 函数逻辑：①首选读 `signals.signal_type` 按 code+ts LIKE 匹配 → ②兜底 close vs prev_close 涨跌判定 → ③无信号且 prev_close 缺失保持 None（禁造数 R1）→ ④signals 有行但 signal_type 不在域（如 strong_buy）→ None（不造数、不降级兜底）；
- 新增 `--date YYYY-MM-DD` CLI 参数（向后兼容）；
- **R7 只增不改**：原 L217 INSERT/UPSERT 逻辑不变、仅 signal_direction 值改为函数调用；新增函数原逻辑零删改；R7 备份 `*.bak_dsde131`。

### C-2（核心）块 B 单测 6/6 PASS
- `data/dsde131/test_get_signal_direction.py`：独立复跑 6/6 PASS、EXIT=0；
- S1 signals 有行 hold → hold；S2 无行 close>prev → buy；S3 close<prev → sell；S4 close==prev → hold；S5 prev_close=None → None；S6 signal_type=strong_buy（不在域）→ None。

### C-3（核心）块 C A 侧快照重跑六步留痕
- 备份 → dryrun → apply → fp_before → fp_after+diff → audit 六步文件齐全（`data/dsde131/`）；
- **A 侧 signal_direction**：改前 2728 全 NULL → 改后 0 NULL（全量填充 sell=2623/buy=97/hold=8）；
- **A 侧 adj_factor**：改前 2728 全 NULL → 改后 8 NULL（2720 填充、8 行合规 NULL）；
- 写库六步留痕完整（backup→dryrun→apply→fp→diff→audit）。

### C-4（核心）生产库零写入
- 生产库 `fusiontrader.db` md5 `4c316448…` 前后一致；
- 实时库 `store_sys_realtime.db` 仅本单授权写 `realtime_daily_snapshot` 两列（signal_direction + adj_factor）。

### C-5 不造数（R1）
- prev_close 缺失 → None（不填默认值）；
- adj_factor 生产库当日无记录 → 保留 NULL（8 行）；
- signals 有行但 signal_type 不在域 → None（不造数、不降级兜底）；
- 值域不擅自映射（按 AR-058 四项口径落实）。

### C-6 硬边界 + R11 三机械
- 未判 gate（0/23）、未触 OOS、不升 admission、不起子代理、不改索引主表（DE 段自取 DE-159）；
- **三机械校验**：①mtime 正序（派单 < 改脚本 < 单测 < 重跑 < 交付 < QA 派单 < 报告）②首屏署名测试/质量真独立会话 ③证据 `data/dsde131/` 可复跑；
- **复跑纪律**：复跑若重写证据 JSON 须 `cp -p` 备份原件、复跑另存 `*.pm4xx-rerun.json`、恢复 md5/mtime（R7）。

---

## 三、硬边界（复核方）

- 只出复核报告 + `data/dsqa062/` 取证，**不改任何原文**、**不写任何库**、不判 gate、不触 OOS、不升 admission、不起子代理、不改索引主表（QA 段回合自取）；
- **复核放行 ≠ de038 第 3/4 项出实测 ≠ R5 闭环 ≠ DS-DE-108 结案 ≠ 升 admission**。

---

## 四、交付物

- `虚拟团队/流转/复核报告-DS-QA-062-独立复核-DS-DE-131落地L217-A侧快照重跑-测试质量.md`：首屏三档总评、C-1~C-6 逐项定级 + 证据引用；
- `data/dsqa062/`：复跑取证（脚本复跑件、md5 基线/后验、SQL 实测等）；
- 台账 QA 段回合自取、不改索引主表。

---

## 五、依据

用户 11-22 12:4x 指令；派单-DS-DE-131；交付-DS-DE-131（DE-159）；裁定-DS-AR-058（AR-060）四项口径；DS-QA-057 C-2（第 3 项 adj_factor 前置=A 侧快照重跑）；`data/dsde131/`（test/blockA_dryrun/blockC_apply/blockC_audit/backup）；台账 PM-440/PM-442；`01-红线与约束.md` R1/R5/R7/R11；PM-088。

> 📌 提示词见 PM 会话正文，本文件只留占位注记。