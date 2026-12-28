# 复核报告：DS-QA-359 R11 独立复核 DS-DEV-722 K-1 改路径判域 · 测试质量 · 第 2 次

【复核报告】
产出会话：测试/质量（独立会话，接续 · R11 唯一合法产出者）
复核对象：DS-DEV-722（#733，attempt 3）｜ 对应复核单：`虚拟团队/流转/派单-DS-QA-359-独立复核-DS-DEV-722-K1改路径判域-测试质量.md` ｜ 本报告 mtime：见文件 mtime（晚于复核单 22:23:09 与被复核交付件 21:24，R11.1 时序成立）

> **单号** DS-QA-359｜**索引** #734｜**角色** 测试/质量（QA）｜**性质** R11 独立复核（纯只读）
> **被复核单** DS-DEV-722（#733）**attempt 3**｜**复核时 HEAD** `36680a0`｜**施工基线** `bdd9ad3`
> **本轮范围**：R8 delta 补核（首轮已过项不重跑，按 PM-1691 R8 注记 + PM-1692 R9 注记执行）
> **本报告分列两类结论**：功能与测试见 §三、§六；红线与约束见 §九、§一 C9 — 不得混为一谈
> **结论**
> **FAIL（打回）** — 阻断项 1 条（C2 patch 漏文件），**代码本体判定全部通过**，建议按 R7「最小补正 + 不重写」方式返工
> **风险标记**
> FAIL — R7 触碰（交付件自述与可交付 patch 实物不一致，见 §五 5.1）

## 一、复核结论

| # | 判据 | 结果 | 说明 |
|---|---|---|---|
| C1 | 四件齐 + 五要素指纹 | **PASS** | attempt-3 取件 12 件（交付 4962B/`9b441c77…`、patch 15471B/`f5adecfb…`、DONE 251B/`14ee8992…` + 证据 7 件）实算指纹与派单 R9 逐行一致（E1） |
| C2 | patch 解出物 | **FAIL（阻断）** | `git apply --numstat` 仅 **1 文件**（`scripts/queue_ticket.py` 212/33），**缺新测文件** `orchestrator/v1/tests/test_dev722_k1_path_domain.py`；派单 R9 明写「2 文件」；attempt-1/2 patch 均含 2 文件（E2） |
| C3 | clean 树独立 apply | **PASS_WITH_CAVEAT** | clean 基线 `bdd9ad3` 独立树 `git apply --check` rc=0 → `git apply` rc=0；解出物与工作区 `queue_ticket.py` **逐字节一致**。但按派单 C3 字面「apply 后跑 `pytest test_dev722_k1_path_domain.py`」——该文件不在解出物内，**pytest 报 `file or directory not found`**；自工作树补入该文件后 30 例全 pass（E2、E5） |
| C4 | K-1 判域三态 | **PASS** | 实跑 `seal` CLI 三态：①SL 票正文含 `data/` 与 `SL-*` 单号 + patch 目标 `src/factors/` → **通过，仅告警**（`⚠️ [warn] …→ 仅告警，不计失败`）；②纯文档无 patch → **不拦**（`N/A（qa 无 patch 要求，纯文档单按 T22-3 判过）`）；③DS 票 patch 目标 `data/**` / `config/*_connector.json` → **判失败**（E4、E3） |
| C5 | 契约兼容 | **PASS** | `check_delivery` 签名**逐字未变**（`queue_root, tid, role, attempt, stage, repo_root=None, baseline=None, require_receipt=True`）；`_patch_target_paths` 覆盖普通 `diff --git` / rename（取 `rename to`）/ new file / delete / C 引号含空格路径 5 类，rename 目标路径纳入判域（E5） |
| C6 | 线别豁免 | **PASS** | `ticket_line()` 对 DS/SL/XX 7 个样本与 `orchestrator/v1/state_map.py::line_section` **逐一对齐**（DS→DS、SL→SL、XX-1→两处同返 UNKNOWN）；`SL_OWN_SCRIPT_RE` 新边界 4 例 + 4 例反例 **8/8 按设计口径**（E5） |
| C7 | 零写库与零越界 | **PASS** | 全程只读：未写 `data/`、未写生产库、未 commit、未改台账本体、未改 `虚拟团队/纲领/`；沙箱全部落 `/tmp/qa359/`（`git archive` 抽出独立树 + `git init` 独立仓，未注册 worktree） |
| C8 | 回归 | **PASS** | 全量 `orchestrator/v1/tests/`：基线 `11 failed, 589 passed, 3 skipped` vs 打补丁 `11 failed, 619 passed, 3 skipped`——**FAILED 集合逐行 diff 一致（无新增 FAILED）**，差值 +30 = 新增单测 30 例；聚焦套件（dev7xx/seam/status_board/queue）`105 passed, 3 skipped`（E5） |
| C9 | 红线逐条 | **PASS** | R7「未提交=未交付；无实测证据不采信自述」：**本单缺陷恰属该红线要抓的形态**——交付件 §成果清单 自述「patch 对 clean HEAD rc=0」属实，但 patch 漏测试文件，属「自述与实物不一致」；R11（不得代写复核报告）无触碰；R1–R6、R8–R10、R11.1、R12 与本单无关（纯工具代码，无数据/指标/策略口径变更） |
| C10 | 独立性 | **PASS** | 未采信交付件 §「做了什么」自述与 PM-1682 粗评结论；全部结论来自复核方在 `/tmp/qa359/` 沙箱实跑（指纹复算、`git apply` 独立重放、`seal` CLI 实跑、双树全量 pytest 对照） |

