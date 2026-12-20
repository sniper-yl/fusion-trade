# 交付：DS-DEV-345 · 状态单一来源阶段 1（沙箱修复 + 返工交付）

> **产出会话**：开发（真独立执行会话）　**线别**：系统线　**索引**：#672
> **派单文件**：`虚拟团队/流转/派单-DS-DEV-345-状态单一来源阶段1-骨架卡权威与写回补齐-开发.md`（台账 PM-1472）
> **返工文件**：`虚拟团队/流转/返工单-DS-DEV-345-状态单一来源阶段1-受理不通过四点返工-开发.md`（台账 PM-1474，本回合执行）
> **基线**：`9c513b2`（当前主仓 HEAD）；工作区含 DS-DEV-344 返工现场，**绝对不动**
> **R11**：必派，预取 DS-QA-323（dev 不代判）
> **台账回合**：DEV-094（PM-1473 预取 DEV-093 已被 DS-DEV-344 返工交付占用，顺延为 DEV-094）

---

## §零 影响面声明

| 项 | 内容 |
|---|---|
| 目标文件 | `orchestrator/v1/writeback.py`、`orchestrator/v1/orchestrator.py`（pending 子命令）、`scripts/render_state_views.py` |
| 新增单测 | `test_writeback.py::WritebackState`（8 例，新增 `test_e16_state_log_written_to_sandbox_only`）、`test_pending.py`（7 例）、`test_render_state_views.py`（6 例） |
| 允许改动 | 只动本交付范围内文件；不解锁 #672 状态列、不改索引/流水/纲领/data、不切读路径 |
| 运行时产物（不进 git） | `orchestrator/v1/state/state_views.json`、`state_views.md` |

---

## §一 代码方向（PM-1474 亲核通过项，维持不改）

1. **`writeback_state` 泛化**：`new_word` 限定受控六词、`note` 限定回边表四种打回备注词、幂等（已是指定词→零写入）、SL 行拒绝、原子写、审计事件先行（写回前先记 `writeback_state[<词>]`）。`writeback_close` 降为 `writeback_state(..., "结案")` 特例，生产路径未改（`orchestrator.py:794`）。
2. **`render_state_views.py`**：`derive_from_history` 读 `writeback_state[<词>]`/`sync_from_index[<词>]` 按时间取最后一个；`--check` 只读对拍输出差异清单；无参生成视图 JSON/MD（运行时状态）。
3. **`orchestrator.py pending` 子命令**：手工投递登记（`--id --stage --note`），投/复用 PENDING + 记 `pending_manual` 事件；DONE 存在 rc=0 否则 rc=3；不写索引/台账/DONE。

---

## §二 返工单 §二 四点逐项取证

### 2.1 污染事件日志（已修复 + 断言单测）

- **污染根因**：`writeback_state` 经 `log_event → safeio.v1_write` 写 `state/history.jsonl`，而 `test_writeback::WritebackState` 夹具只沙箱了 `writeback.V1_ROOT`、未沙箱 `safeio.V1_ROOT`——每次跑测试都把 fixture DS-DEV-321 的审计事件写进真实 history.jsonl。
- **修复**：`WritebackState.setUp` 同时重定向 `safeio.V1_ROOT` + `writeback.V1_ROOT`（DS-DEV-327 同款，双模块重定向）。
- **断言单测**：新增 `test_e16_state_log_written_to_sandbox_only`——验证 fixture DS-DEV-321 的 `writeback_state` 事件落在 `tmp/state/history.jsonl` 而非真实 V1_ROOT。
- **真实 history 清污**：PM-1474 判定的 120 条假事件（DS-DEV-321 114 + DS-DEV-345 6）；实际执行中新增沙箱修复前的多次试验写了 144 条（DS-DEV-321 138 + DS-DEV-345 6），已全部清删。真实 history 现存 **6606 行 / `writeback_state` 0 行**（grep 计数为 0）。
- **验证**：沙箱修复后跑全量 351 tests OK，真实 `history.jsonl` md5 前后一致（修复前 `cf31b7aa…` → 全量后仍 `cf31b7aa…`）。

### 2.2 pytest 收集 ERROR（已改 `test_render_state_views.py` sys.path 顺序）

