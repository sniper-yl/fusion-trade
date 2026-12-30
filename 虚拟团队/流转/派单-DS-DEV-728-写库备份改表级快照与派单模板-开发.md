```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["scripts/db_snapshot.py", "scripts/dispatch_template.md", "scripts/backup_scope_check.py"]
  parallel_ok: false
```

# 派单：DS-DEV-728 · 写库备份改表级快照 + 派单模板与粗评核查同步 · 开发

> **单号** DS-DEV-728｜**索引** #745｜**派单回合** PM-1715（2026-12-29）
> **承接角色**：开发｜**优先级** P1
> **来源**：用户 2026-12-29 指示，按 `虚拟团队/流转/顾问规格-历史备份保留策略-MUSE.md` 第 3 条派单
> **基线**：master `971ce98e`（派单时 HEAD）｜**性质**：新派单
> **并行声明**：`parallel_ok: false`。SYS-9（#740）、SYS-10（#741）已声明 `scripts/` 前缀，本单文件与二者**无同名文件**（`db_snapshot.py` / `dispatch_template.md` / 新 `backup_scope_check.py`），但同目录前缀，故**串行执行**：由 dev 队列租约保证一张一张做，禁止同会话混补丁、禁止同分支并行提交。

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 无同主题在办 | `grep DS-DEV-728 虚拟团队/流转/00-任务闭环索引.md` | 0 命中（新号） | PM 16:50 |
| 基线 HEAD | `git log --oneline -1` | `971ce98e` | PM 16:50 |
| 基线文件指纹 | 见 §二 表 | 三件一致 | PM 16:50 |
| 现状：整库复制 | `scripts/db_snapshot.py` 头部注释 | 现为 sqlite backup API 整库快照 + N=2 轮转，无表级模式 | PM 16:50 |
| 现状：模板无备份条款 | `grep 备份 scripts/dispatch_template.md` | 0 命中 | PM 16:50 |
| 磁盘现状 | `df -BG data` | 786G 盘，可用 185G（76%） | PM 16:44 |

## §一 任务目标

规格第 3 条：**写库单禁止整库复制**，改表级快照（只备份将修改的表）或 SQLite 增量备份；派单模板与执行规范同步修改；粗评核查备份体积与改动面匹配。落三件交付 + 一件建议条文：

1. **`scripts/db_snapshot.py` 增表级模式**：
   - 新增 `--tables t1,t2,...`：只备份指定表（含建表 DDL、索引、触发器），产出单库文件，不含其它表数据；
   - 默认整库模式保留，但新增 `--full-db-reason "<理由>"` 必填；缺省即 `rc≠0` 且不产快照；
   - manifest 增字段：`mode`（`table` / `full`）、`tables`（表名数组）、`bytes`、`rows`（各表行数）、`full_db_reason`；
   - 保留现有 N=2 同族轮转与红线库保护，不放松。
2. **新增 `scripts/backup_scope_check.py`（粗评用只读工具）**：读快照 manifest + 派单声明的「改动表清单」，判定：
   - `table` 模式且表清单与声明一致 → PASS；
   - `table` 模式但表清单缺声明表 / 多出未声明表 → FAIL；
   - `full` 模式无 `full_db_reason` → FAIL；有理由但体积 > 阈值（默认 1G）→ WARN；
   - 无 manifest → FAIL。
3. **`scripts/dispatch_template.md` 增「备份范围」必填段**：模式（表级/整库+理由）、表清单、预估体积、轮转 keep；并在 §三-B 反例门槛示例中加入「整库备份但改动仅 1 张表」类反例。
4. **建议条文（只出文本，不改纲领）**：给出应插入 `虚拟团队/纲领/03-开发规范.md` §六 的条文原文与插入位置，由 PM 受理时落笔并登记 `纲领/VERSION.md`。开发**不得直接改纲领正文**。

## §二 基线指纹（施工前逐件核对，不一致即停报 PM）

> **PM-1748 更正注记（2026-12-30）**：728 修复 patch 已落 PM 主仓工作树（未提交），原基线 2 行 MD5 已过期；本表已按主仓工作树现值重出（`db_snapshot.py` 26527B / `b531fd0c…`、`dispatch_template.md` 18157B / `530f5e40…`）。attempt 6 为形式补正票，不改代码，基线以现值登记。

| 文件 | size | MD5 |
|---|---|---|
| `scripts/db_snapshot.py` | 26527 | `b531fd0c10409a0a8cf7d94653796a9b` |
| `scripts/dispatch_template.md` | 18157 | `530f5e40543a1c309027768124919fd2` |
| `scripts/data_copy_sweep.py`（只读参照，不改） | 12561 | `9867999902cf5b38ae4d0405c18d92a8` |

## §三 验收门槛

### §三-A 正向门槛（C1–C5）

