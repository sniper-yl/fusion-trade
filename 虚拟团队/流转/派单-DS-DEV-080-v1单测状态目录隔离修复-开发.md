# 派单：DS-DEV-080 · v1 单测状态目录隔离修复（test_done_guard tearDown 删实盘 state/sessions，P0）

> **单号**：DS-DEV-080（PM 取号）　**索引**：#596　**台账回合**：PM-1136（立单）
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：P0 骨架测试隔离缺陷（在仓库内跑单测会删除生产状态目录，破坏 DONE 凭据链与 05 §三 append-only）
> **R11**：必派，预取 DS-QA-242（本单改测试与必要注入点，不享免 R11 豁免）　**结案预取**：PM-1137
> **验收基准（唯一）**：本派单 §三 J1~J5 + 文末「本次取证」

---

## §零 前置状态核实确认

- [x] 白名单检查：DS-DEV-080 非白名单（pre_dispatch 三源=新单立单）
- [x] 索引实行已读：本单为新单无行；在途单 #593 DS-DEV-077（待复核）、#594 DS-DEV-078（已派发）、#595 DS-DEV-079（已派发）、#592 DS-AR-071（执行中/pm-review）、#590 DS-DE-287（待复核）
- [x] 台账最新回合已读：PM-1135（DS-DEV-077 粗评 PASS_WITH_CAVEAT + 派 R11 DS-QA-239）
- [x] 偏差实证（PM 2026-12-08 13:0x 只读实测，原样输出见文末「本次取证」）：
  - HEAD `02115b9`（2026-12-08 10:06:56 提交）内含 `orchestrator/v1/state/receipts/` **13 份**已归档 DONE 回执 + `state/done_inbox/` **13 份**收取记录 + `sessions/` 下 **38 份** PENDING（de 5 / dev 4 / qa 29）。PM 实测工作区中这三组文件全部处于 deleted（` D`）状态，且 `state/receipts/`、`state/done_inbox/`、`sessions/dev/`、`sessions/ar/` **目录本身已不存在**（`test -d` 失败、`find . -name "DONE_*"` 全域零命中）。
  - 根因定位：`orchestrator/v1/test_done_guard.py` L112-130 `TestCollectFlow.setUp/tearDown` 对 `V1_ROOT / "sessions"`、`V1_ROOT / "tasks" / "rejected"`、`state/"receipts"`、`state/"done_inbox"` 直接 `shutil.rmtree`；而 `V1_ROOT = Path(__file__).resolve().parent`（`safeio.py` L18，硬编码指向实盘仓库目录，无任何注入点）。即**在仓库内运行该单测 = 删除生产状态目录**，tearDown 的清理目标写错为实盘而非沙箱。
  - 归属判定：`git status --short orchestrator/v1/test_done_guard.py orchestrator/v1/v1bridge.py orchestrator/v1/safeio.py` 零输出 → 三文件与 HEAD 一致，**缺陷系既有骨架（DS-DEV-052 时代）遗留，非 DS-DEV-077 引入**，与 DS-DEV-077/078/079 三单范围互不重叠。
  - 不可逆损害：今日 12:40:21 advance 归档的 `DONE_DS-AR-071.md`、`DONE_DS-DEV-077.md` 两份回执从未提交，随目录删除**不可恢复**——「执行方自落盘 DONE」的原件凭据就此丢失，现存佐证仅 `state/history.jsonl` 的 `stage_done[dev]` 事件与 `state/hold/_resolved/DS-AR-071_resolved_20261208044021.md`。
  - PM 已做处置（不属本单范围，仅止损）：`git restore --source=HEAD --worktree -- orchestrator/v1/state/receipts orchestrator/v1/state/done_inbox` 原样恢复 HEAD 的 13+13 份。恢复的是**已提交内容本身**，PM 全程未生成、未改写任何 DONE/PENDING 内容，不违反「骨架与 PM 绝不代写 DONE」红线。**未**恢复 `sessions/` 下 38 份历史 PENDING（陈旧投递标记会干扰 `ensure_pending` 与 mtime 基准，状态机会按需重投）。
- [x] 三源一致性确认：一致（新单）

> **派单人确认**：缺陷实证确凿（单测即删除器，且已造成不可逆凭据损失），同意派单。**PM · 2026-12-08**

---

## §一 任务目标

把 v1 单测的**写入目标与清理目标全部隔离到临时目录**，使「在仓库内运行测试」不再触碰实盘 `orchestrator/v1/sessions/`、`state/receipts/`、`state/done_inbox/`、`tasks/rejected/`。

