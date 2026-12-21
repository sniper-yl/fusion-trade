# 派单：DS-DEV-329 · writeback.py:_atomic_write 加固 `guard_write`（DS-DEV-328 O4 落地）

> **单号**：DS-DEV-329
> **索引**：#654
> **台账回合**：PM-1376（派单）
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：新派单（writeback 路径守卫加固：`_atomic_write` 路由 `safeio.guard_write()` 内容校验；**唯一允许改 `writeback.py` 的单**，其余核心六文件零改动）　**立单时间**：2026-12-14
> **优先级**：P1
> **上游来源**：DS-DEV-328 结案评审 CAVEAT「O4 writeback 绕行：`writeback.py:64-77` 原子写只走 `_guard`、绕过 `guard_write`，另立单」；DS-DEV-319 结案评审 C2 同项登记
> **前置**：DS-DEV-328 已结案入库（`125f7e3`，含 `safeio.py` 内容校验段）；`writeback.py` 仍为基线 `125f7e3`，`_atomic_write` 未改

---

## §零 派单前置状态核实

- [x] 索引行已读：系统线末行 #653（DS-DEV-328，结案），本单 #654 新建
- [x] 台账回合已读：末尾 PM-1375（三单结案代码合入校正），无本单执行回合
- [x] 编号裁决：DS-DEV-329 未占用（全仓 grep 零命中）；R11 预取 DS-QA-304、收口预取 PM-1377
- [x] `pre_dispatch_check.sh DS-DEV-329` 通过（2026-12-14，交互确认三源一致）
- [x] 纲领指纹校验：00~08 逐文件 9/9 PASS（v2026-12-13.3）
- [x] PM 亲核：`writeback.py:64-77` `_atomic_write` 仅调 `_guard(path)`，未调 `safeio.guard_write()`
- [x] 非 PM worktree 交接：本单为 PM 主仓直接派单，无 worktree 交接

---

## §一 任务目标

### 根因

DS-DEV-328（safeio 白名单内容校验加固）在 `safeio.py` 新增 `guard_write()` 内容校验（文件名+操作+内容变换三重校验），但 `writeback.py:_atomic_write`（lines 64-77）写索引/流水时**只调本地 `_guard(path)`**，未调 `safeio.guard_write()`，导致：

1. 索引行改写（line 148）和流水尾部追加（line 158）的内容**未经 `guard_write` 校验**
2. `guard_write` 的白名单内容校验（行结构/列数/五列约束）对 writeback 路径**形同虚设**
3. 与 DS-DEV-328「白名单权威文件内容校验加固」的设计意图**半闭环**——safeio 侧已加固，writeback 侧仍绕行

### 目标

将 `writeback.py:_atomic_write` 路由 `safeio.guard_write()`，使 writeback 写索引/流水的内容**经 `guard_write` 校验**，与 DS-DEV-328 设计意图完整闭环。

### 范围

| 类别 | 文件 | 改动 |
|---|---|---|
| **核心改动** | `orchestrator/v1/writeback.py` | `_atomic_write` 路由 `guard_write`（lines 64-77） |
| 零改动 | `safeio.py` / `wakeup.py` / `fs_queue.py` / 核心五文件其余 | — |
| 零改动 | `m6_e2e_drill.py` / `test_done_guard.py` / `test_state_map.py` | — |

### 基线

`125f7e3`（PM-1375 三单结案代码合入校正）

---

## §二 任务性质与约束

- **性质**：新派单（writeback 路径守卫加固，R11 适用）
- **R11 适用**：是（写路径守卫加固，涉及白名单权威文件内容校验）
- **白名单任务**：是（DS-DEV-329 属白名单，须三读一核）
- **三读一核**：读索引行 → 读台账回合 → 读交付件 mtime → 核三源一致

---

## §三 验收门槛

### §三-A 正向判据（五项全☑）

| # | 判据 | 证据 |
|---|---|---|
| 1 | `_atomic_write` 路由 `guard_write` | `writeback.py:64-77` 调 `safeio.guard_write()`，不再只调 `_guard(path)` |
| 2 | 索引行改写经内容校验 | `writeback.py:148` 写索引路径时，`guard_write` 校验行结构/状态格值∈受控六词 |
| 3 | 流水尾部追加经内容校验 | `writeback.py:158` 写流水路径时，`guard_write` 校验五列约束 |
| 4 | 幂等 | 重复写同一内容 sha256 不变；`guard_write` fail-closed 不放行非法内容 |
| 5 | 边界不破 | `DONE_*` / 台账 / 策略线索引行仍被拒（`guard_write` 继承既有拒绝逻辑） |

### §三-B 反例门槛（≥3）

| # | 反例 | 预期 |
|---|---|---|
| B1 | 索引行状态格值非受控六词（如「已闭环」） | `guard_write` 拒、`_atomic_write` raise |
| B2 | 流水追加列数非 5（如 4 列或 6 列） | `guard_write` 拒、`_atomic_write` raise |
| B3 | `_atomic_write` 传入 `DONE_*` 路径 | `guard_write` 拒（继承 `_guard` 既有逻辑） |
| B4 | `_atomic_write` 传入台账路径 | `guard_write` 拒（继承 `_guard` 既有逻辑） |

---

## §四 执行约束