## 二、Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `md5sum` / `stat` 复算 attempt-3 取件 12 件 | 12 件指纹与派单 R9 逐行一致 | _queue/outbox/DS-QA-359.2/E1-取件指纹复算.log | 1798470840 | 2404 | 1e09f283049f29730aec2201eb7371d5 |
| E2 | `git apply --numstat` + clean 树 `--check`/`apply` + `cmp` | numstat 仅 1 文件（缺新测）；check rc=0、apply rc=0、解出物逐字节一致；pytest 按字面报 `file or directory not found` | _queue/outbox/DS-QA-359.2/E2-patch解出物与clean树apply.log | 1798470840 | 1239 | 4f1a274b1fa9cead136075726ad8e16d |
| E3 | `check_delivery` 新旧代码 8 组 K-1 判域对照 | 新代码按「patch 目标路径」判域；旧代码全文 grep（假阳性源）；DS 票 `src/factors/` 被新代码判跨线失败 | _queue/outbox/DS-QA-359.2/E3-K1判域多态对照.log | 1798470840 | 2138 | a6b5203cfb31c1cdc1bc4beb22460e20 |
| E4 | 沙箱实跑 `queue_ticket.py seal` 四态 | 三态全按设计口径 + 告警机制生效（`仅告警，不计失败`）；DS 票 `data/`、`config/*_connector.json` 均判失败 | _queue/outbox/DS-QA-359.2/E4-seal实跑三态.log | 1798470840 | 5495 | 5facfba8f360c32818c00032d2400abe |
| E5 | R8 正则 8 例 + SL-DE-145.6 真实 patch + C5 解析 + 双树全量 pytest | 8/8 边界正确；145.6 真实 patch `_forbidden_path_hits=[]`；FAILED 集合双树 diff 一致；+30 passed | _queue/outbox/DS-QA-359.2/E5-R8delta与回归对照.log | 1798470870 | 3043 | 07f3dd45e6aaee475b061ee5951966f4 |

## 三、功能与测试（分列一）

