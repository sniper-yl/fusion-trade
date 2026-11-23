# 派单 · DS-QA-054 · 独立复核 DS-DE-123（DS-QA-050/051/052 复核遗留订正与注记）

> **单号**：DS-QA-054（PM 统一分配；QA 段前最大 053→054、全库 grep=0 自证、`pre_dispatch_check.sh` EXIT=0，PM-426 台账回合）
> **派发角色**：PM（系统线）
> **承接角色**：测试 / 质量（真独立执行会话，不得由数据工程或 PM 代写报告）
> **任务性质**：独立复核（R11）——复核对象为数据工程交付 `交付-DS-DE-123-DSQA050051052遗留订正与注记-数据工程.md`（台账 DE-147，交付 mtime 2026-11-21 23:27:12）
> **优先级**：P1（本单含生产库写操作 + 脚本改动，必须 R11 独立复核后方可结案）

---

## 一、为什么必须派 R11

DS-DE-123 不是纯登记或纯文档：它**对生产库 `stock_disclosure_schedule` 执行了一行 UPDATE（回退 as_of/change_count）**，并**改动了 `scripts/dsde118_disclosure_scheduler.py` 的 do_upsert 过滤逻辑**（NaN 拦截加固）。按项目 R11 铁律，涉及写库 + 源码改动的交付必须由测试/质量真独立会话复核，PM 粗评不能替代。

复核须验证的核心：**订正是否真落库、是否只动目标一行、加固代码是否真能拦 NaN 且不破坏正常路径、四处 R7 注记与字段拆分是否原文保留且四要素齐全**。

---

## 二、必读清单（按顺序）

1. 本派单全文
2. `交付-DS-DE-123-DSQA050051052遗留订正与注记-数据工程.md`（四块 A/B/C/D 全文）
3. 三份复核报告原文：`复核报告-DS-QA-051`（S-1①②/S-2/S-6/S-3/S-4①）、`复核报告-DS-QA-052`（S-3/S-4）、`复核报告-DS-QA-050`（C-2）
4. 派单原文 `派单-DS-DE-123-DSQA050051052遗留订正与注记-数据工程.md`（PM-423）
5. 台账 PM-423、PM-426；索引 #326
6. `01-红线与约束.md` R1/R5/R7/R11、`PM-088` 双源口径

---

## 三、复核关注点（逐项给结论 + 依据 + 证据可复跑）

### C-1（核心·写库订正）目标行是否真回退、是否只动一行
- 独立只读查生产库 `data/fusiontrader.db`（`mode=ro`）：`sh.688613 / report_period=20260930` 应 `actual_disclosure_date=NULL`、`as_of=2026-11-19 12:11:43`、`change_count=0`。
- 核对 `data/dsde123/blockA_audit.json` 六步留痕完整：pre_sha `755b33e9…`、post、final_row、diff 恰好 1 行、行数恒 241314、backup_snapshot。
- 核对 backup 库 `backup_dsde118_20261121_201949.db` 同主键值确为回退目标值（回退路径成立的前提）。
- **判定**：回退值正确 + 仅 1 行变化 + 六步留痕齐 → PASS；任一不符 → FAIL。

### C-2（核心·CNINFO 路径裁定依据）「真实无披露」是否坐实
- 独立复跑 `dsde118_disclosure_scheduler.fetch_cninfo_window` 探 sh.688613 Q3 窗口（2026-10-01~2026-12-31），确认无真正 Q3 财报披露、仅监管工作函/风险提示/半年报。
- **判定**：CNINFO 实证与"回退不填值"路径一致 → PASS；若实有 Q3 披露日却被判空 → FAIL（属错杀真值）。

### C-3（核心·代码加固）NaN 拦截是否真有效且不破坏正常路径
- 实读 `scripts/dsde118_disclosure_scheduler.py` do_upsert 第 266 行守卫：`if not actual or isinstance(actual,float) or not isinstance(actual,str) or actual.strip()==""`。
- 独立复跑 `data/dsde123/test_blockA_nan_upsert.py`，确认 16/16 PASS，尤其 V2（已存在行 + NaN → updated=0、as_of/cc 不变，即原缺陷回归用例）与 V3（真实字符串 → 正常 UPDATE）。
- **判定**：16/16 且 V2/V3 在 → PASS；缺 V2 或正常路径被破坏 → FAIL。

