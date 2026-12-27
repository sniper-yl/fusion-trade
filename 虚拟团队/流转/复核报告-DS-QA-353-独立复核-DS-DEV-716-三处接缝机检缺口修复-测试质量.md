# 复核报告：DS-QA-353 · 独立复核 DS-DEV-716 三处接缝/机检缺口修复（A/B/C）

【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DEV-716（#720） ｜ 对应复核单：派单-DS-QA-353-独立复核-DS-DEV-716-三处接缝机检缺口修复-测试质量.md ｜ 本报告 mtime：2026-12-27 19:40 +08:00
性质：纯只读（不写库、不改码、不 commit、不碰 `data/` 目录）；全部实测在 `/tmp` 沙箱与 `git worktree` 内完成。

1. **数据口径声明**：本单为代码接缝与机检缺口修复，无行情数据、无复权口径、无指标计算改动；未读取或写入任何行情库、分钟线库、运行库。数据抽查/指标抽查/口径校验抽查均不适用（见 §二末）。
2. **指标来源声明**：无指标计算改动；判据全部来自本侧独立重跑的测试输出、独立探针输出与 `git` 结构检查结果，见 §八 Evidence Matrix。
3. **未成交·未执行记录声明**：无交易执行、无下单/成交/持仓记录；沙箱不起真实会话，不涉及真实 claimant 进程。

---

## §0 取件自检五要素

| 项 | 派单声明 | 实测 | 判定 |
|---|---|---|---|
| 单号/attempt | DS-QA-353.1 | 票已领，attempt=1 | 符合 |
| 交付件 | `396374b2c9d8b29e1f484779527b7aed` / 5,256 B | 同值（T16-1） | 符合 |
| patch | `a9cdc14e27f9f7f858ae07f3809ac54c` / 29,016 B | 同值（T16-1） | 符合 |
| 回执 | `26686ad96484a06d2de6161446812737` / 255 B | 同值；stage=check / status=done / attempt=1 | 符合 |
| 前序件 | 粗评 + 派单 PM-1653 | 均在位 | 符合 |

## §一 功能与测试

- 用例通过率：**100%**（本单新增/改动用例 12 + 8 项全过；相关回归 5 文件 71 项全过）。
- 全量测试：**已跑**。tree A（`bd122c5`）= `5 failed, 531 passed, 89 subtests`；tree B（+patch）= `5 failed, 547 passed, 89 subtests`；**FAILED/ERROR 集合逐条相同**（见 §四）。
- 功能缺陷：未发现阻断级缺陷。3 条非阻断发现见 §六（E3 摘要计数陈旧、B 的根路径口径、A 对非 dev 角色的清单空转）。

## §二 红线与约束（独立复核）

### 红线逐条

| 红线 | 判定 | 依据 |
|---|---|---|
| R1 数据不得造数 | 通过 | 无数据改动；本单 patch 新增行对数据目录/库文件引用 0 命中（T16-3） |
| R2 滑点显式建模 | 不适用 | 无策略/回测改动 |
| R3 策略线不得跳步 | 不适用 | 系统线单，无样本外数据使用 |
| R4 指标不得双管线 | 通过 | 无指标代码改动；`_check_matrix` 为机检函数，非指标管线 |
| R5 口径对齐校验 | 不适用 | 未接入执行通道 |
| R6 预注册与试验次数 | 不适用 | 非策略研究 |
| R7 未提交=未交付 | 通过 | 交付件 + patch + 回执 + 证据齐备；提交按队列协议由 PM 结案时执行（本侧不 commit） |
| R8 计划字段开仓前写入 | 不适用 | 无交易 |
| R9 IS 分解 | 不适用 | 无交易 |
| R10 模拟盘定位 | 不适用 | 无模拟盘改动 |
| R11 不得越权代写复核报告 | 通过 | 本报告由测试/质量独立重跑独立撰写；patch 删除了并行会话臆造的 `R11_DS-DEV-716.md`（62 行），方向正确 |
| R11.1 批量更新索引逐行确认 | 不适用 | 本单不改索引；#720/#721 状态由 PM 维护 |
| R12 策略线编号禁用 DS 前缀 | 通过 | 本单编号 DS-* 属系统线，未越界 |

### 约束逐条