1. **行级编辑**：`writeback.py` 仅改 `_atomic_write`（lines 64-77），不改 `_guard`、不改 `write_close` 逻辑、不改 `_locate_row`
2. **原子写**：保留 `tempfile.mkstemp` + `os.replace` 原子替换（R5）
3. **幂等**：`guard_write` fail-closed，非法内容不写、不留痕、不抛裸异常
4. **SL 行拒绝**：`write_close` 已有 SL 行拒绝逻辑（line 140），不改
5. **台账永不写**：`_guard` 已有台账禁写（line 59-61），`guard_write` 继承
6. **平台无关**：`Path` / `tempfile` / `os.replace` 跨平台，不改
7. **零越权边界**：不改 `safeio.py`、不改 `wakeup.py`、不改核心五文件其余、不改测试文件

---

## §五 预期改动清单

### `orchestrator/v1/writeback.py`

```diff
 def _atomic_write(path: Path, content: str) -> None:
     """临时文件 + os.replace 原子替换；中途失败目标保持原样、临时文件清理（R5）。"""
-    _guard(path)
+    safeio.guard_write(str(path), op="write", content=content)
     fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
```

> **注意**：`guard_write` 返回可写路径（不创建文件），实际写仍由 `_atomic_write` 完成；`guard_write` 拒则 `_atomic_write` raise，不进临时文件阶段。

---

## §六 风险与依赖

| 风险 | 缓解 |
|---|---|
| `guard_write` 签名变更 | 本单只调 `op="write"` + `content=`，不改 `safeio.py` |
| `guard_write` 性能开销 | writeback 低频（结案/派单节点），可忽略 |
| `guard_write` 与 `_guard` 重复校验 | 重复校验无害（fail-closed 双保险），不改 `_guard` |

### 依赖

- DS-DEV-328 已结案入库（`125f7e3`，`safeio.py` 内容校验段已合入）
- `safeio.guard_write` 签名稳定（lines 122-126）

---

## §七 零越权边界

本单**只改 `writeback.py`**，以下文件**零改动**：

| 文件 | 原因 |
|---|---|
| `safeio.py` | DS-DEV-328 已改，本单不碰 |
| `wakeup.py` | DS-DEV-326 已改，本单不碰 |
| `fs_queue.py` | 非本单范围 |
| `m6_e2e_drill.py` | DS-DEV-326 已改 |
| `test_done_guard.py` | DS-DEV-327 已改 |
| `test_state_map.py` | DS-DEV-328 §0 前置补丁，本单不碰 |
| 核心五文件其余 | 零改动硬约束 |

---

## §八 预取编号

- **R11 预取**：DS-QA-304（测试/质量独立复核）
- **收口预取**：PM-1377（PM 结案评审）

---

## §九 派单文件落盘

- **派单文件**：`虚拟团队/流转/派单-DS-DEV-329-writeback-atomic-write-guard-write-加固-开发.md`（本文件）
- **五要素提示词已附**：见下方

---

## §十 Git 结案提交锁定四字段

| 字段 | 值 |
|---|---|
| ① 归属线 | 系统线（DS-\*） |
| ② 预取编号 | PM-1377 |
| ③ 结案判据 | 五项正向全☑ + 反例 ≥3 拒毕 + 真实 violations sha256 前后一致 |
| ④ 交付物文件边界 | 仅 `writeback.py`（逐点名气 add，禁 `git add .` / `git add -A`）；`data/` 永不入库；`add→commit→push` 单条命令完成 |

---

## 五要素提示词（§一 Scene B）

```
你是 FusionTrader 的开发。
工作区 = 仓库根 /home/super/workbuddy/fusion-trade，路径相对仓库根，禁止到仓库外读写。
开工第一件事，按顺序读完再答，这些是唯一权威、本提示词只是索引：
  1. AGENTS.md（正文末尾 R7 更正注记口径优先于正文）
  2. 虚拟团队/纲领/00-术语表.md
  3. 虚拟团队/纲领/01-状态与流程定义.md
  4. 虚拟团队/纲领/05-公共条款.md
  5. 虚拟团队/agents/开发.md（你的完整角色定义）
  6. 虚拟团队/流转/00-任务闭环索引.md 两块任务表 —— 系统线任务表（1–4999）+ 策略线任务表（5001–9999），只读、只改本线；状态按受控六词读
  7. 虚拟团队/05-台账.md 最近 3 回合（tail，禁止整读 4.4MB）
  8. 校验纲领版本：cd 虚拟团队/纲领 && sha256sum *.md，与 虚拟团队/纲领/VERSION.md 指纹清单逐行比对。全部一致=最新版；任一不一致=立即重读第 2~5 步并以现文件为准，同时把不一致报给用户与 PM。
涉及具体任务时再按需读 纲领/02~08 与派单文件。
开工自检末尾跑一次 python scripts/doc_maintenance_check.py（只读），把 WARN 项纳入状态回报。
每回合产出后等用户点名，不自行派单、不自行执行、不判 gate、不写复核报告。

本单：DS-DEV-329 · writeback.py:_atomic_write 加固 guard_write（DS-DEV-328 O4 落地）
索引 #654 / 台账回合 PM-1376 / 承接角色 开发 / R11 预取 DS-QA-304 / 收口预取 PM-1377

必读（本单唯一权威）：
  1. 派单文件（本文件 §零~§十）
  2. writeback.py:64-77 _atomic_write（当前只调 _guard，须改调 guard_write）
  3. writeback.py:148 / :158（_atomic_write 调用点：索引路径 / 流水路径）
  4. safeio.py:122-126 guard_write 签名（op="write" + content= 参数）

交付含（结案时须有）：
  1. writeback.py diff（_atomic_write 路由 guard_write）
  2. 验收反例 ≥3（B1~B4 任选 ≥3 拒毕）
  3. 真实 violations sha256 前后一致
  4. R11 复核单落盘（DS-QA-304）
```