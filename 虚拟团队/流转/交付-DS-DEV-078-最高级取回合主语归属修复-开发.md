# 交付：DS-DEV-078 · 最高级取回合主语归属修复（read_ledger 判据）

> **产出会话**：开发（真独立执行会话）
> **派单**：`虚拟团队/流转/派单-DS-DEV-078-最高级取回合主语归属修复-开发.md`（索引 #594 · 台账 PM-1129 立单 · 2026-12-08）
> **状态**：**交付完成，待 PM 受理 + R11**（R11 预取建议 DS-QA-240）
> **线别**：系统线
> **授权范围**：`orchestrator/v1/three_read.py`（read_ledger 判据）+ `orchestrator/v1/tests/`（新增单测）；**未改** 05-台账 / 00-索引 / justified_exceptions.json / state_map.py

---

## 首屏 · 结论先行

1. **判据落在代码**：`read_ledger` 改为「只取本单作为**结论主语**的回合」参与级别比较；新增 `subject_level()` 确定性文本函数（括号剥离 → 子句切分 → 逐子句主语归属 → 逐子句取级），无语义推理、无外部服务。
2. **§三-A 五项实测全达标**：DS-DE-270 → 4（QA-202）、DS-DE-271 → 4（QA-203）、DS-AR-070 → 5（PM-1101）、五免 R11 单 `ok=true`、DS-DEV-077 原 15 测不回归。
3. **§三-B 反例全部被钉住**：R1 取样不再落到 PM-998（5 级主语是 DS-DE-267）；R2 271 最高仍 4、绝不凭空给 5；R3 修复后 270/271 因索引未回退**仍 HOLD**（代码不凑绿灯）；R4 只改 `three_read.py` + 单测。
4. **新增单测 16 项全过**；`test_three_read_077.py` 15 项回归全过；`test_state_map` + `test_sign_gate` 34 项回归全过（`test_done_guard` 已由 PM 紧急叫停，本轮**未在仓库内运行**，见 §五）。
5. **权威三件开发侧零写入**：本轮对 `05-台账.md` / `00-任务闭环索引.md` / `justified_exceptions.json` / `state_map.py` 零写入；`DS-DE-270/271` 索引回退与 `DS-DE-256` 倒挂登记按派单 §八 归 PM 自办。

---

## 【交付】

- **任务对应**：DS-DEV-078 最高级取回合主语归属修复（read_ledger 判据，系统线 P0，索引 #594）
- **改了什么**（白名单内，§七）：
  - `orchestrator/v1/three_read.py`（修改，`+153 / −11`）
    - 新增 `subject_level(line, tid, round_id)`：判定本单是否某行的**结论主语**并取该行最高级；不是主语 → `None`
    - 新增 `_split_clauses()`：按 ` · ` / `+` / `、` / `；` / `;` / `|` 切子句，**括号内分隔符不切**（如「（新浪 CSV 回补+E2 对拍）」）
    - 新增 `_SUBJECT_BRACKETS`：括号内容剥离后再取主语（括号里引述的他单不算主语）
    - 新增 `_ROUND_ID_RE` / `_round_id()`：识别「回合 QA-202 ↔ 单号 DS-QA-202」的本回合归属
    - `read_ledger()`：`evidence_level` / `last_judged_round` 改由 `subject_rounds`（主语回合）取样，同级取最晚；`judged_rounds` / `peak_level` / `rounds_mentioning` 保留（全量可审计）
  - `orchestrator/v1/tests/test_three_read_078.py`（新增，16 测）
  - `orchestrator/v1/tests/fixtures/dsdev078/`（新增夹具：`索引样例-078.md`、`台账样例-078.md`、`flow/` 交付/复核/裁定三件）
- **怎么验收**：
  - 实盘读台账：`python3 -c "import three_read;print(three_read.read_ledger('DS-DE-270'))"`（`cd orchestrator/v1`）
  - 单测：`python3 -m unittest -v tests.test_three_read_078`（16）与 `tests.test_three_read_077`（15）
  - 取证脚本产物：`data/dsdev078/`（before/after 台账、单测日志、`three_read.diff`、`gitdiff_stat.log`、`acceptance_live.log`）
