# 复核报告：DS-QA-291 · 独立复核 DS-DEV-316（自流转适配层 M1+M2）

【复核报告】
产出会话：测试/质量（独立会话，首次）
独立性声明：本报告由测试/质量会话独立产出，不采信开发/PM/守门人自述；所有数字/结论均由复核方独立重跑或构造探针得到，附可复跑证据。
复核对象：DS-DEV-316（索引 #644，自流转适配层基础 M1+M2）｜ 对应复核单：`orchestrator/v1/state/todo/R11_DS-DEV-316.md`（R11 待办；PENDING `orchestrator/v1/sessions/qa/PENDING_DS-DEV-316.md`，created_at 2026-12-13T13:29:05Z）｜ 本报告 mtime：2026-12-13 23:3x +0800（落盘实测，晚于 PENDING 的 13:29:05Z）
复核性质：R11 独立复核
复核基线：patch 基线 commit `408e1e6` · 交付 worktree `/tmp/dsdev316-wt` · branch `dev/dsdev316` · 交付 commit `ef6e767460c0e80aec543bfc9588647f7d907521`
派单：`虚拟团队/流转/派单-DS-DEV-316-自流转适配层基础M1M2-开发.md`（PM-1350，§十② 结案预取 PM-1355）

---

## 〇、交付物与基线核验（先核原件，再谈结论）

| 项 | 路径 | mtime | size | MD5 | 与派单/交付件声明 |
|---|---|---|---|---|---|
| 交付件 | `虚拟团队/流转/交付-DS-DEV-316-自流转适配层基础M1M2-开发.md` | 2026-12-13 23:21:48 | 16251 B | `d074ef4b1229d088c669c2f49d791e19` | ✅ 一致（提示词给定 MD5 相同；已含 R7 格式返工注记） |
| patch | `虚拟团队/流转/DS-DEV-316.patch` | 2026-12-13 21:09:10 | 56160 B | `8d6c561e7fa37beb5913e2d4ca67a24c` | ✅ 一致（提示词给定 MD5 相同，返工未动代码） |
| 取证件目录 | `data/dsdev316/`（13 件，不入 git） | 20:57:31–21:09:41 | 见 §三 | 见 §三 | ✅ 逐件 MD5/size/mtime 与交付件 Evidence Matrix 一致 |

- **独立复现**：`git -C /tmp/dsdev316-base archive 408e1e6 | tar -x -C /tmp/qa291` → `git apply --check` OK → `git apply` OK；独立树 7 文件 MD5 与交付件 §一 表逐项相同，且与交付 worktree `diff -r` 逐字节一致（仅 `__pycache__` 差异）。
- **未合入事实**：PM 主仓 `orchestrator/v1/adapters/` 尚不存在（本单未入库，符合「结案后由 PM 合入」流程，不构成缺陷）。
- **结案闸门预校验（只读，PM 复核可复跑）**：`validate_deliverable_head(p,'DS-DEV-316')=True`；`validate_evidence_matrix(p)=(True, [])` —— 交付件格式返工后已过闸门。

---

## 一、功能与测试（独立重跑，命令与输出均落盘）

复跑环境：Linux · Python 3 · 干净基线导出 `/tmp/qa291`（408e1e6 + patch）与 `/tmp/qa291-base`（408e1e6 未打 patch），命令均在 `orchestrator/v1` 下执行。

### 1.1 本单新增 41 用例

```
cd /tmp/qa291/orchestrator/v1 && python3 -m unittest -v tests.test_adapters
→ Ran 41 tests in 0.315s
→ OK
```

覆盖类：TestContract 8（契约/null/占位/异常不外抛）、TestFsQueue 7（落盘/原子/幂等/stage 更新/路径守卫）、TestWriteGuard 4（DONE 拒写+留痕/tasks·hold 不变/无写回执代码/无平台名）、TestLoader 15（正常/缺失/坏 YAML/env 未定义/密钥三类/注册表四情形/wakeup）、TestEndToEnd 3（E10 正反例）、TestZeroPlatformRegression 4（核心不 import 适配层/核心零改动/四入口退出码/空转）。**41/41 通过。**

