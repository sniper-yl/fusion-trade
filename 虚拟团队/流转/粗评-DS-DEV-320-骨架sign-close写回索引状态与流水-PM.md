# 粗评 · DS-DEV-320 · 骨架 sign close 写回索引状态与流水（PM）

> **复核对象**：`流转/交付-DS-DEV-320-骨架sign-close写回索引状态与流水-开发.md`（mtime 2026-12-14 00:04，size 12229）
> **patch**：`流转/DS-DEV-320.patch`（mtime 00:03，size 27274，MD5 `8ebe74bf1ef39dc0255150c2a5159970`）
> **派单**：`流转/派单-DS-DEV-320-骨架sign-close写回索引状态与流水-开发.md`（#648 / PM-1356）
> **复核单**：`流转/复核单-DS-QA-295-独立复核-DS-DEV-320-骨架sign-close写回索引状态与流水-测试质量.md`
> **粗评人**：项目经理（PM）
> **粗评性质**：自查，非独立复核；独立复核归测试/质量 DS-QA-295
> **粗评时点**：2026-12-14

---

【粗评审】

## 一、受理检查（③，只查齐全不判对错）

| # | 核查项 | 结果 | 说明 |
|---|---|---|---|
| 1 | 三件同批导出 | **通过** | 交付件 / patch / `data/dsdev320/` 同批落 PM 主仓（05 §一）；交付件与 patch mtime 00:03–00:04，落点可读 |
| 2 | 三必答 | **通过** | 数据口径声明（不触行情/因子/复权库，写入面仅 tempfile 夹具）、指标来源声明（数字均实测，取证落盘）、未成交声明（不适用，非交易链路）齐全 |
| 3 | 影响面声明回执 | **通过** | 声明 = 派单 §二 三文件；实测 = `git diff --stat 7947cea` 3 files changed / 512 insertions / 0 deletions，范围外零改动 |
| 4 | Evidence Matrix 闸门 | **通过** | 标题 `## Evidence Matrix` 精确在位；表头 8 列（E 项/判据/命令/输出摘要/产物路径/mtime/size/MD5），含 E1–E7；R 条款另表覆盖 R1–R5 |
| 5 | 取证非空 | **通过** | `data/dsdev320/` 10 件日志 + 1 脚本，逐件 `wc -c` 非 0（29B–1654B）；patch 同目录副本与流转件同尺寸 |
| 6 | 零越权自查 | **通过** | 未 commit/push、未 `git add .`/`-A`、未写复核报告、未改派单件；自述与实测一致（见下节） |

## 二、粗评（④，PM 亲跑，不采信自述）

**复跑环境**：PM 主仓外干净 worktree `/tmp/pm320check2`，`git worktree add --detach @ 7947cea` → `git apply --check` OK → `git apply` OK；基线对照 worktree `/tmp/pm320base`（同 commit，不施 patch）。

| # | 核查项 | 结果 | PM 实测证据 |
|---|---|---|---|
| 1 | 新增单测 | **通过** | `python3 -m unittest -v tests.test_writeback` → `Ran 11 tests … OK`（E1–E6 正向 + R1/R3/R5 反例 + 2 个 close 端到端） |
| 2 | 显式回归套件 | **通过** | 125 既有 + 11 新增 → `Ran 136 tests … OK`；连跑 3 次均 OK |
| 3 | root discover | **通过（基线同败）** | 本单 worktree `Ran 49, FAILED (failures=1)` = `test_state_map.TestSafeWriteGuard.test_authority_files_forbidden`；基线 `/tmp/pm320base`（7947cea 无 patch）**同一条同败** → L1 基线既有，非本单引入 |
| 4 | CLI 冒烟 | **通过** | `selfcheck` rc=0、`board` rc=0 |
| 5 | 核心六文件 + proto 零改动 | **通过** | `git diff 7947cea -- state_map/v1bridge/three_read/heartbeat/sign_gate/safeio + orchestrator/proto` 输出为空 |
| 6 | 平台无关 | **通过** | `grep -inE "orca|zcode|trae|workbuddy|mira|dsh|/home/"` 于三文件 → rc=1 零命中；无 subprocess |
| 7 | 真实索引兼容性 | **通过** | 真实索引 CRLF=0、LF=431；#648 行 4 格 5 管，状态格 ` **已派发** ` 位置与 `_splice_status` 的 pipes[2]/pipes[3] 切分一致；`three_read.AUTHORITY["flow"]` 为目录，close 分支 `flow_dir / FLOW_NAME` 拼接正确 |
| 8 | 失败不静默 | **通过** | close 分支 catch `WriteBackError/SafeWriteError/OSError` → `write_hold(writeback_failed)` + `log_event` + `return 1`；端到端用例 `test_sign_close_writeback_failure_nonzero` 实测 rc=1、索引零改动 |