- **自查结果**：§三-A 五项 ☑、§三-B R1–R4 ☑；16 新测 + 15 回归 + 34 既有回归全绿。
- **数据口径声明**：本轮**未动任何数据口径/写库/清洗/填充逻辑**；仅改判定层选回合算法，不读写行情/财务数据。
- **指标来源声明**：本轮**未动指标计算**；无 `indicators/` 双写问题。
- **未成交/未执行记录**：N/A（骨架判定层，无回测/信号）。
- **遗留/风险**：`DS-DE-270/271` 在新证据级 4 下 `check()` 会 HOLD，直到 PM 回退索引 #555/#556 为「复核通过」；这是**预期**（R3 反例要求），开发不代改。

---

## 一、判据改法（确定性文本规则，禁语义推理）

核心：一条回合标题/署名行可能并列多个单号的结论，旧口径「行内出现本单 → 该行任一级结论都算本单」会把别单的结案记到本单头上。新判据把「结论词」绑定到「子句主语」：

1. **括号剥离**：先删 `（…）` / `(…)` 内容——括号是备注/引述，里面出现的他单不是主语（例：`DS-DEV-072 交付（…DS-AR-070 裁定落地）` 的 2 级主语是 072）。
2. **子句切分**：按 ` · ` / `+` / `、` / `；` / `;` / `|` 切，**括号内分隔符不切**。
3. **主语集合**：每个子句去掉括号后出现的**全部单号**（单子句多主语则都拥有该结论）。
4. **本回合自证**：回合号 `QA-202` ↔ 单号 `DS-QA-202`，且行内出现本单 → 本单也算该行主语（覆盖「独立复核 DS-DE-831」把结论写给复核对象的写法）。
5. **逐子句取级**：子句内按 `LEVEL_PATTERNS` 优先序取首个命中；受理/派发/交付/被取代/提及等词天然无级别、不参与。
6. **行内未提本单 → 不判**（防回合号复用把他单结论记到本单头上，如 `AR-071 · DS-AR-066 裁定`）。
7. **取样**：所有「本单为主语」的子句级里取最高，同级取最晚回合。

> 与 DS-DEV-077 ② 的关系：077 ② 解决「后续单顺带提一句本单把最高级拉低」；本单再排除「他单结论把本单抬高」。两者叠加后，`peak_level`（全量最高，透明审计）与 `evidence_level`（主语最高，判定用）分离。

---

## 二、§三-A 五项实测（`data/dsdev078/acceptance_live.log`）

| # | 验收项 | 期望 | 实测 | 结果 |
|---|---|---|---|---|
| 1 | DS-DE-270 台账证据级 / 取样回合 | 4 / QA-202 | `evidence_level=4`，`last_judged_round=回合 QA-202 … 独立复核 PASS` | ☑ |
| 2 | DS-DE-271 台账证据级 / 取样回合 | 4 / QA-203 | `evidence_level=4`，`last_judged_round=回合 QA-203 … 独立复核 PASS_W` | ☑ |
| 3 | DS-AR-070 台账证据级 | 5（PM-1101 结案） | `evidence_level=5`，`last_judged_round=回合 PM-1101 … 裁定核对通过 → 结案` | ☑ |
| 4 | 五免 R11 单 `check()` ok | 全 true | DS-DE-278 / DS-DEV-059 / DS-DEV-060 / DS-DE-267 / DS-DE-269 均 `ok=True` | ☑ |
| 5 | DS-DEV-077 原单测不回归 | 15/15 | `Ran 15 tests … OK` | ☑ |

原样输出（节选）：

```
DS-DE-270: evidence_level=4 peak=5
    last_judged_round=回合 QA-202 · 2026-12-05 · DS-QA-202 DS-DE-270（新浪 CSV 回补+E2 对拍）独立复核 PASS
DS-DE-271: evidence_level=4 peak=4
    last_judged_round=回合 QA-203 · 2026-12-05 · DS-QA-203 DS-DE-271（DC 主源切换+PK 迁移）独立复核 PASS_W
DS-AR-070: evidence_level=5 peak=5
    last_judged_round=回合 PM-1101 · 2026-12-07 · DS-AR-070 裁定核对通过 → 结案（PM 核对闭环，不派 R11）
DS-DE-278: ok=True index=结案 evidence=5 reasons=[]
DS-DEV-059: ok=True index=结案 evidence=5 reasons=[]
DS-DEV-060: ok=True index=结案 evidence=5 reasons=[]
DS-DE-267: ok=True index=结案 evidence=5 reasons=[]
DS-DE-269: ok=True index=结案 evidence=5 reasons=[]
```

