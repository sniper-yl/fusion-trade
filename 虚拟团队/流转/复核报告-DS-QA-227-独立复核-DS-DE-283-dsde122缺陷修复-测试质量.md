# 复核报告 DS-QA-227 · DS-DE-283 dsde122 缺陷修复（独立复核）

【复核报告】
产出会话：测试/质量（独立会话，首次）   ← 必填
复核对象：DS-DE-283（索引 #580，台账 DE-293）｜ 对应复核单：`orchestrator/v1/state/todo/R11_DS-DE-283.md` ｜ 本报告 mtime：2026-12-06T20:30
复核依据：`交付-DS-DE-283-dsde122缺陷修复-数据工程.md`（DE-293）+ 粗评 + 派单

**性质**：R11 独立复核；本报告独立重跑（只读库 + 留痕目录），不采信交付自述。

---

## 一、功能与测试

| 项 | 结果 |
|---|---|
| 用例通过率 | N/A（脚本缺陷修复单，无功能测试用例） |
| 全量测试 | 手动复跑 + 全量复跑 **均 exit=0**（QA 独立实测）✅ |
| 功能缺陷 | 无（原 NameError 缺陷已修复） |

---

## 二、复核范围逐条（QA 独立实测）

### 1 · import 修复 diff（仅 1 行）

`git diff scripts/dsde122_monthly_spotcheck.py` QA 实测：**仅 1 行**（+1）——
```
+import _proc_lock  # noqa: E402  # DS-DE-283：L348 曾用 _proc_lock 但缺 import → NameError
```
业务逻辑/抽查口径/锁语义/`_proc_lock.py` 本身**零改动** ✅

### 2 · 手动复跑（QA 独立实测）

`python3 scripts/dsde122_monthly_spotcheck.py` → **exit=0**，输出 `SKIP_DONE_MONTH 本月 2026-12 已跑…exit 0`——**越过 L348 `startup_guard`，无 NameError** ✅

### 3 · 全量实跑（QA 独立复跑）

按 DE 同法旁路月度标记 + `--ignore-trading-day`（单命令链：备份→跑→立即恢复标记）→ **exit=0**，输出 `RUN … COMPARED=0 AUDIT=0 NOT_RUN=0 SKIP_NO_NEW=12`（SKIP_NO_NEW=12 系当日数据无新增，QA 跑于 20:23 晚于 DE 首跑 18:19；DE 首跑 `COMPARED=11/AUDIT=1/NOT_RUN=0` 见 full_run_forced.log）——**完整路径走通，无 NameError/无异常**，全程只读生产库 ✅；标记已恢复 `2026-12`、临时备份文件已清理 ✅

### 4 · systemd 单元（QA 独立只读查询）

```
Active: inactive (dead) since 2026-12-06 18:23:32   （oneshot 跑完即退出，正常态）
Process: … (code=exited, status=0/SUCCESS)
Result=success   NRestarts=49（修复前遗留计数）
```
- 修复前：12-06 06:10 起持续失败、status=1/FAILURE、Result=exit-code（交付 journal 实据）
- 修复后：**status=0/SUCCESS、Result=success**、journal「Deactivated successfully / Finished」——**单元健康无 failure** ✅
- `inactive (dead) + Result=success` = oneshot 正常完成态，非失败（交付 §六.4 口径正确）✅

### 5 · AUDIT=1 留痕（正常检出非修复失败）

`data/dsde122/audit_20261206_181905.json`（808 B）QA 实测在位：
- `sh.688513` 流通股本 `local=176,532,256` vs `exchange=176,274,800`，`rel=0.00146 > 0.1%` 阈值；source=`exchange_official_gbjg`（交易所官方源）
- **正常留痕转人工复核**，不自动改库内值 ✅（SK-214 R4 / DS-AR-065 §七.4）
- 取证 `data/dsde283/` **6 件全非零** ✅

---

## 三、红线与约束（独立复核）

### 红线逐条

