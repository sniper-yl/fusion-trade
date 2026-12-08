# 复核单：DS-QA-244 · 独立复核 DS-DEV-083（v1 骨架免 R11 单闭环通道）

> **委托方**：PM（系统线）　**承接**：测试/质量　**性质**：R11 独立复核（骨架 sign 通道代码改动，05 §四 表第一行必派——验证修复本身）
> **前置**：粗评 PASS（`粗评-DS-DEV-083-v1骨架免R11单闭环通道-PM.md`，PM-1166）
> **复核对象**：`交付-DS-DEV-083-v1骨架免R11单闭环通道-开发.md` + `orchestrator/v1/orchestrator.py`（cmd_sign r11 分支入口，+14/−0）+ `tests/test_r11_exempt_channel_083.py` + 取证 `data/dsdev083/`

## 一、R11 五重点（独立重跑，不采信交付自述与 PM 粗评）

1. **E1 E2E 正向独立证（主判据）**：自建备注含免复核关键词（如「不派 R11」）的样例单（override 三件套或沙箱副本），走**真实 cmd_sign 入口** accept → review → r11：核卡片态=test-review、`state/todo/` 无 R11 卡、无 QA PENDING 文件、history 含 pm_r11_exempt 事件与 exempt_basis；再签 close → done=结案；全程断言零 `复核单-*`/`复核报告-*` 件
2. **E2 E2E 负向独立证**：备注无关键词的样例单走老路——todo 卡生成、转 test、QA PENDING 投出、无 pm_r11_exempt 事件；逐字段与修复前一致
3. **E3 红绿双向独立证**：自取 HEAD 版（修复前）跑 E1 场景必翻红（卡片停 test / close 被拒）；修复版全绿
4. **E4 判定复用核**：豁免判定确系 `three_read.r11_exempt`（同一函数、无新关键词——grep 确认 R11_EXEMPT_KEYWORDS/R11_EXEMPT_ID_PREFIX 零改动）；DS-AR- 单号段路径等价覆盖
5. **E5 零越权独立核**：diff 面 = orchestrator.py r11 分支 + 新测试文件；sign_gate/three_read/advance/既有测试零改动；**已知非本单事项勿混判**：test_three_read_078 的 3 个 FAIL 系实盘台账数据漂移（PM-1158/1159 补记回合），PM 已挂账待用户裁——不计入本单；实盘 tasks/ 零写入（082 卡未动）

## 二、反例（≥3）

| # | 反例 | 期望 |
|---|---|---|
| R1 | 豁免判定绕过 r11_exempt 自造关键词表 | E4 翻红 |
| R2 | 命中路径顺手投了 QA PENDING 或生成了 R11 todo | E1 翻红 |
| R3 | 老路被改（未命中行为变化） | E2 翻红 |
| R4 | 把 078 的 3 个台账漂移 FAIL 算进本单 | 判读错误，报告须区分 |

## 三、交付要求

`复核报告-DS-QA-244-独立复核-DS-DEV-083-v1骨架免R11单闭环通道-测试质量.md` 落 `虚拟团队/流转/`；台账回合新格式「回合 QA-2xx · DS-QA-244 DS-DEV-083 …」；mtime 晚于本复核单；取证 `data/qa244/`（不入 git）。完成后由你的会话自落 `orchestrator/v1/sessions/qa/DONE_DS-DEV-083.md`（front-matter `task_id: DS-DEV-083 / stage: test / role: qa`）并交接回 PM。仓库内跑测已允许（080 结案入库）；实盘状态目录零触碰（样例一律 override/沙箱）。

*PM · 2026-12-08 · PM-1166 · 复核单 DS-QA-244（DS-DEV-083 R11 派单）*
