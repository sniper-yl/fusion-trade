# 派单：SL-DE-150 · SL-DE-147 遗留收尾：读取侧 PIT 选择器落地 + 落点清单三要素 + requirements 补登 · 数据工程

> **单号**：SL-DE-150（#5077，策略线）｜**台账回合**：SL-412（本回合新立）
> **派发角色**：策略线守门人（本会话）｜**承接角色**：数据工程（SL-DE-* 段）
> **任务性质**：遗留收尾单（新增只读 PIT selector 模块 + 改造 `web/server.py` 两处读取查询 + 《存量前视落点清单》三要素补全 + `requirements.txt` 补 2 行；**禁改** `stock_daily` / `concept_membership` / `stock_industry` 任何数据行、禁改快照写入脚本）
> **立单时间**：2026-12-29｜**优先级**：P1
> **依据**：`结案评审-SL-DE-147-概念行业前视止血与快照自建-守门人.md`（9,531 B / `97e5884cdbc08e9056bae8a54c500e20`）§四 遗留 L-1/D-2、D-3、L-2；`复核报告-SL-QA-150-独立复核-SL-DE-147-概念行业前视止血与快照自建-测试质量.md`（34,683 B / `64dd430f1ae4887587b4617b4977defc`）§二 D-2/D-3、§五 L-1/L-2
> **批准**：用户 2026-12-29「先把遗留问题派单解决」
> **R11**：适用（代码改动 + 读取口径）；预取 SL-QA-155（#5080），待本单交付并粗评放行后落独立派单件
> **提示词**：见会话正文（本文件不内嵌提示词）

---

## §零 前置状态核实确认（派单前必填）

- [x] 白名单检查通过：非白名单任务（`grep SL-DE-150 虚拟团队/白名单.md` 无命中）
- [x] 索引实行已读：新单，本回合新增 #5077（原 SL 行全为结案，无同主题在办单）；`pre_dispatch_check SL-DE-150` 输出「索引中未找到该任务」符合新单预期，rc=0
- [x] 台账最新回合已读：SL-411（SL-DE-145/SL-QA-148 结案；编号水位 SL-411 → 本回合 SL-412）
- [x] 交付件/报告 mtime 已读：QA-150 报告与主仓 `流转/` 同稿（34,683 B / `64dd430f1ae4887587b4617b4977defc`）；SL-DE-147 结案评审（9,531 B / `97e5884cdbc08e9056bae8a54c500e20`）
- [x] 三源一致性确认：☑ 一致（索引 #5068「结案」/ 台账 SL-406、SL-411「结案」/ QA-150 报告与主仓同稿）
- [x] hm_map 专项核查：不涉及
- [x] 取件指纹机出机核（G-4）：`python3 scripts/fingerprint_check.py dump --tid SL-DE-150` → `outbox 无目录`（新单，无既有产物可取件）
- **派单人/时间**：策略线守门人（本会话）/ 2026-12-29

---

## §零-A 背景与前置（已定，勿重议）

- 前情：SL-DE-147 于 2026-12-29 结案（SL-406，PASS_WITH_CAVEAT）。QA-150 独立复核报告（34,683 B / `64dd430f1ae4887587b4617b4977defc`）揭出三项遗留：
  - **D-2 / L-1（读取侧 PIT 选择器未落地）**：交付 5 件产物中 `<=` 快照选择器实现数为 0（`slde147_weekly_snapshot.py` 的 as-of 为精确日匹配，非 step-function）；`src/` 全树无 `concept_membership` / `stock_industry` 读取代码；唯一存量读取方 `web/server.py:2705-2714` 两处查询无 `snapshot_date` 过滤、无 `source_tag` 去重——`.fetchone()` 跨多快照日取到 2026-11-11 旧行（如 `bj.920000`），`concept_cnt` 跨快照日重复计数。跨多快照日重复 code：`stock_industry` 5,581 / `concept_membership` 5,445（QA-150 实测）。
  - **D-3（清单三要素不齐）**：《存量前视落点清单》（`_queue/outbox/SL-DE-147.1/attach-前视落点清单.md`，5,878 B / `894d7c0778824e17db81bb510a5001bb`）未达判据 1「文件 / 单号 / 行号」齐全要求——`grep -c "SL-DEV-"` = 0，A1/A2 文件栏为「源码符号」，B1–B6 为泛称，缺文件路径/行号/单号列。
  - **L-2（依赖欠账）**：`requirements.txt` 未列 `PyYAML` 与 `croniter`（QA 实测 `.venv` 内 `import yaml` 成功 6.0.4、`import croniter` 失败 `ModuleNotFoundError`；`scripts/slde147_schedule_check.py` 直接 `import yaml` 与 `import croniter`（后者为可选 fallback））。
