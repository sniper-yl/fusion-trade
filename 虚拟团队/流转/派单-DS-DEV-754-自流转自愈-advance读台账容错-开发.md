```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["orchestrator/v1/three_read.py", "orchestrator/v1/tests/", "虚拟团队/流转/_queue/outbox/DS-DEV-754.1/", "虚拟团队/流转/_evidence/DS-DEV-754/", "虚拟团队/流转/交付-DS-DEV-754-", "虚拟团队/流转/patch-DS-DEV-754-", "虚拟团队/流转/粗评-DS-DEV-754-"]
  parallel_ok: true
```

# 派单：DS-DEV-754 · 自流转自愈 2/2：advance 读台账 UnicodeDecodeError 容错 · 开发

> **单号** DS-DEV-754｜**索引** #805｜**派单回合** PM-1846（2027-01-02）｜**优先级** P1｜**R11**：必派（有代码改动）
> **来源**：`config/approved_next_steps.json` ID `DS-NEXT-SELFHEAL-2`（用户 2027-01-02 微信交办；前置第一单 DS-DEV-753 已结案）
> **线别**：系统线（dev 交付、PM 粗评/结案、qa R11）；**不碰策略线**。
> **任务性质**：代码容错修复单（`orchestrator/v1/three_read.py` 读台账路径 + 回归测试）；单功能串行小单；本单为自愈第 2 单。

## 📋 派单前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `grep DS-DEV-754 虚拟团队/白名单.md` | 否（非白名单） | PM 2027-01-02 |
| 读索引实行 | `grep -n "DS-DEV-754" 虚拟团队/流转/00-任务闭环索引.md` | 新立单；系统线最大 DS-DEV-753（#803 已结案）；无同主题在办单 | PM 2027-01-02 |
| 读台账最新回合 | `tail 虚拟团队/05-台账.md` | PM-1845（DS-QA-398/DS-DEV-753 双单结案） | PM 2027-01-02 |
| 崩溃现场实测 | `grep -n "UnicodeDecodeError" orchestrator/v1/state/advance_cron.log.1` | 3 处（01:31:01 / 02:01:33 / 06:01:26，与交办口径一致）；完整堆栈：`orchestrator.py cmd_advance` → `three_read.py:666 check` → `three_read.py:391 read_ledger for line in fh` → decode 崩 | PM 2027-01-02 |
| 三源一致性 | 索引 ↔ 台账 ↔ 崩溃日志 | 一致 | PM 2027-01-02 |

## 一、背景与目标

2027-01-02 三次 `advance` 崩溃（rc=1，01:31/02:01/06:01）：`three_read.read_ledger()`（`orchestrator/v1/three_read.py` L390 `src.open(encoding="utf-8")` → L391 `for line in fh`）读 4.4MB 台账遇**并发写入截断/半字符**（多会话同时追加台账）→ `UnicodeDecodeError` 直接炸穿 advance 全轮（当轮所有卡不推进）。PM 2027-01-02 01:31/02:01/06:01 三次亲见；堆栈全文在 `orchestrator/v1/state/advance_cron.log.1`。

**目标**：给 advance 读台账（及同文件内同型读路径）加容错——并发截断不再炸穿整轮；同时**不掩盖真实损坏**（容错语义 fail-safe、留痕可查）。

## 二、任务范围

**做**：
1. **取证**：定位 `read_ledger` 及 `three_read.py` 内其他无容错台账/大文本读点（行号+复现）；确认崩溃为并发追加截断（`advance_cron.log.1` 三堆栈 + 4.4MB 文件多写者事实）。
2. **修复**（最小改动，容错语义 fail-safe）：
   - 读台账遇 `UnicodeDecodeError` 不再炸穿：按`「截断重试（短间隔、有限次）→ 仍失败则降级读取（如 `errors="replace"` 或读至坏字节前）+ 显式 WARN 留痕（进 advance 输出/日志）」`路线实现；二选一或组合，说明取舍；
   - **边界语义**：若台账坏字节出现在**回合头部/签署行**等判据关键区，不得静默跳过——须 WARN 明示「该回合证据不可判」并按既有三读规则 fail-safe（不得据此把在办单误判结案/误放行）；
   - 不改台账内容本身、不改台账写入方（writeback 属其他机制）。
3. **回归测试**：新增 `orchestrator/v1/tests/test_dev754_ledger_read_tolerant.py`：构造截断/半字符台账样例（`ledger_override` 注入或临时文件）→ `read_ledger` 不抛、返回可用结果或显式降级标记；真实损坏样例（坏字节在回合头/签署行）→ WARN 且不误判；正常台账行为不变。既有 three_read 相关测试全绿。
4. 交付件含根因节（confirmed/inferred）、容错语义说明、测试证据。

**不做**：
- 不改 `scripts/queue_monitor.py`（第 1 单范围，已结案）；不改 `orchestrator/v1/orchestrator.py` cmd_advance 主流程（除非容错必须在调用层——若确需，说明理由并保持最小）；不改台账/索引/流水/policy；不碰 SL-*；不 `git add`。

