# 复核报告：DS-QA-354 · 独立复核 DS-DEV-717 接缝 B 收口（`repo_root` 透传）· 测试质量

> **独立性声明**：本报告由测试/质量会话独立产出，不采信开发/PM/守门人自述；所有数字/结论均由复核方独立重跑或构造探针得到，附可复跑证据。
> **产出会话**：测试/质量（独立会话，首次）
> **复核对象**：DS-DEV-717（#722）attempt 1｜**复核单**：`虚拟团队/流转/派单-DS-QA-354-独立复核-DS-DEV-717-接缝B收口-repo-root透传-测试质量.md`
> **施工基线**：派单 `8b4ae60`；施工 HEAD `f2e68bb`；复核用干净 worktree（`git worktree add --detach /tmp/qa354-clean f2e68bb`，patch `git apply` 后实测）
> **性质**：纯只读复核（不写库、不改码、不 commit、不碰数据域）；临时产物只在 `/tmp/qa354/`

---

## 一、取件自检五要素

| # | 项 | 实值 | 判 |
|---|---|---|---|
| 1 | 交付件 | `虚拟团队/流转/_queue/outbox/DS-DEV-717.1/交付-DS-DEV-717-接缝B收口-repo-root透传-开发.md` 4,530 B / MD5 `fea9d3fedfca0a6d5c8060ac141525a5` | ✅ 与派单一致 |
| 2 | patch | `.../patch-DS-DEV-717-接缝B收口-repo-root透传-开发.patch` 9,232 B / MD5 `df32516059755510a25884ce3422e3e9` | ✅ 与派单一致 |
| 3 | DONE 回执 | `.../DONE_DS-DEV-717.md` 251 B / MD5 `52df5cacaa990a2ec1b62d442ebd4afe` | ✅ 与派单一致 |
| 4 | 证据 5 件 | `虚拟团队/流转/_evidence/DS-DEV-717/E1..E5*.txt` 合计 6,254 B | ✅ 与派单一致 |
| 5 | 票 | `_queue/claimed/qa/DS-QA-354.1.md` attempt=1 / role=qa / stage=check / P1 | ✅ 未错单 |

> 三项指纹（派单件 MD5 / 交付件 MD5 / 产物目录前缀 `DS-DEV-717.1`）均指向本单，未判「复核错单」。

---

## 二、判据 C1–C9 逐条

| # | 判据 | 结果 | 证据 |
|---|---|---|---|
| C1 | 四件齐 | **PASS** — 交付 4,530 B / patch 9,232 B / DONE 251 B / 证据 5 件 6,254 B，size 与交付件 §四 表逐行一致 | E5 |
| C2 | 证据 MD5 复算 | **PASS** — E1 `145347f3…` / E2 `1c17a01a…` / E3 `74c304d5…` / E4 `b6314913…` / E5 `c0775549…`，5/5 与交付件 §四 对拍一致 | E5 |
| C3 | patch 解出物 | **PASS** — `+++` 三行 = `scripts/queue_monitor.py`、`scripts/queue_ticket.py`、新建 `orchestrator/v1/tests/test_dev717_repo_root_done.py`；干净 HEAD worktree（`f2e68bb`）`git apply --check` rc=0 | E5 |
| C4 | T17-1 monitor 透传 | **PASS** — 自造沙箱（主仓 `REPO_ROOT`→M，`repo_root`→X）：`route_round` accepted 后 X 树 `sessions/dev/DONE_<tid>.md` 落盘，M 树同名路径不存在 | E1 |
| C5 | T17-2 seal 透传 | **PASS** — `seal --repo-root X` 写 X 树、M 树不写；`--repo-root` 缺省回落 `REPO_ROOT`（行为不变） | E1 |
| C6 | T17-3 不回归 | **PASS** — `test_dev716_seam_gates.py` 8 passed、`scripts/test_dev361_unit.py` 33 tests OK（HEAD+patch 树）；「已存在不覆盖」语义不变（`queue_monitor.py` 的 `if not done_path.exists():` 守卫在位，新测 `test_existing_target_done_not_overwritten` 在基线失败、在 patch 树通过） | E2 / E3 |
| C7 | 零写库 | **PASS** — patch 全文 数据目录前缀命中 0；无 SQL/写库调用（改动仅路径参数透传 + 新增单测） | E5 |
| C8 | 双树 C8 | **PASS** — C6 测试集 `^FAILED|^ERROR` 集合 diff 为空；全量套件 HEAD `5 failed, 554 passed` vs HEAD+patch `5 failed, 558 passed`（+4 = 新增 4 测全过），FAILED 集完全相同（5 条 `test_zcode_adapters.py` 常驻宿主不可用，环境预存、与本 patch 无关） | E4 |
| C9 | 报告格式 | **PASS** — 首行 `# 复核报告：DS-QA-354`；含 `## Evidence Matrix` 七列实值；结论段见文末 | 本件 |

---

## 三、红线逐条（R1–R12 + R11.1）