- PIT 判定口径（SL-DE-147 已写死，勿重议）：**信号日 t 只准用 `snapshot_date <= t` 的最近一个快照行（step-function PIT）**；同日同股同概念按 `(code, block_code)` 去重；无快照显式 `available=false`；不得读 `snapshot_date > t` 行；vendor 冲突显式计数留档。
- 现状（SL-DE-147 交付 §六 只读实测）：`concept_membership` 125,444 行、2 个快照日（2026-11-11 / 2026-12-02）；`stock_industry` 5,667 行、快照日 2026-11-11 / 2026-12-06（另 PIT1 快照 2026-12-28）。
- **不在本单**：落点清单 A1/A2（`industry_neutralize` / `make_academic_classic_panels` 增 `as_of`）归 SL-2 检验管线组装统一落；本单只登记，不改 `src/factors/*`。

## §一 任务目标（要做成什么）

1. **新增只读 PIT selector 模块**（建议 `src/data/pit_snapshot.py`，须落 `src/` 内）：
   - 至少提供按表（`concept_membership` / `stock_industry`）+ `code`（单码或全量）+ `as_of` 日期 t 的查询接口；
   - 语义写死：对给定 t，取该 `(表, code)` 中 `snapshot_date <= t` 的最大 `snapshot_date` 的全部行；`concept_membership` 同日同 `(code, block_code)` 去重；无快照返回 `available=false` 的空结果（不得回退到更晚快照、不得抛未定义异常）；禁止读 `snapshot_date > t`；内部 SQL 使用参数绑定；
   - 连接只读（`mode=ro`）。
2. **改造 `web/server.py:2705-2714` 两处查询**：改用 selector（或等效 SQL：先 `MAX(snapshot_date) WHERE snapshot_date <= :t` 再按该日过滤 + 同日去重），修复「`fetchone()` 取 2026-11-11 旧行」与「`concept_cnt` 跨快照日重复计数」两缺陷；展示端 t 取请求当日（UTC+8 自然日）并写进交付件。交付须含**修复前/后对比证据**（复现旧 bug + 修复后正确值）。
3. **《存量前视落点清单》三要素补全**：出终稿 `attach-前视落点清单-终稿.md`（放 `outbox/SL-DE-150.1/`），每行补齐【文件路径（可回查）+ 行号或精确符号 + 单号列】；单号列有实单号填单号，无则填 `无（首次登记：SL-DE-147）`；禁止保留「源码符号」等泛称；三分类（含前视 / 已用快照日后样本 / 不受影响）条目与结论原则上不变，如需改动逐条列明前后值。
4. **`requirements.txt` 补登**：按现有排法补 `PyYAML` 与 `croniter` 两行（先查重不重复）；只补登，不改脚本逻辑、不装包、不动其他依赖行。

## §二 前两次漏洞 → 本单针对性硬化

1. SL-DE-147 首次交付缺口（D-2：派单要求「读取侧 selector」未实现即交付）→ 本单 selector 与 web 改造列为硬判据（判据 1–3），须实跑测试与前后对比证据；不得以「仅登记后续」充数。
2. SL-DE-147 清单缺文件/单号（D-3）+ G-4 手抄指纹教训 → 判据 4 用机械 grep 核验；交付内指纹必须由 `python3 scripts/fingerprint_check.py dump --tid SL-DE-150` 机出，禁手抄。
3. QA-150 seal 机检项 → Evidence Matrix 七列、mtime 纯整数、三必答三字段齐（含 未成交·未执行记录声明），否则 seal_fail。

## §三 执行规格与约束

