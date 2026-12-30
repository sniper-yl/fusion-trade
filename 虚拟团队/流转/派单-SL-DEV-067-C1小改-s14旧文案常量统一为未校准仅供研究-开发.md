# 派单：SL-DEV-067 · C-1 小改（`src/scheduler/s14.py` 旧文案常量统一为「未校准，仅供研究」） · 开发

> **单号** SL-DEV-067（策略线 #5095）｜**台账回合** SL-470｜**立单** 2026-12-31
> **派发角色** 守门人｜**承接角色** 开发（DEV / dev）｜**优先级** P0｜**性质** 代码修复（单常量 + 同文件文档串），非研究试验
> **R11** 适用；待本单交付、守门人受理和粗评 PASS 后另取 `SL-QA-*` 号独立派发（不预取）。批准只到文案统一，非准入、非阶段放行。
> **依据**：`SL-QA-164` R11 复核报告（#5094，2026-12-30 结案）§六 C-1；`PM-1787` 留待条款（返工/整改票按 05 §十四 P0 置顶）；用户 2026-12-31「先立小单」。

```yaml
conflict:
  writes_tables: []
  reads_tables: [stock_daily, universe_snapshot, postclose_runs]
  external_source: ""
  workspace_paths: [src/scheduler/s14.py, tests/test_sldev067_s14_copy.py]
  parallel_ok: false
```

## §零 前置状态核实确认（守门人，2026-12-31 01:05 起）

| 核查项 | 核查方法 | 结果 |
|---|---|---|
| 白名单检查 | `echo y \| ./scripts/pre_dispatch_check.sh SL-DEV-067` | 非白名单，rc=0；hm_map/registry 写入及 SL-180 专项不适用 |
| 索引实行已读 | `00-任务闭环索引.md` 策略线表 | #5089 SL-DEV-065 暂缓；#5090 SL-QA-162 暂缓；#5093 SL-DEV-066 结案；#5094 SL-QA-164 结案；无同主题在办 SL-DEV 单；#5095 为新增行 |
| 台账最新回合已读 | `虚拟团队/05-台账.md` tail | 末回合 PM-1788；策略线 SL-468（SL-DEV-066 结案）、SL-469（SL-DEV-066 源码 13 文件入库补正） |
| 三源一致性确认 | 索引 / 台账 / 交付件 | ☑ 一致（#5093 结案，源码已于 `40bcd210` 入库） |
| 用户确认 | 用户 2026-12-31「先立小单」 | ☑ |

### 取件指纹（G-4）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/复核报告-SL-QA-164-R11独立复核-SL-DEV-066-SL3止血承接-SLAR043口径契约修复-测试质量.md` | 16520 | 1798643995 | `366a0ff84582e0b264c6810005d06044` |
| `虚拟团队/流转/交付-SL-DEV-066-SL3止血承接-SLAR043口径契约修复-开发.md` | 14973 | 1798626097 | `e12cc4e8691e7f2bb860d94e4972bf5c` |
| `虚拟团队/流转/SL-DEV-066.patch` | 78087 | 1798626073 | `07044be9680d695a3d0abb804fedc0d4` |
| `虚拟团队/流转/粗评-SL-DEV-066-SL3止血承接-SLAR043口径契约修复-守门人.md` | 5349 | 1798633737 | `06cf1912c26ad68012a9e8c7fb1c1503` |

## §一 任务目标

把 `src/scheduler/s14.py:38` 的 `UNVERIFIED = "未验证 · 仅供研究参考"` 统一为全系统一致的新文案「未校准，仅供研究」（`src/selection/engine.py:29` `UNVERIFIED_TEXT`），使 s14 写入 `postclose_runs` 与产出的 `verification_status` 不再出现旧文案；同文件 `:13` 文档串中的旧文案一并清理。

## §二 问题（复核报告 C-1 原文）

`SL-QA-164` R11 复核报告 §六：「**C-1（建议同批修正，1 处常量）**：`s14.py` 的 `UNVERIFIED` 仍为旧文案。若严格按 C4「界面/报告明示」判定，此项应视为未完全满足；建议改为引用 `engine.UNVERIFIED_TEXT` 或 `web.UNVERIFIED`，单常量改动、零逻辑影响。」

现状（主仓 HEAD `40bcd210`，SL-DEV-066 源码入库后）：