**代码走查（PM 阅读 `writeback.py` 162 行 + orchestrator 20 行 diff）**：行级定位用编号+单号双匹配并做区块判定（策略线区块拒写）；状态格只替换第 3 格；原子写 `mkstemp + fsync + os.replace`，异常清理 tmp 后重抛；幂等双路径（索引状态已结案零写入、流水尾部已记则跳过）；SL 单号入口拒绝；台账名与 `DONE_*` 守卫拒绝并落 `state/violations.jsonl`。

## 三、非阻断项登记（CAVEAT，交 R11 一并核）

| # | 事项 | PM 判断 |
|---|---|---|
| C1 | 派单 §三-B R3 文本点名 `safeio.guard_write` 拒绝，实现用 `writeback._guard` 自带守卫（行为等价：拒绝 + violations 留痕 + 台账 md5 不变） | 非阻断；机制名与派单文本有差，交 QA 核行为等价即可，不要求返工 |
| C2 | 索引与流水两次独立原子写，非跨文件事务：索引写成功、流水写失败时索引已改而流水未追加 | 非阻断；rc=1 + hold 显式暴露，`advance` 漂移检测兜底；跨文件事务属行为变更，另单 |
| C3 | 测试执行会向真实 `orchestrator/v1/state/violations.jsonl` 追加拒绝留痕（R3 用例） | 非阻断；留痕本身是设计要求，入库时该文件改动属测试副作用，PM 提交不纳入 |
| C4 | PM 首次在 `/tmp/pm320check` 跑显式套件出现 1 次失败，未捕获用例名；随后两个干净 worktree 共 6 次复跑全部 OK，无法复现 | 登记为一次性现象，交 QA 在独立环境复跑确认；若 QA 复现即按 FAIL 处理 |
| C5 | `_locate_row` 用 `tid in ln` 子串匹配；`DS-DEV-32` 这类前缀单号理论上可误命中 `DS-DEV-320` 行 | 非阻断；编号定宽三位、现网无 `DS-DEV-32` 形式，风险为零 |

## 四、产品面评审

| # | 产品视角 | 结果 | 说明 |
|---|---|---|---|
| P1 | 功能完整性 | **通过** | 落地 `01 §三 A 表第 8 行`「结案评审通过 → done → 索引写回『结案』」与 `05 §三 第 4 条`骨架写入通道（状态列 + 流水，台账永不写）；消除 DS-DEV-316 结案时 PM 手工补正 #644 的重复劳动 |
| P2 | 产品定义 / 价值 | **通过** | 服务于「状态列只认受控六词、禁止从派单/台账推断」的可信闭环：状态由签字触发、由骨架机械写回，PM 汇总不再靠猜；不触交易/选股/因子链路 |
| P3 | 业界常规做法 | **【适配】** | 业界常规是 CI/CD 流水线在 issue 关闭时由 workflow 回写工单状态与 changelog（GitHub Actions close-issue writeback、Jira transition post-function）；本项目适配为本地骨架 + 文件台账，行级最小改写而非全量重写，符合 05 §三 第 2 条 |
| P4 | 易用性 / 可用性 | **通过** | 写回成功无额外操作；失败给 `⛔` 提示 + hold + rc=1，不静默；`--round` 可覆盖依据回合，缺省自动生成 `sign-close/<who>@<ISO8601>` |
| P5 | 产品面不回退 | **通过（PM 自查）** | sign 五步顺序、`--back-to` 回边、闸门三拒、证据矩阵判据零改动；136 项显式套件与 selfcheck/board 全绿 |

## 五、结论分档

**粗评 PASS_WITH_CAVEAT（自查，非独立复核）**：交付齐全、PM 亲自复跑、范围未越权、核心零改动；C1–C5 均为非阻断登记项。

最终判定依赖 **DS-QA-295** 独立复核；QA 判 FAIL/BLOCK → 按 `01 §三 ⑤ FAIL 回边` 打回「执行中」+ 备注 `R11 FAIL 打回`，不结案。

---

**R11.1**：索引 #648 = DS-DEV-320 在位（待复核），DS-QA-295 复核单已落盘，结案预取 PM-1357 与派单 §十② 一致；复核报告唯一产出者 = 测试/质量，PM 不代写。

**产品定义核对**：本轮无产品定义新增/修改。

**状态回报**：DS-DEV-320 `已派发 → 待复核`（交付落盘 + 粗评 PASS_WITH_CAVEAT + R11 已派 DS-QA-295）；#644 DS-DEV-316 结案；#647 DS-DEV-319 暂缓不动。