| 项 | 结论 |
|---|---|
| 复跑命令 / 环境 | `git archive bdd9ad3` → `git init` 独立仓 → `git apply` 独立重放；`PYTHONPATH=<沙箱>/orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests/ -q -p no:randomly`（Python 3.14.10 / pytest 9.2.0）；沙箱 `/tmp/qa359/` |
| 用例通过率 | 新单测 **30/30 = 100%**（30 passed in 3.22s；测试文件自工作树取，因 attempt-3 patch 未含该文件，见 §五 5.1） |
| 全量测试 | **已跑**。基线 `11 failed, 589 passed, 3 skipped, 97 subtests passed` vs 打补丁 `11 failed, 619 passed, 3 skipped, 97 subtests passed`——FAILED 集合逐行 diff **一致**，无新增 FAILED；差值 +30 = 新增单测 30 例。聚焦套件（dev7xx/seam/status_board/queue）`105 passed, 3 skipped, 8 subtests passed` |
| 功能缺陷 | **1 条**（见 §五 5.1 阻断项）：attempt-3 patch 漏新单测文件 → clean 树 apply 后 `pytest orchestrator/v1/tests/test_dev722_k1_path_domain.py` 报 `ERROR: file or directory not found`，patch 不自足。复现步骤：`git apply --numstat <attempt-3 patch>` → 输出仅 1 行 `212 33 scripts/queue_ticket.py`。影响范围：DS-DEV-722 attempt 3 的可交付 patch 与其 R8 4 例新回归均不可由 patch 独立复现 |

### 抽查三项（本单为纯工具代码，如实记「不适用」而非跳过）

- **数据抽查**：**N/A** — 本单为队列体检脚本 + 单测改动，零写 `data/`、零读行情与分钟线、无落库数据；无数据可抽（**未实测数据**，不默认通过）。
- **指标抽查**：**N/A** — 本单零指标新增；`indicators/` 管线未被触碰，故「盘后与实时同源」不适用（未抽查）。
- **口径校验抽查**：**N/A** — 本单零落库、零复权口径变更；口径相关面已由 §六 R8-8（SL-DE-145.6 真实 patch `_forbidden_path_hits=[]`）与 §六 R8-9（`ticket_line` ↔ `state_map.line_section` 对齐）替代核验。

## 四、三必答声明

- **数据口径声明**：本次复核零写库、零读行情与分钟线、零复权口径变更；全部验证在 `/tmp/qa359/` 沙箱（`git archive bdd9ad3` 抽出独立树 + `git init` 独立仓）与 clean worktree 完成，未触碰 `data/` 与生产库。
- **指标来源声明**：K-1 判据指标来自 `scripts/queue_ticket.py` 的 `_patch_target_paths()` / `_patch_target_paths_via_git()` / `_forbidden_path_hits()` / `ticket_line()` / `SL_OWN_SCRIPT_RE` 与 `orchestrator/v1/state_map.py` 的 `line_section()`；三态判定以沙箱 `seal` CLI 实际输出为准，未引用开发会话自述或 PM 粗评结论。
- **未成交·未执行记录声明**：本次复核为纯只读独立复核，无交易、无下单、无成交记录，无未执行操作。

## 五、阻断项与根因（FAIL 唯一阻断项）

### 5.1 阻断项：C2 —— patch 漏新测文件

| 维度 | 实测 |
|---|---|
| 派单 R9 声明 | 「310 行 +212/−33，**2 文件**」（`queue_ticket.py` + 新测 `test_dev722_k1_path_domain.py`） |
| 实算 `git apply --numstat` | **仅 1 行**：`212 33 scripts/queue_ticket.py` |
| attempt-1 patch（22,510 B / 622 行） | `149 32 scripts/queue_ticket.py` + `264 0 orchestrator/v1/tests/test_dev722_k1_path_domain.py` → **2 文件** |
| attempt-2 patch（622 行） | `196 32 scripts/queue_ticket.py` + `348 0 orchestrator/v1/tests/test_dev722_k1_path_domain.py` → **2 文件** |
| attempt-3 patch（15,471 B / 310 行） | **1 文件，新测缺失** |
| 后果 | clean 树 apply 后 `orchestrator/v1/tests/test_dev722_k1_path_domain.py` 不存在；按派单 C3 字面跑 pytest → `ERROR: file or directory not found`；**R8 的 4 例新回归根本不在可交付物内** |