| 红线 | 结果 | 说明 |
|---|---|---|
| R1 数据不得造数 | 不适用 | 本单不读写行情/财务数据 |
| R2 滑点显式建模 | 不适用 | 无策略/回测改动 |
| R3 策略线不得跳步 | 不适用 | 系统线单 |
| R4 指标不得双管线 | 不适用 | 不触指标层 |
| R5 口径对齐校验 | 不适用 | 不触执行通道 |
| R6 预注册与试验次数 | 不适用 | 无策略试验 |
| R7 未提交=未交付；无实测证据不采信自述 | **PASS** | 交付件附 E1–E5 实测证据；patch 由 PM 以 `9cd2fd0` 临时落码（R11 在跑，FAIL 则按 R7 撤回）；本报告全部结论独立重跑所得，未采信开发自述 |
| R8 计划字段开仓前写入 | 不适用 | 无开仓/计划字段 |
| R9 IS 分解不得排除未成交 | 不适用 | 无 IS 分析 |
| R10 模拟盘核心数据生产层 | 不适用 | 不触模拟盘 |
| R11 角色不得越权代写复核报告 | **PASS** | 本报告由测试/质量会话独立撰写；patch 三文件均非 `复核报告-*.md`，开发未越权代写 |
| R11.1 批量更新索引逐行确认 | 不适用 | patch 未触索引/台账 |
| R12 策略线编号禁用 DS 前缀 | 不适用 | 系统线单，DS 前缀正确 |

---

## 四、约束逐条（C1–C8）

| 约束 | 结果 | 说明 |
|---|---|---|
| C1 技术栈固定 | 不适用 | 无新栈引入 |
| C2 存储口径统一 | 不适用 | 不触存储 |
| C3 指标层独立成模块 | 不适用 | 不触指标层 |
| C4 可见性分层 | 不适用 | 不触前台/后台可见性 |
| C5 IS 分析须早于实盘 | 不适用 | 不触执行状态字段 |
| C6 策略演进上限 | 不适用 | 不触策略迭代计数 |
| C7 批次与口径标签 | 不适用 | 不触数据/代码标签 |
| C8 不得引入规范外依赖 | **PASS** | patch 仅改两个脚本的路径参数透传 + 新增单测，无新依赖 |

---

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `python /tmp/qa354_indep.py`（自写沙箱：C4 route_round 透传 + C5 seal 透传/缺省回落） | C4 target=True main=False PASS；C5a target=True main=False PASS；C5b target=False main=True PASS；RESULT PASS | /tmp/qa354/E1-indep-c4c5.txt | 1798371427 | 536 | cea60007231269dc7261049e338c3bf3 |
| E2 | `[HEAD+patch] pytest tests/test_dev716_seam_gates.py tests/test_dev717_repo_root_done.py -q` + `python scripts/test_dev361_unit.py` | 12 passed；dev361 Ran 33 tests OK | /tmp/qa354/E2-patched-c6.txt | 1798371432 | 264 | 391206baaddc317601a6ad54fb4bd43c |
| E3 | `[HEAD clean f2e68bb] pytest tests/test_dev716_seam_gates.py tests/test_dev717_repo_root_done.py -q` + `python scripts/test_dev361_unit.py` | dev716 8 passed；dev717 3 failed 1 passed（基线缺口复现）；dev361 Ran 33 tests OK | /tmp/qa354/E3-head-c6.txt | 1798371436 | 757 | 0271664aeae0c15781b74c05bdc9050d |
| E4 | `[HEAD+patch] pytest tests/ -q` vs `[HEAD clean] pytest tests/ -q`，比对 `^FAILED|^ERROR` 集合 | HEAD+patch 5 failed 558 passed；HEAD 5 failed 554 passed；FAILED 集 diff 为空（5 条 zcode_adapters 常驻宿主不可用，环境预存） | /tmp/qa354/E4-fullsuite-diff.txt | 1798371440 | 995 | d908b85b4d2f117ecbd450df16732b4c |
| E5 | 干净 worktree `git apply --check` + `grep '^+++'` + `grep -c 数据目录前缀` + `md5sum` 四件与证据 5 件 | apply-check rc=0；`+++` 三行 = queue_monitor.py / queue_ticket.py / 新测；数据目录前缀命中 0；四件与证据 MD5 全对拍 | /tmp/qa354/E5-apply-md5.txt | 1798371456 | 1131 | 1266bf170afb6aff3c513d9f3df7ea6d |

---

## 六、三必答声明

- **数据口径声明**：本单不读写任何行情/财务数据；运行主库与分钟线库零访问；改动只在编排脚本的路径参数透传与新增单测。
- **指标来源声明**：本单不涉及指标计算，无盘后/实时双管线问题。
- **未成交·未执行记录声明**：本单不涉及成交/执行状态字段，无未成交·未执行记录。

---

## 七、结论

**PASS**

C1–C9 全 PASS；红线 R1–R12 + R11.1 无违反（适用项 R7/R11 均 PASS，其余不适用）；约束 C1–C8 无违反（适用项 C8 PASS，其余不适用）。T17-1/T17-2/T17-3 全部满足，patch 在干净 HEAD（`f2e68bb`）可应用、双树无新增失败、零写库、无夹带。建议放行 DS-DEV-717 进入结案评审。

> 注：本单为纯只读复核，未改码、未写库、未 commit、未碰数据域；临时产物在 `/tmp/qa354/`。
