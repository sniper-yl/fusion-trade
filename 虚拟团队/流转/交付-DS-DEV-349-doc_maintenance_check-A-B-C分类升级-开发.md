# 交付：DS-DEV-349 · doc_maintenance_check A/B/C 分类升级 · 开发

> **产出会话**：开发（本会话）　**线别**：系统线　**索引**：#676（DS-DEV-349，已派发）
> **派单文件**：`虚拟团队/流转/派单-DS-DEV-349-doc_maintenance_check-A-B-C分类升级-开发.md`（台账 PM-1498 立项 / PM-1499 派单）
> **基线 commit**：派单时 `56bb000`；本单 patch 生成时 HEAD `f270dc0`（PM-1499/1500 只落派单件与台账/索引，未触本单文件）
> **R11**：适用，预取 **DS-QA-329**（dev 不代判、不代签、不写复核报告）
> **台账回合**：DEV-099（顺延 DEV-098）
> **上游**：PM-1498（`versioning_policy.md` 落地，commit `226c5dd`）

---

## §零 影响面声明

| 项 | 内容 |
|---|---|
| 修改 | `scripts/doc_maintenance_check.py` ——「备份与 git 同步」检查项（+233/−8）：新增 policy 解析 + 逐文件 A/B/C/U 归类；其余 4 项判据未动 |
| 未动 | `orchestrator/v1/config/versioning_policy.md`（正文零改动，只读消费）、`.gitignore`、orchestrator 运行逻辑、索引、台账正文、任何在办单 |
| 新增（交付物） | `流转/交付-DS-DEV-349-*.md`、`流转/patch-DS-DEV-349-*.patch`；证据 `data/dsdev349/*.txt`（data/ 不入 git） |
| 允许范围外 | 无。patch 仅命中 `scripts/doc_maintenance_check.py`（§十.2 声明文件） |

---

## §一 三必答之一：改了什么

### 1. 分类清单从 `versioning_policy.md` 解析（不硬编码）

- `_policy_patterns()`：按 `## <n>.` 切章节，分别解析——
  - **§1 类别 A**：markdown 表格首列的反引号路径记号；
  - **§2 类别 B**：围栏代码块（去 `#` 注释）；
  - **§3 类别 C**：去命令 span 后取反引号/裸路径记号（`tasks/done`、`history/alarm/history_replay.jsonl`、`hold/_resolved`）。
- 记号 → 正则：`_brace_expand`（`{a,b,c}`，末尾花括号无通配补 `*` 前缀语义）→ `_compact_expand`（`a/b/c.ext` 压缩列表）→ `_glob_to_regex`（`*`/`?`/`[...]`）；**首段是仓库顶层目录则锚定根，否则按路径后缀匹配**（于是 policy 里的相对写法 `state/rejected_*.json` 也能命中）。
- **脚本内零分类路径字面量**：`grep` 命中 0（见 §二 证据）；改分类只需改 policy 文件。

### 2. 逐文件归类 → A/B/C/U

- `_status_entries()`：`git status --porcelain=v1 -z --untracked-files=all`（`-z` 避免中文路径被 quote；目录展开到单文件；rename 双记录跳过原路径）。
- `_classify_status()`：
  - **B**（任何状态命中 B 清单）→ 机器态泄漏 → **WARN**（本该被 ignore）；
  - **A**（未跟踪 `??` 且命中 A 清单）→ 审计证据未纳入 git → **WARN**；
  - **C**（已跟踪 M/D/R 且命中 A 或 C 清单）→ 已跟踪 churn/待提交 → **INFO**；
  - **U**（其余）→ policy 未覆盖 → **INFO**（显式标「建议补 policy」，不猜、不告警）。
- 输出：一行分类计数 + 各类明细（前 8 条，超出标「共 N 条」）+ 分类动作建议。
- **policy 缺失/不可解析 → WARN**（不静默放行）。

### 3. 取证支持（不影响正常使用）

- `DOC_MAINT_ROOT` 环境变量：设置后全部检查同源改指该根，供 `/tmp` 沙箱反例取证；正常执行不设，行为不变。
- `_git(..., strip=False)`：`-z` 原始输出不得被 `strip()` 吃掉首个记录的前导空格（否则首条路径丢首字符）。

