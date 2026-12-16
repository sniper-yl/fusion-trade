# 派单：DS-DEV-338 · test_delivery_watch 日期炸弹修复（夹具真实时钟依赖消除）

> **单号**：DS-DEV-338
> **索引**：#663
> **台账回合**：PM-1420
> **派发角色**：PM　**承接角色**：开发
> **派发时间**：2026-12-16　**优先级**：P1（不阻塞 DS-DEV-337 更正，但先于 337 合入结案为佳）
> **来源**：DS-DEV-337 PM 粗评发现（PM-1419 打回记录附卷），根因属 DS-DEV-336 已结案交付遗留；用户 2026-12-16 点名「派发336任务修改单」
> **R11 适用**：是（代码文件改动）→ **R11 预取 DS-QA-314**
> **📌 提示词见会话正文**

---

## §零 前置状态核实确认（派单前必填，不填不准派单）

| 核查项 | 核查结果 | 核查人/时间 |
|--------|----------|-------------|
| 白名单检查 | 否（不在白名单） | PM / 2026-12-16 |
| 读索引实行 | `grep -n 'DS-DEV-338'` 无同号在办单；#663 为新建行（最高行号 #662 之后顺延） | PM / 2026-12-16 |
| 读台账最新回合 | `## 回合 PM-1419`（DS-DEV-337 粗评打回）为最新；DS-DEV-338 无历史回合，编号只增不复用 | PM / 2026-12-16 |
| 读交付件/报告 mtime | 无（新单）；病灶文件实测：`orchestrator/v1/tests/test_delivery_watch.py` 隔离跑 FAILED (failures=11, errors=1)（2026-12-16 06:39 UTC） | PM / 2026-12-16 |
| hm_map 专项核查 | 不涉及（非 hm_map registry 单） | PM / 2026-12-16 |
| pre_dispatch_check.sh | `./scripts/pre_dispatch_check.sh DS-DEV-338` rc=0 通过（14:37 CST）；纲领指纹 9/9 PASS（v2026-12-13.3） | PM / 2026-12-16 |

---

## §一 目标

修复 `orchestrator/v1/tests/test_delivery_watch.py` 的**日期炸弹**：夹具时钟硬编码 + 真实时钟判龄，使该测试文件在 2026-12-16 14:00 CST（06:00 UTC）之后**任何时刻运行必红**，全量 unittest 永久失绿。

**病灶（PM 已定位，实测留证）**：
1. `orchestrator/v1/tests/test_delivery_watch.py:60` 夹具 `self.t0 = datetime(2026, 12, 16, 0, 0, 0, tzinfo=timezone.utc)` 硬编码；
2. 该文件内 ~16 处 `dw.scan(...)` 裸调用未注入 `now`（行号：84 / 95 / 101 / 109 / 118 / 126 / 130 / 137 / 142 / 149 / 164 / 165 / 171 / 181 / 198 / 200；行 188/191/193 已有带 `now=` 的现成范例）；
3. `orchestrator/v1/delivery_watch.py:206-219 scan()` 默认 `now = now or datetime.now(timezone.utc)`，且 `DEFAULT_MAX_AGE_SEC = 6 * 3600`（6h staleness 判龄）→ 真实时钟越过 t0+6h 后，夹具运行被判定「过期」跳过，连续失败计数/告警断言全部落空；
4. **实测症状**（2026-12-16 06:39 UTC，时钟已越点）：`python3 -m unittest tests.test_delivery_watch` = `Ran 17 tests, FAILED (failures=11, errors=1)`；全量 `unittest discover` 同样红（DS-DEV-337 受理时实测）。