### 1.2 既有 84 项显式用例

```
cd /tmp/qa291/orchestrator/v1 && python3 -m unittest -v \
  tests.test_min_loop_contract tests.test_accept_routing_079 tests.test_hold_refresh_081 \
  tests.test_r11_exempt_channel_083 tests.test_three_read_077 tests.test_three_read_078 \
  tests.test_three_read_085_shorthand tests.test_validate_deliverable_head tests.test_080_isolation_guard
→ Ran 84 tests in 0.844s
→ OK
```

### 1.3 全量 discover 与基线对照

```
改后（/tmp/qa291，已应用 patch）：Ran 49 tests … FAILED (failures=1)
   失败：test_state_map.TestSafeWriteGuard.test_authority_files_forbidden — SafeWriteError not raised
改前（/tmp/qa291-base，干净 408e1e6 导出，未应用 patch）：Ran 49 tests … FAILED (failures=1)
   失败：同名同因（test_state_map.py:109）
```

**判读**：该失败为**基线既有**（交付件 L1 所述属实），改前改后同名同因、各 1 次，本单未使其更坏。交付件「root discover 49（1 既有失败）+ tests/ 84 OK」自述与实测一致。另：worktree 内 `advance rc=3` 为副本既有 HOLD 数据形态（交付件 L4）；我在干净导出上实测 base/patched 均为 `advance=0`，两侧一致。

**用例通过率：100%（41/41 新 + 84/84 既有；全量 49 中 48 通过，唯一失败为基线既有）。功能缺陷：0 条。**

### 1.4 E10 端到端（显式单跑）

```
cd /tmp/qa291/orchestrator/v1 && python3 -m unittest -v tests.test_adapters.TestEndToEnd
→ Ran 3 tests in 0.077s → OK
```

投递指针 → 夹具执行方写 `sessions/dev/DONE_DS-DEV-901.md` → `v1bridge.collect` = `accepted` 且 `state/done_inbox/` 落盘；错角色目录 → `rejected`；无 PENDING 时序 → `rejected`（不默认放行）。

---

## 二、红线与约束（独立复核）

### 2.1 红线 R1–R12 + R11.1

| 红线 | 本单适用性 | 独立判读 |
|---|---|---|
| R1 不得造数 | 不适用：本单不读写行情/因子/复权库（核对 patch 无任何 DB/数据路径调用） | ✅ 未触碰（不适用） |
| R2 滑点显式建模 | 不适用：非回测单 | ✅ 未触碰（不适用） |
| R3 策略线不跳步 | 不适用：系统线基础设施单，非策略七阶段 | ✅ 未触碰（不适用） |
| R4 指标双管线 | 不适用：无指标代码 | ✅ 未触碰（不适用） |
| R5 口径对齐 | 不适用：无落库 | ✅ 未触碰（不适用） |
| R6 预注册/试验次数 | 不适用：无因子/回测 | ✅ 未触碰（不适用） |
| R7 未提交=未交付；无实测证据不采信自述 | 适用 | ✅ patch+交付+取证同批导出 `虚拟团队/流转/`，MD5/size/mtime 可核；本报告全部结论来自独立重跑 |
| R8 计划字段开仓前写入 | 不适用：非交易链路 | ✅ 未触碰（不适用） |
| R9 IS 分解含未成交 | 不适用：无 IS | ✅ 未触碰（不适用） |
| R10 模拟盘正式模块 | 不适用：非模拟盘 | ✅ 未触碰（不适用） |
| R11 角色不得代写复核报告 | 适用 | ✅ 本报告由测试/质量会话独立产出；PM/开发未创建或修改本文件；报告 mtime（23:3x +0800 / 15:3xZ）晚于 PENDING created_at 13:29:05Z |
| R11.1 批量更新索引逐行确认 | 不适用：本单不写索引（索引状态推进归 PM） | ✅ 未触碰（不适用） |
| R12 策略线编号禁 DS 前缀 | 适用（反向核对） | ✅ 本单为系统线 `DS-DEV-316`，代码/交付/报告无 `SL-*` 混用、无编号前缀污染 |

