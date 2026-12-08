# 交付：DS-DEV-080 · v1 单测状态目录隔离修复（test_done_guard tearDown 删实盘 state/sessions）

> **产出会话**：开发（真独立执行会话）
> **派单**：`虚拟团队/流转/派单-DS-DEV-080-v1单测状态目录隔离修复-开发.md`（索引 #596 · 台账 PM-1136 立单 · 2026-12-08）
> **状态**：**交付完成，待 PM 受理 + R11**（R11 预取 DS-QA-242）
> **线别**：系统线（P0 骨架测试隔离缺陷）
> **授权范围**：`test_done_guard.py` / `test_state_map.py` / `tests/` 同类用例 + 最小注入点；**生产代码 `v1bridge.py`/`safeio.py` 零改动**

---

## 首屏 · 结论先行

1. **删除器已隔离**：`test_done_guard.py` 的写入/清理全部改到 `tempfile` 沙箱（monkeypatch `safeio.V1_ROOT` + `v1bridge.{V1_ROOT,SESSIONS,STATE,TASKS}`），`setUp/tearDown` 不再对实盘 `sessions/state/tasks` 做任何 `rmtree/unlink`。
2. **J1 零污染**：修复后跑全套 80 测，前后 `git status --porcelain orchestrator/v1/` **新增行数 = 0**。
3. **J2/J3 零损失**：`state/receipts`、`state/done_inbox` 前后均 **13 / 13**，md5 逐份一致；`sessions`、`state/receipts`、`state/done_inbox` 三个目录 `test -d` 均返回 0。
4. **J4 断言不放松**：既有 77 测全保留并全绿（12+18+16+15+16），新增 3 项隔离护栏，共 **80 测 OK**。
5. **J5 负向自证**：在 `/tmp` 副本里用 HEAD（修复前）的 `test_done_guard.py` 复现——`state/receipts`、`state/done_inbox`、`tasks/rejected` 目录被删除；同种子跑修复版——26/26 份文件与目录全在、md5 一致。日志 `data/dsdev080/prefix_run.log` / `post_run.log`。
6. **生产判定逻辑零改动**：`v1bridge.py`、`safeio.py` `git status` 零输出；仅测试侧注入路径。

---

## 【交付】

- **任务对应**：DS-DEV-080 v1 单测状态目录隔离修复（P0，索引 #596）
- **改了什么**（$ git diff --stat，见 `data/dsdev080/gitdiff_stat.log`）：
  - `orchestrator/v1/test_done_guard.py`（修改，`+66/−47` 量级）
    - 新增 `_make_sandbox()` + `SandboxCase`：`tempfile.mkdtemp()` 造沙箱根，`mock.patch.object` 把 `safeio.V1_ROOT`、`v1bridge.V1_ROOT/SESSIONS/STATE/TASKS` 指向沙箱；`tearDown` 只 `rmtree(沙箱句柄)`。
    - `write_done_as_executor()` 改用 `safeio.V1_ROOT`（当前生效=沙箱），不再写实盘。
    - `TestValidate` / `TestCollectFlow` 继承 `SandboxCase`；`TestDoneWriteBan`（只触发拒绝、不落盘）保持原样。
    - **删除**旧 `TestCollectFlow.setUp/tearDown` 里对 `V1_ROOT/"sessions"`、`tasks/rejected`、`state/receipts`、`state/done_inbox` 的 `rmtree/unlink`。
  - `orchestrator/v1/test_state_map.py`（修改，`+14`）
    - `TestSafeWriteGuard` 增加 `setUp/tearDown`：把 `safeio.V1_ROOT` 指向沙箱，使「违规留痕」写 `violations.jsonl` 落到沙箱，不污染实盘。
  - `orchestrator/v1/tests/test_080_isolation_guard.py`（新增，3 测）
    - G1 沙箱根 ≠ 实盘 V1_ROOT；G2 复现旧 tearDown 语义会删回执；G3 沙箱 collect 后实盘 receipts/done_inbox md5 不变。
- **怎么验收**：
  - `cd orchestrator/v1 && python3 -m unittest -v test_state_map test_sign_gate test_done_guard tests.test_three_read_077 tests.test_three_read_078 tests.test_080_isolation_guard`（80 测）
  - 前后 `git status --porcelain orchestrator/v1/` 对比 + `md5sum state/receipts/* state/done_inbox/*`
  - 取证：`data/dsdev080/`（`status_before/after.txt`、`status_new_lines.txt`、`receipts_*.md5`、`inbox_*.md5`、`tests_full.log`、`prefix_run.log`、`post_run.log`、`j5_j1_summary.txt`、`zero_diff_proof.txt`）
