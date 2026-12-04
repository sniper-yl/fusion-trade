# 交付：DS-DEV-051 · 骨架生产化任务1（真单号接入+三读一核+状态映射层）

【交付】
- 任务对应：DS-DEV-051（索引 #538，派单 PM-935）——立项单 §三 项1 全部范围
- 线别：系统线（开发承接）
- 改了什么（git 改动文件清单，全部为**新增**；`orchestrator/` 目前整体未跟踪）：

| # | 文件 | 性质 | 说明 |
|---|---|---|---|
| 1 | `orchestrator/v1/state_map.py` | 新增 | 状态映射层唯一源（7 态↔受控六词 + 级别序 + 单号格式/角色段 + C3 selfcheck 防线） |
| 2 | `orchestrator/v1/safeio.py` | 新增 | 写路径守卫：权威三件（索引/台账/流水）绝对禁写 + 越界拒写 + violations.jsonl 留痕 |
| 3 | `orchestrator/v1/three_read.py` | 新增 | 三读一核：读①索引行状态列 / 读②台账回合证据级（流式） / 读③交付件·复核 mtime 时序 / 核=一致才放行 |
| 4 | `orchestrator/v1/orchestrator.py` | 新增 | v1 CLI：create（真单号准入，T-9xxx 拒绝）/ advance（先核后动，不一致 hold+报警）/ board / show / selfcheck |
| 5 | `orchestrator/v1/test_state_map.py` | 新增 | E3 单测 16 用例（映射双向/兼容/无效词/单号准入/C1 守卫/C3 漂移） |
| 6 | `orchestrator/v1/tests/fixtures/01-漂移样例-缺复核通过.md` | 新增 | C3 测试夹具（病态六词表副本） |
| 7 | `orchestrator/v1/tests/fixtures/索引样例-结案无依据.md` | 新增 | E2 测试夹具（索引结案 vs 台账无结案回合） |
| 8 | `orchestrator/v1/tests/run_evidence.sh` | 新增 | E1~E5+C1~C3 一键取证脚本（QA 复跑入口） |

运行时目录（**不入 git**）：`orchestrator/v1/tasks/`、`orchestrator/v1/state/`、`orchestrator/v1/evidence/`、取证 `data/dsdev051/`（data/ 永不进 git）。
原型 `orchestrator/proto/` 零改动（E5 实证）。

- 怎么验收：
  1. `cd orchestrator/v1 && python3 -m unittest -v test_state_map`（E3+C1+C3 单测面）
  2. `rm -rf tasks state && bash tests/run_evidence.sh`（E1/E2/C2 活体面 + E4/E5 对照面；输出重生成 `data/dsdev051/` 9 件）
  3. 逐件核 `data/dsdev051/*.log` 内 `EXIT` 行与 `OK/FAIL` 判定行
  4. 设计口径核对：映射表 vs `流转/立项单-任务流转骨架生产化-PM.md` §二；受控六词 vs `纲领/01` §二（state_map.selfcheck 运行时实证一致）

- 自查结果（验收门槛 E1~E5 + 反例 C1~C3，全部实测通过；关键输出原样摘录，完整件在 `data/dsdev051/`）：