a. **首选方案（最小改动）**：用例内用 `tempfile.TemporaryDirectory()` 构造沙箱根，经 monkeypatch / 参数注入使 `v1bridge` 的 `SESSIONS` / `STATE` / `TASKS` 路径指向沙箱；生产代码语义零改动。
b. 若必须给 `v1bridge`/`safeio` 增加路径注入点，**只允许「默认值不变 + 可选参数覆盖」的向后兼容形式**，禁改任何判定逻辑与门禁条件。
c. `setUp`/`tearDown` 中**禁止出现任何指向 `V1_ROOT` 子路径的 `rmtree`/`unlink`**；清理动作只能作用于沙箱句柄。
d. 同法核查并修 `test_sign_gate.py`、`test_state_map.py`、`tests/` 下同类模式（凡对实盘目录做 rmtree / unlink / 覆写的用例一并隔离）；**只隔离，不改断言语义**。

## §二 前单教训 → 本单硬化

- 骨架状态目录是「执行方自落盘」的**唯一凭据源**（05 §三 append-only）：测试绝不能成为状态目录的写入方或删除方。本单 J1~J3 即为该条的机械化护栏。
- DS-DEV-077 教训（PM-1124）：口径表与断言必须逐项一致、双向验证。本单要求 J5 负向自证——修复前的行为必须能被新用例抓为 FAIL，防止「只加断言不设反例」的空转修复。
- 取证一律以命令原样输出入 `data/dsdev080/`，禁手写结论表替代实测。

## §三 验收门槛（J1~J5，全过方为 PASS）

| # | 判据 | 实测方式 |
|---|---|---|
| J1 | 跑测试零状态污染 | 以 PM 基线跑全套 v1 测试，前后 `git status --porcelain orchestrator/v1/` 逐行 diff，**新增 ` D` / `??` / `M` 行数 = 0** |
| J2 | 回执零损失 | 跑测试前后 `state/receipts/`、`state/done_inbox/` 文件数仍为 **13 / 13**，且 `md5sum` 逐份前后一致 |
| J3 | 目录不被删 | 跑测试后 `test -d orchestrator/v1/sessions`、`test -d orchestrator/v1/state/receipts` 均返回 0 |
| J4 | 断言不放松 | 既有用例数量不减少、全部通过；删除/跳过任何既有用例（含 DS-DE-900 类证伪用例）= FAIL |
| J5 | 负向自证 | 受控复现修复前行为（把清理目标指回实盘或用桩拦截）证明 J1/J3 判据能抓到删除动作，日志入 `data/dsdev080/`；复现后必须已还原，且仍满足 J1 |

## §四 结论分档

PASS（J1~J5 全过）/ PASS_WITH_CAVEAT（仅非护栏项瑕疵且已登记）/ FAIL（任一条 J1~J4 不过，或 J5 无反例证据）。

## §五 执行约束（禁改清单）

- 禁改：`虚拟团队/05-台账.md`、`虚拟团队/流转/00-任务闭环索引.md`、`虚拟团队/流转/01-任务变更流水.md`、`orchestrator/v1/config/justified_exceptions.json`、`orchestrator/v1/state_map.py`。
- **禁动 `orchestrator/v1/state/**`、`tasks/**`、`sessions/**` 下任何真实状态文件**：不得为「修复」而补写、删除、改名或 touch 任何 DONE / PENDING / receipts / done_inbox。
- 生产判定逻辑零改动：`three_read.py`、`sign_gate.py` 分支不得调整；`v1bridge.validate` 的收取条件不得放宽。
- 禁 `git add .` / `git add -A` / `git commit` / `git push`（提交只在结案按 §十）。
- **上线前的临时约定（PM 已同步各执行会话）**：本单落地前，任何会话**不得在仓库内运行 `test_done_guard.py` 或整套 v1 单测**；需跑测试请先自行 `cp -r orchestrator/v1 /tmp/<沙箱>` 在副本内跑。

## §六 交付物与取证

- `交付-DS-DEV-080-v1单测状态目录隔离修复-开发.md`（首行 `# 交付`；三必答：改了什么 / 怎么验收 / 未成交，另含数据口径与指标来源声明）
- 取证目录 `data/dsdev080/`（测试前后 `git status --porcelain` 原样输出、`state/receipts` 与 `done_inbox` 的文件数与 md5 清单、`test -d` 结果、J5 反例日志），非零且不入 git
- 真独立开发会话自行落盘 `orchestrator/v1/sessions/dev/DONE_DS-DEV-080.md`（front-matter 含 `task_id: DS-DEV-080` / `stage` / `role: dev`，与目录一致）——**PM 与骨架绝不代写**