1. **C1 表级快照正确性**：在 `/tmp` 副本上对 ≥3 张表（含 1 张有外键/索引的表）做表级快照，逐表比对 `COUNT(*)` 与 `md5(group_concat(...))` 抽样，须与源一致；快照内**只有**指定表数据 + `sqlite_sequence` 等系统表，未声明表 `COUNT(*)`=0 或不存在。
2. **C2 体积匹配**：表级快照体积 ≤ 源库体积 × 5%，且 ≤ 该表数据量 × 1.5（二者取更宽）；须报实测数字（源库 X MB / 快照 Y MB / 占比 Z%）。
3. **C3 整库模式强制理由**：不带 `--full-db-reason` 调整库模式 → `rc≠0` 且目标文件未生成；带理由 → 成功且 manifest `mode=full` 且记录理由原文。
4. **C4 轮转与红线保护不回归**：同族 keep=2 仍只留 2 份（含表级/整库混合）；红线三库（`store_str_minute_history.db` / `fusiontrader.db` / `store_sys_realtime.db`）保护逻辑不变，须有实测输出。
5. **C5 粗评工具四组用例**：`table` 匹配 PASS；`table` 缺表 FAIL；`full` 无理由 FAIL；`full` 有理由 >1G WARN。四组各给命令 + rc + 判定行。

### §三-B 反例门槛（不得少于 3 条）

1. **表清单为空**：`--tables ""` 须被拒绝（rc≠0），不得退化成整库快照。
2. **表名不存在**：`--tables no_such_table` 须在快照前报错并列出实际存在的表，不得产出空快照当成功。
3. **manifest 缺 `mode` 字段**（旧格式文件）：`backup_scope_check.py` 须 FAIL 并提示升级，不得默认按 `full` 放行。
4. **只跑语法检查充当验证**：本单以「`/tmp` 副本实测 + 真实 rc + 体积数字」为证据；`bash -n` / `py_compile` 只能作辅助，不得作为 C1–C5 通过依据。

## §四 三个必答声明

1. **数据口径声明**：零写库。所有演练在 `/tmp` 副本进行，生产库只读。
2. **指标来源声明**：不涉及指标计算，无 indicators 同步。
3. **未成交/未执行记录**：不涉及回测或信号。

## §五 执行约束

- 在 PM 主仓工作区作业，先核 §二 三件指纹；不一致停报 PM。
- **禁复制生产库**：演练用 `/tmp` 下按日期范围只读 URI 取数或 `sqlite3` 只读打开后导出小表，不得 `cp` 生产库。
- 不改 `虚拟团队/纲领/*.md` 正文（只出建议条文）；不改 `scripts/data_copy_sweep.py`；不碰 SYS-9/10 在办文件。
- 不自行提交业务代码，不派 QA、不判 gate、不自审当独立复核。

## §六 交付物

| 件 | 内容 |
|---|---|
| 代码 | `scripts/db_snapshot.py`（表级模式 + manifest 字段）、`scripts/backup_scope_check.py`（新） |
| 模板 | `scripts/dispatch_template.md` 备份范围段 + §三-B 反例示例 |
| 建议条文 | `03-开发规范.md` §六 条文原文 + 插入位置（独立 `.md`，不落纲领） |
| 正向 patch | 仅含本单改动，`git diff` 从基线生成 |
| 证据 | C1–C5 命令与实测输出（含体积数字、rc、判定行）、反例 4 条输出 |
| 回执 | `DONE_DS-DEV-728.md`，front-matter `task_id` / `role: dev` / 实际 `stage` |
| 交付件 | 交付说明 + 证据矩阵七列（路径/mtime/size/MD5） |

**PM 主仓落点**：`虚拟团队/流转/`。非 PM worktree 产出时，交付件、patch、证据须同批导出至 PM 主仓；未导出 = 未交付。MD5 实算，不手抄。

## §七 零越权边界

- 不派 QA、不判 gate、不签放行、不执行结案评审。
- 不删任何历史备份（清理由 PM 每周机制执行）。
- 不自行改纲领、不改 AGENTS.md。

## §八 后续流程

开发交付 → PM 受理（核 C1–C5 与证据）→ 粗评（非实施方，核备份体积与改动面匹配）→ R11 独立复核 → 结案评审 → PM 逐文件点名提交 + 落笔 §六 建议条文 + 登记 `纲领/VERSION.md`。

## §九 依据

- `虚拟团队/流转/顾问规格-历史备份保留策略-MUSE.md` 第 3 条
- `虚拟团队/纲领/03-开发规范.md` §六（提交单位、结案人标准动作）
- `虚拟团队/纲领/04-红线与约束.md` R7（写库前快照须走统一助手）
- `虚拟团队/纲领/05-公共条款.md` §一（提示词五要素）

## §十 Git 结案提交锁定

归属线：系统线（结案人=PM）。开发只交付，不自行提交业务代码；PM 按双线结案流程逐文件点名提交。

## §十一 派单三步 + 三条验证

按 `scripts/dispatch_template.md` §十一 执行：建卡 → 投递 → 回执；派单后 5 分钟内看到 `inbox` 票、`claimed` 票、队列状态三处一致。

## §十二 冲突块

头部 YAML 已填：`parallel_ok: false`，与 SYS-9/10 同目录前缀，串行执行；不得同会话混补丁。