**根因（已定位，非推测）**：attempt-3 patch 与仓内 `git diff -- scripts/queue_ticket.py` **逐字节一致**（`diff` 无输出）。新测文件在开发工作区是**未跟踪新文件**（`git status` 显示 `?? orchestrator/v1/tests/test_dev722_k1_path_domain.py`；`git ls-files --error-unmatch` 返回 `未匹配任何 Git 已知文件`）。`git diff` **不输出未跟踪文件**，故生成 patch 时该文件被漏掉。attempt-1/2 用的是含未跟踪文件的导出方式，attempt-3 换成了纯 `git diff`，**丢了这一个文件**。

**次生问题（需一并修正）**：attempt-3 的 `queue_ticket.py` 改动里**夹带了 `_check_matrix` 矩阵闸门加固**（PM-1691「723 证据全 TBD 退回补实算指纹，不许 R11 无证据取件」），attempt-1 patch **不含**该加固（grep `prose_placeholder_re` 命中 0）。该加固本身经复核判定**正确且必要**（前 3 列禁 TBD/待填/占位、`size`/`mtime` 须 > 0、`MD5` 不得全零），但它**不在原派单 §二 判据范围内**，属夹带改动；返工时应在本轮派单里显式认领（补写进交付边界 §十④），否则下一轮仍会触发「改动不在单内」的争议。

### 5.2 不构成阻断的观察项（供返工参考，非本次 FAIL 理由）

1. **DS 票 `src/factors/` 判跨线失败**：新代码 `CROSS_LINE_DOMAINS = {"SL": ("scripts/", "orchestrator/"), "DS": ("src/factors/",)}`，DS 票 patch 目标 `src/factors/selection.py` 判 `[DS] src/factors/ 跨线代码域` 失败；旧代码判**通过**。这**符合派单 C4③ 字面**（「DS 票 patch 目标命中禁改域（`data/**` / `config/*_connector.json` / **跨线代码**）→ 判失败」）与 T22-1「`DS-*` 单不得改 `src/factors/` 下策略线因子代码」，故**判 PASS**。但**派单 C4① 与之存在字面冲突**：C4① 写「SL 票（正文/patch 提及 `data/` 与 `SL-*`、**patch 目标 `src/factors/`**）→ 通过仅告警」——而 `src/factors/` 在新实现里是 **DS 票**的跨线域，SL 票改 `src/factors/` 不在 SL 跨线域内故通过，实跑与 C4① 一致；**C4③ 对 DS 票 `src/factors/` 亦判失败**。两者分别按「SL 票 / DS 票」分述，自洽；但派单未把「跨线代码域按线别双向定义」写清，返工派单宜显式写明，避免下一轮误判。
2. **纲领正文路径不再判失败**：旧代码把 `虚拟团队/纲领/00-术语表.md` 列为禁改域（正文 grep 命中），新代码只判 `data/**` + `config/*_connector.json` + 跨线域，纲领路径**不再是硬拦**（仅正文提及时告警）。这**符合 T22-1 字面**（「**不设** … 纲领路径文本的正文判据」）与「K-1 只判 patch 目标路径」的立意；但属**收窄硬拦面**，属用户/PM 裁定的设计口径，非本次可判缺陷——**记入遗留，供 PM 知悉**。

## 六、R8 delta 补核结果（PM-1691 口径）

| # | 核验项 | 期望 | 实测 | 判定 |
|---|---|---|---|---|
| R8-1 | `SL_OWN_SCRIPT_RE` 放宽为 `^scripts/(?:slde|sld)[^/]*(?:/[^/]+)*\.py$` | 按脚本名定线、不限层级 | 正则逐字符一致 | PASS |
| R8-2 | slde 命名子目录过 | True | `scripts/slde145/run_drift.py` → True | PASS |
| R8-3 | sld 前缀命名子目录过 | True | `scripts/sldev053/run_drift_recalibration.py` → True | PASS |
| R8-4 | 多层子目录过 | True | `scripts/slde145/a/b/c/deep.py` → True | PASS |
| R8-5 | 非 .py 仍拦 | False | `scripts/slde145/readme.md` / `data.json` → False | PASS |
| R8-6 | 任意子目录仍拦 | False | `scripts/sub/x.py` → False（`[SL] scripts/ 跨线代码域`） | PASS |
| R8-7 | 非本线命名仍拦 | False | `scripts/other/x.py` → False | PASS |
| R8-8 | SL-DE-145.6 **真实 patch** 的 `_forbidden_path_hits` | 空 | `patch-SL-DE-145-slde145-code.patch` → `hits=[]` | PASS |
| R8-9 | `ticket_line()` 与 `state_map.line_section` 对齐 | 一致 | 7 个样本（DS×3 / SL×3 / XX-1）逐一对齐 | PASS |
| R8-10 | 基线漂移口径 | 按 R8 验收，不据此误判越权 | 本报告全部结论在 clean 基线 `bdd9ad3` 上取得；现网工作区代码与 HEAD 入库基线不同，已按派单 R8 注记处理 | PASS |

