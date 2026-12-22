# 复核报告：DS-QA-336 · DS-DEV-355 自流转收尾卫生（bridge 出库 + 派单 SOP 补建卡） · R11 独立复核

> **产出会话：测试/质量**（独立会话，DS-QA-336 · 索引 #687）
> **复核对象**：DS-DEV-355（索引 #686，状态「待复核」）
> **对应复核单**：`虚拟团队/流转/派单-DS-QA-336-独立复核-DS-DEV-355自流转收尾卫生-测试质量.md`（mtime 2026-12-22 19:51，PM-1534 派发）
> **被复核交付**：`流转/交付-DS-DEV-355-自流转收尾卫生bridge出库与派单SOP补建卡-开发.md`（26,842 B，mtime 2026-12-22 18:11:58，**实测 MD5 `c65b29f4461ae80ce43b73ce53e65488`**——⚠️ 与派单/粗评/台账登记值不一致，见 §八 K-1）
> **复核日期**：2026-12-22（20:04 开工，实测至 ~21:0x）　**台账回合**：QA-340
> **环境**：主仓 HEAD `f3491c3`（PM-1532）；取证 worktree 基于 HEAD 干净树（`ac18086..f3491c3` 对本单 20 路径零改动，实测 `git diff --name-only` 为空，两基线等价）；解释器 `.venv/bin/python`（CPython 3.14）
> **纲领版本校验**：sha256 九文件与 `VERSION.md`（v2026-12-21.1）指纹清单逐行一致 ✅

**独立性声明**：本报告由测试/质量会话独立产出，不采信开发/PM/守门人自述；所有数字/结论均为复核方在 `/tmp/dsqa336` 独立 worktree 与主仓只读实测所得，附可复跑命令与原始输出。未采信 PM 粗评任何实测值，全部重跑。

---

## 一、结论

**PASS_WITH_CAVEAT**

- B1–B6 六判据全部独立实测通过（开发交付链实质内容无缺陷）；Caveat K-1/K-2 指向**复核链上游 PM 侧登记**（派单/粗评/台账/索引），K-3/K-4 为环境观察，K-5 为交付件 `/tmp` 清理自述轻微不实（现场级，不涉交付实质与六判据）。
- 建议 PM：结案前按 K-1 以 R7 更正注记修正交付件 MD5 登记（5 处），K-2 复核派单 §三「O-1~O-4」引用错位；其余为留痕观察。

| 判据 | 结果 | 一句话依据 |
|---|---|---|
| B1 范围零越界 | ✅ | patch 20 文件=17D+3M，`.py`/`data/`/库/其他流转文件命中 0 |
| B2 A1–A3 出库+盘保留+探针+反例 | ✅ | 独立 worktree 真跑 `--cached`：ls-files=0、盘 19 文件全在、探针静默；反例裸 apply/--index 真删盘（19→2）坐实 |
| B3 回归+纯增+A6 一致 | ✅ | 14 passed/75 subtests 复现；template 删除行 0（-U0 `@@ -151,0 +152,30 @@`）；policy/.gitignore 改后无矛盾 |
| B4 反例门 R1–R7 复测 | ✅ | close_release 两态输出逐行一致；LEAK_BRIDGE 3 路径在盘；py 零 tracked 依赖 |
| B5 三必答+MD5+时序 | ✅（附 K-1） | sign_gate=True；交付件↔回执↔实测三方一致；R11.1 时序链成立；派单侧登记串误 |
| B6 零越权 | ✅ | 主仓未 apply、无交付后提交、data/ 零写、无 dev 代写复核 |

---

## 二、功能与测试（独立复跑）

**复跑命令/环境**：
```
cd /home/super/workbuddy/fusion-trade
.venv/bin/python -m pytest orchestrator/v1/tests/test_m6_346.py -q -p no:cacheprovider
```
**原始输出（复核方实测）**：`14 passed, 75 subtests passed in 0.14s` ✅（与交付件 §二-A4 / 粗评 §五 计数一致，独立复现）

