# 复核报告 · DS-QA-330 · DS-DEV-349 R11 独立复评（doc_maintenance_check A/B/C 分类升级）· 测试质量

**产出会话**：测试/质量（独立会话；不判 gate / 不改索引·台账·流水·纲领·policy·派单 / 不代签 / 不改代码）
**复核对象**：DS-DEV-349（索引 #676，状态「待复核」）——`scripts/doc_maintenance_check.py` 第 4 项（派单称第 6 项）A/B/C 自动分类升级
**复核单号源**：DS-QA-330（台账 PM-1501 立项；DS-QA-329 因 DS-DEV-350 撤销占用，取实时水位 330）
**无专门派单文件说明**：截至本报告，`虚拟团队/流转/` 下**尚未生成 DS-QA-330 专门派单文件**（台账 PM-1501 明记「R11 复核单/报告尚未创建，inbox 0」）。用户当场点名「执行DS-QA-330」（冲突优先级第 1 条）授权本复核；判据从 DS-DEV-349 派单公开验收门槛 §三-A/§三-B/§十③ 与索引 #676 结案判据重建，**不扩大、不缩小、不自造判据**。本复核不改正文中任何流程文件。
**基线**：`f270dc0`（patch 基线）→ `1b52e40`（PM-1501 已结案提交入库）；工作区脚本 MD5 `42cc47ffecae88e38038b031c751b294`
**取证目录**：`data/dsqa330/`（独立探针脚本与结果；`data/` 不进 git，结案同批删）
**取证窗首采样**：2026-12-21 16:56:53

## 独立性声明

本报告全部数字与结论由复核方独立重跑或独立构造探针得到，不采信 dev/PM 自述：判据 1 亲自跑真实仓 `doc_maintenance_check.py` 取第 4 项输出；判据 2 自写 `data/dsqa330/qa330_probe.py` 自建 3 个临时 git 仓库 + policy 副本，构造 R1/R2/R3 真实 git 状态并直接调用 `check_backup_and_git()`；判据 3 自改 policy 清单验证分类跟随 + 自建 policy 缺失场景验证 WARN 不静默；patch 一致性经干净 worktree `apply` + MD5 + `diff` 三方核对。纲领 9 文件指纹逐文件比对 VERSION.md 全部一致，只读自检已跑并纳入状态。取证窗内未向 `虚拟团队/流转/` 写入除本报告外的任何文件；未改代码/policy/索引/台账；staged 区 0。

## 一、Evidence Matrix（判据 → 命令 → 实测 → 判定）

| 判据 | 命令/探针 | 实测结果 | 判定 |
|---|---|---|---|
| **开工：纲领版本** | python 逐文件 sha256 比对 VERSION.md 指纹清单 | 9/9 文件 OK（00–08 全部一致）；只读自检 `doc_maintenance_check.py` 已跑，纳入状态回报 | **PASS** |
| **判据 1：A/B/C 自动分类（正向）** | 真实仓 `python3 scripts/doc_maintenance_check.py`（只读）第 4 项 | 实测 `A 36｜B 0｜C 112｜U 4`：A 类审计游离→WARN 并点名 DONE_* 件；C 类已跟踪 churn→INFO（112 处 cron churn）；U 类未覆盖→INFO 且诚实不猜。A/B/C/U 自动区分生效（本次 U=4 与 PM-1501 采样 U=6 的差异来自两次采样间 `__pycache__`/临时文件，U 本就是「policy 未覆盖、脚本不猜」类，不影响判据） | **PASS** |
| **判据 2 R1：A 类未跟踪→WARN** | `qa330_probe.py::case_r1_a_untracked`（自建 git 仓 + 未跟踪 `虚拟团队/流转/交付-QA330-probe.md`） | status=**WARN**；msg=`A 审计游离 1｜B 0｜C 0｜U 1`；点名 `交付-QA330-probe.md` | **PASS** |
| **判据 2 R2：B 类机器态→WARN** | `case_r2_b_machine`（policy §2 明列路径 `state/bridge/heartbeat.json` 未跟踪） | status=**WARN**；`B 机器态泄漏 1`；点名 `heartbeat.json`。（复核方自查：初版探针误用 `state/heartbeat/probe.json`——不在 policy B 清单，脚本正确归 U、判 INFO；改用 policy 明列路径后 B=1/WARN，证明脚本严格按 policy 而非宽泛匹配） | **PASS** |
| **判据 2 R3：C 类已跟踪 churn→INFO** | `case_r3_c_tracked`（`state/history.jsonl` 跟踪后追加 churn） | status=**INFO**；`C 已跟踪 churn 1`、`A/B=0`；未误判 WARN | **PASS** |
| **判据 3：不硬编码·policy 唯一源** | `case_r4_policy_follow`（改 policy 清单移除交付模式）+ 脚本词表扫描 + policy 缺失探针 | 改 policy 后分类跟随：A 1→0、U 1→3（同一未跟踪件由 A 转 U）；脚本内分类路径字面量 grep 0 命中；policy 缺失时 status=**WARN**「A/B/C 分类不可用：边界规约缺失」（不静默放行） | **PASS** |
| **patch 一致性 + 语法** | patch MD5 + 干净 `f270dc0` worktree `apply --check`/`apply` + `md5sum` + `diff` + `py_compile` | patch MD5 `03ae93e72202bd7fad9eb467c1caa61f`（309 行，与交付 §五一致）；worktree 正向 check OK + apply OK；应用后脚本 MD5 `42cc47ff…` 与工作区一致、diff 0 行；`py_compile` OK | **PASS** |
| **残留/隔离** | `ls` 计数 + `git diff --cached` | `流转/zz_m6348_probe_*`=0；`/tmp/dsdev349*`=0；staged 区=0；探针沙箱仅 /tmp 且已清理 | **PASS** |

