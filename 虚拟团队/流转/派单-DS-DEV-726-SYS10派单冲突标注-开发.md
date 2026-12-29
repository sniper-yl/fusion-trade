# 派单：DS-DEV-726 · SYS-10 派单冲突标注 · 开发

> **单号** DS-DEV-726｜**索引** #741｜**派单回合** PM-1708（2026-12-29）
> **承接角色**：开发（PM-1710 原单返工，开发独立实施并重交；文末 R7 优先，取件基线 `master@bfa37576`）｜**优先级** P1
> **PM-1711 二次退件反馈（2026-12-29，优先于下文；不是新发票）**：725 未成功封存不得开工，自动补票不等于解除前置。仅限仓库根内的独立 worktree，禁止使用仓外目录。`.2` 的 0 字节 patch 被退，`bash -n` 只能证明语法正确，不能证明 C2。须由开发实际修复并新增回归用例，附真实预检新单缺块 rc=1、合法新单通过、有依据的存量单豁免三组可复现证据及原定 C1–C9 结果。不得将旧版 24 项单测当作缺陷已修。按实际认领票的 attempt 在对应 outbox 交正向非空 patch、原件与日志，旧 `.2` 只读；同步至 PM 主仓流转根后执行 seal，禁止预写 DONE。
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
| `scripts/pre_dispatch_check.sh` | 6083 | 2026-12-29 10:30:47 | `a93042bd6ebca497bfe57cbce32c2af3` |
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

## R7 更正注记 · PM-1710（2026-12-29，优先于前文）

1. 用户指定开发正式承接整改。PM-1708 的 PM 实施说明与「已落地」仅属历史，`e0e3594` 已在基线内。725 封存后串行做本单；由开发本人在仓内独立开发 worktree 基于 `master@bfa37576` 实施，核 §二 四件输入，记录实际工作区、分支和基线；隔离条件不具备或内容漂移即停报 PM。不得在 PM 主工作区施工、不得混入 725。§二 预检脚本原登记时间 10:09:59 更正为实测 10:30:47，大小及 MD5 未变。
2. 以 C2/C5 纠正 §三「无块即存量」：新单缺块必须由真实 `pre_dispatch_check.sh` 拒派（rc=1）；仅有可核实历史依据的存量单可豁免，身份不明不能放行。给出存量依据及可复跑的新旧对照，覆盖合法块、缺键、类型错、坏 YAML（`check` rc=2）、`scan` 与 `exempt`，不得改弱 G-4 或人工判定。参考【适配】[JSON Schema required](https://json-schema.org/understanding-json-schema/reference/object#required) 的必填校验，免检资格另判，不引入新依赖。
3. 保留 C1–C9。附 150/151/152 回放、`bash -n`、G-4 实跑与 `PYTHONPATH=orchestrator/v1` 全量回归日志（命令、时间、退出码）；逐项复核首轮 E1 的 5 项失败，区分基线与新增，未全绿不得报通过。C1 分开列 §二 取件与修改后逐件路径/mtime/size/MD5，附影响面、三必答及七列 Evidence Matrix（E1–E5）。
4. 首轮 `.1` 反向 patch 禁用，禁止覆盖旧件。新票 `DS-DEV-726.2` 向 `虚拟团队/流转/_queue/outbox/DS-DEV-726.2/` 交 `交付-DS-DEV-726-SYS10派单冲突标注-开发.md`、`patch-DS-DEV-726-SYS10派单冲突标注-开发.patch` 与日志。只交基线→整改的正向差异，附 patch MD5、diff --stat、干净基线 `git apply --check` 与应用后内容对照。按新票实际 stage 执行 seal（status=done），由开发同步交付原件及 patch 到 PM 主仓 `虚拟团队/流转/` 并按 PENDING 自落新回执。不得代改主表、代签或提交。未导出不算交付。
5. 开发重交 → 受理检查 → 未参与原施工及本轮实施的 PM 会话亲验粗评 → 再发 DS-QA-364 新票，独立测试/质量重跑 R11。旧 QA 仅作缺陷线索，未过粗评不得唤醒。

## R7 补正 · PM-1712（2026-12-29，第三次票，优先于前文）

- 725 已于 11:57:35 封存，串行开工条件满足，不等于 725 受理通过。仅认领 `DS-DEV-726.3`（P1，`stage: check`）。仓内隔离位置为 `.worktrees/DS-DEV-726.3`，从 `bfa37576` 独立检出，记录实际分支或 detached HEAD；若路径已占用、解析到仓外或隔离不成立，停报 PM。禁止使用仓库同级目录、其他单的工作区或 PM 主工作区施工；测试临时文件与状态写入也须限定在本单隔离区。
- C2/C5 补充实测反例：12:28 `pre_dispatch_check.sh DS-DEV-726` 的 SYS-10 段报告 `workspace_paths=['虚拟团队/流转']`，误取文件名含本单号的 QA-364；直接校验本单应为 `scripts`、`orchestrator/v1/tests`。在 §二、§五 原边界内补同目录含引用单号的 QA 派单对照，证明真正的开发新单缺块时不能被合法 QA 块遮蔽，身份不明不得当作存量放过。保留 G-4 和人工判定。
- 原单第 4 条的 `.2` 仅留历史，本轮输出 `虚拟团队/流转/_queue/outbox/DS-DEV-726.3/`。按 PM-1711 要求先由开发把同稿交付件和非空正向 patch 同步到 PM 主仓 `虚拟团队/流转/`，实核一致后再 seal，按 PENDING 自落回执。不得覆盖前两轮或以封存替代 PM 受理；其余验收条件不变。
