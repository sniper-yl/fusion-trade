# 复核报告 · DS-QA-295 · 独立复核 DS-DEV-320（骨架 sign close 写回索引状态与流水）

> **产出会话：测试/质量**（独立会话，首次）
> **复核对象**：`流转/交付-DS-DEV-320-骨架sign-close写回索引状态与流水-开发.md` + `流转/DS-DEV-320.patch`（MD5 `8ebe74bf1ef39dc0255150c2a5159970`，27274 B）
> **对应复核单**：`流转/复核单-DS-QA-295-独立复核-DS-DEV-320-骨架sign-close写回索引状态与流水-测试质量.md`
> **本报告 mtime**：2026-12-14（晚于复核单 00:18 与交付件 00:04，R11.1 满足）
> **基线**：commit `7947cea`（PM-1355 DS-DEV-316 结案）
> **复核环境**：独立 worktree `/tmp/qa295-review`（`git worktree add --detach … 7947cea`）；基线对照 worktree `/tmp/qa295-base`（同 commit，无 patch）
> **结论：PASS**（无阻断项；非阻断观察 O1–O4 已登记，不阻断结案）

---

## 零、独立性声明（R11）

本报告由测试/质量会话独立撰写，**未采信开发/PM 自述**。下列每条结论均绑定本会话自己重跑的命令与输出。所有测试在独立 worktree 内运行，未复用开发或 PM 的“已跑通”结论；patch 由本会话自行 `git apply` 落地。

---

## 一、功能与测试（独立重跑）

### 1.1 patch 落地

```
$ md5sum 虚拟团队/流转/DS-DEV-320.patch   → 8ebe74bf1ef39dc0255150c2a5159970（27274 B，与派单/复核单一致）
$ git worktree add --detach /tmp/qa295-review 7947cea
$ git apply --check …/DS-DEV-320.patch    → rc=0
$ git apply …/DS-DEV-320.patch            → rc=0
$ git apply --stat …/DS-DEV-320.patch     → 3 files changed, 512 insertions(+)
     orchestrator/v1/orchestrator.py         |  20 ++
     orchestrator/v1/tests/test_writeback.py | 330 +++++
     orchestrator/v1/writeback.py            | 162 +++
```

### 1.2 新增用例（`tests.test_writeback`）

```
$ cd /tmp/qa295-review/orchestrator/v1
$ python3 -m unittest -v tests.test_writeback
Ran 11 tests in 0.902s
OK
```

### 1.3 显式回归套件（125 既有 + 11 新增 = 136）连跑 3 次（对应 C4）

```
$ for i in 1 2 3; do python3 -m unittest tests.test_min_loop_contract tests.test_accept_routing_079 \
    tests.test_hold_refresh_081 tests.test_r11_exempt_channel_083 tests.test_three_read_077 \
    tests.test_three_read_078 tests.test_three_read_085_shorthand tests.test_validate_deliverable_head \
    tests.test_080_isolation_guard tests.test_adapters tests.test_writeback; done
RUN 1: Ran 136 tests … OK
RUN 2: Ran 136 tests … OK
RUN 3: Ran 136 tests … OK
```

**C4 结论：3/3 全绿，未复现 PM 所述的一次性失败。**（基线 10 模块 = 125 OK，加 writeback 11 = 136，数目自洽。）

### 1.4 root discover（49 项，含 1 项基线既有失败）

```
补丁 worktree：Ran 49 tests … FAILED (failures=1)
              FAIL: test_authority_files_forbidden (test_state_map.TestSafeWriteGuard.test_authority_files_forbidden)
基线 worktree（7947cea，无 patch）：
              Ran 49 tests … FAILED (failures=1)
              FAIL: test_authority_files_forbidden (test_state_map.TestSafeWriteGuard.test_authority_files_forbidden)
```

**结论：同一用例、同一失败点在无 patch 基线复证同败 → 基线既有（L1），非本单引入。** 复核单 §三.2 要求满足。

### 1.5 CLI 冒烟

```
$ python3 orchestrator.py selfcheck   → 受控六词一致：['暂缓','已派发','执行中','待复核','复核通过','结案']；rc=0
$ python3 orchestrator.py board       → rc=0
```

### 1.6 功能缺陷

未发现阻断性功能缺陷。非阻断观察见 §四。

---

## 二、验收门槛逐条独立实证（E1–E7 / R1–R5）

以下由本会话独立取证脚本 `/tmp/qa295-evidence/verify.py`（临时夹具，不写仓库）跑出：