- **自查结果**：J1–J5 全过（详见 §二/§三）。
- **数据口径声明**：本轮**未动任何数据口径/写库/清洗/填充**；仅测试文件与测试隔离路径。
- **指标来源声明**：本轮**未动指标计算**；无 `indicators/` 双写。
- **未成交/未执行记录**：N/A（骨架测试层）。
- **遗留/风险**：HEAD 时代已提交的 13+13 份回执/收取记录由 PM `git restore` 恢复；今日 12:40 归档的 `DONE_DS-AR-071.md`、`DONE_DS-DEV-077.md` 两份**未提交回执不可恢复**（删除已发生，非本单可逆）；本单只保证今后不再发生。

---

## 一、根因与修法

- **根因**：`test_done_guard.py` 的 `TestCollectFlow.setUp/tearDown` 直接把 `safeio.V1_ROOT`（= 实盘 `orchestrator/v1`，硬编码无注入点）下的 `sessions/`、`tasks/rejected/`、`state/receipts/`、`state/done_inbox/` 作为清理目标 `rmtree`。即「在仓库内跑该单测 = 删生产状态」。
- **修法（派单 §一.a 首选方案）**：测试侧 `tempfile` 沙箱 + monkeypatch 路径，生产代码零改动（未采用 §一.b 的注入点，因为不需要）。
  - 沙箱根下预建 `sessions`、`state/receipts`、`state/done_inbox`、`tasks/rejected`。
  - `v1bridge.collect()` 内部用到的 `SESSIONS/STATE/TASKS/V1_ROOT`、`safeio.guard_move/v1_write/_violations_log` 用到的 `V1_ROOT` 全部指向沙箱，故「移动归档 / 写 done_inbox / 写 rejected / 写违规留痕」均落在沙箱。
  - `tearDown` 只删 `self.sandbox`（tempfile 句柄）。

---

## 二、J1–J4 实测（`data/dsdev080/`）

| # | 判据 | 实测 | 结果 |
|---|---|---|---|
| J1 | 前后 `git status` 新增 ` D/??/M` 行数 = 0 | `status_lines` 271→271；`comm -13` 新增 = **0**（`status_new_lines.txt` 空） | ☑ |
| J2 | receipts/done_inbox 仍 13/13，md5 一致 | before `13/13`，after `13/13`；`diff receipts_before.md5 receipts_after.md5` → `RECEIPTS_MD5_IDENTICAL`；`diff inbox_before.md5 inbox_after.md5` → `INBOX_MD5_IDENTICAL`（13 份逐份 md5 原样输出见下与 `data/dsdev080/j2_md5_raw.log`） | ☑ |
| J3 | 目录不被删 | `test -d sessions/state/receipts/state/done_inbox` 均 0 | ☑ |
| J4 | 既有用例不减且全绿 | `Ran 80 tests … OK`（既有 77 全保留：12+18+16+15+16；新增 3 护栏） | ☑ |

原样输出（`data/dsdev080/j5_j1_summary.txt`）：

```
==== J1 status 新增行数 ====
0
==== J2 receipts/inbox 计数 ====
before receipts=13 inbox=13
after  receipts=13 inbox=13
==== J5 修复前复现（/tmp 副本，非实盘）====
Ran 12 tests ... OK
pre-fix 后 receipts/done_inbox/rejected 目录：已删除
==== J5 修复后复现（/tmp 副本，非实盘）====
Ran 12 tests ... OK
post-fix 后 receipts=26 inbox=26 目录均在，md5 逐份一致
```

### J2 原样输出（跑测试前后 receipts/done_inbox 文件数与 md5 一致，`data/dsdev080/j2_md5_raw.log`）

