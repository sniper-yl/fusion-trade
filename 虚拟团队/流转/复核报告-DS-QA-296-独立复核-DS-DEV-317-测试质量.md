# 复核报告：DS-QA-296 · 独立复核 DS-DEV-317（自流转适配层 M3：wakeup.py 唤醒器）

- **产出会话：测试/质量（独立会话，首次）**
- **复核对象**：DS-DEV-317 ｜ 交付件 `虚拟团队/流转/交付-DS-DEV-317-自流转适配层M3唤醒器-开发.md` + `虚拟团队/流转/DS-DEV-317.patch`
- **对应复核单**：`虚拟团队/流转/复核单-DS-QA-296-独立复核-DS-DEV-317-测试质量.md`
- **上游派单**：`虚拟团队/流转/派单-DS-DEV-317-自流转适配层M3唤醒器-开发.md`（判据取源 §三-A/§三-B）
- **PM 粗评**：`虚拟团队/流转/粗评-DS-DEV-317-自流转适配层M3唤醒器-PM.md`（PASS_WITH_CAVEAT；C1–C3 本报告独立核）
- **本报告 mtime**：2026-12-14 01:43:00（晚于复核单 01:07:50 与交付件 00:58:22，满足 R11.1）
- **结论：PASS** —— E1–E7 + R1–R5 全部独立通过；红线 0 触碰 / 约束 0 违反 / 零越权；非阻断观察 O1–O6 已登记

**独立性声明（R11）**：本报告由测试/质量会话独立产出，不采信开发/PM/守门人自述。下列每个数字与结论均绑定本会话自己重跑的命令与输出；开发交付件与 PM 粗评只作线索，未作证据使用。

---

## 一、复核环境与基线（本会话自建，不复用他人 worktree）

| 项 | 值 |
|---|---|
| 复核 worktree | `/tmp/qa296-review`（`git worktree add --detach … c0b5b8d`） |
| 基线对照 worktree | `/tmp/qa296-base`（同 commit `c0b5b8d`，**不落 patch**） |
| 基线 commit | `c0b5b8d`（PM-1358 流转索引重跑），与派单 §五.1 一致 |
| patch | `虚拟团队/流转/DS-DEV-317.patch` · 37337 B · MD5 `cd2e67f3bdeeb66619da95958b8888ea`（与复核单/交付件声明一致） |
| 落地 | `git apply --check` rc=0 → `git apply` rc=0 |
| 影响面 | `git apply --stat` = 3 files / **+835 / −1**（`orchestrator.py` 11 行、`tests/test_wakeup.py` 436、`wakeup.py` 389），无第 4 文件 |

---

## 二、功能与测试（本会话亲跑）

| 项 | 命令 | 结果 |
|---|---|---|
| 本单新用例 | `python3 -m unittest -v tests.test_wakeup` | **Ran 21 … OK（21/21）**，0.258s（无 sleep） |
| DS-DEV-316 回归 | `python3 -m unittest tests.test_adapters` | **Ran 41 … OK（41/41）**，0.321s |
| DONE 代写守卫 | `python3 -m unittest test_done_guard` | **Ran 12 … OK（12/12）** |
| 显式套件 ×10 | 15 模块套件（含 test_wakeup），连跑 10 次 | 每次 **Ran 206**，失败恒为 1 条：`test_state_map.TestSafeWriteGuard.test_authority_files_forbidden`（基线既有，见 §三） |
| 无 patch 基线同套件 ×10 | `/tmp/qa296-base`，14 模块（无 test_wakeup） | 每次 **Ran 185**，同一条基线失败 10/10；**第 4 次额外出现 C1（k5）**，见 §四 |
| root discover | `python3 -m unittest discover -s . -p "test*.py" -t .` | Ran 49，1 失败 = 同一条基线既有 |
| CLI | `python3 orchestrator.py selfcheck` / `board` | **rc=0 / rc=0**（selfcheck 受控六词一致） |
| 时钟参数 | `python3 wakeup.py --now not-a-time` | rc=2 + `⛔ --now 不是合法 UTC ISO8601` |

**功能缺陷：0 条。**

---

## 三、E1–E7 / R1–R5 逐条独立实证

> 除单测外，另建**独立沙箱** `/tmp/qa296-sand`（复制 v1 树，自造卡片与 7 类 hold，真实 `wakeup.py` CLI + 真实 `fs_queue` 适配器 + `--now` 注入时钟），**不使用开发取证脚本 `run_evidence_317.py`**。沙箱内 zcode_app 因未注入会话环境变量而跳过、落 fs_queue——即真实链路行为。