| 项 | 本会话实测输出 | 判定 |
|---|---|---|
| **E1** close 后索引状态格写回 | 夹具索引 `index_changed=True`，**改动行索引仅 [7]**（目标行）；目标行其余三列与改前一致；`other_lines_identical=True`、行数相等 | ✅ 通过 |
| **E2** 流水恰好多 1 行、五列 | 数据行 3→4（+1）；新行 `\| 2026-12-13 \| DS-DEV-320 / #648 \| 待复核 → 结案 \| PM-1358 \| 骨架 sign close 写回（DS-DEV-320） \|`；五列齐全；原文件字节为新文件前缀（`flow_original_is_prefix=True`） | ✅ 通过 |
| **E3/R2** 幂等 | 二次写回 `index_changed=False`、`flow_appended=False`；索引/流水 MD5 双不变 | ✅ 通过 |
| **E4** 原子写 / 无 tmp 残留 | 写回后 `glob("*.tmp")=[]` | ✅ 通过 |
| **E5** 台账零写入 | 真实 `05-台账.md` MD5 前后一致；`writeback.py` 无台账路径构造（仅 `name == "05-台账.md"` 守卫比较） | ✅ 通过 |
| **E6/R4** SL 行拒绝 | 入口 `SL-DEV-001` → `WriteBackError("SL 行拒绝…")`；DS 单号错配进策略线区块 → `WriteBackError("…属策略线区块…")`；双路径零改动 | ✅ 通过 |
| **E7** 回归 / 核心零改动 / 平台无关 | 11 OK / 136 OK×3 / selfcheck=0 / board=0；核心六文件 + `proto/` diff 空；平台专名与绝对路径 grep rc=1 零命中 | ✅ 通过 |
| **R1** 行缺失/编号错 | `writeback_close(…, ROW+1, …)` → `WriteBackError("找不到…")`；索引/流水 MD5 不变 | ✅ 通过 |
| **R5** `os.replace` 抛错 | mock `os.replace` 抛 `OSError("disk on fire")` → 异常上抛、目标原样、`*.tmp` 已清理 | ✅ 通过 |

---

## 三、红线与约束（独立复核）

**红线逐条**：R1 通过（不涉数据造数，写入面仅 tempfile 夹具）/ R2 通过（无滑点）/ R3 通过（无策略线阶段/样本外）/ R4 通过（未碰 `indicators/`）/ R5 通过（未碰双管线口径）/ R6 通过（无因子/试验次数）/ R7 通过（交付含实测证据、未整树提交）/ R8 通过（无交易计划字段）/ R9 通过（无 IS）/ R10 通过（无模拟盘）/ **R11 通过（本报告由测试/质量独立产出，未采信自述）** / R12 通过（本单为系统线 `DS-*`，无策略线编号污染）/ R11.1 通过（首屏三要素齐全、mtime 晚于复核单与交付件）。

**约束逐条**：C1 通过（仅标准库，无规范外依赖）/ C2 通过（无存储混用）/ C3 通过（未新建指标模块）/ C4 通过（不涉前台可见性）/ C5 通过（不涉 IS）/ C6 通过（不涉策略迭代计数）/ C7 通过（不涉批次口径标签）/ C8 通过（未引入规范外依赖）。

**数据抽查 / 指标抽查 / 落库口径抽查**：不适用——本单为骨架代码单，零行情/因子/复权读写（交付件数据口径声明属实，本会话核 `writeback.py` 无数据库连接、无 `data/` 访问）。

---

## 四、C1–C5 独立核验 + 附加观察项

### C1（R3 用 `writeback._guard` 而非派单文本点名的 `safeio.guard_write`）

- 实测：`writeback_close(…, flow_path=真实05-台账.md)` → 拒绝 `⛔ 台账禁写`；台账 MD5 不变；`state/violations.jsonl` 追加留痕（`who=orchestrator/v1/writeback`）。
- 对比 `safeio.guard_write`：两者对 `DONE_*` 与 `05-台账.md` 均拒绝并留痕；`guard_write` 额外对非索引/流水目标做 `relative_to(V1_ROOT)` 越界检查，而 `_guard` 无此项。**但 writeback 的写目标恒为索引/流水，`guard_write` 对这两类也走 `allowed_update` 早退放行**——在 R3 场景行为等价。
- **判定：行为等价，非阻断。**

### C2（索引/流水非跨文件事务）

- 实测（模拟第二次 `os.replace` 即流水写失败）：`index_written(结案)=True`、`flow_rows=2`（未追加）、异常上抛、`*.tmp=[]`。即**索引已改、流水未追加**。
- 调用方 `cmd_sign` close 分支 catch `WriteBackError/SafeWriteError/OSError` → `write_hold("writeback_failed")` + `log_event` + `return 1`；端到端用例 `test_sign_close_writeback_failure_nonzero` 实测 rc=1、hold 留痕、流水零改动。
- **判定：失败面被 rc=1 + hold 兜住，跨文件事务属行为变更，非阻断。**

### C3（测试向真实 `state/violations.jsonl` 追加留痕）

- 实测：本会话跑 `tests.test_writeback` 后，worktree 内 `orchestrator/v1/state/violations.jsonl` 出现 `git status` 修改（320 行，末行含 `writeback`/台账守卫留痕）。
- **判定：留痕是设计要求；入库时该文件改动属测试副作用，PM 提交不纳入即可。非阻断。**

### C4（PM 曾 1 次不可复现失败）

- 实测：显式套件 136 连跑 **3/3 OK**，未复现。**判定：非阻断，不复现。**

### C5（`_locate_row` 子串匹配误命中）