**全量回归同树 A/B（复核方自设对照，交付件未提供本态）**：
```
cd /tmp/dsqa336/wt_base/orchestrator/v1 && <venv>/python -m pytest tests -q -p no:cacheprovider --tb=no -rf   # 改前
cd /tmp/dsqa336/wt/orchestrator/v1      && <venv>/python -m pytest tests -q -p no:cacheprovider --tb=no -rf   # 改后（bridge 已出库+ignore 在盘）
```
- 改前基线：**16 failed, 399 passed, 84 subtests passed in 68.70s**
- 改后 run1：17 failed, 398 passed（新增 `test_done_stage_352.py::TestA5SandboxE2E::test_a5_three_stages_independent` 1 项）
- 该新增项单跑 `1 passed in 0.54s`；改后 run2 全量：**16 failed, 399 passed, 84 subtests（62.38s）**，FAILED 集与改前 `diff` **完全一致**
- **判定：零新增失败成立**；run1 的 A5 为 flake（顺序/时序敏感），非本 patch 引入。留痕：交付件 §四 登记 13f/402p 与复核方基线 16f/399p 差 3 项，属 `ed5acf8`→`f3491c3` 基树漂移（当日 17:42 后管道态提交所致），与本 patch 无关（见 K-3）。
- 功能缺陷：**无**（本单为仓库卫生+SOP 文档，无产品功能面）。

---

## 三、B1–B6 逐项实测记录

### B1 范围零越界 —— ✅
```
grep "^diff --git" <patch> | wc -l          → 20
grep -c "^+++ /dev/null" <patch>             → 17
git apply --numstat <patch>                  → 20 行；bridge 17 文件删除行合计 1677；3 M 合计 +33 −4（=stat 口径 33 insertions/1681 deletions 一致）
```
- 文件清单：`recon/*.md` 14 + `out/*.md` 3 + `.gitignore` + `versioning_policy.md` + `dispatch_template.md`；**无第 21 文件**；与主仓 `git ls-files orchestrator/v1/state/bridge/`（17）集合 `diff` 为空。
- 违规扫描 `\.py|a/data/|\.db|流转/`：命中 **0**。无任何 `git add .`/`-A` 痕迹（patch 仅点名 20 文件，与派单 §一 六点名项一致）。
- `git apply --cached --stat`：20 files changed, 33 insertions(+), 1681 deletions(-)。

### B2 A1–A3 出库与磁盘保留 + 污染探针 + 反例 —— ✅
独立 worktree `/tmp/dsqa336/wt`（基于 HEAD 干净树，复制 heartbeat/watchdog 两只 json 还原 19 文件现场）：
```
git apply --cached --check <patch>  → rc=0
git apply --cached <patch>          → rc=0
① git ls-files orchestrator/v1/state/bridge/            → 0
② find orchestrator/v1/state/bridge -type f | wc -l     → 19（17 .md + heartbeat.json + watchdog_state.json，逐个点名清单见 /tmp/dsqa336/b2a.log）
   17 .md 与 HEAD blob 逐一 `git hash-object` 比对 → 零 MISMATCH（磁盘内容未被改动）
③ apply 后（未提交中间态）：17 `D` + 目录折叠 1 `??`（旧 ignore 无目录规则，属预期）；
   checkout 3 个 M 文件到磁盘后：17 `D`、`??`=0；模拟结案提交后：bridge 条目 **0**
   git check-ignore -v heartbeat.json / watchdog_state.json / recon/*.md → 全部命中 `.gitignore:44:orchestrator/v1/state/bridge/`
④ 探针 `recon/_dsqa336_probe.md`：创建后 status 条目 0；删除后 status 条目 0（两次输出取证 /tmp/dsqa336/b2b.log）；check-ignore 命中 :44
改后产物 md5（与交付件 §十一 登记逐一吻合）：
   .gitignore 54 行 e5a0fcf883a0a61e21cae9618af64e9c ✓
   versioning_policy.md 61 行 38b680a409d0f20806cb6b12cfc20172 ✓
   dispatch_template.md 181 行 07307637f2ac40e5d6e51d0e1bfae54a ✓
```
**反例（独立新树）**：裸 `git apply <patch>` → 磁盘 19→**2**（17 .md 被真删）；`git apply --index <patch>` → 同样 19→**2**。交付件 §8.2 风险声明**属实**，「`--cached` 或 `git rm --cached` 是唯一安全路径」成立 → 结案必须按派单 §十③ 点名 `git rm --cached`。