**修复方向（PM 建议，实现手法由 dev 决定，须过 §三-B）**：
- 测试侧消除真实时钟依赖：所有裸 `scan` 调用注入确定性 `now`（如 `now=self.t0 + timedelta(...)`），或 setUp 统一冻结时钟——`scan()` 本身已支持 `now=` 形参，**生产代码零改动**；
- 禁止反向修法：不得为绿而放宽/删除生产判龄逻辑（`DEFAULT_MAX_AGE_SEC`、staleness guard 原样保留）、不得删减/弱化断言。

**范围**：只改 `orchestrator/v1/tests/test_delivery_watch.py` 一个文件。

---

## §二 影响面声明（§十.1）

- **目标文件**：`orchestrator/v1/tests/test_delivery_watch.py`（唯一）；
- **组件/符号**：该文件内 TestCase 夹具（`t0` 定义）与 `dw.scan(...)` 调用点的时间注入；不新增/删除测试方法，不改断言语义；
- **允许改动范围**：仅该文件；新增常量/辅助注入函数允许；
- **禁止触碰清单**：`orchestrator/v1/delivery_watch.py`（生产逻辑零改动，diff 零命中）；DS-DEV-337 已交付 12 文件（wakeup.py / v1bridge.py / adapters/base.py / adapters/zcode_app.py / adapters/loader.py / orchestrator.py / supervise.py / scripts/commit_release.py / scripts/clean_done_inbox.py / tests/test_dev337.py / tests/test_min_loop_contract.py / tests/test_zcode_adapters.py）；`state/hold/`、`state/receipts/`、`data/`、纲领区。
- 与任务单 E 项一一对应：E1 夹具时钟去硬编码 / E2 裸 scan 调用注入 now / E3 生产零改动 / E4 断言零删减。

---

## §三 验收门槛

### ③-A 正向（pass 判据，逐条留证）
- [ ] P1 隔离跑：`cd orchestrator/v1 && python3 -m unittest tests.test_delivery_watch` → **OK（17 tests）**，连跑 3 次稳定；
- [ ] P2 全量跑：`cd orchestrator/v1 && python3 -m unittest discover -s tests -p "test_*.py"` → 全绿（当前基线树 **224 例**；若与 337 patch 同树则 **247 例**——按实际工作区树报数并注明）；
- [ ] P3 证据落盘：修复前 FAILED 输出 + 修复后 OK 输出（命令 + 时间戳 + 尾行）写入交付件；
- [ ] P4 `git diff --stat` 仅命中 `orchestrator/v1/tests/test_delivery_watch.py`；
- [ ] P5 patch 导出 `虚拟团队/流转/` 并附 MD5/SHA256（声明值 = 实测落地值）。

### ③-B 反例（≥3 条，逐条验证，任一未验 = 交付不完整）
- [ ] R1 **现症留证**：修复前在真实时钟已越点时刻（现在即满足）隔离跑 17 例必红（11F+1E，PM 06:39 UTC 已留证）→ 修复后同命令全绿，证明时钟依赖已消除，而非碰巧躲开；
- [ ] R2 **无裸调用**：`grep -n 'dw.scan(' tests/test_delivery_watch.py` 输出中每个调用点均显式携带 `now=`（或 setUp 统一冻结时钟的等价实现），不存在走真实时钟的裸调用；
- [ ] R3 **生产零改动**：`git diff --name-only` 零命中 `delivery_watch.py`；`DEFAULT_MAX_AGE_SEC` 与 staleness guard 原样存在（`grep -n 'DEFAULT_MAX_AGE_SEC' delivery_watch.py` 可定位）；
- [ ] R4 **断言零删减**：测试方法数不减（≥17）、断言不改语义、不跳过（@skip/xfail）任何用例；
- [ ] R5 **时钟无关性**：注入的 now 全部为确定性常量/表达式（不调用 `datetime.now`），`grep -n 'now(' tests/test_delivery_watch.py` 修复后零命中（夹具内）。

**判定**：五条全过才算交付；任一未验 = 交付不完整，PM 不予受理。

