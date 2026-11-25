# 派单：PM-566 · AGENTS 与角色定义入库（协调线）

> **单号**：PM-566
> **派发**：PM　**承接**：PM 自办（协调线文档入库，无执行角色）
> **性质**：新派协调线单（把 9 个已就位制度文件入 git，归属协调线）
> **时间**：2026-11-25 15:20

## §一 任务目标
把 9 个已就位的制度文件（AGENTS.md + 虚拟团队/07-公共条款.md + 虚拟团队/agents/ 7 份）入 git，归属协调线。**全部为新增，不覆盖不删除。**

## §二 前置核实（已实测）
- 9 文件已就位：AGENTS.md / 虚拟团队/07-公共条款.md / 虚拟团队/agents/{architect,data-engineer,developer,gatekeeper,pm,supervisor,tester}.md（共7）
- 三处 HEAD 已对齐 6d6a713，无 non-fast-forward 风险
- git status：仅这 9 路径为未跟踪（?? AGENTS.md / ?? 虚拟团队/07-公共条款.md / ?? 虚拟团队/agents/）

## §三 执行约束（铁规）
1. **逐个点名 git add**，严禁 git add . / git add -A（铁规④）
2. git status 中文八进制转义属正常（core.quotepath 默认），用 git -c core.quotepath=false status 看中文
3. **不得修改这 9 个文件正文**
4. **不得删除** 虚拟团队/*启动提示词.md
5. **不得建** ~/.zcode/agents/ 软链

## §四 评审意见（AGENTS.md §二.7 / §五）
- **§二.7 红线编号**：✅ 同意。实测 01-红线与约束.md 红线主编号 R1–R12 共 12 条 + R11.1 = 13 条，与声明一致，"R1–R11/R1–R10 为过期口径"成立。
- **§五 代码事实**：⚠️ 同意主体，1 处措辞需微调。
  - ✅ src/ 硬编码 new_tdx = 0（实测）；requirements.txt 漏列 scipy（实测 0 命中，validation.py 用 scipy）；前视截断 ASOF_CUTOFF=20261030 属实。
  - ⚠️ **mootdx 声明需修正**：原文"mootdx 全项目 0 引用"，实测 src/ 0 引用属实，但 scripts/de053_explore_all.py 有 20 处 mootdx 引用（含 import mootdx 可选降级探针）。建议措辞改为"mootdx 仅 scripts/de053_explore_all.py 历史探针可选引用、src/ 0 引用"。**不阻断入库**（历史探针、日常链路不依赖），记录为观察项。

## §五 结案判据（四条全绿）
1. git log --oneline -1 含本单编号 PM-566
2. git ls-files AGENTS.md 虚拟团队/07-公共条款.md 虚拟团队/agents/ | wc -l = 9
3. 工作区不再出现这 9 个路径（git status 干净）
4. git rev-list --count origin/master..HEAD = 0

## §六 归属/编号/边界（§十四字段锁定）
- 归属线：协调线（结案人=PM）
- 预取编号：PM-566
- 交付物边界：AGENTS.md、虚拟团队/07-公共条款.md、虚拟团队/agents/ 7 份、本派单文件、台账回合、索引行
