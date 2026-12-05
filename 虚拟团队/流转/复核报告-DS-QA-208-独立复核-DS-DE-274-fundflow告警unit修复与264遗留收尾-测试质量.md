# 复核报告 DS-QA-208 · DS-DE-274 fundflow 告警 unit 修复 + 264 遗留收尾（独立复核）

【复核报告】
产出会话：测试/质量（独立会话，首次）   ← 必填
复核对象：DS-DE-274（索引 #559）｜ 对应复核单：`orchestrator/v1/state/todo/R11_DS-DE-274.md` ｜ 本报告 mtime：2026-12-05T20:59
复核依据：`粗评-DS-DE-274-fundflow告警unit修复与264遗留收尾-PM.md`（PM-1015）+ `交付-DS-DE-274-fundflow告警unit修复与264遗留收尾-数据工程.md`（DE-284）+ `派单-DS-DE-274-fundflow告警unit修复与264遗留收尾-数据工程.md`

---

## 一、功能与测试

| 项 | 结果 |
|---|---|
| 用例通过率 | N/A（unit 配置 + shell 脚本单，无功能测试用例） |
| 全量测试 | 未跑（本单不涉及策略/因子链路；verify + bash -n 已覆盖） |
| 功能缺陷 | 无 |

---

## 二、复核范围逐条

### 1 · unit 修复（PM-974 收口）

| 项 | QA 实测 | 结论 |
|---|---|---|
| `systemd-analyze verify` fundflow 自身警告 | `grep -c fundflow-daily` = **0**（12 行告警全为其他 unit 的 StartLimitIntervalSec 既有缺陷，与 fundflow 无关） | ✅ |
| L29 单行引用 | `ExecStopPost=/home/super/workbuddy/fusion-trade/scripts/dsde274/fundflow_alert.sh`（无嵌套引号，路径与落盘一致） | ✅ |
| alert.sh 可执行 | `-rwxrwxr-x` + `bash -n` exit=0 ✅ | ✅ |
| `\|\| true` 语义 | 脚本末行 `"$PY" …slde094_fundflow_notify.py \|\| true` + `exit 0`，与原语义一致 | ✅ |

### 2 · C-3 watch 上限过滤

- `backfill_watch.sh` `get_gap_dates()` SQL 含 `AND trade_date <= date('now')` ✅（1 行，与交付一致）
- 独立复算：改动前缺口 19 日全为未来日（12-07~12-31）→ 改动后 0 未来日 ✅（对照 evidence_3）

### 3 · C-2 注释口径

- 旧注释「≥60s/防延长」全文件 grep = **0 命中** ✅
- L423 `time.sleep(1.2)  # 限速（单票一次请求，1.2s/票…）` 注释与行为自洽 ✅
- 「已解决不改」裁定核实：确系 `7d035d76`（DE-275 批）引入，不改防新漂移合理 ✅

### 4 · R1 反例复现

构造独立 bad unit（双 ExecStopPost）跑 verify → **exit=1 + `Unit … has a bad unit file setting`** ✅（verify 真能拦坏配置；DE 取证 `evidence_2` 同口径 Unbalanced quoting 复现于含 ExecStart 的 bad unit）

### 5 · 零越权抽验

- `git diff HEAD -- scripts/slde094_daily_ingest.py` = **0 行** ✅
- 白名单外 scripts/ 零改动（git status 仅 fundflow-daily.service / dsde274/ / backfill_watch.sh）✅
- 未 daemon-reload（按提示词边界，部署归用户）✅

---

## 三、红线与约束（独立复核）

### 红线逐条

| 红线 | 判定 | 依据 |
|---|---|---|
| R1（禁造数） | ✅ 通过 | 零写库、零造数；C-2 未改代码仅核实 |
| R2（滑点显式） | N/A | 不涉及回测配置 |
| R3（策略线跳步） | N/A | 系统线数据工程单 |
| R4（指标单管线） | ✅ 通过 | src/indicators/ 零触碰 |
| R5（口径对齐） | N/A | 单管线盘后阶段 |
| R6（预注册/试验次数） | N/A | 非因子/策略检验 |
| R7（未提交=未交付） | ✅ 通过 | unit/sh/watch 改动已在 git（git diff 实证） |
| R8（计划字段） | N/A | 不涉及交易日志 |
| R9（IS 分解） | N/A | 不涉及 IS 分析 |
| R10（模拟盘） | N/A | 不涉及模拟盘 |
| R11（复核报告独立产出） | ✅ 通过 | 本报告由测试/质量独立会话产出 |
| R11.1（索引批量更新） | N/A | 结案时 PM 执行 |
| R12（策略线编号） | ✅ 通过 | 系统线 DS-DE-274，编号正确 |

**红线触碰：0 条**

### 约束逐条

| 约束 | 判定 | 依据 |
|---|---|---|
| C1（技术栈固定） | ✅ 符合 | systemd unit + bash 脚本，无技术栈变更 |
| C2（存储口径统一） | ✅ 符合 | 未涉及存储层（零写库） |
| C3（指标层独立） | N/A | 不涉及 indicators/ |
| C4（可见性分层） | N/A | 后台运维链路，不涉及前台 |
| C5（IS 早于实盘） | N/A | 不涉及 |
| C6（策略演进上限） | N/A | 不涉及 |
| C7（批次/口径标签） | ✅ 符合 | 代码注释标 `[DS-DE-274]` |
| C8（规范外依赖） | ✅ 符合 | 无新依赖 |

**约束违反：0 条**

### 数据抽查

N/A（本单零写库；unit 配置 + shell 脚本层）

### 指标抽查

N/A（本单不涉及 indicators/ 模块）

### 口径校验抽查

N/A（本单为运维配置修复，无盘后重算对拍）

---

## 四、QA 自行取证

`data/dsqa208/evidence_274.json`（不入 git）：
- A1 verify（fundflow 自身 0 警告 / 12 行既有告警 / exit=0）/ L29 / alert.sh 可执行 / C-3 SQL / C-2 注释 0 命中 / R1 复现 exit=1 / 零越权 diff=0

---

## 五、结论

**放行（PASS）**

- unit 修复：fundflow 自身 0 警告、L29 单行引用、alert.sh 可执行、`|| true` 语义一致 ✅
- C-3：SQL today 上限生效，0 未来日 ✅
- C-2：已解决（1.2s/票 自洽），不改防新漂移合理 ✅
- R1 反例：verify 拦坏配置实证（exit=1）✅
- 零越权：slde094 diff=0、白名单外零改动 ✅
- 红线 0 触碰，约束 0 违反

**CAVEAT（2 条，与粗评 C1/C2 同口径，非阻断）**：
- C1：派单 §三-A.1「verify 零输出」字面在本机不可达（12 个既有 unit StartLimitIntervalSec 误置恒报）——按意图判据（fundflow 自身 0 警告）达成 ✅
- C2：12 个 unit 的 StartLimitIntervalSec 误置 + sudo_commands.md 在 data/ 不入 git——如实登记，归口建议另立小单

---

*测试/质量（独立会话） · 2026-12-05 · QA-208 · DS-QA-208 · DS-DE-274 · **PASS · 红线 0 · 约束 0 · CAVEAT 2（同粗评口径，非阻断）**