### B3 回归 + A4–A6 纯增 —— ✅
- `.gitignore` diff：新增仅 2 行（注释 + 整目录规则，行 43–44，原 43/44 heartbeat/watchdog 两规则保留为 45/46，实测 `git show <patch>` hunk `@@ -40,8 +40,10 @@`）。
- `dispatch_template.md`：删除行 **0**；唯一 hunk（-U0）`@@ -151,0 +152,30 @@`（复核方在自有 worktree `-U0` 实测复现；默认上下文形态 `@@ -149,3 +149,33 @@` 等价）；§零~§十 标题序列新旧逐行一致，仅末尾追加 §十一（155 行起，181−151=+30）；§十一 含「④ 回执落点（PM-1518 补）」实测在位（行 179）。
- A6 一致性：改后 `versioning_policy.md` §2 类别 B 两行→整目录一行、§1 类别 A 移出 recon/out 两行；grep「跟踪/recon/out/bridge」全文无残留矛盾语句（仅 §0 PM-1498 取证历史叙述，属「历史判定保留原文」既有口径）。

### B4 交付件 §三 R1–R7 反例门独立复测 —— ✅
- **R2/close_release tracked 核验不受影响**：`scripts/close_release.py --id DS-DEV-355` 干-run 在改前树（wt_base）与改后树（wt，bridge 已出库+ignore 生效）输出**逐行一致**（均「✅ 全通过：交付链文件均 tracked」）；`grep -in bridge scripts/close_release.py` 命中 **0**（bridge 不在其核验面）。
- **LEAK_BRIDGE（test_m6_346.py:31-35）3 路径主仓在盘**：`heartbeat.json` ✓ `watchdog_state.json` ✓ `recon/DS-DEV-346-54aff7e6af.md` ✓（后者 md5 `1be1e4cfb9db00d184be97b42ac5f3b0` 与交付件 §十一 登记一致）；该测试文件 mtime 2026-12-22 01:55，patch 不触及 `tests/`（B1 命中 0）。
- **零代码依赖**：`grep --include=*.py -rn "state/bridge" orchestrator/ src/ scripts/` 仅 `drill/m6_e2e_drill.py:292/314`（运行期剔除前缀，路径判定非 tracked 判定）；`orchestrator/v1/*.py` 顶层与 `adapters/` 对 `state/bridge` 命中 **0**；无任何代码按 `git ls-files`/tracked 状态消费 bridge .md（专项扫描 0 命中）。heartbeat 现由桥在写：复核方实测 `ts 2026-12-22T09:11:18Z`（交付件记录 06:49:33Z 为书写时点值，持续刷新正常）。
- R1/R3/R4/R5/R6/R7（交付件 §三 反例门六项）逐条与实测一致：无 `rm`、无 `git rm -r state/`、ignore 仅整目录一条、既有节编号未动、tests 零改动、路径原样。

### B5 三必答 + MD5 + 时序链 —— ✅（附 K-1）
```
.venv/bin/python：sign_gate.validate_deliverable(text, role="DEV") → (True, [])
三必答字面标记「数据口径声明/指标来源声明/未成交」各 1 处，§九按「不适用+理由」填写（工程卫生单豁免口径成立，零写库/零指标/非交易场景）
md5sum：交付件 c65b29f4461ae80ce43b73ce53e65488（26,842B/mtime 18:11:58）
        patch  4cba5143c2da239fbef4bfbde8f99fc0（233,891B/15:52:38）
        回执   DONE_DS-DEV-355_20261222101503.md 4,140B/18:14:16；回执内登记交付件 MD5=c65b29f44…✓、patch=4cba5143…✓
```
- **交付件 ↔ 回执 ↔ 实测三方一致** ✅（回执由 `v1bridge.collect` 于第二次交付 mtime 18:11:58 之后收取，无倒挂；文件名戳 10:15:03Z=18:15:03+08 与 mtime 18:14:16 差 ~47s 属落盘/取戳先后，不影响时序判定）。
- **R11.1 时序链**：patch(15:52) < 交付件返工(18:11) < 回执收取(18:14) < 粗评(19:44 叙述/文件 19:46) < 派单-336(19:51) ✅ 成立。
- ⚠️ **派单侧登记串误**：派单头注、粗评、台账 PM-1534、索引 #686/#687 备注共 **5 处**把交付件 MD5 记作 `c65b29f59a689bcc7c1d2ecf25a0d05e`——该串在全仓无任何文件/历史版本与之匹配（旧回执与 f148798 提交版实测均为 `4367fe4a3e41c12c78d6e264ee214259`）→ PM-1534 转录错误。开发交付链无涉。详见 §八 K-1。