- `src/scheduler/s14.py:38` `UNVERIFIED = "未验证 · 仅供研究参考"`；使用点 `:179`、`:193`、`:204`、`:253`
- `src/scheduler/s14.py:13` 文档串「页面固定「未验证 · 仅供研究参考」」
- `src/selection/engine.py:29` `UNVERIFIED_TEXT = "未校准，仅供研究"`（新文案唯一源）
- `web/server.py:52` `UNVERIFIED = "未校准，仅供研究"`（SL-DEV-066 已改）

## §二-B 备份范围

不适用。纯代码改动 + 只读核对，`writes_tables=[]`，不创建快照、不跑生产写入口。

## §三 验收门槛

### A. 正向门槛

| 项 | 依据出处 | 证据来源与交付 | 四问：单位 / 对比对象 / 可得性 / 独立性 |
|---|---|---|---|
| A1 常量统一 | 复核报告 C-1 | `grep -n "UNVERIFIED" src/scheduler/s14.py` 原文 | 行号 / 常量值 / 已有 / 实跑为准 |
| A2 旧文案清零 | 同上 | `grep -c "未验证 · 仅供研究参考" src/scheduler/s14.py` = 0（含 :13 文档串） | 行数 / 0 / 已有 / 实跑为准 |
| A3 使用点输出新文案 | 同上 | 隔离夹具/单测断言 `verification_status == "未校准，仅供研究"` 覆盖 4 处使用点 | 值 / 新文案 / 已有 / 单测实跑 |
| A4 零逻辑影响 | 同上 | `.venv/bin/python -m pytest tests/test_s3_selection.py tests/test_sldev066_outlets.py tests/test_sldev066_scoring.py tests/test_sldev067_s14_copy.py -q` 全绿 | 通过数 / 不回归 / 已有 / 实跑为准 |
| A5 导入分支健壮 | s14.py:25/:32 | 无 `selection_engine` 时 `except ImportError` 分支仍可导入（或改字面量则无依赖） | 实跑 / 可导入 / 已有 / 实跑为准 |
| A6 范围干净 | §十④ | `git -C .worktrees/SL-DEV-067 diff --stat` 仅 2 文件 | 文件数 / 2 / 已有 / 实跑为准 |

### B. 负向门槛（反例）

| 项 | 反例 | 期望 |
|---|---|---|
| B1 | 改 `web/src/components/DashboardView.tsx`、`web/server.py`、`web/dist/` | 拒绝（范围外） |
| B2 | 引入第三种文案（如「未验证」其他写法） | 拒绝（只允许「未校准，仅供研究」） |
| B3 | 写生产库 / 复制库 / 碰 `data/` | 拒绝 |

## §四 结论分档

- **PASS**：A1–A6 全满足、B 类全拦、E 表七列机出齐全、三必答齐全。
- **PASS_WITH_CAVEAT**：仅剩非阻断备注（不影响验收硬项），由守门人粗评裁定。
- **FAIL**：任一硬项不满足或反例复现，回原步骤返工。

## §五 执行约束

- 仓根 `/home/super/workbuddy/fusion-trade`，基线 **clean HEAD `master@40bcd210`**（派单时 HEAD；若开工时 HEAD 漂移，停报守门人）。仅在仓内 `.worktrees/SL-DEV-067` 隔离施工，基于该提交，交付注明实际分支/提交；主仓只接收交付件、patch、证据和票据。不得污染共享暂存区；禁代签、改台账/索引、提交或推送。基线相关路径漂移或须扩围时停报。
- 只改文案常量与同文件文档串，**不得**改任何计算/排序/阈值/写库逻辑；不得引入第三种文案。
- 生产仅 `file:...?mode=ro`（主仓根解析，`query_only=ON`）只读，按需限界。禁写库/复制库、碰分钟库、改 `data/`、外部取数；不在主仓构建前端，禁止覆盖 `web/dist/`。所有 Python 调用 `.venv/bin/python`，不得升级系统 Python。

## §六 交付与取证