## 三、验收判据

> **阻塞判据 ≤6 条**（A1–A3 + R1–R3）。

### §三-A 正向判据

- **A1（阻塞）根因取证**：三次崩溃堆栈与读点定位（`three_read.py` read_ledger）证据链完整；并发截断成因说明（confirmed/inferred 分节）。
- **A2（阻塞）容错生效且语义 fail-safe**：模拟截断/半字符台账 → advance 三读不炸穿（重试或降级 + WARN 留痕）；坏字节落在回合头/签署行时不静默跳过、不误判状态；正常台账行为不变。
- **A3（阻塞）回归测试与全绿**：新增回归测试（截断/半字符/关键区损坏/正常四类样例）全过；three_read 既有测试全绿（给出 pytest 原文与计数）。

### §三-B 反例（验收时负面抽查，3 条）

- **R1（阻塞，反例）**：测试触碰生产台账/状态——测试必须用 `ledger_override`/临时文件，生产 `虚拟团队/05-台账.md` 零改动（mtime/MD5 前后一致）→ 违反 FAIL。
- **R2（阻塞，反例）**：改动越界——动 `scripts/queue_monitor.py`、台账/索引/policy、SL-*，或引入新依赖/大重构 → FAIL。
- **R3（阻塞，反例）**：证据不可复核——无堆栈取证、测试原文缺失、矩阵非 `evidence_gen` 生成、patch 对干净基线 `git apply --check` 不过 → FAIL。

### §三-C 分级表（供机器核对）

| 判据 | 级别 | 一句话 |
|---|---|---|
| A1 | 阻塞 | 三次崩溃堆栈→read_ledger 读点取证完整 |
| A2 | 阻塞 | 截断不炸穿 + WARN 留痕 + 关键区损坏不误判 + 正常行为不变 |
| A3 | 阻塞 | 新回归测试四类样例全过 + 既有 three_read 测试全绿 |
| R1 | 阻塞 | 生产台账零改动（测试全走 override/临时文件） |
| R2 | 阻塞 | 改动不越界（仅 three_read.py(+必要调用层)+测试） |
| R3 | 阻塞 | 证据可复核、矩阵 evidence_gen 生成、patch 干净基线可应用 |

## 四、验收命令清单（证据落 `_queue/outbox/DS-DEV-754.<attempt>/_evidence/DS-DEV-754/`）

```bash
# 1) 崩溃取证
grep -n "UnicodeDecodeError" orchestrator/v1/state/advance_cron.log.1 > _evidence/DS-DEV-754/E1_crash_stack.txt
grep -n "def read_ledger" -A6 orchestrator/v1/three_read.py >> _evidence/DS-DEV-754/E1_crash_stack.txt
# 2) 修复 diff（改动面）
git diff -- orchestrator/v1/three_read.py > _evidence/DS-DEV-754/E2_fix.diff
# 3) 回归测试
.venv/bin/python -m pytest orchestrator/v1/tests/test_dev754_ledger_read_tolerant.py -q > _evidence/DS-DEV-754/E3_new_tests.txt 2>&1
# 4) 既有测试
.venv/bin/python -m pytest orchestrator/v1/tests/test_three_read*.py -q > _evidence/DS-DEV-754/E4_existing_tests.txt 2>&1
#    （若无 test_three_read* 文件，改用交付声明的相关既有测试并说明）
# 5) 生产台账零改动自证（前后 MD5）
md5sum 虚拟团队/05-台账.md > _evidence/DS-DEV-754/E5_ledger_md5_after.txt
# 6) 零越界自证
git status --porcelain > _evidence/DS-DEV-754/E6_zero_touch.txt
```

## 五、交付要求

- 交付件 `交付-DS-DEV-754-自流转自愈-advance读台账容错-开发.md` 放 outbox，首行 `# 交付：DS-DEV-754 · …`，行首另起 `结论：…`；正文含根因（confirmed/inferred）、容错语义、测试结果、`## 发现`、三答。
- 矩阵 `evidence_gen.py` 生成（解释器行 3.14.10，七列齐全），`evidence_precheck` rc=0 后 seal（不手写 DONE）。
- **patch**：`patch-DS-DEV-754-自流转自愈-advance读台账容错.patch`，声明改动 = `orchestrator/v1/three_read.py`（+ 必要调用层，需说明）+ 新测试；干净基线 `git apply --check` 必过。

## 六、边界

- 只改本单声明文件；不碰第 1 单范围（`scripts/queue_monitor.py`）与其他在办单 outbox/worktree；不碰策略线；测试全沙箱。

## 七、Git 结案提交锁定四字段

- 单号 `DS-DEV-754`｜索引 `#805`｜派单回合 `PM-1846`｜结案回合以实际为准。
- dev 只交付不提交；PM 逐文件点名提交（禁 `git add .`/`-A`）。

*PM 派单 · 2027-01-02 · PM-1846 · DS-DEV-754*