### ④ 结论分档
PASS / PASS_WITH_CAVEAT / FAIL，由 PM 粗评与 QA R11（DS-QA-314）按本节判定。

---

## §五 执行约束

- 基线 `02c4456`（当前 HEAD；`test_delivery_watch.py` 与 1475301 同状态，337 patch 未合入，互不触碰）；
- 工作区：独立 worktree（如 `/tmp/dev338-wt`，从 `02c4456` checkout），改动以 patch 导出，PM 合入主仓；结案时临时 worktree 同批清理；
- 台账取号：dev 交付回合取号 `DEV-085`（开写回合前 `tail` 台账实测水位，若已被占用顺延重算）；
- 交付回合标题格式 `## 回合 DEV-085 · 2026-12-16 · DS-DEV-338 交付（…）`（解析器只认 `^## 回合 `）；
- 修复手法自选但须留痕：交付件 §0.5 写明采用「逐调用点注入 now=」还是「setUp 统一冻结」及理由；
- 不做本单外「顺手修」；不引入第三套复权口径（本单不涉复权）。

---

## §六 交付物与取证

1. `虚拟团队/流转/patch-DS-DEV-338-test_delivery_watch日期炸弹修复-开发.patch`（唯一 patch，含 MD5/SHA256 声明）；
2. `虚拟团队/流转/交付-DS-DEV-338-test_delivery_watch日期炸弹修复-开发.md`（首行 `# 交付：DS-DEV-338 · test_delivery_watch 日期炸弹修复`；§三-A/B 逐条留证；三必答在位）；
3. DONE 回执 `orchestrator/v1/state/receipts/DONE_DS-DEV-338_20261216083002.md`（补交付轮；patch_md5/patch_sha256 与落地实测一致）；
4. dev 台账回合（DEV-085）；
5. 基线修复前 FAILED 输出留证（可引用 PM-1419 回合已留证 + 自测输出）。

---

## §七 零越权边界

- ❌ 不改 `orchestrator/v1/delivery_watch.py` 及任何生产文件；
- ❌ 不改 337 已交付 12 文件（上列禁止触碰清单）；
- ❌ 不删/不弱化/不跳过任何既有测试；
- ❌ 不碰 `state/hold/`、`state/receipts/` 他人回执、`data/` 下任何库文件；
- ❌ 不改 crontab / 不写库 / 不动 registry；
- ❌ 红线 R1–R12 + R11.1 全适用；硬规矩「禁 git add . / git add -A」「data/ 永不进 git」全适用。

---

## §八 后续流程

1. dev 交付 → PM 受理（三读一核）→ PM 粗评 → 派 R11 DS-QA-314（测试/质量独立重跑）→ 结案评审 → 结案（结案编号预取 PM-1422，漂移按开回合实测水位重算）；
2. 与 DS-DEV-337 的顺序协调：两单改动零交集（338 只碰 test_delivery_watch.py，337 不碰它），交付先后不互斥；**合入顺序建议 338 先、337 后**——337 合入后全量 247 全绿依赖 338 先落地，否则 337 结案树仍是红的；
3. 336（#661，已结案）不改状态、不返工；本单为 336 遗留缺陷的独立收口单，台账/索引只在 DS-DEV-338 名下留痕。

---

## §九 依据

- DS-DEV-337 PM-1419 粗评打回记录（`派单-DS-DEV-337-…-开发.md` §打回记录 PM-1419）；
- 纲领 05-公共条款 §十.1 影响面声明、§四 R11 适用范围（代码改动须派）；01-状态与流程定义 受控六词与回边表；
- 实测证据：06:39 UTC 隔离跑 17 例 11F+1E（PM-1419 回合留证）。

---

## §十 Git 结案提交锁定四字段

> 铁规：以下四字段派单时锁定，结案人不得改归属、不得换编号、不得扩缩边界；变更须升级用户重新派单。

### ① 归属线（结案提交走哪条线）
- **DS 系统线**，结案提交由 **PM** 执行（DS-* 前缀归属 PM）。