1. 主仓 `虚拟团队/流转/交付-SL-DEV-067-C1小改-s14旧文案常量统一为未校准仅供研究-开发.md`，首行 `# 交付：SL-DEV-067 · C-1 小改（s14.py 旧文案常量统一为「未校准，仅供研究」）`，首屏三必答「数据口径声明 / 指标来源声明 / 未成交·未执行记录声明」。列真实落点、覆盖与未覆盖、差异清单、逐项结论。
2. 同批导出主仓 `虚拟团队/流转/SL-DEV-067.patch`（含新增测试文件，不含他单）及 `_evidence/SL-DEV-067/` 下 E1–E4 实物和反例。交付写路径、mtime、size、实算 MD5、基线、`git diff --stat`、干净基线 `git apply --check` 与主仓可复跑命令。
3. 精确二级标题 `## Evidence Matrix`，七列（编号、实跑命令、实际输出摘要、仓根相对路径、mtime 秒、字节、MD5）；表内强制 `解释器` 行，命令 `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'`，实测 3.14.10。自检 `scripts/interpreter_version_check.py`。
4. 仅原认领者将同稿、同 patch、证据、`DONE_SL-DEV-067.md` 放主仓 `虚拟团队/流转/_queue/outbox/SL-DEV-067.1/` 并 `queue_ticket.py seal --tid SL-DEV-067 --stage check`；回执 `task_id: SL-DEV-067`、`role: dev`、`stage: check`（以实际票为准）、`attempt: 1`、`status: done`，按协议投递。

## §七 零越权边界

不得改台账/索引/他单文件；不得代签/代封章；不得 `git add .`/`git add -A`；不得推送（提交由守门人结案时统一做）。

## §八 后续流程

交付 → 守门人受理 + 粗评（`pre_dispatch_check` 与指纹机核）→ 粗评 PASS 后另取 `SL-QA-*` 号派 R11 独立复核 → 复核通过 → 结案评审 → 守门人结案提交（含源码入库）。

## §九 依据与业界对照

- 复核报告 C-1 原文（`复核报告-SL-QA-164-…` L80）。
- PM-1787 留待条款（`虚拟团队/05-台账.md` 回合 PM-1787）。
- 单一事实源原则：文案常量应引用同一常量（`engine.UNVERIFIED_TEXT`），避免多处字面量漂移。

## §十 Git 结案提交锁定

① **归属**：策略线，守门人结案提交；不授权前端发布。

② **编号**：派前水位 SL-469（SL-DEV-066 源码入库补正回合），2026-12-31 预取 SL-470（本单立项及结案提交引用，台账后续回合按当时水位另取，不复用）；主体 `SL-DEV-067` / 索引 #5095；R11 另取 `SL-QA-*` 号待粗评 PASS 后定。

③ **结案判据**（验收通过硬条件，全部 ☑ 即结案）：
- [ ] 判据 1：A1 常量统一为「未校准，仅供研究」（引用 `engine.UNVERIFIED_TEXT` 或逐字一致）
- [ ] 判据 2：A2 `s14.py` 内旧文案 0 残留（含 :13 文档串）
- [ ] 判据 3：A3 四处使用点输出新文案（隔离夹具/单测实测）
- [ ] 判据 4：A4 相关测试全绿（48 passed 不回归 + 新增单测）
- [ ] 判据 5：A6 范围干净（仅 2 文件）
- [ ] 判据 6：B 类负向全拦（未碰 DashboardView/server/dist/生产库）
- [ ] 判据 7：E 表七列机出 + 三必答齐全 + 干净基线 `git apply --check` 通过

④ **交付边界**：限 §十三 `workspace_paths` 2 路径与 §六 交付件/patch/`_evidence/SL-DEV-067/`；不改库、不改他单、不碰 `web/dist/`、不碰 `data/`。

## §十一 建卡与 §十二 发票

- 建卡：`orchestrator.py create --index-row 5095 --task-id SL-DEV-067 --role DEV --title "C-1 小改（s14.py 旧文案常量统一为「未校准，仅供研究」）"`；索引 #5095 标「已派发」。
- 发票：`SL-DEV-067.1`（`dev/check/P0/attempt=1`），经 `advance --only SL-DEV-067` 同步投 `dev`；只经共用 dev 票盘单消费者领取。

## §十三 冲突标注

`writes_tables: []`；`reads_tables: [stock_daily, universe_snapshot, postclose_runs]`（只读）；`external_source: ""`；`workspace_paths` 见文首 yaml（2 路径）。
