# 派单：DS-DEV-726 · SYS-10 派单冲突标注 · 开发

> **单号** DS-DEV-726｜**索引** #741｜**派单回合** PM-1708（2026-12-29）
> **承接角色**：开发（本轮由 PM 按规格最小改法实施，R11 独立复核 DS-QA-364）｜**优先级** P1
> **来源**：顾问规格 `虚拟团队/流转/顾问规格-SYS9-11-模型熔断冲突标注自动并行-MUSE.md` §四（用户 2026-12-29 批准推进）。
> 证据：派单件头部只有文字字段、无机读冲突信息；SL-375 并行硬约束靠人记；今早 SL-DE-150（改代码+只读库）/
> 151（只读核查）/152（写库）本可 150+151 并行、152 串行，实际全串行。
> **基线**：master `62afb4e` + 本次施工（`scripts/conflict_check.py` 新增、`pre_dispatch_check.sh` 增【SYS-10】段、
> `dispatch_template.md` 增 §十三、新测）

```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["scripts/", "orchestrator/v1/tests/"]
  parallel_ok: true
```

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 索引同主题在办 | `grep -n "SYS-10\|冲突标注" 虚拟团队/流转/00-任务闭环索引.md` | 无同主题在办单 | PM / PM-1708 |
| 台账水位 | `tail -c 3000 虚拟团队/05-台账.md` | 末回合 PM-1707 | PM / PM-1708 |
| 编号占用 | `grep -rn "DS-DEV-726\|DS-QA-364" 虚拟团队/` | 未占用 | PM / PM-1708 |
| 白名单 | `grep -n DS-DEV-726 虚拟团队/白名单.md` | 不在白名单（常规单） | PM / PM-1708 |
| G-4 段基线 | `md5sum scripts/pre_dispatch_check.sh` | `2e82cf2d…`（G-4 已接线，禁回退） | PM / PM-1708 |

## §一 目标

把「两单会不会撞」变成机读事实：派单件带 `conflict:` 块 → `pre_dispatch_check` 校验格式（缺失 fail-closed）
→ `conflict_check.py pair` 判定可并行性（供 SYS-11 调用）。

## §二 取件指纹（施工件，实算）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `scripts/conflict_check.py` | 11568 | 2026-12-29 10:09:30 | `22527ec8878ecb543a0c17f35d8ef419` |
| `scripts/pre_dispatch_check.sh` | 6083 | 2026-12-29 10:09:59 | `a93042bd6ebca497bfe57cbce32c2af3` |
| `scripts/dispatch_template.md` | 14651 | 2026-12-29 10:10:23 | `afe3cb4c6b55e1f7bf709a95915348e9` |
| `orchestrator/v1/tests/test_sys10_conflict.py` | 9194 | 2026-12-29 10:09:45 | `b8e018935eba0a30837b6c2a7c7618e6` |

## §三 实现要点（已落地，供 R11 逐条核）

1. **机读块格式**（`dispatch_template.md` §十三，新单必填、存量单豁免）：
   `conflict: {writes_tables, reads_tables, external_source, workspace_paths, parallel_ok}`。
2. **`scripts/conflict_check.py`**：
   - `extract_block`：取第一个含 `conflict:` 的围栏块；无围栏裸块兜底；
   - `parse_block` + `validate`：缺键/类型错/坏 YAML → `ConflictError`（fail-closed）；
   - `normalize`：表名小写去空白、路径去尾斜杠；
   - `pair_conflict`：`writes∩(writes∪reads)` 非空 / `external_source` 相同且非空 / `workspace_paths` 前缀重叠 /
     任一方 `parallel_ok: false` → 冲突；只读+只读不冲突；
   - `is_exempt`：无块 = 存量单豁免；
   - CLI：`check`（rc=2 非法）、`pair`（rc=1 冲突）、`scan`（批量，自动跳过无块存量单）、`exempt`。
3. **`pre_dispatch_check.sh` 增【SYS-10】段**：派单文件存在时校验，缺块/非法 → `exit 1` 禁派；
   文件未生成 → SKIP（生成后须复跑）；存量单无块 → SKIP。**未动【G-4】段**（`2e82cf2d…` 起增段）。
4. **单测 24 例**：写-写/写-读/读-写/读-读/同源/异源/路径重叠/路径兄弟/空标注/`parallel_ok:false`/大小写/缺块/缺键/类型/坏 YAML/裸块/CLI 四种 rc/150-151-152 回放。

## §四 验收门槛（R11 逐条）

| 编号 | 判据 |
|---|---|
| C1 | 四件齐 + §二 指纹逐行实算一致 |
| C2 | 新派单缺 `conflict:` 块 → `pre_dispatch_check.sh` rc=1（fail-closed，票不得发出） |
| C3 | 格式错误（缺键/类型错/坏 YAML）给出可读报错，`check` rc=2 |
| C4 | 六类判定单测覆盖：写-写、写-读、读-读、同源、路径重叠、空标注（+ 写-读对称） |
| C5 | 存量单豁免：无块 `exempt` rc=0；`scan` 不把无块历史单报非法 |
| C6 | 真实回放：150（写代码+只读库）+151（只读）无冲突；152（写库）与二者冲突 |
| C7 | 【G-4】段未被回退（`verify-dispatch` 仍在、实跑仍 PASS） |
| C8 | 全量回归绿（`PYTHONPATH=orchestrator/v1`）；`bash -n scripts/pre_dispatch_check.sh` rc=0 |
| C9 | 零越权：未写库、未碰 `data/`、未改票格式/索引/台账、未改 `src/` |

## §五 执行约束

- 只改 §二 四件；禁 `git add .` / `git add -A`，点名 add。
- `pre_dispatch_check.sh` 只增【SYS-10】段，禁删改【G-4】段与人工判定段。
- 冲突标注是派单人职责；标注错误导致撞库按流程事故记；执行中发现实际写表超出标注必须停报派单人。

## §六 交付物

`交付-DS-DEV-726-…-开发.md` + 四件代码 + `DONE_DS-DEV-726.md`（stage=dev/status=done）+ patch。

## §七 零越权边界

不实现 SYS-11（须等 SYS-9/SYS-10 结案）；不改编排协议正文；不碰 SL 线。

## §八 后续流程

受理检查 → 粗评 → R11（DS-QA-364）→ 结案评审 → 结案 → git 入库。

## §九 依据

顾问规格 §四；`scripts/dispatch_template.md` §十三；`scripts/pre_dispatch_check.sh` 现有【G-4】段。

## §十 Git 结案提交锁定（四字段）

| 字段 | 内容 |
|---|---|
| 归属线 | 系统线（结案人=PM） |
| 预取编号 | DS-QA-364（R11） |
| 结案判据 | C1–C9 全 PASS（含 150/151/152 回放与全量回归绿） |
| 交付物边界 | §二 四件 + 交付/回执/patch；不得扩缩 |