### ② 编号与预取
- 本线当前最大 PM 回合号：PM-1420（本派单回合）；
- **结案编号预取 PM-1422**（R11 派单回合预计占 PM-1421；如漂移，按开结案回合时台账实测水位取号重算，先例 PM-1413/PM-1418 预取漂移重算）；
- R11 复核单号预取 **DS-QA-314**。

### ③ 结案判据（pass/fail 清单）
- [ ] §三-A P1–P5 全过；
- [ ] §三-B R1–R5 五条反例全过；
- [ ] R11 DS-QA-314 独立复核 PASS（或 PASS_WITH_CAVEAT 且 CAVEAT 不涉判据）；
- [ ] 交付件 / DONE 回执 / patch 三方 MD5+SHA256 一致；
- [ ] 台账 DEV-085 交付回合 + QA 回合在案。

### ④ 交付物边界（结案 commit 纳入范围）
- **纳入**：`orchestrator/v1/tests/test_delivery_watch.py`（修改）；
- **纳入**：`虚拟团队/流转/`（派单 / 交付件 / patch / R11 复核件 / 粗评件——本单名下文件）；
- **共享文件**：台账 / 索引 / 流水谁提交谁整文件带走（§八 双会话约定，禁拆分）；
- **排除**：`data/`、`state/`、337 名下文件、其他一切未点名文件。

---

*PM（本会话） · 2026-12-16 · 派单已生成。待开发交付后受理 → 粗评 → 派 R11 DS-QA-314。*

---

## §打回记录（PM-1421 · 2026-12-16）· 受理 E5 形式缺口

PM 受理三读一核**实质 PASS**（patch 哈希实测一致 / 独立树 `git apply --check` rc=0 / 338+337 同树全量 247 OK），但 `sign accept` 判 **E5 不过** → `--back-to dev` 退回。原因与要求：

### 一、缺口（`sign_gate.py:41 ACCEPT_REQUIRED_MARKERS` 精确匹配零命中）
`纲领/06-协议格式.md` §七（L95-97、L106）要求交付件含三个必答字段，**缺任一个监督者应直接打回**：
- `数据口径声明`
- `指标来源声明`
- `未成交/未执行记录`（闸门匹配字面量 `未成交`）

本单交付件现有三必答（口径一致性 / 来源可追溯 / 影响面）措辞不含上述字面量 → 闸门判缺。参照 `虚拟团队/流转/交付-DS-DEV-336-投递失败兜底告警-开发.md:15-17` 写法（系统链路代码单的标准措辞）。

### 二、要求（纯文档补三行，代码零改动）
1. 交付件「三必答」区补三条**独立条目**，标签逐字使用 `**数据口径声明**` / `**指标来源声明**` / `**未成交记录**`，内容按本单实际（系统链路代码单：未触碰行情/复权/因子数据、不产出收益指标、无下单委托成交）；
2. `sessions/dev/DONE_<单号>.md` 回执重落（补同样三行摘要）；
3. 台账补 dev 补交付回合（`## 回合 DEV-XXX · 2026-12-16 · <单号> 交付件三必答字段补齐`）。
4. **不动项**：patch 文件、MD5/SHA256、基线、代码一律不动；R11 预取编号保留。

### 三、PM 侧自纠（dev 无需处理）
派单 §六.2 原写 `交付件-<单号>-…md` 前缀，与全仓 514 份历史 `交付-<单号>-…md` 及受理闸门 `orchestrator.py:438`（非 AR 段只认 `交付-*`）不符 → PM 已将两份交付件改名为 `交付-…`、派单路径同步更正、索引/台账留痕。dev 后续只写 `交付-` 前缀。

*PM（本会话） · 2026-12-16 · PM-1421 · DS-DEV-337/338 退回 dev 补三必答字段，patch 与代码零改动。*