| 约束 | 判定 | 依据 |
|---|---|---|
| C1 四件齐 + 证据 5/5 | 通过 | 交付件/patch/回执/证据 5 件齐全；Evidence Matrix E1–E5 的 mtime/size/MD5 **5/5 复算相符**（T16-1、T16-2） |
| C2 patch 解出物一致 | 通过 | `numstat` 5 文件与派单逐项吻合；`^+@@` 坏行 0（T16-3） |
| C3 仅 A/B/C 增量 | 通过 | 新增行数据目录/库文件/策略线单号/纲领路径 0 命中（T16-3） |
| C4 clean HEAD 可应用 | 通过 | clean `bd122c5` `apply --check` rc=0 → `apply` rc=0 → 反向 `--check` rc=0；4 文件与工作区 MD5 相同（T16-3） |
| C5 A 受理冻结清单 | 通过（有保留） | 真检查全绿时清单只含交付件+patch 且值逐项正确；体检失败不改写；写失败以失败项上抛（T16-4 §A）。保留：清单收录写死 dev 前缀，QA/AR 角色会得到空清单 `[]`（§六 C-3） |
| C6 B accepted 补接缝 | 通过（有保留） | 缺失补写、已存在不覆盖、stage 缺失跳过、写错不打断且记 warn 流水，8/8（T16-4 §B）。保留：补写路径用 `REPO_ROOT` 而非 `route_round` 的 `repo_root`（§六 C-2） |
| C7 C 矩阵值机检 | 通过 | 真实矩阵通过；占位符/非整数/大写 MD5/短 MD5/负 mtime 全部拒绝；下一标题后行不误杀；基线版「数据行被整体排除」空转已复现反证（T16-4 §C，11/11） |
| C8 双树回归 | 通过 | FAILED/ERROR diff 为空；净增 +16 passed（§四、T16-5） |
| C9 零写库 + 零越权 | 通过 | patch 新增行对库访问/附件/命令执行 0 命中；`data/` 工作区无改动；未碰台账/索引/他人段落 |

### 数据抽查 / 指标抽查 / 口径校验抽查

均**不适用**：本单无数据、无指标、无落库动作。已核 `git status` 下数据目录零改动。

## §三 A/B/C 三处改动逐项核验

### A · 受理时冻结交付件清单（`queue_ticket.check_delivery`）

- 实现：体检全绿后 `_artifact_manifest(outbox_dir, tid)` 收集 `交付-<tid>-*.md` + `patch-<tid>-*.patch`，
  `NamedTemporaryFile` + `fsync` + `os.replace` 原子写 `.accepted_manifest.json`；异常不静默，追加失败项。
- 独立实测（T16-4 §A）：真检查 2 轮——全绿时清单 2 条且 `size/MD5/mtime` 与磁盘逐项一致；
  删除 patch 后体检转红且**清单未被改写**；写失败时新增 `accepted_manifest` 失败项（detail 含 `disk full`）。
- 判定：**符合 C5**。

### B · accepted 补 `sessions/<role>/DONE_<单号>.md`（`queue_monitor.route_round`）

- 实现：`stage` 非空且 DONE 缺失时调 `queue_ticket._write_session_done`；异常只置
  `session_done_error` 并记 `session_done_warn` 流水，不阻断路由。
- 独立实测（T16-4 §B，8/8）：补写生效且 front-matter `stage: check` / `status: done`；
  已存在不覆盖；`stage` 缺失跳过；写异常时 route 仍 ok、无半成品、有 warn 流水。
- 判定：**符合 C6**。

### C · `_check_matrix` 矩阵单元格值机检

- 实现：表体改为「表头之后连续表格行」，逐行校验 mtime（≥0 整数）/size（非负整数）/
  MD5（32 位小写 hex），并拒绝括号占位/见下/见log/tbd/xx:xx 等占位值。
- 独立实测（T16-4 §C，11/11）：真实矩阵通过；7 类非法值全拒绝；下一标题后的附注表格不被误杀；
  **基线版空转反证成立**（同一段含 `tbd` 的矩阵，`bd122c5` 版返回 True，补丁版返回 False）。
- 判定：**符合 C7**。

## §四 C8 双树回归

| 树 | 口径 | 结果 |
|---|---|---|
| A：`bd122c5` 干净工作树 | `pytest tests -q` | `5 failed, 531 passed, 89 subtests` |
| B：A + patch | 同上 | `5 failed, 547 passed, 89 subtests` |
| FAILED/ERROR diff | — | **空**（DIFF_EMPTY） |

- 两树 5 项失败完全相同，均为 `tests/test_zcode_adapters.py::TestZcodeApp` 的
  `常驻宿主不可用（FT_ZCODE_MODE=host）`，属环境项、与本 patch 无关。
- 净增 **+16 passed** = `test_dev715_matrix_gate.py`（8→12，+4）+ 新增
  `test_dev716_seam_gates.py`（8 项）——与 patch 内容自洽。