### B6 零越权 —— ✅
- 主仓未被 apply：`git ls-files bridge` 仍 17、`.gitignore` 仍 :43/:44 无目录行、`dispatch_template.md` 仍 151 行 §零~§十；交付件对工作区 HEAD 呈未提交 M（4+/4−=§九 字段名补注+§十一 自指更正，内容哈希 `c65b29f4461…`/mtime 18:11:58 与复核方 20:26、20:41 两次实测及新回执登记完全一致，属 PM-1531 先提交旧版/PM-1522 返工待结案提交的正常态，非复核后异动）；patch 已提交无工作区变化。
- `git log`：交付件 mtime 18:11 之后主仓**零提交**（HEAD=f3491c3 18:04，PM-1532 在交付前）。
- 零写库旁证：`data/fusiontrader.db` mtime 14:03:29（开发会话开工前）、分钟线库 mtime 11-27；patch 无数据层文件；复权口径 `adj_factor`/`level_tag` 零触碰（§九-4 声明复核一致）。
- 无越权代写：`流转/` 下 355 相关复核报告仅本报告（dev 自述未写，实测无第二件）；状态列六词合规（#686「待复核」、#687「已派发」，均由 PM 署名推进）；索引/台账在办状态与目录现场一致。
- 交付件自曝 §十-1/§十-2 与复核方实测吻合（worktree 全量基线差异属环境；A6 超字面改动已在派单 §乙① 依据内）。
- **K-5（清理登记）**：交付件 §十-6 如实自曝 `_wt`/`_verify`/`_verify2` 三 worktree 留至结案（与实测一致，诚实✓）；但头部行 6 称 `/tmp/dsdev355_regen`「验证后移除」**不实**——2026-12-22 20:40 实测仍在盘（主仓 `git worktree list` 在列）。/tmp 现场、不污染主仓、不改六判据结论，列入结案批次一并清理。

---

## 四、红线与约束（独立复核逐条）

| 红线 | 判定 | 依据 |
|---|---|---|
| R1 数据不得造数 | 不适用 | 零写库、patch 无数据层；主仓 db mtime 复核（B6） |
| R2 滑点显式建模 | 不适用 | 非策略/交易单 |
| R3 不得跳步/重复样本外 | 不适用 | 协调线文档单；无 R3 消耗（交付件 §六 声明与台账吻合） |
| R4 指标无双管线 | 不适用 | 零指标代码改动 |
| R5 口径对齐先于接入 | 不适用 | 无接入变更 |
| R6 预注册/试验次数 | 不适用 | 非回测单 |
| R7 未提交=未交付/不采信自述 | 符合 | 交付件+patch+回执已落 PM 可读落点 `流转/`（worktree 硬规则）；提交归 PM 结案（§十③ 口径）；自述全部实测 |
| R8 计划字段开仓前 | 不适用 | 非交易执行 |
| R9 IS 分解未成交 | 不适用 | 非回测 |
| R10 模拟盘数据生产层 | 不适用 | 非模拟盘 |
| R11 不得越权代写复核 | 符合 | dev 未写复核（实测）；本报告为 QA 会话独立产出 |
| R11.1 索引行/复核单同步+时序 | 符合 | #686 待复核 + #687 已派发同批入账；时序链成立（B5） |
| R12 策略线禁 DS 前缀 | 符合 | 本单系统线 DS-*；patch 触及的 SL-AR-031/032 为 bridge 运行态文件名（非策略线文档），无违规 |