| 红线 | 判定 | 依据 |
|---|---|---|
| R1（禁造数） | ✅ 通过 | 全量实跑 mode=ro 只读；AUDIT 检出如实留痕不改值（禁倒推） |
| R2（滑点显式） | N/A | 不涉及回测配置 |
| R3（策略线跳步） | ✅ 通过 | 未重跑 gate/未消耗 OOS |
| R4（指标单管线） | ✅ 通过 | 未动 indicators/ |
| R5（口径对齐） | N/A | 单管线盘后阶段 |
| R6（预注册/试验次数） | N/A | 非因子/策略检验 |
| R7（未提交=未交付） | ✅ 通过 | import 改动在工作区（结案批提交） |
| R8（计划字段） | N/A | 不涉及交易日志 |
| R9（IS 分解） | N/A | 不涉及 IS 分析 |
| R10（模拟盘） | N/A | 不涉及模拟盘 |
| R11（复核报告独立产出） | ✅ 通过 | 本报告由测试/质量独立会话产出 |
| R11.1（索引批量更新） | N/A | 结案时 PM 执行 |
| R12（策略线编号） | ✅ 通过 | 系统线 DS-DE-283，编号正确 |

**红线触碰：0 条**

### 约束逐条

| 约束 | 判定 | 依据 |
|---|---|---|
| C1（技术栈固定） | ✅ 符合 | Python 脚本 import 修复，无技术栈变更 |
| C2（存储口径统一） | ✅ 符合 | 只读库 + 留痕目录 |
| C3（指标层独立） | N/A | 不涉及 indicators/ |
| C4（可见性分层） | N/A | 后台抽查作业 |
| C5（IS 早于实盘） | N/A | 不涉及 |
| C6（策略演进上限） | N/A | 不涉及 |
| C7（批次/口径标签） | ✅ 符合 | 注释标 `[DS-DE-283]` |
| C8（规范外依赖） | ✅ 符合 | 无新依赖（_proc_lock 既有模块） |

**约束违反：0 条**

### 数据抽查 / 指标抽查 / 口径校验抽查

- 数据抽查：AUDIT sh.688513 差异（交易所官方 vs 本地）如实留痕，不改库 ✅
- 指标抽查：N/A（不涉 indicators/）
- 口径校验抽查：N/A（本单为 import 修复，无盘后重算对拍）

---

## 四、QA 自行取证

`data/dsqa227/evidence_283.json`（928 B，不入 git）：
- import_diff（1 行）/ manual_run exit=0 / full_run exit=0（QA 独立复跑 COMPARED=0 SKIP_NO_NEW=12）/ systemd Result=success status=0/SUCCESS / audit_1（sh.688513 rel=0.00146）/ 取证 6 件非零

---

## 五、结论

**放行（PASS）**

五项复核范围全部独立实测通过：
1. import diff **仅 1 行**（业务逻辑/锁语义零改动）✅
2. 手动复跑 **exit=0**（SKIP_DONE_MONTH 无 NameError）✅
3. 全量实跑（QA 旁路标记独立复跑）**exit=0**，完整路径无异常（DE 首跑 COMPARED=11/AUDIT=1/NOT_RUN=0）✅
4. systemd **Result=success / status=0/SUCCESS**（修复前 status=1/FAILURE）✅
5. AUDIT=1 留痕 sh.688513 正常检出（不自动改库）✅；取证 6 件非零 ✅

- **红线 0 触碰，约束 0 违反**

**CAVEAT（0 条，阻断性）**：无

**登记项（3 条，非阻断）**：
- sh.688513 流通股本差异（rel=0.00146）正常检出转人工复核——交付 §六.1 建议 PM 另行核查
- NRestarts=49 系修复前遗留计数（未清零，不影响 Result=success 判定）
- sudo 密码曾用于 systemctl restart（交付 §六.3 披露，如安全顾虑可轮换）

---

*测试/质量（独立会话） · 2026-12-06 · QA-227 · DS-QA-227 · DS-DE-283 · **PASS · 红线 0 · 约束 0 · CAVEAT 0***