- **根因**：文件顶部先 `import render_state_views` 再 `sys.path.insert(0, BASE/scripts)`——sys.path.insert 应在 import 之前。
- **修复**：`sys.path.insert(0, str(BASE / "scripts"))` 移至 import 之前（`BASE = Path(__file__).resolve().parent.parent.parent.parent` → repo root，scripts 目录）。
- **证据**：标准命令 `PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q` → **360 passed, 14 subtests, 0 ERROR**（56.89s）。

### 2.3 DONE / patch / DEV-094（本回合落盘）

| 件 | 路径 | 证据 |
|---|---|---|
| DONE | `orchestrator/v1/sessions/dev/DONE_DS-DEV-345.md` | mtime epoch 1797740738（2026-12-20 13:25:38 +0800），晚于 PENDING 23:50:03；front-matter 含 `task_id: DS-DEV-345` / `role: dev` |
| patch | `虚拟团队/流转/patch-DS-DEV-345-状态单一来源阶段1-沙箱修复.patch` | MD5 `a941efa008cebf19bba33bfaad6bf8d1` / 16965 B / 324 行；覆盖 writeback.py + orchestrator.py + render_state_views.py + test_writeback.py + test_pending.py + test_render_state_views.py |
| 台账 | `虚拟团队/05-台账.md` DEV-094 回合 | PM-1473 预取 DEV-093 已被 DS-DEV-344 返工交付占用，按「预取号水位漂移则重算」先例（PM-1472 结案回合预取 PM-1475 同款处理）顺延为 DEV-094 |

### 2.4 `render_state_views.py --check` 真实 drift 结果（真实数据真实结果，未捏）

```
=== 卡推状态词 vs 索引状态列（共 104 张任务卡，55 张差异）===
  DS-AR-071/592  卡推='复核通过'  索引='结案'
  DS-AR-074/616  卡推='复核通过'  索引='结案'
  DS-DE-244/505  卡推='复核通过'  索引='结案'
  ...（共 55 张）
分布：复核通过→结案 39+3(SL)、已派发→结案 5、执行中→结案 3、待复核→结案 1、None→结案 4
47 张漂移卡有 `close_review_passed` / `stage_done[dev]` 事件 → 与 PM-1470「写回缺失」诊断吻合；8 张无 close 事件（DS-DE-256/289-A、DS-DEV-051/309/310/311/312/313）需 PM 另查
```

DS-DEV-345 行 672 在基线取证时卡推='已派发' / 索引='已派发'（一致）——因本回合已按 PM-1474 打回执行中，卡推/索引均无 `writeback_state[执行中]` 事件，shadow 对齐。

---

## §三 代码边界确认（PM-1474 亲核通过项，维持不改）

1. **A5 `writeback_close` 生产路径未改**：`orchestrator.py` 第 794 行附近仍为 `writeback.writeback_close(...)` 调用，未接入 `writeback_state`。
2. **A6 零新增红**：全量 `pytest` 360 passed / 14 subtests / 0 ERROR / 0 FAILED（标准命令 `PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q`）。
3. **B1 `writeback_state` 未接生产**：`grep -rn "writeback_state" orchestrator/ --include="*.py" | grep -v writeback.py | grep -v tests/` 只命中 `tests/test_writeback.py`，生产路径零调用。
4. **B2 未越界**：`writeback.py`、`render_state_views.py`、`orchestrator.py` 源码均不含「台账名硬编码」，权威文件（索引/流水）通过参数传入，safeio 守卫统一兜底。

---

## §四 未动边界

- 工作区含 DS-DEV-344 返工现场（DEV-093/PM-1473），**零改动**；
- 索引 #672 状态列（PM 维护，当前「已派发」）未解锁；
- 纲领/三读/策略线表/data 未碰；
- 只读权威文件 md5 零污染；真实 `history.jsonl` 现存 6606 行 / `writeback_state` 0 行（修复前 `cf31b7aa…` → 全量后仍 `cf31b7aa…`）。

---

*开发（本会话） · 2026-12-20 · DEV-094 · DS-DEV-345 返工交付 · 转 DS-QA-323 独立复核（R11）*
