```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["scripts/flow_append.py", "orchestrator/v1/tests/test_dev749_flow_append.py", "虚拟团队/流转/"]
  parallel_ok: true
```

# 派单：DS-DEV-749 · flow_append.py 快照脏值 TypeError 修复（防御性归一 + 沙箱可测） · 开发

> **单号** DS-DEV-749｜**索引** #791｜**派单回合** PM-1829（2027-01-01）
> **派发角色** 项目经理｜**承接角色** 开发｜**任务性质** 缺陷修复（健壮性 + 单测）｜**立单时间** 2027-01-01 22:4x CST｜**优先级** P1
> **来源**：台账登记 **PM-1824**（DS-DEV-748 派单回合）起多回合实测：`flow_append.py` 每次运行即 `TypeError`，流水行长期手工补（PM-1826/PM-1827 回合均手工补 2 行）。
> **R11**：**适用**（改运行时脚本 + 单测，须独立复核；复核单号派复核时按实测最大号取）。

## 📋 派单前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `grep DS-DEV-749 虚拟团队/白名单.md` | 否（非白名单） | PM 2027-01-01 |
| 读索引实行 | `grep -n "DS-DEV-749" 虚拟团队/流转/00-任务闭环索引.md` | 新立单；系统线最大 DS-DEV-748 / #790（已结案）；无同主题在办单 | PM 2027-01-01 |
| 读台账最新回合 | `grep -oE "^## 回合 PM-[0-9]+" 虚拟团队/05-台账.md \| tail -1` | PM-1828（准星：DS-QA-345 结案对齐）；缺陷登记源 PM-1824 | PM 2027-01-01 |
| 交付件/报告 mtime | 本单为新派发，尚无交付件 | 不适用 | PM 2027-01-01 |
| 缺陷实测（三源之一） | `.venv/bin/python scripts/flow_append.py --回合 PM-9999` | `TypeError: cannot use 'dict' as a set element`（`flow_append.py:88`）；脏值源 `虚拟团队/流转/.flow_snapshot.json` 键 `744` 值为 `{"status": "已派发", "updated": ...}`（快照 532 条中 1 条 dict、531 条 str） | PM 2027-01-01 |
| 三源一致性 | 索引（无同主题单）↔ 台账（PM-1824 登记）↔ 实测复现 | 一致 | PM 2027-01-01 |
| 冲突检查 | `./scripts/pre_dispatch_check.sh DS-DEV-749` | 见派单状态行（rc=0 才发） | PM 2027-01-01 |
| G-4 取件指纹 | `fingerprint_check.py verify-dispatch --tid DS-DEV-749` | SKIP（新派发无 outbox 取件指纹表） | PM 2027-01-01 |
| 并行性 | 本单只改 `scripts/flow_append.py` + 新增 1 测试文件；与在办单（dev715/dev721/done_stage_352/receipt_lifecycle 等测试文件）无路径交集 | 无写冲突，可并行（`parallel_ok: true`） | PM 2027-01-01 |

## §零 前置状态核实确认

- [x] 白名单检查通过（非白名单）
- [x] 索引实行已读：无同主题单，最大 DS-DEV-748 / #790
- [x] 台账最新回合已读：PM-1828；缺陷在 PM-1824 起多回合留痕
- [x] 缺陷实测复现（TypeError + 脏值定位）
- [x] 三源一致性确认：一致
- [x] 冲突检查通过（SYS-10，rc=0 才发）
- [x] hm_map 检查：不涉及
- [x] 判据数 6（A1–A3 + R1–R3，全阻塞，≤6），`dispatch_criteria_check` PASS

## §一 任务目标与接口契约

**目标**：修复 `scripts/flow_append.py` 因快照脏值（value 为 dict）崩溃的缺陷，使「索引状态 diff → 自动追加 01-任务变更流水.md」恢复可用；同时保证同类脏值未来不再使脚本崩溃（fail-soft + 归一），且行为可用沙箱测试验证。

**根因（已实测定位，实现照此修，不必重新定位）**：
- `parse_index()` 返回 `{tid: str}`；`load_snapshot()` 直接 `json.load`；
- 快照 `虚拟团队/流转/.flow_snapshot.json` 存在外来格式条目（键 `744`，值为 dict `{"status": ..., "updated": ...}`，2026-12-29 15:45 写入，写入方不明）；
- `main()` 第 88 行 `old_s in VALID`：dict 不可哈希 → `TypeError`，脚本任何一次运行（含 `--snapshot` 以外的正常路径）必崩。