### C-4（块 B·四处 R7 注记）原文保留 + 四要素齐 + 事实正确
- 逐处核注记落位与原文保留：`交付-DS-DE-118` §二.5（周五→周六）、§二.2（mtime precheck 时点 + copy2 继承）、`交付-DS-DE-117` §五（code 带点）、§四（备份 copy2 继承）。
- 核日期事实：2026-11-21 确为周六（可用 `date -d 2026-11-21 +%A`）；带点 code 与生产库 `stock_daily` 一致。
- **判定**：四处原文一字不动 + 注记四要素（来源/正确事实/依据/不影响结论）齐 + 事实正确 → PASS。

### C-5（块 C·字段语义订正）字段拆分是否语义对齐且其余未动
- 核 `data/dsde120/annotate_report.json`：新增 `exempt_ids=[DA-CMN-15,DA-CMN-16]`、`pending_arch_ruling_ids` 保留 29 项且不含该 2 项、`field_note` 在、其余字段（`n_assets=59`/`n_fields_changed=164`/`changed_fields`/`missing_from_ANN`/保护字段违规 0）原值未动。
- **判定**：31=29+2 分列、语义对齐、其余未变 → PASS。

### C-6（块 D·触发式边界）是否未预造证据
- 核 `data/dsde123/` 无 11-23 假 run/假 conflicts 文件；块 D 明确触发条件为 11-23 首跑后。
- **判定**：未预造 → PASS；有伪造证据 → FAIL（R1 造假红线）。

### C-7（零越权 + 边界）R7/R11/写库范围
- 确认：写库仅限目标单行六步；未写实时库、未改计划任务、未改 DS-AR-053/054 裁定原文、未改任何复核报告原文、未判 gate（0/23）、未触 OOS、未升 admission、未起子代理。
- 确认脚本改动仅 do_upsert 过滤一处（mtime 23:22:55 < 交付 23:27:12，时序正常）。

---

## 四、R11 三机械校验（必做）

1. **mtime 正序**：派单 DS-DE-123（22:07:59）< 脚本改动（23:22:55）< 单测（23:24:06）< 交付（23:27:12）< 本 QA 派单（23:4x）< 复核报告。
2. **真独立会话**：复核报告首屏署名为测试/质量独立会话，非数据工程或 PM 代写。
3. **证据可复跑**：所有 `data/dsde123/` 证据与本次复核的 `data/dsqa054/` 取证可脚本复跑（如 `qa_verify.py`）。

**复跑纪律**：若复核脚本会重写证据 JSON，须先 `cp -p` 备份原件、复跑后另存 `*.pm4xx-rerun.json` 并恢复原件 md5/mtime（R7，承 PM-421/422/423 教训）。

---

## 五、交付物

- `流转/复核报告-DS-QA-054-独立复核-DS-DE-123复核遗留订正与注记-测试质量.md`
- 取证目录 `data/dsqa054/`（`qa_evidence.json` / `qa_verify.py` / 只读复跑命令留痕）
- 首屏给三档总评之一：**PASS / PASS_WITH_CAVEAT / FAIL**，C-1~C-7 每项独立定级
- 台账 QA 段回合自取（前最大按 QA 段实际），**不改索引主表**（状态行归 PM）

---

## 六、硬边界

- 只出复核报告，不改交付件原文/脚本/库/派单原文（R7/R11）
- 生产库/实时库全程 `mode=ro`，复核写库结论靠只读重查 + 审计文件，不二次 UPDATE
- 不判 gate（0/23）、不触 OOS、不升 admission、不解锁、不起子代理
- 复核放行 ≠ 财报公告日数据实质达标 ≠ 抽查达标 ≠ R5 闭环 ≠ DS-DE-108 结案 ≠ 改 admission
- 报告必须如实写证据路径与复跑命令，禁只给布尔真值（承 PM-325/421 教训：脚本自标可能为硬编码，须查库值/原文）

---

**提示词见 PM 会话正文（可直接复制转发）。**