**R8 delta 结论：10/10 全过**。attempt-3 相较 attempt-2 的**唯一实质增量**（`SL_OWN_SCRIPT_RE` 放宽 + 4 例 R8 回归测试）**代码本体正确**；问题只在交付物形态（patch 漏文件）。

## 七、基线漂移与验算环境声明

- **基线漂移**：派单 §一/§二 仍以 `139a8fd` 为 clean 树基线，而 attempt-3 交付件声明的施工基线是 `bdd9ad3`。经实测：`139a8fd` 是 `bdd9ad3` 的祖先，且 `git diff 139a8fd bdd9ad3 -- scripts/queue_ticket.py` **为空**（该文件在两基线间无变更），故两个基线对本单判据**等价**。本报告统一在 `bdd9ad3` 上验算。
- **验算环境**：`git archive bdd9ad3` 抽出独立树 → `git init` 独立仓（**未注册 git worktree**，不污染仓内 worktree 列表）→ `git apply` 独立重放。全量 pytest 用仓内 `.venv/bin/python`（Python 3.14.10 / pytest 9.2.0），`PYTHONPATH` 指向沙箱 `orchestrator/v1`。
- **基线失败集说明**：`orchestrator/v1/tests/` 在**未打补丁的基线上即有 11 个 FAILED**（`test_g4_fingerprint_check.py` 4 个 + `test_zcode_adapters.py` 7 个），属**既存失败**，与本单无关；本单以「双树 FAILED 集合逐行一致」为准判定无新增回归。

## 八、建议返工方式（最小补正，不重写）

1. **补齐 patch**：以「含未跟踪文件」的方式重新导出 patch（`git add -N` 后 `git diff`，或 `git diff --no-index` 逐件拼接），确保 `git apply --numstat` 输出 **2 文件**（`scripts/queue_ticket.py` M + `test_dev722_k1_path_domain.py` new file），且新测文件内容 = 工作区当前 30 例版本（md5 `96c0642acafc9783437917009a913ccc`）。
2. **认领夹带改动**：本轮派单 §十④ 交付物边界显式写入 `scripts/queue_ticket.py` 的 `_check_matrix` 矩阵闸门加固（PM-1691 要求），避免下轮再被指「改动不在单内」。
3. **补一张证据**：干净树 apply 后的 pytest 实跑输出（含 `30 passed`），证明 patch 自足。
4. **不必重做的部分**：代码本体（`_forbidden_path_hits` / `_patch_target_paths*` / `ticket_line` / `SL_OWN_SCRIPT_RE` / `_check_matrix`）经本轮独立复现，**全部判定正确**，返工时**无需重写逻辑**，只需修正交付物形态。

## 九、红线与约束（独立复核 · 分列二）

**红线逐条**（`纲领/04-红线与约束.md` R1–R12 + R11.1，唯一源）：