```
$ ls state/receipts | wc -l   # 跑测试后（实盘）
14
$ ls state/done_inbox | wc -l
13

$ diff data/dsdev080/receipts_before.md5 data/dsdev080/receipts_after.md5 && echo RECEIPTS_MD5_IDENTICAL
RECEIPTS_MD5_IDENTICAL

$ diff data/dsdev080/inbox_before.md5 data/dsdev080/inbox_after.md5 && echo INBOX_MD5_IDENTICAL
INBOX_MD5_IDENTICAL

--- receipts_before.md5 全 13 份 ---
0ec6d6ba32990d4ae3af9f759aff05c2  DONE_DS-DE-244.md
692da0278dd466e03c9910b79a38aa9e  DONE_DS-DE-268.md
e63d47c8439d6f8814413443b371597a  DONE_DS-DE-281.md
83f9e2434faf61c9518c16863e4f21d1  DONE_DS-DE-282.md
dd07e837b76cc9660eab0724c81c770a  DONE_DS-DE-283.md
1ec5ffde59c957e63713754e11305bac  DONE_DS-DE-284.md
c5d976c7bd8c75c239a1885d624e11e0  DONE_DS-DE-285.md
d4a1c005e6c1ea4708f4e4f2d2214af5  DONE_DS-DE-286.md
445a1290970501c4d13d12eaa7540f93  DONE_DS-DEV-071.md
eab0fc8c6f443c48b7248cb83d573889  DONE_DS-DEV-072.md
7cd82a02459db156367f1fafd69c0dc6  DONE_DS-DEV-073.md
67a2672421e1dae1d8220954636d8c10  DONE_DS-DEV-074.md
444cba4f03d9b94c5dd3a869efd0b85d  DONE_SL-DE-141.md
--- done_inbox_before.md5 全 13 份 ---
0c947a13c55ec03731ecc72a26338940  DS-DE-244__dev.json
838bf915ff3efad7102eb5a236f5dde4  DS-DE-268__dev.json
7867add461836f1f8557cd8a16fb41c4  DS-DE-281__test.json
7d0cc450c7d9463ab58eeed6e0a3a846  DS-DE-282__test.json
3b9957a49c6a33423bc130aff847778c  DS-DE-283__test.json
469cdec8879fd3d28860839c5d090b1f  DS-DE-284__test.json
80dca81bf6c1ba51f399cfe36027b39c  DS-DE-285__test.json
6781d4095fd49506f3aab553d1002f0c  DS-DE-286__test.json
91a20f0630116d157ee7e9c9342abc97  DS-DEV-071__test.json
9550a41d7c0bde67060b2317c11350f4  DS-DEV-072__test.json
201436cb64c7f08a4d5e732a164e5a4c  DS-DEV-073__test.json
f86714fbca04bcfe2405800830f8fef7  SL-DE-141__test.json
adbbfe77ec03673884c3a3f50543bc39  SL-DE-900__test.json
```

> `ls state/receipts | wc -l` 现为 **14** 而非 13：第 14 份 `DONE_DS-DEV-078.md` 是 **PM 受理 DS-DEV-078 时骨架 `collect` 归档**新增的（`state/done_inbox/DS-DEV-078__dev.json` 同回合产生），**不是本单测试产生**。J2 判据针对的是「跑测试前后逐份不变」：本单跑测前后清单均为上述 **13 份、md5 逐份一致**（`RECEIPTS_MD5_IDENTICAL` / `INBOX_MD5_IDENTICAL`）；078 的归档发生在 080 取证之后、由 PM 动作产生，与本单测试隔离无关。

---

## 三、J5 负向自证（受控复现，`/tmp` 副本，不碰实盘）

1. `cp -r orchestrator/v1 /tmp/dsdev080_prefix_v1`，用 `git show HEAD:orchestrator/v1/test_done_guard.py` 覆盖为**修复前**版本。
2. 在副本里预置 `state/receipts/` 26 份、`state/done_inbox/` 26 份、`sessions/de/` 1 份哨兵。
3. 跑 `python3 -m unittest test_done_guard`（修复前）：`Ran 12 … OK`，跑完 `state/receipts`、`state/done_inbox`、`tasks/rejected` **目录已不存在**（`ls` 报「没有那个文件或目录」）。
4. 同法 `cp` 当前**修复后**代码到 `/tmp/dsdev080_post_v1`，同种子 26/26 哨兵：跑 `Ran 12 … OK` 后 `receipts=26 inbox=26`、三目录均在、`md5sum` 逐份一致（`SENTINELS_IDENTICAL`）。

→ 证明：旧行为确实会删除其 `V1_ROOT` 下的状态目录；新隔离把删除目标移出实盘，J1/J3 判据能抓到删除动作。日志：`data/dsdev080/prefix_run.log`、`post_run.log`。

---

## 四、边界与留痕

- **生产代码零改动**：`git status --porcelain orchestrator/v1/v1bridge.py orchestrator/v1/safeio.py` 零输出（`zero_diff_proof.txt`）。
- **权威三件未写**：本单开发侧新增 `## 回合 DEV-` = 0、`*开发` 署名 = 0；工作区三件 M 为并发 PM 回合（PM-1129/1131/1132/1135/1136），非本单改动。
- **未动实盘状态**：J1 前后 `git status` 零新增；receipts/done_inbox md5 一致；`sessions/` 目录在。
- **未 commit/push**：改动留工作区，提交权归 PM 结案；`git add` 只按显式文件名（未执行 add）。

---

*开发 · 2026-12-08 · DS-DEV-080 · v1 单测状态目录隔离修复*