| 约束 | 判定 | 依据 |
|---|---|---|
| C1 技术栈固定 / C2 存储口径统一 / C3 指标层独立 / C4–C8 | 不适用或符合 | patch 仅 .gitignore/config 文档/SOP 模板，零依赖零存储零代码变更 |

数据抽查/指标抽查/口径校验抽查：**不适用**——本单零写库、零数据层改动、零指标计算（三必答 §九 原文 + B6 实测佐证）。

---

## 五、Evidence Matrix

| 验收项 | 结论 | 复核方证据（可复跑） |
|---|---|---|
| A1 patch 恰 20 文件 | PASS | `grep -c "^diff --git"` = 20（/tmp/dsqa336/b1.log） |
| A2 17 `+++ /dev/null` | PASS | grep 计数 17；numstat D 侧 1677 行 |
| A3 ls-files=0/盘 19/探针静默/check-ignore :44 | PASS | wt 实测（b2a.log/b2b.log，提交态条目 0） |
| A4 主仓 test_m6_346 14/75 | PASS | 主仓复跑 0.14s（b3a.log） |
| A5 template 纯增 +30/-0 | PASS | 删除行 0；-U0 `@@ -151,0 +152,30 @@` 复现（b3a/b3b.log） |
| A6 policy 同步无矛盾 | PASS | 改后 61 行全文 grep 无残留冲突（b3b.log） |
| §8.2 反例风险 | 属实·已登记 | 裸 apply 与 --index 均 19→2（b2c.log）→ O-1 |
| 三必答 sign_gate | True | validate_deliverable(role='DEV') → (True, []) |
| 三 MD5 链 | 交付链一致 | 实测 c65b29f44…/4cba5143…；回执登记吻合；派单侧串误→K-1（b5a/b5d.log） |
| R11.1 时序链 | 成立 | 15:52→18:11→18:14→19:44→19:51（stat 实测） |
| 全量回归零新增失败 | PASS | 同树 A/B 失败集 diff 空（full_base.out/full_wt2.out） |
| 主仓零污染（复核方自证） | PASS | 复核后 `git status --porcelain` 对本单 20 路径与 §四 禁止清单全部无变化；仅新增本报告+双回执+台账 1 回合 |

---

## 六、O-1~O-4 结论（QA 侧登记；派单原文未定义，见 K-2）

- **O-1（§8.2 反例风险登记）**：复核方实测坐实裸 `git apply`/`git apply --index` 均真删 17 个磁盘文件（19→2）。**结论：风险声明属实，结案必须走 `git rm --cached`/`git apply --cached` + checkout-index 路径；已写入本报告 B2 供 PM 执行。**
- **O-2（交付件自曝超字面 A6 改动）**：`versioning_policy.md` 同步删 §1 类别 A recon/out 两行超出派单字面「§2 同步」。**结论：属消除「同路径同时列 A（不跟踪）与 B」自相矛盾的必要最小改动，有派单 §乙①/⑤ 授权依据，验收通过，不退回。**
- **O-3（heartbeat 活跃写与出库并存）**：复核方实测 heartbeat.json `ts 2026-12-22T09:11:18Z`（晚于交付时点 06:49:33Z），桥仍在写、出库不阻断运行；提交态 status 对 bridge 零条目。**结论：出库与运行态解耦成立，无观察风险。**
- **O-4（骨架卡片/回执链现场）**：`sessions/qa/PENDING_DS-DEV-355.md`（stage: test）与 `PENDING_DS-QA-336.md`（stage: check）双卡在位；旧错位回执 `tasks/rejected/DONE_DS-DEV-355.md`、旧归档 `receipts/DONE_DS-DEV-355.md`（07:58Z 版）为历史留存不复用。**结论：本 QA 按 §三-2 补正写双 DONE 回执，PM 结案时请确认 advance 收取归档双件。**

---

## 七、三必答声明（复核方自身）