## 二、关键发现

1. **A/B/C 分类升级真实生效，且严格以 policy 为唯一源**：正向实测 A36/B0/C112/U4 自动区分，A→WARN、C→INFO；R1/R2/R3 反例精确命中各自判定，无交叉误判。R2 探针的曲折（误用非 policy 路径→脚本正确归 U）反而是强证据：脚本不做宽泛路径猜测，完全按 `versioning_policy.md` 明列清单归类。
2. **不硬编码、缺失即 WARN 双保险**：改 policy 清单后分类即时跟随（A1→0/U1→3），脚本内零分类路径字面量；policy 缺失时判 WARN 而非静默放行——符合派单 §二「漏洞 2」针对的硬化目标。
3. **U 类诚实不猜**：U 类（policy 未覆盖）一律 INFO 并提示补 policy，不伪装成 A/B/C；PM-1501 登记的「U 类 5 处另立 PS 单」与脚本行为一致，本单不扩大范围。
4. **号源与流程状态透明**：DS-QA-330 专门派单文件尚未生成（台账 PM-1501 明记 inbox 0），本复核依用户点名执行、判据从公开门槛重建；索引 #676「待复核」状态准确（R11 未派），代码已由 PM-1501 在 `1b52e40` 结案提交——本复核在结案提交后补做，不影响 R11 独立性判断。

## 三、裁定

**结论：PASS（无保留意见）**

- 判据 1/2/3 全部成立；R1/R2/R3 反例与判据 3 不硬编码均由复核方独立构造探针验证，未采信 dev/PM 自述。
- 无新增 D 项需升级。派单 §三 5 项 PM 裁决（编号映射 6→4、U 类另立 PS 单、ahead/behind 失效记录、--with-remote 非判据、范围诚实）均属 PM 已核实范围，不在 R11 复核判据内，本复核不重判。
- 取证窗自证：首采样 16:56:53，`流转/` 内本单仅写入本报告；staged 区 0；探针沙箱仅 /tmp。
- R11.1 满足：本报告 mtime 晚于交付件 16:25:53、patch 16:03:26 与台账 PM-1501 立项回合。

**D 项登记**：
- **D-1（号源例外，已说明）**：DS-QA-330 无专门派单文件，依用户点名执行、判据从 DS-DEV-349 公开验收门槛重建；已在报告开头透明标注，不升级。
- **D-2（复核方自查）**：本会话全程只读实盘；证据仅写 `data/dsqa330/` 与 /tmp 沙箱；未写索引/台账/派单/纲领/policy；staged 区 0；未判 gate、未代签。

*测试/质量（独立会话） · 2026-12-21 · DS-QA-330 · DS-DEV-349 R11 独立复评*