### 范围声明（覆盖 / 未覆盖）

- **覆盖**：第 4 项（派单称「第 6 项」，见 §三.1）的「未提交改动」分类；A/B/C/U 计数与明细；policy 单一源；沙箱反例可复跑。
- **未覆盖**：① `git status -sb` 的 ahead/behind 判据（沿用原文，未改，见 §三.3）；② `--with-remote` 的 ssh 核对（未实测连通性，非本单判据）；③ 第 1/2/3/5 项判据（零改动）；④ policy 正文（禁改）。

---

## §二 三必答之二：怎么验的

### §三-A 正向门槛

| # | 判据 | 实测 | 结论 |
|---|---|---|---|
| A1 | 第 4 项读 policy 的 A/B/C 分类、逐文件归类 | `_policy_patterns`+`_classify_status`；真实仓输出 `A 33｜B 0｜C 112｜U 4` | ✅ |
| A2 | A 审计件未跟踪 → WARN | **R1**：沙箱造 `state/receipts/DONE_FAKE.md` → `WARN`，计数 `A 1` 并点名该文件 | ✅ |
| A3 | B 机器态被 ignore 却出现 → WARN | **R2**：沙箱 `.gitignore` 删 `wakeup.jsonl` 行 + 写该文件 → `WARN`，计数 `B 1` 并点名 | ✅ |
| A4 | C 已跟踪 cron 态 → INFO | **R3**：沙箱仅改已跟踪 `state/history.jsonl` + `tasks/done/DS-FAKE-1.json` → `INFO`，计数 `C 2`，A/B=0 | ✅ |
| A5 | 不硬编码，policy 为唯一源 | `grep` 分类路径字面量 = **0**；**R4**：只改沙箱 policy §2 插入 `probe_new.json`（脚本零改动）→ 该文件即由 `U` 变 `B`→WARN | ✅ |

### §三-B 反例门槛（R1/R2/R3 全过）

命令（三条同构，`DOC_MAINT_ROOT` 指沙箱；沙箱均 `git init` + 拷 policy/.gitignore，全程 `/tmp`，不碰真实仓）：

```
DOC_MAINT_ROOT=/tmp/dsdev349/rN .venv/bin/python scripts/doc_maintenance_check.py
```

- **R1 → WARN**：`【4. 备份与 git 同步】⚠️  WARN … A 审计游离 1｜B 0｜C 0｜U 0；A 类（审计证据未纳入 git，须处理）（orchestrator/v1/state/receipts/DONE_FAKE.md）`
- **R2 → WARN**：`… WARN … A 0｜B 机器态泄漏 1｜C 0｜U 0；B 类（ignore 失效，机器态游离）（orchestrator/v1/state/wakeup.jsonl）`
- **R3 → INFO**：`… INFO … A 0｜B 0｜C 已跟踪 churn 2｜U 0；C 类（已跟踪 churn，正常）（orchestrator/v1/state/history.jsonl、orchestrator/v1/tasks/done/DS-FAKE-1.json）`
- 附加 **R4**（单一源证明）：`… WARN … B 机器态泄漏 1；B 类（…）（orchestrator/v1/state/probe_new.json）`——script 零改动，仅 policy 增行。

完整输出：`data/dsdev349/r1_a_warn.txt` / `r2_b_warn.txt` / `r3_c_info.txt` / `r4_policy_follow.txt`（均非零字节）。
真实仓基线：`data/dsdev349/real_run.txt`（`A 33｜B 0｜C 112｜U 4` → WARN，A 类为 SL-* 待守门人归线件）。交付后终稿复跑 `data/dsdev349/real_run_final.txt`：`A 36｜B 0｜C 112｜U 6`——A 增加 3 条即本单交付物（交付件/patch/DONE，待结案提交），U 增加 `05-台账.md` 与 `00-任务闭环索引.md`（见 §三.2 policy 缺口）。
硬编码核：`data/dsdev349/hardcode_grep.txt`（`hits=0`）。

### 其他核验

