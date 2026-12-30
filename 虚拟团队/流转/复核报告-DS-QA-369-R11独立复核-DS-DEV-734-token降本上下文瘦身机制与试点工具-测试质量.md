# 复核报告：DS-QA-369 · R11 独立复核 DS-DEV-734 token 降本（一）上下文瘦身机制与试点工具

> **单号** DS-QA-369（#756，系统线）｜**被复核** DS-DEV-734（#755）第 2 次交付
> **复核角色** 测试质量（R11 独立复核，只读）｜**复核日期** 2026-12-30
> **施工基线** master@`17173240`；被复核 7 件在 worktree `.worktrees/DS-DEV-734`（未应用主仓）
> **结论**：**FAIL / 打回**（1 项阻断：C3 / R1 `form_precheck.py` 未实现「可自动补正」三档，纯形式缺项仍按 FAIL 阻断）

独立性声明：本报告由测试/质量会话独立产出，不采信开发/PM 自述；所有数字与结论均由复核方在 worktree 内独立重跑或构造反例探针得到，证据落盘 `虚拟团队/流转/_queue/outbox/DS-QA-369.2/evidence-*.txt`。

## 一、交付件指纹核验（先核后评）

| 交付件 | 声明 size / MD5 | 实测 size / MD5 | 结论 |
|---|---|---|---|
| 交付件（outbox `DS-DEV-734.2/`） | 6,672 B / `cfe3d9e644654bcf6deebb0a42189971` | 6,672 B / `cfe3d9e644654bcf6deebb0a42189971` | 一致 |
| patch（outbox `DS-DEV-734.2/`） | 43,485 B / `93f9b0176aa9bebe240b0d7f7fa73635` | 43,485 B / `93f9b0176aa9bebe240b0d7f7fa73635` | 一致 |
| 粗评（`虚拟团队/流转/`） | 3,626 B / `9121f8b982b92c297cddfb7d8cb6b7f2` | 3,626 B / `9121f8b982b92c297cddfb7d8cb6b7f2` | 一致 |

`scripts/fingerprint_check.py verify-dispatch --tid DS-DEV-734` → **PASS 3/3**（tester.md 7421B、interpreter_version_check.py 15517B、fingerprint_check.py 8527B 三行全一致）。C1 通过。

## 二、C1–C7 逐项复核

| 判据 | 复核方式 | 实测结果 | 结论 |
|---|---|---|---|
| C1 取件指纹 3/3 | md5sum + `fingerprint_check.py verify-dispatch` | 三件逐件一致，verify-dispatch PASS 3/3 | PASS |
| C2 tester.md 瘦身 | worktree 内 `stat`/`wc` + 红线编号逐条 grep | 2,021 B / 29 行（≤2,473 B、≤35 行）；R1–R12 + R11.1 共 13 条字面全在（R11.1 出现 2 次）；主仓对照 7,421 B 未应用（属预期） | PASS |
| C3 form_precheck 三档 fail-closed | 正向交付件 + R1–R3 反例探针（见 §三） | **正向 5/5 PASS**；但 **R1 标题级别反例 FAIL rc=1 且未自动补正、缺解释器行/版本不符反例亦 FAIL 未自动补写**；脚本无任何自动改写路径（`grep write_text/open/--fix` 命中 0） | **FAIL** |
| C4 context_budget 对账 | `--dispatch` / `--lines` / `--ratio` worktree+主仓两侧 | `--dispatch` PASS（model_tier=strong + 执行所需上下文节）；worktree `--ratio` PASS（2021B ≤ 2448B）；主仓 FAIL（自证判别力，不算缺陷） | PASS |
| C5 token_usage_report 真值 | `--oneshot-dir orchestrator/v1/state/oneshot` 实跑 + 缺 usage 探针 | DS-QA-341 13,933,374 in（test-review）+ 4,264,609 in（test）；DS-QA-343 2,956,007 in；无目录报「无 usage 记录」rc=1 非 0 | PASS |
| C6 测试与边界 | worktree 内 pytest 3 新测文件 + patch 触碰面 + 禁忌域 grep | 28 passed；patch 恰 7 件（3 脚本 + 3 测试 + tester.md）；禁忌域命中 0；`git apply --check` 对干净 master rc=0 | PASS |
| C7 三处一致（本单只核 2/3） | sha256 + 条文 grep | `05-公共条款.md` §十二 与 `06-协议格式.md` §4「受理补正项」已落（VERSION v2026-12-30.1，05 指纹 `4c4d098e…` 与登记一致）；第三处 `scripts/dispatch_template.md` 未落（命中 0） | 2/3，按派单注明「第三处未落，以 2/3 + 结案前补齐为条件」 |

## 三、阻断项详解（C3 / R1）

**要求**（派单-DS-DEV-734 §三-A C1、§三-B R1–R3；用户 2026-12-30 新口径，`纲领/05-公共条款.md` §十二）：
- ① 可自动补正：标题级别归一为精确 `## Evidence Matrix`；缺 `解释器` 行或版本不符 → 以 `.venv/bin/python` 实测版本补写该行 → **自动改写并打印「补正项 + 改前/改后」**；
- ② 不可自动补正（三必答缺、patch 无新增文件、路径越界）→ 打印「提示受理人补正」清单，**不阻断、不进退回重投循环**；
- ③ 红线：证据数字与实质内容不得自动改写。

