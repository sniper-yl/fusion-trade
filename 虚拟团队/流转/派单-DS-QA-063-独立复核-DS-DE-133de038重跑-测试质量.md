# 派单 · DS-QA-063 · 独立复核 DS-DE-133（de038 重跑 第3项 adj_factor + 第4项 signal 对拍）· 测试/质量

> **单号**：DS-QA-063（PM 统一分配；QA 段前最大 062→063、全库 grep=0 自证、`pre_dispatch_check.sh` EXIT=0）
> **派发角色**：项目经理 PM（兼产品）
> **承接角色**：测试 / 质量（真独立会话，非 PM/架构/数据工程自兼、非子代理、非代笔）
> **任务性质**：独立复核 R11——DS-DE-133 用隔离副本重跑 de038 四项（零写生产库），按 R11 铁律必须真独立会话复核，PM 粗评不替代
> **派发时点**：2026-11-22 13:3x
> **前置核查**：`pre_dispatch_check.sh DS-QA-063` EXIT=0
> **复核对象**：DS-DE-133（交付件 `交付-DS-DE-133-de038重跑-数据工程.md`，台账 DE-161，交付 mtime 2026-11-22 13:16）
> **粗评依据**：PM 独立核实 7 项结果全产出、第 3 项 adj_factor PASS（2720/2728 max_rel=0.0）、第 4 项 signal NOT_RUN（B 侧 11-20 无 signals 行）、生产库 md5 `4c316448…` 未变（零写入）

---

## 〇、一句话说清要干什么

数据工程按 DS-DE-133 派单，用 SQLite 在线备份 API 从生产库生成隔离副本，跑完整 `run_checks`（79.9s），7 项结果字典均产出（6 PASS + 1 NOT_RUN）。你要独立核实：**第 3 项 adj_factor 从 NOT_RUN 解锁为 PASS（2720/2728 max_rel=0.0）、第 4 项 signal 仍 NOT_RUN（B 侧 11-20 无 signals 行，合规）、生产库零写入、不造数、不判 gate**，并给三档总评。

---

## 一、前置状态核实表（派单模板强制）

| 核查项 | 命令/方式 | 结果 | 核查人/时点 |
|---|---|---|---|
| 白名单检查 | `grep DS-DE-133 WHITELIST_RULES.md` | 否（非白名单任务） | PM / 11-22 13:3x |
| 读索引实行 | `grep -n "DS-DE-133" 00-任务闭环索引.md` | #348 待交付 | PM / 11-22 13:3x |
| 读台账最新回合 | `grep "^## 回合 DE-161" 05-台账.md` | 在案 | PM / 11-22 13:3x |
| 交付件 mtime | `stat 交付-DS-DE-133*.md` | 2026-11-22 13:16 | PM / 11-22 13:3x |
| 白名单 | 无此项 | ✅ | PM / 11-22 13:3x |
| 三源一致 | 索引=台账=交付件 | ✅ 一致 | PM / 11-22 13:3x |

---

## 二、复核范围与关注点

### C-1（核心）块 A 隔离副本跑 de038 四项
- 备份生产库 `fusiontrader.db.bak_dsde133`（3817 MB，md5 `4c316448…`）；
- 生成隔离副本 `prod_copy.db`（13.2s，3817 MB，stock_daily 14,248,799 行一致）；
- 跑 `run_de038_isolated.py`：patch `DB` 指向副本、in-memory 跑完整 `run_checks`（79.9s）；
- 7 项结果字典均产出、EXIT=0；
- **生产库 md5 前后一致** `4c316448…`（零写入）。