## §七 零越权边界

改动面限于 `orchestrator/v1/test_done_guard.py` 及 `test_sign_gate.py` / `test_state_map.py` / `tests/` 同类用例，加必要的最小向后兼容注入点（`v1bridge.py`/`safeio.py` 可选参数）。交付件须附 `git diff --stat` 逐文件自证，并声明禁碰件 diff = 0。

## §八 后续流程

DONE 落盘 → PM 受理检查（`sign accept`）→ PM 粗评 → **派 R11 DS-QA-242**（独立复核为结案前置）→ 结案评审登记于 PM-1137 或其后顺延回合。状态词按受控六词与任务卡同回合写齐。

## §九 依据

`虚拟团队/纲领/05-公共条款.md` §三（append-only）、§四（R11 适用范围）、R2（确定性地基）、R7（禁整文件重写）；DS-DEV-052 单测遗留；PM-1136 台账回合实证。

## §十 Git 结案提交锁定

结案且本条判据齐备后，按**显式文件名**逐件 `git add`（改动测试文件 + 注入点文件 + 派单件 + 交付件 + 复核报告 + 索引/流水/台账三件），禁目录级 add、禁 sweep 夹带其他会话的未提交改动。

---

## 本次取证（PM 只读实测原样输出，2026-12-08）

```
$ git log -1 --format='%h %ad' --date=iso HEAD
02115b9 2026-12-08 10:06:56 +0800

$ git ls-tree --name-only HEAD orchestrator/v1/state/receipts/ | wc -l
13
$ git ls-tree --name-only HEAD orchestrator/v1/state/done_inbox/ | wc -l
13
$ git ls-tree --name-only -r HEAD orchestrator/v1/sessions/ | cut -d/ -f3 | sort | uniq -c
      5 de
      4 dev
     29 qa

$ git status --short orchestrator/v1/ | grep '^ D' | awk '{print $2}' | cut -d/ -f3-4 | sort | uniq -c
     29 sessions/qa
     13 state/receipts
     13 state/done_inbox
      6 tasks/inbox
      5 sessions/de
      4 sessions/dev

$ ls orchestrator/v1/state/receipts/          # PM 实测时
ls: 无法访问 'orchestrator/v1/state/receipts/': 没有那个文件或目录
$ ls orchestrator/v1/state/done_inbox/
ls: 无法访问 'orchestrator/v1/state/done_inbox/': 没有那个文件或目录
$ find . -name "DONE_*" -not -path "./.git/*"
（零命中）
$ ls -1 orchestrator/v1/sessions/
de
qa
test

$ sed -n '112,130p' orchestrator/v1/test_done_guard.py
    def setUp(self):
        self.state_dir = V1_ROOT / "state"
        self.backup = self.state_dir / "_ut_backup_0521"
        if self.backup.exists():
            shutil.rmtree(self.backup)
        self.snapshot_paths = [
            V1_ROOT / "sessions", V1_ROOT / "tasks" / "rejected",
            self.state_dir / "receipts", self.state_dir / "done_inbox",
            self.state_dir / f"rejected_{TID}.json",
        ]

    def tearDown(self):
        for p in self.snapshot_paths:
            if p.is_dir():
                shutil.rmtree(p)
            elif p.exists():
                p.unlink()

$ grep -n "V1_ROOT =" orchestrator/v1/safeio.py
18:V1_ROOT = Path(__file__).resolve().parent

$ git status --short orchestrator/v1/test_done_guard.py orchestrator/v1/v1bridge.py orchestrator/v1/safeio.py
（零输出 → 三文件与 HEAD 一致，缺陷系既有遗留）

# PM 止损（已执行，属协调线职责而非本单范围）：
$ git restore --source=HEAD --worktree -- orchestrator/v1/state/receipts orchestrator/v1/state/done_inbox
RESTORE_OK；恢复后 ls 计数 13 / 13；git status 对这两目录零输出
$ git status --short orchestrator/v1/*.py
 M orchestrator/v1/orchestrator.py
 M orchestrator/v1/three_read.py
（DS-DEV-077 在途代码改动未被波及）
```

*PM · 2026-12-08 · PM-1136 · 派单 DS-DEV-080（索引 #596，R11 预取 DS-QA-242，结案预取 PM-1137）*