---

## 三、§三-B 反例自证（R1–R4）

| # | 反例 | 实测/单测 | 结果 |
|---|---|---|---|
| R1 | 270 取样 = PM-998（5 级主语是 267） | `test_270_takes_qa202_level4_not_pm998`：断言取样含 QA-202、**不含 PM-998**；实盘 `subject_rounds` 无 PM-998 | ☑ 不通过 |
| R2 | 271 取样含 QA-203 即判 5 | `test_271_never_5`：`evidence_level<=4` 且 `peak_level==4` | ☑ 不通过 |
| R3 | 270/271 不回退索引也能通过 | 实盘 `check('DS-DE-270')` `ok=False`（索引 结案(5) ≠ 证据 4）；`DS-DE-271` 同 | ☑ 仍 HOLD，代码不凑绿 |
| R4 | 只改文档/索引/台账凑通过 | `git status`：仅 `three_read.py` M + `tests/test_three_read_078.py`、`tests/fixtures/dsdev078/` 新增；台账/索引/justified/state_map 无改动 | ☑ |

R3 原样输出：

```
DS-DE-270: ok=False evidence=4 reasons=['三源不一致：索引级 结案(5) ≠ 台账证据级 4（末判回合：回合 QA-202 … 独立复核 PASS）']
DS-DE-271: ok=False evidence=4 reasons=['三源不一致：索引级 结案(5) ≠ 台账证据级 4（末判回合：回合 QA-203 … 独立复核 PASS_W）']
```

> 依派单 §八：`DS-DE-270/271` 索引回退、`DS-DE-256` 倒挂登记均归 PM 自办；开发**不得**代为修正后让 HOLD 归零，故此处保留 HOLD。

---

## 四、单测与回归（`data/dsdev078/tests_078.log`）

```
==== 078 单测 ====
Ran 16 tests in 1.008s
OK
==== 077 回归 ====
Ran 15 tests in 0.346s
OK
==== state_map + sign_gate 回归 ====
Ran 34 tests in 0.808s
OK
```

新增 16 测覆盖：实盘三单（270/271/070）、污染回合不入主语（`DS-DE-801` 夹具 PM-7004）、077 ② 保留（`DEV-7005` 拉不低）、受理/被取代不判级、括号他单不算主语（`DS-AR-821`）、单子句多主语（811/812）、`·` 切子句（852=5 / 853=2）、R2 只 4 不抬 5（842）、署名行主语归属（861）、本回合号自证（QA-7009）、`subject_level` 纯函数边界、夹具三源一致 `check()` 集成。

---

## 五、边界与留痕

- **白名单改动**：`orchestrator/v1/three_read.py`（M）、`orchestrator/v1/tests/test_three_read_078.py`（新增）、`orchestrator/v1/tests/fixtures/dsdev078/`（新增）。`git diff --stat`：`three_read.py | 164 +++…`（`+153/−11`）。
- **权威件零写入**：`05-台账.md`、`00-任务闭环索引.md`、`justified_exceptions.json`、`state_map.py` 均未改。
- **台账取号自证**：`grep -oE '回合 DEV-[0-9]+' 虚拟团队/05-台账.md | … | tail -1` → 最新 `DEV-072`，故 DEV 段下一可用号 = **DEV-073**（本轮开发未写台账，回合由 PM 受理/结案时登记）。
- **测试安全说明**：本轮只在仓库内跑 `tests.test_three_read_078` / `tests.test_three_read_077` / `test_state_map` / `test_sign_gate`（均无状态清理副作用）；**未运行** `test_done_guard.py`（其 `setUp/tearDown` 会 `rmtree` 实盘 `sessions/`、`state/receipts/`、`state/done_inbox/`、`tasks/rejected/`，已由 PM 紧急叫停并另立 DS-DEV-080 修复）。
- **未 commit/push**：改动留工作区，提交权归 PM 结案。

---

*开发 · 2026-12-08 · DS-DEV-078 · 最高级取回合主语归属修复*
