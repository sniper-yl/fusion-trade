# 派单 · DS-QA-058 · 独立复核 DS-DE-129（调度器 S5 自检与 conflicts 落盘）· 测试/质量

> **单号**：DS-QA-058（PM 统一分配；QA 段前最大 057→058、全库 grep=0 自证、`pre_dispatch_check.sh` EXIT=0）
> **派发角色**：项目经理 PM（兼产品）
> **承接角色**：测试 / 质量（真独立会话，非 PM/架构/数据工程自兼、非子代理、非代笔）
> **任务性质**：独立复核 R11——DS-DE-129 修改了 `scripts/dsde118_disclosure_scheduler.py`（新增 S5 自检门 + conflicts 落盘），按 R11 铁律必须真独立会话复核
> **派发时点**：2026-11-22 09:0x
> **前置核查**：`pre_dispatch_check.sh DS-QA-058` EXIT=0
> **复核对象**：DS-DE-129（交付件 `交付-DS-DE-129-调度器S5自检与conflicts落盘-AR054-Q3Q4-数据工程.md`，台账 DE-155，交付 mtime 2026-11-22 09:1x）

---

## 〇、一句话说清要干什么

数据工程按 AR-054 Q3 在调度器新增 S5 自检门（`actual_disclosure_date` 非空率 ≥95%，本批更新行，准入硬门）、按 Q4 把两源冲突落盘独立 JSON（裁定路径 `data/slde090r/conflicts/`，8 字段含 run_id/ts），并造端到端验证 `conflicts>0` 跑通。你要独立核实：**S5 函数逻辑正确、阈值不放宽、conflicts 落盘字段/路径/命名合规、端到端验证真实、生产库零写入、阈值/分母/双条件零回归**，并给三档总评。

---

## 一、前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `grep DS-DE-129 WHITELIST_RULES.md` | 否 | PM / 11-22 09:0x |
| 读索引实行 | `grep -n "DS-DE-129" 00-任务闭环索引.md` | #334 粗评采信待 R11 | PM / 11-22 09:0x |
| 读台账最新回合 | `grep -A 20 "DE-155" 05-台账.md` | DE-155 交付到账 | PM / 11-22 09:0x |
| 读交付件 mtime | `stat 交付-DS-DE-129*.md` | 2026-11-22 09:1x | PM / 11-22 09:0x |
| 三源一致性 | 索引=台账=交付件 | ✅ 一致 | PM / 11-22 09:0x |

---

## 二、复核范围与关注点

### C-1（核心）S5 自检门逻辑正确、阈值不放宽
- `scripts/dsde118_disclosure_scheduler.py` md5 前后（交付称 `827ad857…→fc2b4c5f…`）：新增 `selfcheck_s5`、`write_conflicts`、`CONFLICTS` 常量；`do_upsert` 补 `run_id`（原 6 字段不动）；main 纳入 S5 硬门；
- S5 作用域＝`WHERE change_count > 0`（本批更新行）、检查列＝`actual_disclosure_date`、阈值＝≥95%（**不放宽为 ≥90%**）、NULL/NaN/空串均计空、不满足 → `pass=False` 记 `failed_codes`、**准入硬门**（不满足即不启用调度）；
- 原有 `selfcheck_s1~s4` 逻辑未删改；阈值 0.001/分母 1e-12/双条件过滤未改（那是 DS-DE-124/127 事）；
- **R7**：裁定 `DS-AR-054`/`DS-AR-051` 原文未动（仅脚本注释同步口径表述）；11-20 旧报告未动。

### C-2（核心）S5 单测
- `data/dsde129/test_selfcheck_s5.py`：独立复跑 7/7 PASS、EXIT=0；
- T1 本批全非空 PASS、T2 含 >5% 空 FAIL+失败清单、T3 历史 NULL 不入分母、T4 本批 0 行真空通过（rate=1.0）、T5a/T5b 阈值边界 95%/90%。

### C-3（核心）Q4 conflicts 落盘独立 JSON + 端到端验证
- `write_conflicts` 落盘 `conflicts_<ts>.json`，每条 8 字段（code/report_period/old_actual/new_actual/source/reason/ts/run_id）；
- **路径统一至裁定路径 `data/slde090r/conflicts/`**（旧 `EVID/conflicts` 分支删除）；
- run log 有 `conflicts_count` + `conflicts_file` 引用，读回一致；
- `e2e_conflicts_verify.py`：造 conflicts>0 场景在隔离表副本跑通（PASS、EXIT=0、3.69s）、`conflicts_20261122_090402.json` 落盘 1 条、run log 引用读回一致；
- **R1**：生产库零写入（mtime=00:24:40 未变）、副本跑完丢弃。

### C-4 Q4 路径矛盾处置
- AR-054 Q4 写 `data/slde090r/conflicts/`，实落代码原本可能用 `data/dsde118/conflicts/`；
- 本单**按裁定路径为口径标准**统一实现，旧分支删除；
- 你判断：**统一到裁定路径是否正确、是否需要回 AR-054 追加澄清注记**（建议本单无需回，交付已说明）。

### C-5 硬边界 + R11 三机械
- 零写业务库（仅 mode=ro 读 + 隔离副本验证）；
- R7 只增不改（旧报告/裁定原文未动）；
- 未判 gate（0/23）、未触 OOS、不升 admission、未起子代理、未改索引主表；
- **三机械校验**：mtime 正序、真独立会话署名、证据 `data/dsde129/` 可复跑。

---

## 三、硬边界（复核方）

- 只出复核报告 + `data/dsqa058/` 取证，**不改任何原文**、**不写任何库**、不判 gate、不触 OOS、不升 admission、不起子代理、不改索引主表；
- **复核放行 ≠ 11-23 首跑放行 ≠ R5 闭环 ≠ DS-DE-108 结案 ≠ 升 admission**。

---

## 四、交付物

- `虚拟团队/流转/复核报告-DS-QA-058-独立复核-DS-DE-129调度器S5自检与conflicts落盘-测试质量.md`：首屏三档总评，C-1~C-5 逐项定级 + 证据引用。
- `data/dsqa058/`：复跑取证。
- 台账 QA 段回合自取、不改索引主表。

---

## 五、依据

用户 11-22 09:0x 指令；派单-DS-DE-129；交付-DS-DE-129（DE-155）；AR-054 §二 Q3/Q4；AR-056；台账 PM-431、PM-433；`01-红线与约束.md` R1/R5/R7/R11。

> 📌 提示词见 PM 会话正文，本文件只留占位注记。