- 实测（只读真实索引副本）：`_locate_row(real, row=648, tid="DS-DEV-316")` → 返回行 363（#648 行），因该行备注含 `DS-DEV-316` 子串 → **确认存在子串误命中可能**；`tid="DS-DEV-320"` 正常命中同一行。
- 但生产调用中 `tid` 与 `index_row` 同源于同一任务卡，二者恒一致，误配不可达；且行号先做精确匹配，缩小到唯一行。
- **判定：现网零风险，非阻断；建议后续把匹配收紧为“任务列精确包含 `**<tid>**`”。**

### 附加观察项（非阻断，建议另单跟踪，不影响本单结案）

| # | 观察 | 说明 |
|---|---|---|
| O1 | `test_e2` 末行 `assertEqual(lines[:4], lines[:4])`、`test_e6` 末行 `assertEqual(md5(sl_idx), md5(sl_idx))` 为**自反式断言（恒真）**，不验证任何东西；E2/E6 的关键断言（行数/五列/拒绝异常）另在，功能未受影响 | 测试质量瑕疵 |
| O2 | `_flow_last_done` 只检查**最后一条数据行**；若在两次 close 之间穿插了其他单的流水行，重复 close 本单会重复追加流水行 | 幂等边角；闸门正常路径不触发 |
| O3 | `_splice_status` 用 `splitlines()` + `"\n".join()`，会把 CRLF 归一为 LF；真实索引实测 `CRLF=0 / LF=431 / 末尾有换行`，故当前零影响 | 若索引未来改 CRLF 才会波及其他行 |
| O4 | `_guard` 未复刻 `safeio.guard_write` 的 `relative_to(V1_ROOT)` 越界检查 | 写目标恒为索引/流水，当前无影响 |

---

## 五、真实索引兼容性（复核单 §三.3）

```
真实 虚拟团队/流转/00-任务闭环索引.md：bytes=428082，CRLF=0，LF=431，末尾有换行
#648 行（第 364 行）状态格 `_splice_status` 切分一致：status_cell → **结案**，仅状态格变化
three_read.AUTHORITY["flow"] = REPO_ROOT/虚拟团队/流转（目录）；close 分支 flow_dir/FLOW_NAME 拼接正确
three_read.AUTHORITY["index"] = REPO_ROOT/虚拟团队/流转/00-任务闭环索引.md
```

**判定：与现网索引兼容，无 CRLF/格位错配。**

---

## 六、零越权核验（复核单 §三.5）

```
$ git diff 7947cea -- state_map.py v1bridge.py three_read.py heartbeat.py sign_gate.py safeio.py orchestrator/proto
  → 空（核心六文件 + proto 零改动）
$ grep -inE "orca|zcode|trae|workbuddy|mira|dsh|/home/" writeback.py orchestrator.py tests/test_writeback.py
  → rc=1 零命中
$ patch 文件清单：orchestrator.py(改) + tests/test_writeback.py(新) + writeback.py(新)，3 files / 512 insertions
  → 未触及 纲领/、05-台账.md、真实索引、真实流水、策略线表、proto
  → 无 commit / 无 push（patch 为纯 diff）
```

**判定：零越权，通过。**

---

## 七、复现命令（PM 可在主仓复现）

```bash
git worktree add --detach /tmp/<你的目录> 7947cea
git apply --check 虚拟团队/流转/DS-DEV-320.patch && git apply 虚拟团队/流转/DS-DEV-320.patch
cd orchestrator/v1
python3 -m unittest -v tests.test_writeback                    # 预期 Ran 11 … OK
python3 -m unittest tests.test_min_loop_contract tests.test_accept_routing_079 \
  tests.test_hold_refresh_081 tests.test_r11_exempt_channel_083 tests.test_three_read_077 \
  tests.test_three_read_078 tests.test_three_read_085_shorthand tests.test_validate_deliverable_head \
  tests.test_080_isolation_guard tests.test_adapters tests.test_writeback   # 预期 Ran 136 … OK（连跑 ≥3 次）
python3 -m unittest discover -s . -t . -p "test_*.py"           # 预期 Ran 49，1 失败=基线既有
python3 orchestrator.py selfcheck; echo rc=$?                   # rc=0
python3 orchestrator.py board; echo rc=$?                       # rc=0
```

> 注：root discover 的 1 项失败在**无 patch 的 7947cea 基线同样失败**，属 L1 基线既有（`test_state_map.TestSafeWriteGuard.test_authority_files_forbidden`），非本单引入。

---

## 八、结论

**PASS** —— E1–E7 与 R1–R5 全部通过；红线 0 触碰、约束 0 违反；C1–C5 独立核验后均为非阻断；零越权。非阻断观察 O1–O4 如实登记（不阻断本单结案，建议另单跟踪 O1 测试自反断言与 O2 幂等边角）。

> **R11 FAIL 回边不触发**；本单可进入结案评审（⑥）。**QA PASS ≠ PM 粗评 ≠ 入库签字 ≠ 已入库**，结案/入库由 PM 依 05 §十.5/§十.6 执行。

---

*测试/质量 · 2026-12-14 · DS-QA-295 · R11 独立复核 · PASS · 红线 0 · 约束 0 · 非阻断观察 O1–O4*