- `py_compile scripts/doc_maintenance_check.py` → OK。
- 真实仓自检五项均正常执行（1 WARN 索引过期 / 2 INFO / 3 OK / 4 WARN / 5 OK），第 4 项输出如 §二 A1。
- **patch 双向**：干净 HEAD `f270dc0` worktree 正向 `git apply --check` rc=0；工作区反向 `apply -R --check` rc=0；应用后 MD5 与工作区一致（`42cc47ff…`）。
- **未动核**：`git status --porcelain -- .gitignore orchestrator/v1/config/versioning_policy.md` = 0 行；`git diff --cached` = 0 文件。

---

## §三 三必答之三：没做到 / 需 PM 裁决

1. **「第 6 项」编号映射**：派单与 PM-1498 均称「第 6 项（备份与 git 同步）」，但现行脚本仅 5 项、该检查打印为「**4. 备份与 git 同步**」（`check_backup_and_git`），`纲领/08` §2.2 也称「四项检查」。本单按语义定位到该项，**未改编号**（避免影响既有引用）。请 PM 知悉；若要统一编号，另单处理。
2. **U 类暴露的 policy 缺口（5 处，本单禁改 policy，故只登记）**：
   - `虚拟团队/05-台账.md`、`虚拟团队/流转/00-任务闭环索引.md`（已跟踪被改）→ **最核心的两份审计件竟不在 A 清单**，故归 U；建议补入 A（跟踪态即映射 C-INFO）；
   - `虚拟团队/流转/待转发清单.md`（`_pending_digest.py` 每 30min 生成，未跟踪）→ 按性质应归 **B**（机器态），policy 未列；
   - `orchestrator/v1/tasks/test/*.json` 的已跟踪删除（卡流转产物）→ 宜归 **C**，policy A 只列 `{done,rejected,check,archive}`；
   - `scripts/*.py` 等代码在途改动 → 性质上既非审计缺失也非 cron churn，U-INFO 是中性桶；若希望「代码在途」单独可见，需在 policy 增一类。
   建议 PM 在 policy 补条目（改一处即全链生效，无需改脚本）。
3. **ahead/behind 判据现状（发现未改）**：脚本用英文关键字 `"ahead" in sb or "behind" in sb` 判上游差异，但本机 git 本地化输出为 `## master...origin/master [领先 21]` → **该判据实际从不触发**；且按 PM-1497 权威远端应为 gitea 而非 origin(gitee)。本单不动（超出 §三-A/B 分类范围、且改判据需 PM 口径确认），建议另单修。
4. **`--with-remote`**：未实测 ssh 连通性（非本单判据；连通失败时既有代码已降级 INFO 并给原因）。
5. **无其他偏离**：未 `git add`/`commit`；未改索引状态；未判 gate；未写/代签复核报告（R11 由 DS-QA-329 独立承担）。

---

## §四 开发模板三必答（数据/指标/未成交）

- **数据口径声明**：不涉及（未动数据清洗/填充/复权逻辑，未写库）。
- **指标来源声明**：不涉及（未动指标计算，未触 `indicators/`）。
- **未成交/未执行记录**：不涉及（非回测/信号链路）。

---

## §五 终稿实测 MD5 与交付清单

| 文件 | MD5 / 说明 |
|---|---|
| `scripts/doc_maintenance_check.py` | `42cc47ffecae88e38038b031c751b294`（工作区终稿；diff +233/−8） |
| `patch-DS-DEV-349-doc_maintenance_check-A-B-C分类升级-开发.patch` | `03ae93e72202bd7fad9eb467c1caa61f`（309 行） |
| 交付件（本件） | `虚拟团队/流转/交付-DS-DEV-349-doc_maintenance_check-A-B-C分类升级-开发.md` |
| DONE | `orchestrator/v1/sessions/dev/DONE_DS-DEV-349.md` |
| 证据 | `data/dsdev349/{real_run,r1_a_warn,r2_b_warn,r3_c_info,r4_policy_follow,hardcode_grep}.txt`（data/ 不入 git） |

**承诺**：未 `git add`/`commit`；未改索引状态/行号；未判 gate；未代签 R11。代码入库待粗评成立 + DS-QA-329 PASS 后由 PM 执行。

---

*开发（本会话） · 2026-12-21 · DEV-099 · DS-DEV-349 交付 · 转 PM 受理 + DS-QA-329 独立复核（R11）*