**实测**（证据 `evidence-E3-form-precheck.txt`）：
- R1 反例 `### Evidence Matrix`：rc=1，输出「1/5 精确标题: FAIL - 缺精确标题」，文件 md5 前后未变 → **未自动补正、仍阻断**；
- R1 反例缺 `解释器` 行：rc=1「2/5 解释器行: FAIL」，未补写；
- R1 反例版本 `3.13.0`：rc=1，未按实测 3.14.10 补写；
- ② 类反例（三必答缺 / patch 无新增 / 路径越界）：均 rc=1 且输出「FAIL（存在缺项）」，无「提示受理人补正」措辞；
- 脚本 docstring 自述为「交付件形式件 seal 前机检（fail-closed，五项）」，`grep write_text|open(|--fix|补正` 命中 0，无自动补正分支；
- 正向（本单真实交付件）5/5 PASS rc=0 —— 说明的是「五检」本身在位，不满足 §三-A C1 的「三档处理」。

**为何是阻断而非 CAVEAT**：派单 §三-B 明言「C1–C6 全过 + R1–R5 全按新口径处置（可自动补正的自动补正、不可的提示受理人补）才算交付完整；任一未验 = 交付不完整，PM 不予入库」。C3 判据（派单-DS-QA-369 §二.3）逐字要求「可自动补正 → 补正并回显前后」，当前实现整条缺失。

**返工建议**（仅建议，不代改）：`form_precheck.py` 增加可自动补正档（精确标题归一 / 解释器行补写或改版本，打印改前/改后），把不可自动补正项改为「提示受理人补正」清单且不作为 FAIL 阻断；同时保留证据数字与实质不改写；补对应单测并重出 patch + 交付件 + 新指纹。

## 四、其余观察（非阻断，建议顺带处理）

1. `context_budget_check.py --fingerprint-tid DS-DEV-734` 在 worktree 内运行时，因 worktree 下无 `虚拟团队/流转/派单-DS-DEV-734-*.md` 而 SKIP（rc=0）。在 worktree 复核场景属可预期，但建议在 SKIP 时打印「未找到派单件」而非仅 SKIP，便于结案前 PM 在主仓复跑。
2. `token_usage_report.py --compare` 缺字段输入（如空 JSON）会抛异常栈（`rc=1` 但非友好提示），建议补参数校验；`--gate` 判定、混算角色/阶段报错（rc=2）均符合 R4。
3. 交付件 E1 中「C1 缺精确标题」反例输出与本复核复现一致（FAIL rc=1），即开发自测按旧口径（fail-closed）验收，新口径未被实现——与阻断项同源。

## 五、三必答声明

- **数据口径声明**：本复核只读，不写生产库、不改 `data/`、不改纲领正文；所有数字均来自 worktree 内实跑与 md5 实算。
- **指标来源声明**：本单无指标计算；「瘦身比 2,021/7,421」「28 passed」「降幅 0.40」等均为复核方本机命令实测值，见 Evidence Matrix。
- **未成交·未执行记录声明**：本单为工具/模板复核，无交易、无下单、无实盘动作；未执行 `git add .` / `git add -A`，未删除任何证据文件。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python --version` | Python 3.14.10 | - | - | - | - |
| E1 | fingerprint_check.py verify-dispatch + md5sum 三件 | 3/3 指纹一致 verify-dispatch PASS | 虚拟团队/流转/_queue/outbox/DS-QA-369.2/evidence-E1-fingerprint.txt | 1798601704 | 1344 | 98534e9c6ebd82160b358e0c4f2e364c |
| E2 | stat/wc/grep 红线字面 worktree tester.md | 2021B 29行 13条红线字面全在主仓7421B | 虚拟团队/流转/_queue/outbox/DS-QA-369.2/evidence-E2-tester-slim.txt | 1798601704 | 550 | 63df5a52b91d1e4264971ec270b9874a |
| E3 | form_precheck 正向+R1-R3 反例 | 正向5/5PASS R1标题级别FAIL rc1未补正缺解释器行FAIL未补写 | 虚拟团队/流转/_queue/outbox/DS-QA-369.2/evidence-E3-form-precheck.txt | 1798601766 | 5327 | e4ddf929d5f14b22d68d7a50ec8e62ed |
| E4 | context_budget --dispatch --lines --ratio 两侧 | dispatch PASS worktree ratio PASS 主仓 FAIL | 虚拟团队/流转/_queue/outbox/DS-QA-369.2/evidence-E4-context-budget.txt | 1798601836 | 1730 | 1304c90996f08caa03789dbd4c8f0d6d |
| E5 | token_usage_report oneshot 真值+gate+混算 | DS-QA-341 13933374in DS-QA-343 2956007in gate与混算符合 | 虚拟团队/流转/_queue/outbox/DS-QA-369.2/evidence-E5-token-usage.txt | 1798601853 | 1317 | 33ae0fc9909eb5b5e270beebe9215eeb |
| E6 | pytest 3新测文件 + patch 触碰面 | 28 passed patch恰7件 apply-check rc0 禁忌域0 | 虚拟团队/流转/_queue/outbox/DS-QA-369.2/evidence-E6-pytest-patch.txt | 1798601866 | 1122 | 968ea33638d14576739e2d70acd46ec2 |

*测试质量 · 2026-12-30 · 复核报告-DS-QA-369 · #756*