- PM 粗评的「536 vs 552 passed」为**收集总数**（含上述 5 项环境性失败）；本侧实测通过数
  531 vs 547、总数 536 vs 552 一致，净差同为 +16，判据成立。

## §五 证据真实性与零越权

- 交付件自述的每条判据均有对应产物；E1–E5 的 `mtime/size/MD5` 经本侧**逐件复算 5/5 相符**。
- 未采信交付件自述作为结论：A/B/C 三处均用独立探针重跑（`/tmp/qa353_probe/`，不入库）。
- patch 删除的 `orchestrator/v1/sessions/dev/R11_DS-DEV-716.md` 经查验为并行会话臆造的
  R11 报告（首屏即写「通过」并引用未实测项），删除方向正确；R11 只能由测试/质量产出。
- 未写库：patch 无库访问语句；工作区数据目录零改动；沙箱全部位于 `/tmp`。

## §六 发现（均非阻断）

| 编号 | 发现 | 影响 | 建议 |
|---|---|---|---|
| C-1 | 交付件 §六 E3 行「输出摘要」写 `11 passed`，其自证文件 T16-3.md 与独立复跑均为 `12 passed` | 摘要计数陈旧，元数据正确；不影响判定 | 结案时顺手改 `12 passed`（或注明） |
| C-2 | B 补写会话 DONE 用 `qt._session_done_path(role, tid)`（默认 `REPO_ROOT`），未透传 `route_round` 的 `repo_root` | 主仓运行无影响；若 monitor 以 `--repo-root <worktree>` 运行，DONE 会写进主仓而非该 worktree | 后续单把 `repo_root` 透传进 `_session_done_path` / `_write_session_done` |
| C-3 | A 的清单收录写死 `交付-{tid}-*.md` + `patch-*`，未按角色取 `DOC_GLOB` | QA/AR 角色受理时清单为 `[]`（本侧已实测），冻结机制对非 dev 角色空转 | 后续单改为按 `DOC_GLOB[role]` 收录；不影响本单（dev 线） |
| C-4 | 交付件 §四称已写 `orchestrator/v1/sessions/dev/DONE_DS-DEV-716.md`，该文件当前不存在（`tasks/rejected/` 下的同名件是退件回执，非会话 DONE） | 该自述当前不可复现（疑被后续并行会话清理）；B 机制本身已在沙箱验证可用 | 结案时以 outbox 回执为准；如需会话 DONE 由 monitor accepted 时补写 |
| C-5 | 台账 DEV 72.2 回合正文含大量无意义/臆造语句；另有 1 行（行 84874）为 2,529 个 NUL 字节 | 台账可读性/可检索性受损（`grep` 判为二进制）；**非本单引入** | 另单处置台账清洗；本单不越权改共享件 |

## §七 结论

**放行（PASS_WITH_CAVEAT）**。

- C1–C9 全部通过；A/B/C 三处修复均经本侧独立实测确认有效，且 C 项修复有「基线空转」反证。
- 5 条发现均为非阻断：C-1 为摘要笔误，C-2/C-3 为后续加固项，C-4 为自述与现状的时点差，
  C-5 为台账既有污染（非本单引入）。
- 建议 PM 结案时同步修正 E3 摘要计数（C-1），并为 C-2/C-3/C-5 另立后续单。

## §八 Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | 取件自检 MD5/size/mtime 复算 | 3 件全符 | 虚拟团队/流转/_evidence/DS-QA-353/T16-1.md | 1798366896 | 1376 | 2a3fd3a1707775a8f67eede027163278 |
| E2 | C1 四件齐 + 矩阵 5/5 复算 | 5/5 相符 | 虚拟团队/流转/_evidence/DS-QA-353/T16-2.md | 1798366908 | 1010 | d58a913d11518fa176f1b2ecb908c4a6 |
| E3 | C2/C3/C4 patch 结构检查 | 5 文件/0 坏行/0 命中/apply rc=0 | 虚拟团队/流转/_evidence/DS-QA-353/T16-3.md | 1798366908 | 1881 | c37b7389b00aa178735f4d3bbe4ee75f |
| E4 | C5/C6/C7 A/B/C 独立探针 | A 真检查 2 轮 + B 8/8 + C 11/11 | 虚拟团队/流转/_evidence/DS-QA-353/T16-4.md | 1798366919 | 2445 | fd95cf94b8069d4ced8a4c749eb61515 |
| E5 | C8 双树回归 | diff 空，+16 passed | 虚拟团队/流转/_evidence/DS-QA-353/T16-5.md | 1798366919 | 1436 | 03192d0feefa142b6d219c72eb354ba2 |