1. **数据口径声明**：不适用——本复核零写库、零数据层改动；仅只读主仓 + `/tmp/dsqa336` 独立 worktree 取证。
2. **指标来源声明**：不适用——不涉及指标计算/回测/信号；本报告中全部数字为复核方命令实测（非引用开发/PM 值）。
3. **未成交/未执行记录**：不适用——非交易执行场景。

## 八、Caveat K-1~K-5（不构成判据缺陷，需 PM 处置）

- **K-1（须更正，PM-1534 转录错误）**：交付件 MD5 实测 `c65b29f4461ae80ce43b73ce53e65488`（=回执登记值），但**派单头注/粗评/台账 PM-1534/索引 #686 备注/索引 #687 备注共 5 处登记 `c65b29f59a689bcc7c1d2ecf25a0d05e`**——该串与现文件、f148798 历史版（`4367fe4a…`）、任何候选文件均不匹配。影响：B5 字面判据「登记与实测一致」在 PM 侧文档不成立。**处置**：QA 不改动被复核链文件，请 PM 结案时以 R7 更正注记修正 5 处，勿覆盖原文。
- **K-2（派单自身格式观察）**：派单 §三-1 要求报告含「O-1~O-4 结论」，但复核链全部文档（派单/交付件/粗评/台账 PM-1517~1536/索引两行）检索无 O-1~O-4 定义（同族 O 项存在于 DS-DEV-353/SL-QA-136 链，疑模板引用错位）。本报告按 §六 QA 自登记四项结论补位，标「未查证上游定义·待核」并升级 PM。
- **K-3（全量回归口径）**：交付件 §四-1 命令字面（仓根 `pytest orchestrator/v1/tests -q`）在现主仓/worktree 均 collection error（`test_080` `import safeio` ModuleNotFoundError，tests/ 无 conftest，需 `cd orchestrator/v1` 内跑或注入 sys.path）；复核方以内部形态完成 A/B。且交付件基线 13f/402p 与复核方 HEAD 基线 16f/399p 差 3 项 = `ed5acf8`→`f3491c3` 基树漂移。**处置**：不影响本 patch 结论（同树 A/B 失败集一致）；建议后续交付件回归命令写明调用目录。
- **K-4（工作区漂移旁证）**：主仓 `test_m6_346.py` 存在 +21 行未提交改动（属其他在办单，非本 patch 文件——B1 已证 patch 不含 tests/）；14/75 实测在该漂移态复现。结案提交时请 PM 注意该文件归属口径，勿与本单混提。
- **K-5（清理自述不符·现场级，详 §三-B6）**：交付件头部行 6 称 `/tmp/dsdev355_regen`「验证后移除」不实（20:40 实测在盘）；§十-6 自曝其余三 worktree 留至结案与实测一致（诚实✓）。不涉交付实质、不改六判据；列入结案批次清理项（连同本复核 `/tmp/dsqa336/wt`、`wt_base`）。

## 九、零越权声明（复核方自证）

本会话仅新建：本报告、`sessions/qa/DONE_DS-QA-336.md`、`sessions/qa/DONE_DS-DEV-355.md`、台账追加 1 回合（QA-340）；`/tmp/dsqa336` 取证目录（反例用 2 个 worktree 已随取证删除；`wt`/`wt_base` 留至结案同批删除，`git worktree remove` 本会话权限未放行，请结案批次执行 `git worktree remove --force /tmp/dsqa336/wt /tmp/dsqa336/wt_base`，日志保留至结案）。未改派单/粗评/交付件/索引/红线；未判 gate、未签字、未 git commit/add；未触 `data/`。复核期间主仓并发活动（PM 会话 20:31 对 DS-DEV-355 的 sign_rejected 记录）与本会话无关，留痕知悉。

**可复跑清单（PM 验收用）**：见 /tmp/dsqa336/（b1.log/b1b.log/b2a.log/b2b.log/b2c.log/b3a.log/b3b.log/b4a.log/b4c.log/b4d.log/b4e.log/b5a.log/b5c.log/b5d.log/b6.log/final.log/full_base.out/full_wt.out/full_wt2.out/fail_base.txt/fail_wt2.txt/numstat.txt）。