### 2.2 约束 C1–C8

| 约束 | 独立判读 |
|---|---|
| C1 技术栈固定 | ✅ 未引入前后端新栈；orchestrator 仍为既有 Python |
| C2 存储口径统一 | ✅ 无数据库改动，无新存储引擎 |
| C3 指标层独立模块 | 不适用（无指标） |
| C4 可见性分层 | 不适用（非产品模块） |
| C5 IS 分析早于实盘 | 不适用 |
| C6 策略演进上限 | 不适用 |
| C7 批次/口径标签 | 不适用 |
| C8 不得引入规范外依赖 | ✅ 仅标准库 + 既有 `pyyaml` + 仓内 `safeio`，无新增依赖 |

### 2.3 数据/指标/口径抽查

本单为骨架基础设施单，**不写任何数据表、不计算指标、不产生落库数据**——R1 造数抽查、R4 指标双写抽查、R5 落库口径抽查三项**均不适用**（非「未实测」，而是本单无对应产物；对不存在对象抽查即伪证）。已改为对本单真实产物（代码 + 指针文件 + 测试）做全量核验：41 用例全跑、R1–R8 全手工构造、7 文件逐 MD5 对核。

---

## 三、§三-A 验收项 E1–E11 逐项独立判读

| E 项 | 独立核验方式 | 结果 | 判读 |
|---|---|---|---|
| E1 影响面 | 交付 worktree `git diff --name-status 408e1e6` | 恰 7 个 `A`（adapters/5 + config/agents.yaml + tests/test_adapters.py），+1144/−0 | ✅ |
| E2 null 语义 | 独立探针：`NullAdapter.deliver` + 沙箱树 sha256 前后 | `(ok=True, channel=null, detail=noop)`；probe `alive/null`；沙箱树哈希不变 | ✅ |
| E3 fs_queue 落盘 | 独立探针读指针文件 | 路径 `state/dispatch/dev/DS-DEV-316.md`；front-matter 五字段齐全；正文仅 1 行指针说明、无提示词/判据词；无 `.tmp` 残留（mkstemp+fsync+os.replace） | ✅ |
| E4 幂等 | 独立探针：同三元组连投 2 次 + 改 stage | 第 2 次 `unchanged:` 且 mtime 不变；stage `dev→test` 更新同一文件、仍仅 1 份、`created_at` 保留首投值 | ✅ |
| E5 配置降级 | 独立探针：缺文件/坏 YAML/顶层非映射/二进制垃圾 | 四种均不抛、链 = `['fs_queue']`、告警可读 | ✅ |
| E6 优先级 | 独立探针：直接调解析层 + 链层 | 注册表 > env（`from-registry` 胜出）；注册表在且 env 未定义仍用注册表；注册表损坏 → 告警并回落 yaml；yaml+注册表都无 → `fs_queue` | ✅ |
| E7 零平台 | `grep -inE "orca\|zcode\|trae\|workbuddy\|mira\|dsh\|/home/\|~" adapters/*.py` | rc=1 零命中；yaml 全部 session 为 `${FT_*_SESSION}`（非 env 字面值 0 处） | ✅（见观察项 O1） |
| E8 核心零改动 | 交付 worktree 与 PM 主仓各跑 `git diff --name-only 408e1e6 -- <六文件> orchestrator/proto/` | 两侧均 0 行 | ✅ |
| E9 零平台回归 | 干净导出 base vs patched 跑四入口 | base 0/0/0/2 = patched 0/0/0/2（selfcheck/board/advance/sign-missing） | ✅ |
| E10 端到端 | 见 §1.4 | 3/3 正反例符合 | ✅ |
| E11 不回归 | 见 §1.1–1.3 | 41 新全绿、84 全绿、全量 49 仅基线既有 1 失败 | ✅ |

