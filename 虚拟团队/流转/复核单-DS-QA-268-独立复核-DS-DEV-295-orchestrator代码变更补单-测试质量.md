# 复核单：DS-QA-268 · 独立复核 DS-DEV-295（orchestrator代码变更补单）

> **任务对应**：DS-DEV-295（索引 #618）／派单 `流转/派单-DS-DEV-295-orchestrator代码变更补单-开发.md`／派发回合 PM-1298
> **线别**：系统线
> **派单方**：项目经理（PM）　**承接**：测试/质量
> **R11 适用**：✅ 必派（代码/测试改动；`纲领/05-公共条款.md` §四「有代码改动 / 写库变更 / 阈值或判据实质裁定」；**不按号段豁免**）
> **复核对象**：`流转/交付-DS-DEV-295-orchestrator代码变更补单-开发.md`
> **对照件**：DS-DEV-295 §一/§三 E1~E5 + R1~R4；`orchestrator/v1/orchestrator.py`；`orchestrator/v1/sign_gate.py`；`orchestrator/v1/state_map.py`（pre-existing in-scope）；`orchestrator/v1/three_read.py`（pre-existing in-scope）；`orchestrator/v1/test_sign_gate.py`；`orchestrator/v1/tests/test_min_loop_contract.py`；`scripts/doc_maintenance_check.py`；`tests/test_doc_maintenance_check_dsdev295.py`；`纲领/04-红线与约束.md`
> **复核单状态**：已派发·待独立复核

## 一、复核范围

红线 R1–R12 + R11.1 + 约束 C1–C8 + 三个必答声明（数据口径声明 / 指标来源声明 / 未成交记录）。
DS-DEV-295 专属硬验收：E1 范围清单；E2 监督轮次13三项闭合；E3 自动化测试原样命令+输出；E4 无行为回退；E5 最小文档/契约同步；R1 PASS+说明性 FAIL/BLOCK 不误拦；R2 明确 FAIL/BLOCK 必须阻断；R3 缺交付/缺复核证据必须拒绝且不假结案；R4 台账正文历史日期不污染回合标题日期判断。

## 二、必核项（逐项独立重跑，**禁止采信 PM 粗评与交付自述**——05 §四 真实性硬规则）

| # | 判据 | 你须自己拿到的证据 |
|---|---|---|
| C1 | **sign close 交付在场校验**：所有 close 路径先 `find_deliverable(...)`；交付缺失拒绝；非免复核单还须真实 `复核报告-<QA号>-*DS-DEV-295*.md` 在场；免复核单只豁免复核要求、不豁免交付 | 构造缺交付 / 缺复核 / 有交付缺复核 / 免复核缺交付反例；确认不进 `done`、给明确原因；命令输出落 `data/dsdev295` 或你自己的 `data/dsdev295` 证据名下，不改生产状态 |
| C2 | **sign_gate 结构化判定**：只读取约定 `## 结论...` / `结论：...` 结论字段/段落；仅结论值明确为 `FAIL` / `BLOCK`（含 `FAIL(...)` / `BLOCK: ...` 类明确形态）阻断；PASS 后说明性 FAIL/BLOCK、引用、字段名、失败分析不误拦；无结论/其他正文不新增阻断 | 构造 R1/R2 样本；独立测 `_conclusion_value` / `has_blocking_verdict`；与 `orchestrator.sign close` 链路联测；记录输入与输出 |
| C3 | **doc_maintenance_check 日期解析**：台账新鲜度取最后一条约定 `## 回合 <...> · YYYY-MM-DD ...` 回合标题行日期；正文历史日期、伪标题、标题无约定日期不误污染；只读不改文件 | 构造正文含历史日期 / 伪标题 / 标题缺日期样本；独立重跑单测；实跑只读 `scripts/doc_maintenance_check.py`；记录命令与输出 |
| C4 | **无行为回退**：three_read / sign / close / r11_exempt / accept / state_map 既有关键路径仍过；#616 PM-1295 误拦场景仍为 PASS 后说明性 FAIL/BLOCK 不阻断；close 既有 K2/K2b；免复核 `test_r11_exempt_channel_083.py`；mtime / `R11.1` 不因本单削弱 | 独立重跑 `orchestrator/v1` 全量 + doc check；确认无跳过；`R11.1` 逐行核对交付+复核+裁定+派单相关行；报告 mtime 须晚于本复核单与原派单 |
| C5 | **范围与零越权**：仅 orchestrator 代码/测试与 doc_maintenance_check 最小修复；不改业务策略、不改库数据、不改纲领正文、不改既有结案记录、不改 `*.bak*`、不改 `data/` 生产/取证既有件（本单取证可新增独立日志）、不改策略线文件、不改 web/tmp/D:/；不 commit/push；不声称已结案 | `git diff --check`；`git diff` / `git status` 范围自证；与 `data/dsdev295/scope-diff-before.patch` 和交付 §4 对照；明确区分本单改动 vs pre-existing；列出未覆盖 |

## 三、本单验收命令（最低基线，你须独立重跑；可加反例）

```bash
cd /home/super/workbuddy/fusion-trade
.venv/bin/python -m pytest -q orchestrator/v1 tests/test_doc_maintenance_check_dsdev295.py
.venv/bin/python -m pytest -q orchestrator/v1/test_sign_gate.py
.venv/bin/python scripts/doc_maintenance_check.py
git diff --check
```

## 四、交付要求

- 产出会话：**测试/质量**
- 唯一产出：`流转/复核报告-DS-QA-268-独立复核-DS-DEV-295-orchestrator代码变更补单-测试质量.md`
- 报告首屏：`产出会话：测试/质量`；复核对象；对应复核单文件名；本报告 mtime
- 报告结论字段（约定格式之一）：`## 结论：**PASS（放行）**` / `## 结论：**FAIL（...）**` / `## 结论：**BLOCK（...）**`；别把说明性 FAIL/BLOCK 放在结论值里
- 报告必须绑定可复跑证据；不得采信 PM/开发自述；不得改代码、不得改数据、不得改交付原文；不得代写或修订 `复核报告-*`（本复核单不适用）
- 功能缺陷与红线触碰分列；每条判定可复现；未实测写「未实测」，不默认通过；产品面不达标不得判粗评通过