| 项 | 本会话实证 | 判定 |
|---|---|---|
| **E1** hold 扫描 + 角色解析 | 沙箱 4 类 hold：`await_done@check`→dev、`await_sign@pm-review`→pm、`await_done@test`→qa、`drift`→跳过；同轮 3 类损坏 hold（空文件/缺单号/非法类型）各留 `invalid_hold:*` 且不中断 | ✅ |
| **E2** 投递成功路径 | 真实链 `zcode_app`(env 未注入→跳过并告警) → `fs_queue` 落指针；`wakeup.jsonl` 恰 +1 行，字段 `task_id/stage/role/channel/at/event` 齐全；同窗口重跑只 1 次投递 | ✅ |
| **E3** 链式降级 | 单测 + 本会话 R2 场景：`retryable=False` 换下一适配器；全失败落 `failed`（attempts 记录逐通道 ok/detail）、无异常上抛、rc=0 | ✅ |
| **E4** 退避（注入时钟） | 沙箱：`02:00:00` 投递；`02:00:01`、`02:15:00`（<1800s）均 `skipped/backoff`；`02:30:01`（+1801s）再投递；`02:31:00` 两次（<3600s）均 backoff；`03:30:02`（+3601s）第 3 次投递 | ✅ |
| **E5** 升级 + board | ①唤醒路径：第 3 次投递后写 `escalations.jsonl` 3 行，字段 `at/task_id/stage/role/reason=max_wakes/wakes=3` 齐全；同 `(单,阶段,原因)` 重跑不再追加（3 行不变）。②board 路径：本会话自 seed（DS-DEV-316 两条升级 + 1 条坏行）→ `board` rc=0，`DS-DEV-316 [#644] [done] esc=2`，未升级卡片（DS-DEV-320）**无** `esc=` 字段，坏行被跳过不崩 | ✅ |
| **E6** drift 不推送 | 沙箱 drift hold：投递 0 次、升级 0 条，`wakeup.jsonl` 仅 `skipped/drift` 审计行 | ✅ |
| **E7** 回归 + 零越权 | 见 §二（21/41/12、206×10、49 discover）；核心六文件 + `adapters/` + `proto/` `git diff` **0 字节**；`orchestrator.py` diff 仅 `cmd_board` **+10/−1**；`grep -niE "orca|zcode|trae|workbuddy|mira|dsh|/home/|/tmp/" wakeup.py` **rc=1 零命中** | ✅ |
| **R1** 损坏 hold | 3 类损坏各 1 条 `invalid_hold:*`，有效 hold 同轮照常投递，rc=0 | ✅ |
| **R2** 链全失败 | 沙箱把 `state/dispatch` 置为普通文件 → 3 条 `failed`（attempts 含 `fs_queue` detail「Not a directory」），**无异常上抛、rc=0** | ✅ |
| **R3** 无禁写路径 | `wakeup.py` 唯一写入口 `_append_jsonl` → `safeio.v1_write`，目标仅 `state/wakeup.jsonl` 与 `state/escalations.jsonl`；`tasks/`、`state/hold/`、`DONE_*` 无写代码路径；`test_done_guard` 12/12 复跑通过 | ✅ |
| **R4** 同窗口幂等 | 同一 `--now` 连续 5 次运行 → 投递仍为 1 次（累计 2 次投递分别落在两个跨窗口时刻，其余 4 次 `skipped/backoff`），无重复成功行 | ✅ |
| **R5** 配置降级 | `--config /tmp/qa296-no-such.yaml`：3 单全落 `fs_queue`、指针落盘、rc=0；yaml 坏值/环境变量未注入由单测覆盖 | ✅ |

---

## 四、PM 登记 C1–C3 的独立核

### C1（偶发干扰：`test_min_loop_contract.TestMinLoop.test_k5_dispatched_must_move`）→ **基线既有，非本单引入**

本会话证据链：

1. **patched 套件 ×10**：k5 **0/10 复现**；唯一失败恒为 `test_authority_files_forbidden`。
2. **无 patch 基线套件 ×10**：k5 **1/10 复现**（第 4 次），失败文本：
   ```
   AssertionError: 'check' != 'pm-review'
    : DONE 到账未推进： 🚫 DS-DEV-901: DONE 校验不过 → 拒收 receipt_rejected，停在 check（不补写）
   ```
   失败路径是 `v1bridge` 的 DONE 回执校验（`orchestrator.py` 的 `rejected` 分支），**该文件在本 patch 中 diff 为 0**。