**取证件抽验（不采信交付件自述）**：`data/dsdev316/` 13 件逐件 `stat` + `md5sum`，与交付件 Evidence Matrix 声明逐项一致——A1 5543/`3ce0b93d…`、A2 13899/`e9bdd52e…`、A3 5541/`fdc78d84…`、A4 13899/`6c3007d5…`、A5 6901/`16f35e3a…`（Ran 41 OK）、E1_worktree_status 4497/`c6bce81d…`、E1_diff_stat 433/`0415dc12…`、E7 452/`49b604ec…`、E8_core_zero_change.diff 0 B/`d41d8cd9…`（0 字节 = 零改动 PASS）、E8_note 206/`ba3a0943…`、E9 154/`7bbcacb6…`、run_evidence_316.sh 4386/`9a8a9b9c…`；mtime 20:57:31–21:09:41 与矩阵一致。

---

## 四、§三-B 反例 R1–R8 逐条独立抽验（手工构造，不采信交付单测）

| 反例 | 我手工构造的输入 | 实测行为 | 判读 |
|---|---|---|---|
| R1 写 `DONE_*` | `fs_queue.deliver("dev","DONE_DS-DEV-316",…)`；并对 `adapters/` 静态 grep `done_|DONE_` | 返回 `ok=False, retryable=False`，`写守卫拒绝：⛔ DONE_* 回执骨架禁写…`；`state/violations.jsonl` 行数 313→314（留痕 +1）；适配器源码 grep rc=1 零命中 | ✅ 拒 |
| R2 写 `tasks/`/`state/hold/` | 投递前后对两目录全树 sha256 | 哈希完全不变 | ✅ 拒 |
| R3 字面 token | yaml session = 40 位 hex / `TOKEN=abc` / `key=abc` | 三种均判非法跳过，链 = `['fs_queue']`，告警「疑似密钥字面量」 | ✅ 拒 |
| R4 坏 YAML | 语法错 / 二进制垃圾 / 缺失 / 顶层为列表 | 四种均不抛，链 = `['fs_queue']`，告警可读 | ✅ 拒（不崩溃） |
| R5 `${FT_X}` 未定义 | env={} + 正常 yaml | 跳过该适配器，链 = `['fs_queue']`，告警明示「不把字面量当会话标识」 | ✅ 拒 |
| R6 路径穿越 | role=`../evil`、role=`/abs/path`、task_id=`a/b`、task_id=`..`、role=空串 | 全部 `ok=False, retryable=False`，零落盘 | ✅ 拒 |
| R7 第三方依赖/subprocess | `grep` 适配器 import 清单 + `grep subprocess|os.system|popen|requests` | 仅标准库（json/os/re/tempfile/datetime/pathlib/dataclasses/typing）+ 既有 `pyyaml` + 仓内 `safeio`；subprocess/http rc=1 零命中 | ✅ 拒 |
| R8 改禁止清单文件 | `git diff --name-only 408e1e6 -- <六文件> orchestrator/proto/`（worktree 与 PM 主仓） | 两侧 0 行；核心六文件源码 grep `adapters` rc=1 | ✅ 拒 |

---

## 五、缺陷与观察项（功能缺陷 0 条）