**实现要求**：
1. **加载归一（fail-soft）**：`load_snapshot()` 后对每个 value 归一——str 原样；dict 取 `value.get("status")`（且须 ∈ VALID 才保留，否则视为无效丢弃）；其他类型丢弃。被归一/丢弃的条目打印一行 WARN（`WARN 快照条目归一: <tid> <原值类型>`），不中断。
2. **保存归一**：`save_snapshot()` 只写 str 值（杜绝脏值再入）。
3. **路径可注入**：三个路径常量（INDEX/FLOW/SNAP）支持环境变量覆盖（如 `FT_FLOW_INDEX` / `FT_FLOW_FILE` / `FT_FLOW_SNAP`，缺省仍为现值），使测试可在 `tempfile` 沙箱跑全流程，不碰生产 `虚拟团队/流转/`。
4. **行为不变**：diff 判定、追加格式（五列流水行）、`--snapshot` 基线模式、无变化时不追加——语义均保持现状；不引入第三套状态词表（VALID 维持现状）。

**新增测试** `orchestrator/v1/tests/test_dev749_flow_append.py`（沙箱内，覆盖 §三 全部判据场景）。

## §二 范围与实现边界

- **只改** `scripts/flow_append.py` + 新增 `orchestrator/v1/tests/test_dev749_flow_append.py`。
- **不得改**：`虚拟团队/流转/.flow_snapshot.json` 生产快照（脏值 `744` 保留原样，由修复后的脚本自然归一吸收；本单不手改数据）；`00-任务闭环索引.md` / `01-任务变更流水.md`；其他任何脚本。
- **禁写**生产库 / `data/`；**禁动**策略线文件与在办单 outbox/worktree。
- **回退**：单文件 revert 即回退（无数据/协议变更）。

## §三 验收门槛

### §三-A 正向门槛

- **A1（阻塞）**：脏快照不崩——快照含 dict 值条目（复刻 `744` 形态）时，`flow_append.py --回合 PM-TEST` 在沙箱正常完成：打印 `WARN 快照条目归一` 行，rc=0，diff/追加行为与 str 条目一致（dict 条目按 `status` 字段参与 diff）。
- **A2（阻塞）**：正常 diff→追加——沙箱内索引基线 快照A→索引B 出现状态变化（如 已派发→待复核）时，流水文件按五列格式追加对应行、内容含 `→` 与回合号；二跑（快照已更新）输出「无状态变化，流水未追加。」且流水文件字节不变（幂等）。
- **A3（阻塞）**：保存归一——任何一次运行后重写的快照文件全部 value 为 str；`--snapshot` 基线模式行为不变（rc=0、不追加流水）。

### §三-B 反例门槛（必填，≥3 条）

- **R1（阻塞，反例）**：不碰生产区——测试全程在 tempfile 沙箱（环境变量注入路径）；生产 `虚拟团队/流转/.flow_snapshot.json` / `01-任务变更流水.md` / `00-任务闭环索引.md` 字节不变（交付时给出运行前后 MD5 对照）。
- **R2（阻塞，反例）**：无效脏值不复活——快照 value 为 dict 但缺 `status`、或 status ∉ VALID、或 value 为 list/int 时，条目被丢弃（带 WARN），脚本不崩、不把无效值当状态写入流水。
- **R3（阻塞，反例）**：不引入第三套状态词表、不改追加行格式——`VALID` 集合与流水行五列格式与修复前逐字一致（`grep` 对照：VALID 定义行 diff 为空；追加行格式 f-string 除归一处外 diff 为空）；`parse_index()` 解析逻辑不改（两块表 + `## ` 截断语义保持）。

### §三-C 判据上限、验收命令清单、预算与澄清（05 §十五）

**判据上限**：阻塞判据 **6 条**（A1–A3 + R1–R3，反例计入，=6 未超限；单功能不拆单）。

**判据分级与验收命令清单（逐条可执行原文，PM 亲跑用）**：