| 项 | 命令 | 实际结果 | 判定 |
|---|---|---|---|
| **E1 真单号接入** | `orchestrator.py create --index-row 535 --task-id DS-DE-256 --role DE` → `advance`×2 | `created DS-DE-256 (#535, role=DE, line=DS)`；`✅ 三读一核过 → inbox→done（对齐索引「结案」）`；二跑 `done 已对齐`（幂等）；state JSON 含 index_row/task_id/role | ✅ `e1_real_closed.log` + `e1_state_DS-DE-256.json` |
| **E2 三源不一致停单** | 用 fixture（索引#538 结案、台账实际仅 PM-935 派单级）`advance` | `⛔ DS-DEV-051: 三源不一致 → 停单 hold（3 因，快照见 state/hold/DS-DEV-051.md）`；hold 件含「索引级 结案(5) ≠ 台账证据级 1」+三源快照 JSON | ✅ `e2_hold_inconsistent.log` |
| **E3 映射表单测** | `python3 -m unittest -v test_state_map` | `Ran 16 tests … OK`，`E3 EXIT=0` | ✅ `e3_state_map_unit.log` |
| **E4 骨架不写索引** | 取证前后 `md5sum` 索引/台账/流水 + `git status --porcelain` | 三件 md5 **before==after 逐字节一致**（1a9fe090…/c1b8c8a0…/a1ebfab4…）；`E4-OK 权威三件 md5 零变化（骨架全程未写）`，git 的 `M` 为 PM/DE 会话既有未提交态、非本窗口产生 | ✅ `e4_authority_zero_touch.log`（`e4_e5_baseline.log` 为基线） |
| **E5 原型零污染** | 全部取证跑完后 `stat` proto 5 文件与基线 diff | `E5-OK proto mtime 前后完全一致，零污染`；`E5-OK 全部早于派单时刻`（12-01/12-02 < 12-03 11:06:25） | ✅ `e5_proto_untouched.log` |
| **C1 写索引→拒** | 活体 `safeio.guard_write(三件权威)` | 三行均 `C1-OK 拒绝写入 -> ⛔ 权威文件禁写（骨架不持状态权，立项单 §一.2）`，violations.jsonl 留痕 | ✅ `c1_guard_refuses_write.log` |
| **C2 不一致仍推进→拒** | E2 同轮断言 | `tasks/inbox/DS-DEV-051.json` 在位 + `tasks/done/` 无 → `C2-OK 未推进` | ✅ 含于 `e2_hold_inconsistent.log` |
| **C3 映射表与六词不符→拒** | 真实 01 selfcheck + 漂移 fixture | `✅ state_map 与 01 §二 受控六词一致`；`漂移样例检出: 权威多 ['已交付'] / 本表多 ['复核通过']` + `C3-OK`；advance 入口同口径漂移即 exit 2 | ✅ `c3_mapping_drift.log` |

**取证文件自查**：`wc -c data/dsdev051/*` → 9 件全非零（406~2612B，总 12,508B）。本单零库操作（不涉及生产库，无 md5 对照项——非涉库单）。

**三必答声明**
- 数据口径声明：本轮**未动任何数据清洗/填充逻辑**，零写库（全程无数据库连接）；唯一权威三文件（索引/台账/流水）经 E4 字节级验证零改动。不涉复权口径。
- 指标来源声明：本轮**未动任何指标计算**，未新增/修改 `src/indicators/` 消费路径，与盘后/实时双管线无交集（本单为编排层代码，R4/R5 不适用）。
- 未成交/未执行记录：不涉回测与交易信号。骨架编排事件零假设执行：所有推进仅在三读一核通过后发生，未通过一律 hold 留痕（E2/C2 实证），无「假设成交」类路径。

**遗留/风险**
1. **读②判级为确定性字面规则**（仅回合标题行+署名行、且须显式含单号），不解析正文语义——保守设计，宁可多 hold 不可漏漂移；任务3（PM 态扩展）若需五步细分再按真实回合结构增强。
2. **R11.1 时序倒挂登记不 hold**：`复核单-DS-QA-175` 系 PM-913 补落（C-1）、mtime 晚于报告属既判历史（E1 输出中以 ⚠️ 警告呈现）。是否给骨架加「既判豁免名单」机制归 PM 裁定，本单不扩权。
3. 本交付件与台账 DEV-048 落盘后，#538 三源将呈「台账超前（交付级）vs 索引已派发」——**v1 对该单 advance 将 hold，属设计行为**（等 PM 受理/粗评同步索引后自愈），QA 复核时请勿误判为缺陷。
4. 派单文件未预填 §十 Git 结案锁定四字段（模板要求 PM 派单时锁定）——本交付件首节即改动文件清单，PM 结案提交时按 §十④ 逐项显式 add 即可，不需 `add .`。
5. 范围外未做（按派单 §五）：DONE 只校验化（任务2）、approve 闸门实测+PM 态扩展（任务3）、真单全链（任务4）、定时器（任务5）；zcode_bridge 唤醒未并入 v1（属任务4 依赖，届时按原型 §风险1 真单实测）。
6. 开工自检发现的 `纲领/VERSION.md` 05 行 `30␉` 粘贴污染与合计指纹未随改，仍待 PM 同回合补登（与本单代码无关，防丢失再此登记）。

*开发 · 2026-12-03 · DEV-048 · DS-DEV-051 交付待 PM 受理*