3. **单测隔离**：patched 单跑该模块 20/20 通过；基线单跑同模块 20/20 通过 → 属**测试间顺序/状态干扰**，非功能缺陷。
4. 追加定位：在无 patch 基线内以进程内方式跑全套件 15 轮**未复现** k5，故未能捕获该次的 `reasons` 明细；已捕获的同类拒收原因含「无 PENDING 投递登记，mtime 时序不可证」「mtime 早于 PENDING 投递时刻」——指向 `v1bridge` 的 pending_at/mtime 时序判据，属基线代码。

**判定：非阻断。** 该偶发在无 patch 基线即可复现，patch 三个文件（`wakeup.py` 新增、`test_wakeup.py` 新增、`cmd_board` 只读显示）与 `v1bridge`/`advance` 无任何接触；建议另立小单（测试隔离或时序判据容差），不阻断本单。

### C2（`upgrade_after_min` / `digest_sec` 已加载未消费）→ **属实，非阻断**

`wakeup.py::run` 仅消费 `repeat_sec / backoff / max_wakes`（L269–271），全文无 `upgrade_after_min`、`digest_sec` 引用；两参数只在 `loader.DEFAULT_WAKEUP` 中定义并被 `load_wakeup()` 返回。与 PM-1351 范围裁定（只做设计 §4.6 唤醒器、汇总上报归 M6）一致，非本单遗漏。

### C3（yaml 缺失时告警重复）→ **属实，非阻断**

本会话 R5 场景独立复现：同一 delivered 记录 `warnings` 出现两条同文
`agents.yaml 缺失（qa296-no-such.yaml）：全部角色直接落兜底链`
（分别来自 `load_wakeup` 与 `load_chain`）。仅文案重复，不影响投递行为。

---

## 五、零越权 / 红线 / 约束（独立复核）

**零越权**：

- patch 仅命中派单 §二声明的 3 文件；未触 `config/agents.yaml`、`adapters/*`、`orchestrator/proto/`、`虚拟团队/纲领/`、台账、真实索引/流水、策略线表。
- 核心六文件 + `adapters/` + `proto/` `git diff c0b5b8d` = **0 字节**。
- `wakeup.py` 无 `sqlite3`/`fusiontrader.db`/`store_str_minute_history.db`/`new_tdx`/`data/` 引用（grep rc=1）→ 不碰数据面。
- 复核全程未 commit / 未 push；`data/` 未写入。

**红线逐条**：R1 不适用（不造数、不碰行情/因子）｜R2 不适用（无回测/滑点）｜R3 不适用（非策略线）｜R4 不适用（无指标计算）｜R5 不适用（无落库口径）｜R6 不适用（无因子）｜R7 通过（本报告无更正注记需求）｜R8 不适用｜R9 不适用｜R10 不适用｜**R11 通过**（报告由测试/质量会话独立产出，唯一产出者）｜**R11.1 通过**（首屏三要素齐全，mtime 01:43:00 > 复核单 01:07:50 > 交付件 00:58:22）｜R12 通过（无 `DS-` 前缀出现在策略线产物；本单为系统线）。

**约束逐条**：C1 符合（仅用 Python 标准库 + 既有 `yaml`）｜C2 符合（新增写入仅为仓库内 `state/*.jsonl` 审计文件，无新存储后端）｜C3 不适用｜C4 不适用｜C5 不适用｜C6 不适用｜C7 不适用（不产生盘后/实时标签数据）｜C8 符合（未引入新依赖）。

**数据抽查 / 指标抽查 / 口径校验抽查**：本单为骨架唤醒器，零数据面（不读库、不算指标、不落行情），三项**不适用**；以「不碰数据面」grep 证据代替。

---

## 六、证据矩阵抽样（不采信自述，逐值核对）

对 `data/dsdev317/` 按 MANIFEST 抽 8 件，本会话 `wc -c` + `md5sum` 实测，**size 与 MD5 全部一致**：