| 判据 | 级别 | 验收命令（可执行原文） | 期望 rc/输出 |
|---|---|---|---|
| A1 | 阻塞 | `.venv/bin/python -m pytest orchestrator/v1/tests/test_dev749_flow_append.py -q -k "dirty or dict"` | rc=0；≥2 passed（脏快照归一 + WARN 断言） |
| A2 | 阻塞 | `.venv/bin/python -m pytest orchestrator/v1/tests/test_dev749_flow_append.py -q -k "append or idempotent or diff"` | rc=0；≥2 passed（追加 + 幂等 + 无变化不追加） |
| A3 | 阻塞 | `.venv/bin/python -m pytest orchestrator/v1/tests/test_dev749_flow_append.py -q -k "snapshot or save or baseline"` | rc=0；≥1 passed（保存后全 str 值 + 基线模式） |
| R1 | 阻塞（反例） | 交付件 §Evidence Matrix 内给出生产三文件 MD5 前后对照（`md5sum 虚拟团队/流转/.flow_snapshot.json 虚拟团队/流转/01-任务变更流水.md 虚拟团队/流转/00-任务闭环索引.md` 开跑前+交付前各一次） | 前后 MD5 三对全等 |
| R2 | 阻塞（反例） | `.venv/bin/python -m pytest orchestrator/v1/tests/test_dev749_flow_append.py -q -k "invalid"` | rc=0；≥1 passed（缺 status/非法 status/非 dict-str 类型丢弃不崩） |
| R3 | 阻塞（反例） | `git diff -- scripts/flow_append.py \| grep -E "^[+-].*(VALID|五列\|\| {dt} \|)" \| wc -l` + `git diff --stat -- scripts/flow_append.py` | VALID/格式行 0 改动；diff 仅归一/路径注入/测试相关 hunks |

**证据生成器（硬要求）**：交付件 `## Evidence Matrix` 由 `scripts/evidence_gen.py` 实跑生成（命令清单 JSON + artifact 产物 + `解释器` 七列行 `3.14.10`），禁手写矩阵；seal 前 `evidence_precheck.py` rc=0。

**预算**：≤80 万 token / 墙钟 ≤2h；打回上限 2 次。**澄清**：口径含糊按 05 §十五.5 在交付件 `## 澄清` 栏提问，保守口径先行。

## §四 结论分档

- **PASS**：A1–A3 + R1–R3 全过、测试全绿、patch 仅含列明 2 文件、Evidence Matrix 机检通过。
- **PASS_WITH_CAVEAT**：实质全过，仅形式/描述类瑕疵（受理人就地补齐，不返工）。
- **FAIL**：任一阻塞判据未过、改到范围外文件、手改生产快照/流水/索引。

## §五 执行约束

- 🐍 Python 一律 `.venv/bin/python`，禁裸 `python3`/`python`。
- 测试全程 tempfile 沙箱，禁写生产 `虚拟团队/流转/` 与 `orchestrator/v1/state/`。
- 不 `git add`/`commit`；patch 用 `git diff` 产出（`patch-DS-DEV-749-*.patch`，仅 2 文件），PM 结案时点名提交。
- 交付件含三必答、覆盖范围声明（覆盖了什么/没覆盖什么）。

## §六 交付物与取证

- 交付件 `虚拟团队/流转/交付-DS-DEV-749-flowappend快照脏值TypeError修复-开发.md`（Evidence Matrix 生成器生成、三必答、亲跑命令+输出+rc）。
- `patch-DS-DEV-749-flowappend快照脏值TypeError修复.patch`（仅 2 文件）。
- 证据目录 `虚拟团队/流转/_evidence/DS-DEV-749/`（命令清单 JSON、各判据产物、matrix.md、生产三文件前后 MD5 对照）。

## §七 零越权边界

- 不碰生产库/`data/`/策略线/索引/台账；不改除列明 2 文件外任何代码；不手改 `.flow_snapshot.json` 脏值；不动在办单 outbox/worktree。
- 范围外缺陷记交付件 `## 发现`，不顺手修。

## §八 依据

- 缺陷登记：台账 PM-1824 起多回合「flow_append.py TypeError 缺陷仍在（PM-1824 已登记）」；PM-1827 实测复现（`flow_append.py:88` TypeError、快照键 `744` dict 脏值）。
- `scripts/flow_append.py`（parse_index/load_snapshot/save_snapshot/main，41/101 行）；`虚拟团队/纲领/05-公共条款.md` §十五；`scripts/dispatch_template.md` §三/§十。

## §十 Git 结案提交锁定

- **归属线**：系统线（结案人 = PM）。
- **预取编号**：本线当前最大 PM-1828；本单派单回合 **PM-1829**；结案回合计入结案时回合。
- **结案提交锁定四字段**：单号 `DS-DEV-749`｜索引 `#791`｜派单回合 `PM-1829`｜结案回合以实际为准。
- 开发只交付不提交；PM 逐文件点名提交（禁 `git add .`/`-A`）。

*PM 派单 · 2027-01-01 · PM-1829 · DS-DEV-749*