| 红线 | 判定 | 位置 / 依据 |
|---|---|---|
| R1 数据不得造数 | 通过 | 本单零写 `data/`、零读行情与分钟线；`data/**` 仅作为**被禁目标路径**出现在判据与测试夹具中，非数据造数 |
| R2 滑点显式建模 | 通过 | 无关单（纯工具代码，无撮合/滑点逻辑） |
| R3 策略线不跳步 | 通过 | 本单为系统线 DS 单，不涉策略线样本外 |
| R4 指标双管线 | 通过 | 零指标新增，`indicators/` 未触碰 |
| R5 口径对齐校验 | 通过 | 无关单；本单新增的线别口径已与 `state_map.line_section` 对齐（§六 R8-9） |
| R6 预注册与试验次数 | 通过 | 无关单（无策略试验） |
| **R7 未提交=未交付；无实测证据不采信自述** | **触碰（本次 FAIL 的红线依据）** | 交付件 §成果清单自述「patch 对 clean HEAD rc=0」「30 例新单测全 pass」，与**可交付 patch 实物**不符：patch 仅 1 文件，clean 树 apply 后新测文件不存在、pytest 报 `file or directory not found` → 自述与实物不一致（§五 5.1） |
| R8 计划字段开仓前写入 | 通过 | 无关单（无开仓/计划字段） |
| R9 IS 分解未成交 | 通过 | 无关单（无成交/持仓） |
| R10 模拟盘手动模式 | 通过 | 无关单（无模拟盘） |
| **R11 角色不得越权代写复核报告** | 通过 | 本报告由测试/质量会话**独立产出**（首屏「产出会话：测试/质量（独立会话，接续）」）；未采信开发自述与 PM-1682 粗评结论；未修改任何他人交付件原文 |
| R11.1 首屏三要素 + 时序 | 通过 | 首屏含「产出会话 / 复核对象 / 对应复核单文件名 / 报告 mtime」；本报告 mtime 晚于复核单（22:23:09）与被复核交付件（21:24），时序成立；本轮新增块位于文档尾部、未改动首屏三要素本身 |
| R12 策略线禁 DS 前缀 | 通过 | 本单为 DS-QA-359（系统线 QA），未创建策略线编号 |

**约束逐条**（`纲领/04-红线与约束.md` C1–C8）：C1–C8 **全部符合**——C1 零 `git add .`/`add -A`（本次零提交）；C2 `data/` 零改动；C3 禁 `shutil.copy2`/`cp` 复制活跃库（本次零库操作）；C4 白名单三读一核不适用（非白名单单）；C5 派单前跑 `pre_dispatch_check.sh`（PM 侧职责，非本角色）；C6 不碰在办任务库副本（本次未碰任何 `data/`）；C7 红线编号统一为 R1–R12 + R11.1；C8 遇事先检索后裁决（判据争议点已对照 `纲领/03-开发规范.md` §⑥-A 与 T22-1 字面裁决，见 §五 5.2）。

**一票否决检查**：R1（造数）未触碰、R4（指标双写）未触碰 → 不触发「功能全过也打回」的一票否决情形；本次打回理由为**交付物不自足（C2）**，属 R7 范畴。

## 十、结论与流转

- **R11 结论**：**FAIL（打回）**。阻断项 1 条 = **C2 patch 漏新测文件**；其余 9 条判据（C1、C3*、C4、C5、C6、C7、C8、C9、C10）全过，**代码本体判定通过**。
- **打回理由**：按 R7「未提交 = 未交付；无实测证据不采信自述」——交付件自述「2 文件」「patch 对 clean HEAD rc=0」「30 例新单测全 pass」与**可交付 patch 实物**不符（patch 只有 1 文件，clean 树 apply 后新测文件不存在、pytest 报 `file or directory not found`）。该形态属**交付物不自足**，须返工后重投。
- **建议打回对象**：开发（DS-DEV-722 attempt 4）。
- **建议判定**：**PASS_WITH_CAVEAT 不适用**——C2 为阻断项、非提示级；按 `纲领/01-状态与流程定义.md` §四「QA FAIL 回边」处理为**回到「执行中」+ 备注列写 `R11 FAIL 打回`**。
- **本报告落点**：`_queue/outbox/DS-QA-359.2/复核报告-DS-QA-359-R11独立复核-DS-DEV-722-K1改路径判域-测试质量.md`；证据 E1–E5 同目录；沙箱临时产物在 `/tmp/qa359/`（结案同批删除）。

*测试/质量（QA）· 2026-12-28 · DS-QA-359 attempt 2 · R11 独立复核*