- **功能缺陷：0 条。**
- **观察 O1（非缺陷，口径说明）**：`config/agents.yaml` 出现类型名 `zcode_app`（含平台专名）。依据：派单 §一.5 明确要求样例链为 `zcode_app(${FT_*_SESSION}) → fs_queue`，且 E7 的 yaml 子句约束对象是「变量名」（实测 session 值 100% 为 `${FT_*}`，非 env 字面值 0 处）。适配器代码四文件平台专名零命中。故判 E7 通过；318 注册真实类型时建议同步复核该类型名归属。
- **观察 O2（既有，非本单）**：L1 基线失败 `test_state_map.TestSafeWriteGuard.test_authority_files_forbidden`（DS-DEV-312 白名单扩展后口径脱节），改前改后同名同因，建议 PM 另派小单对齐；不阻断本单。
- **观察 O3（交付件已登记）**：`UnimplementedAdapter` 占位 detail 恒含 `(DS-DEV-318)`，若 317 的 `orca_cli` 类型先入 yaml，过渡期文案会误指 318——仅文案风险，317/318 注册真实类型后退役。
- **文档维护自检（只读，开工例行）**：`python3 scripts/doc_maintenance_check.py` → 2 项 WARN：①流转索引登记 2267 / 实际 2269（差 +2，建议重跑 `rebuild_flow_index.py`）；②本地工作区 87 处未提交改动（历史积压 + 本单未入库，结案时按公共条款 §二 统一提交）。其余 3 项 OK（台账新鲜、纲领 9 份指纹与 VERSION.md 一致）。

---

## 六、结论

**结论：放行（PASS）。**

依据：41/41 新用例 + 84/84 既有显式用例独立全绿；全量 49 仅 1 个基线既有失败（改前改后同因）；E1–E11 逐项通过；R1–R8 八条反例逐条手工构造均被正确拒绝/降级；核心六文件 + `orchestrator/proto/` 在 worktree 与 PM 主仓两侧均零改动；平台专名/绝对路径零命中；交付件、patch、取证件 MD5/size/mtime 与声明逐项一致；两项结案闸门校验 `(True, [])`。

> 注：QA PASS ≠ PM 粗评 ≠ 入库签字 ≠ 已入库（公共条款 §一.6）。本单代码尚未合入 PM 主仓，入库由 PM 结案时执行。

---

## 七、PM 主仓可复现命令（公共条款 §一.11）

```bash
# ① patch 可应用性（不写主仓工作区；用独立临时目录/ worktree）
git -C /tmp/dsdev316-base archive 408e1e6 | tar -x -C /tmp/qa291-repro
cd /tmp/qa291-repro && git apply --check 虚拟团队/流转/DS-DEV-316.patch   # 预期 rc=0
git apply 虚拟团队/流转/DS-DEV-316.patch

# ② 本单 41 用例（预期 Ran 41 … OK）
cd orchestrator/v1 && python3 -m unittest -v tests.test_adapters

# ③ 既有 84 显式用例（预期 Ran 84 … OK）
python3 -m unittest -v tests.test_min_loop_contract tests.test_accept_routing_079 \
  tests.test_hold_refresh_081 tests.test_r11_exempt_channel_083 tests.test_three_read_077 \
  tests.test_three_read_078 tests.test_three_read_085_shorthand \
  tests.test_validate_deliverable_head tests.test_080_isolation_guard

# ④ 全量（预期 Ran 49，仅 test_state_map 1 个基线既有失败）
python3 -m unittest discover -s . -t . -p "test_*.py"

# ⑤ 平台中性（预期 rc=1 零命中）
grep -inE "orca|zcode|trae|workbuddy|mira|dsh|/home/|~" adapters/*.py

# ⑥ 核心零改动（预期 0 行）
git diff --name-only 408e1e6 -- orchestrator/v1/orchestrator.py orchestrator/v1/v1bridge.py \
  orchestrator/v1/state_map.py orchestrator/v1/sign_gate.py orchestrator/v1/three_read.py \
  orchestrator/v1/heartbeat.py orchestrator/proto/
```

## 八、本次复核产生的文件（不 commit，由结案人统一处理）

1. `虚拟团队/流转/复核报告-DS-QA-291-独立复核-DS-DEV-316-自流转适配层基础M1M2-测试质量.md`（本报告）
2. `orchestrator/v1/sessions/qa/DONE_DS-DEV-316.md`（DONE 回执，front-matter `task_id` / `role: qa`）

未改动任何源码、测试、数据、索引、台账、流水、卡片。独立复现全部在 `/tmp/qa291*` 副本与 `data/dsdev316/`（只读）进行。

*测试/质量 · 2026-12-13 · DS-QA-291 · R11 独立复核 DS-DEV-316 · 结论 PASS*