### C-2（核心）第 3 项 adj_factor 从 NOT_RUN 解锁为 PASS
- **状态变化**：NOT_RUN（DS-DE-127 时 A 侧 adj_factor 全 NULL）→ PASS（DS-DE-131 块 C 刷新后 2720/2728 非空）；
- **实测数据**：A_rows=2728、B_rows=5216、pass=2720、mismatch=0、not_run=8、max_rel=0.0；
- **PASS 原因**：DS-DE-131 块 C 从 stock_daily 读取 adj_factor 写入 realtime_daily_snapshot，A/B 同源、精确一致；
- **NOT_RUN 8 行**：生产库 stock_daily 11-20 该 8 标的无 adj_factor 记录（R1 合规）；
- **8/2728 = 0.3% NOT_RUN**，属数据管道预期缺口（非代码缺陷）。

### C-3（核心）第 4 项 signal 仍 NOT_RUN（合规）
- **状态**：仍 NOT_RUN（DS-DE-127 时也是 NOT_RUN，但原因不同）；
- **A 侧 signal_direction**：全 NULL（DS-DE-127）→ 全量填充（DS-DE-133，sell=2623/buy=97/hold=8）；
- **B 侧 11-20 signals 行**：0（DS-DE-127 时 0、DS-DE-133 时仍 0）；
- **NOT_RUN 根因**：B 侧 `signals` 表仅 14 行（全部 11-02，sz.000001/sh.600000 各 7），11-20 无 signals 行 → 跨源 0 可比对；
- **合规判定**（DS-AR-057 裁定项 1）：NOT_RUN 是合规状态（B 侧数据缺失 → NOT_RUN，禁标 PASS/MISMATCH）；
- **不影响 de038 整体 6/7 PASS** 的有效性。

### C-4 生产库零写入
- 生产库 `fusiontrader.db` md5 `4c316448…` 前后一致；
- 实时库 `store_sys_realtime.db` 本单不碰（全程 mode=ro）；
- 隔离副本 `prod_copy.db` 跑完丢弃。

### C-5 不造数（R1）
- 8 行 adj_factor NULL 保留（不填 1.0 或其他默认值）；
- NOT_RUN 如实记录（不硬编码 PASS/MISMATCH）；
- 第 4 项 NOT_RUN 如实记录（不因 A 侧已填充就标 PASS）。

### C-6 硬边界 + R11 三机械
- 未判 gate（0/23）、未触 OOS、不升 admission、不起子代理、不改索引主表（DE 段自取 DE-161）；
- **三机械校验**：①mtime 正序（派单 < 副本 < 重跑 < 交付 < QA 派单 < 报告）②首屏署名测试/质量真独立会话 ③证据 `data/dsde133/` 可复跑；
- **复跑纪律**：若复跑重写证据 JSON 须 `cp -p` 备份原件、复跑另存 `*.pm4xx-rerun.json`、恢复 md5/mtime（R7）。

---

## 三、硬边界（复核方）

- 只出复核报告 + `data/dsqa063/` 取证，**不改任何原文**、**不写任何库**、不判 gate、不触 OOS、不升 admission、不起子代理、不改索引主表（QA 段回合自取）；
- **复核放行 ≠ de038 第 3/4 项全 PASS ≠ R5 闭环 ≠ DS-DE-108 结案 ≠ 升 admission**。

---

## 四、交付物

- `虚拟团队/流转/复核报告-DS-QA-063-独立复核-DS-DE-133de038重跑-测试质量.md`：首屏三档总评、C-1~C-6 逐项定级 + 证据引用；
- `data/dsqa063/`：复跑取证；
- 台账 QA 段回合自取、不改索引主表。

---

## 五、依据

用户 11-22 13:3x 指令；派单-DS-DE-133；交付-DS-DE-133（DE-161）；DS-AR-057 裁定项 1/2；DS-AR-058 四项口径；DS-DE-131（DE-159，A 侧 adj_factor + signal_direction 已刷新）；QA-057 C-2（第 3 项前置=A 侧快照重跑）；`data/dsde133/`（full_run_receipt/item3_analysis/item4_analysis）；台账 PM-443；`01-红线与约束.md` R1/R5/R7/R11。

> 📌 提示词见 PM 会话正文，本文件只留占位注记。