# 复核单：DS-QA-239 · 独立复核 DS-DEV-077（三读一核四项修正）

> **委托方**：PM（系统线）　**承接**：测试/质量　**性质**：R11 独立复核（代码改动，05 §四 必派）
> **前置**：PM 粗评 PASS_WITH_CAVEAT（`粗评-DS-DEV-077-三读一核四项修正-PM.md`，PM-1135）
> **复核对象**：`交付-DS-DEV-077-三读一核四项修正-开发.md` + 代码改动（`orchestrator/v1/three_read.py`、`orchestrator/v1/orchestrator.py`）+ 单测（`orchestrator/v1/tests/test_three_read_077.py`、`tests/fixtures/dsdev077/`）+ 取证 `data/dsdev077/`

## 一、R11 五重点（独立重跑，不采信交付自述）

1. **E1 免 R11 豁免降二读独立核**：`R11_EXEMPT_KEYWORDS`/`R11_EXEMPT_ID_PREFIX` 常量与单测断言集合逐项一致；五免单（DS-DE-278/DS-DEV-059/060/DS-DE-267/269）实测 ok=true 且降二读 warning；未命中夹具（DS-DEV-903）仍 hold（未放松）
2. **E2 末判回合取最高结论级独立复算**：read_ledger 对 DS-AR-070 取样 evidence=5（PM-1101 结案主语=070 本单）、DS-DE-270/271 取样 evidence=4（QA-202/QA-203）；同 level 取最晚、后续单顺带提及不污染（自造夹具验证）
3. **E3 交付件三前缀读取独立核**：read_artifacts glob 交付-/裁定-/架构判定- 三前缀；DS-AR-071 裁定件被识别（deliverables 非空含 裁定-DS-AR-071-*）；既有前缀不新增/不废弃
4. **E4 HOLD 必须可见独立实测**：`report_holds([])==0`、非空==3 且汇总行含全部单号；`cmd_advance` 返回 `report_holds(holds)`（防回退 return 0）；全量 advance 末尾「HOLD N 张」汇总行 + exit 非 0
5. **E5 零越权独立核**：`git diff` 仅 three_read.py + orchestrator.py + tests；`justified_exceptions.json` 仍空数组、`state_map.py`/台账/索引无开发写入（开发署名=0、开发新增回合=0）

## 二、重点抽验（PM 转交）

- **HOLD 口径偏差核处**：§三-A「HOLD=2」与实盘「HOLD=4」偏差成因（PM-1127 索引回退 + 256 PM 自办 + AR-071 并发）——QA 独立确认偏差非代码凑数所致（270/271 的 index_regress、256 的倒挂均规则性保留）
- **骨架行为登记**：state/hold/*.md 对齐成功后不自动清除（board 陈旧标记）——本单范围外，QA 仅确认不影响判定
- **边界自证**：交付件 §六 git diff --stat 两文件 + 新增单测/夹具；禁碰件零改动

## 三、反例（≥3）

| # | 反例 | 期望 |
|---|---|---|
| R1 | 关键词常量与单测断言集合不一致 | FAIL |
| R2 | 为凑 HOLD=0 放宽规则（未命中夹具放行） | FAIL |
| R3 | 改 state_map.py / justified_exceptions.json / 台账 / 索引凑通过 | FAIL |
| R4 | 只改文档不改代码 | FAIL |
| R5 | 三前缀读取波及 DE/DEV 线既有行为（前缀误读/误判） | FAIL（读取层只增兼容，既有单行为不变） |

## 四、交付要求

`复核报告-DS-QA-239-独立复核-DS-DEV-077-三读一核四项修正-测试质量.md` 落 `虚拟团队/流转/`；首屏「产出会话：测试/质量」+ 复核对象 + 本复核单；mtime 晚于本复核单；取证 `data/qa239/`（不入 git）非零。

*PM · 2026-12-08 · PM-1135 · 复核单 DS-QA-239（DS-DEV-077 R11 派单）*