- 只读生产库；禁改 `stock_daily` / `concept_membership` / `stock_industry` 数据行；禁改 `scripts/slde147_weekly_snapshot.py` 等快照写入脚本；禁改 `src/factors/*`。
- 单元测试须用临时 sqlite 夹具（不依赖生产库），至少覆盖：3 个快照日、同日多 `block_code`、注入未来快照行、t 早于最早快照；交付列复跑命令与输出。
- 交付形态：`虚拟团队/流转/_queue/outbox/SL-DE-150.1/`：`交付-SL-DE-150-…md`（首行 `# 交付：SL-DE-150`）、Evidence Matrix（七列 E1–E5）、`attach-前视落点清单-终稿.md`、`patch-SL-DE-150-*.patch`（`git diff --no-index` 生成，空树可 apply）、`evidence/`、`DONE_SL-DE-150.md`（stage=check / status=done / attempt=1）。
- 判据（逐条自检并附证据，≥8 条）：
  1. selector 测试五项全过（t<最早快照→`available=false` 且 0 行；t 介于两快照间→取 ≤t 最近快照；t=快照日→取该日；同日多 `block_code` 去重后计数 1；`snapshot_date > t` 零命中）。
  2. 生产库只读抽验 ≥3 个 code（含 `bj.920000`）返回 `max(snapshot_date <= t)` 且无未来行，与手工 SQL 复算一致。
  3. `web/server.py:2705-2714` 已改：修复前复现（旧行/重复计数）+ 修复后正确值证据；语法/import smoke 通过。
  4. 落点清单三要素：`grep -c "SL-"` > 0；文件列全为可回查路径；无「源码符号」泛称残留；行号/符号具体；三分类统计不变或变更逐条列明。
  5. `requirements.txt` diff 仅新增 `PyYAML`、`croniter` 两行且无重复。
  6. 零越界：改动仅限授权文件（selector 模块/测试、`web/server.py`、`requirements.txt`、交付/附件/patch）；生产库零写证据；`data/` 未入 git。
  7. patch 空树 `git apply --check` + `apply` 通过，重建文件 MD5 与交付一致。
  8. Evidence Matrix 七列齐、mtime 纯整数、三必答三字段齐；`fingerprint_check.py dump --tid SL-DE-150` 入交付；回执 stage=check status=done。

### §三-B 反例门槛（不得留空，≥3 条，逐条实跑）

1. 夹具注入 `snapshot_date > t` 行 → selector 结果零命中该行（且 `available` 判定不回退到未来行）。
2. t 早于最早快照 → `available=false` 且不返回任何行（不抛异常、不取最早行充数）。
3. 同日同 `(code, block_code)` 多行（不同 `source_tag`/vendor）→ 去重后 1 行且 vendor 冲突计数留档。
4. `bj.920000` 在 `stock_industry` 两快照日（2026-11-11 / 2026-12-28）→ web 查询取 2026-12-28 行，不再取 2026-11-11。

- §四 结论分档：PASS / PASS_WITH_CAVEAT / FAIL（证据不全即 FAIL）。
- §五 交付要求：交付件/附件/patch 放 `outbox/SL-DE-150.1/`，seal 机检 9/9；不写台账/索引（守门人统一记）。
- §六 红线：禁 `git add .` / `git add -A`（de 不得执行任何 `git add`/`git reset`/`git stash`/`git checkout --`，见 R7）；`data/` 永不进 git；不复制生产库；只推 gitea；不消耗 R3；越界即返工。

---

## R7 追加 · 2026-12-29 · 多 de 会话并行期硬约束（守门人）

> 追加写，不改前文。背景同 SL-DE-149 R7：de 并行时共享 git 索引会互清暂存区/抢 lock。
1. **禁共享 git 索引操作**：不得执行 `git add` / `git add -N` / `git reset` / `git stash` / `git checkout --`；patch 用 `git diff --no-index /dev/null <file>` 等只读方式在 `/tmp` 生成。
2. **只写本单目录**：只写 `outbox/SL-DE-150.1/`、授权源文件与 `/tmp/slde150/`；不得触碰他单产物。
3. **台账/索引只有守门人写**：de 不写 `05-台账.md`、`00-任务闭环索引.md`、`01-任务变更流水.md`。
4. **外部源限速**：本单应零网络请求；如确需访问，单线程 + 间隔 ≥1s，遇 429/空页有界重试。
5. **交付件形式**：首行 `# 交付：SL-DE-150`；Evidence Matrix 七列；三必答三字段齐；回执 `DONE_SL-DE-150.md` 含 `task_id/stage/role/status` 四行（stage=check，禁写 done 作 stage）。

---

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线
- 线别：☑ 策略线（结案人=守门人）
- 判定依据：SL-* 单号 + 交付物属策略线数据/代码前置；结案随守门人 SL 回合提交。

### ② 编号锁定
- 本单：SL-DE-150（#5077）；预取 R11：SL-QA-155（#5080）
- 锁定时点：2026-12-29（落笔前 grep 空号自检）

### ③ 结案判据（验收通过硬条件）
- [ ] 判据 1–8 全过（selector/测试/web 修复/清单三要素/requirements/零越界/patch/机检）
- [ ] R11 独立复核（SL-QA-155）PASS 或 PASS_WITH_CAVEAT 无阻断项
- [ ] 反例门槛 4 条实跑通过

### ④ 交付物边界
- 仅：`outbox/SL-DE-150.1/` 交付件+清单终稿+patch+evidence+DONE；授权改动 `src/data/pit_snapshot.py`（或类似路径）+ 其测试、`web/server.py`、`requirements.txt`；`data/` 永不入 git；点名 add，禁 `git add .` / `git add -A`。

---

*策略线守门人（本会话） · 2026-12-29 · SL-412 · SL-DE-150 已派发*