| 文件 | size | MD5 | 与 MANIFEST |
|---|---|---|---|
| `e1_calls.json` | 519 | `8d8736bb9adb9c9247eab6a6a3e754fe` | 一致 |
| `e5_escalations_after.jsonl` | 122 | `53e89f092fb4a21e1da1fc83ee97f767` | 一致 |
| `e5_board.txt` | 129 | `ac33eb33247bc43e0470f542734585e0` | 一致 |
| `test_wakeup_verbose.txt` | 2575 | `38091c2fd072edf39531aa2c1feaba63` | 一致 |
| `git_diff_core.txt` | 83 | `583e2a263270c33778b1c5c9641607e9` | 一致 |
| `grep_platform.txt` | 49 | `1ef42e0bfd59331a784b58484375bdc5` | 一致 |
| `run_evidence_317.py` | 9623 | `05cf77be14da842fed14b34159c03f6d` | 一致 |
| `fixtures_hold/04-drift.md` | 159 | `7936791b391911fac381f2323c974435` | 一致 |

`fixtures_hold/05-corrupt-empty.md` 为 **0 字节且属故意损坏夹具**（验证跳过留痕），README 已说明，不计取证缺失。

---

## 七、非阻断观察（登记，不阻断本单）

| # | 观察 | 说明 / 建议 |
|---|---|---|
| O1 | C1 偶发干扰（k5）在**无 patch 基线**复现 1/10 | 基线既有测试间干扰，建议并入「测试隔离/时序判据」清理小单 |
| O2 | `upgrade_after_min` / `digest_sec` 已加载未消费（C2） | 按 PM-1351 范围裁定留待 M6 汇总上报单 |
| O3 | yaml 缺失时同文告警重复两条（C3） | 可在后续小单去重 |
| O4 | `board` 的 `esc=N` 是**升级行数**：同单若同时有 `max_wakes` 与 `needs_attention` 会显示 `esc=2` | 与交付件自述「N=升级行数」一致；如需按原因去重展示，后续单再定 |
| O5 | 损坏 hold 的 `skipped` 记录只有 `hold` 文件名、无 `task_id` | 排障需回查文件；不影响行为 |
| O6 | `tests/test_wakeup.py` 内含 `zcode_app` 字面（夹具/词表） | 派单 E7 的平台中性口径只约束 `wakeup.py`（rc=1 零命中）；测试内引用真实适配器类型名属预期 |

**L1 基线既有失败**：`test_state_map.TestSafeWriteGuard.test_authority_files_forbidden` 在无 patch 基线 10/10 同败、patched 10/10 同败 → 基线既有、非本单引入，仍挂账。

---

## 八、PM 可在主仓复现的验证命令

```bash
# 干净基线（不覆盖主仓工作区）
git worktree add --detach /tmp/pm296-check c0b5b8d
cd /tmp/pm296-check && git apply --check /home/super/workbuddy/fusion-trade/虚拟团队/流转/DS-DEV-317.patch \
  && git apply /home/super/workbuddy/fusion-trade/虚拟团队/流转/DS-DEV-317.patch
cd orchestrator/v1
python3 -m unittest -v tests.test_wakeup          # 期望 Ran 21 … OK
python3 -m unittest tests.test_adapters           # 期望 Ran 41 … OK
python3 orchestrator.py selfcheck; echo rc=$?     # 期望 rc=0
python3 orchestrator.py board; echo rc=$?         # 期望 rc=0
grep -niE "orca|zcode|trae|workbuddy|mira|dsh|/home/|/tmp/" wakeup.py; echo rc=$?   # 期望 rc=1
git diff --stat                                    # 期望仅 orchestrator.py +10/-1
# E5：seed 一条升级记录后看 board 是否出现 esc=
printf '{"task_id":"DS-DEV-316","stage":"test","role":"qa","reason":"max_wakes","wakes":3}\n' >> state/escalations.jsonl
python3 orchestrator.py board | grep "DS-DEV-316"  # 期望出现 esc=1
```

---

## 九、结论

**PASS。** E1–E7 + R1–R5 全部独立通过（21/21 + 41/41 + 12/12 + 沙箱 7 类 hold 与降级/退避/升级/幂等场景）；核心六文件 + `adapters/` + `proto/` 零改动；`orchestrator.py` 仅 `cmd_board` +10/−1；`wakeup.py` 平台专名/绝对路径零命中、不碰数据面；证据矩阵抽样 8/8 size+MD5 一致。

**红线 0 触碰 / 约束 0 违反 / 零越权**；非阻断观察 O1–O6 与 L1 基线既有失败如实登记（不阻断）。

> 本报告不代行 PM 粗评与结案评审；DS-DEV-317 的定级与入库由 PM 统一执行。

---

*测试/质量（独立会话） · 2026-12-14 · DS-QA-296 · 独立复核 DS-DEV-317 · **PASS · 红线 0 · 约束 0 · 非阻断观察 O1–O6***
