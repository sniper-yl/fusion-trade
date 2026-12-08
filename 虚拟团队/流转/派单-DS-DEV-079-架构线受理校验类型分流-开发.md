# 派单：DS-DEV-079 · 架构线交付件受理/校验类型分流（DS-AR-071 裁定 Path A 落地，P1）

> **单号**：DS-DEV-079（PM 取号）　**索引**：#595　**台账回合**：PM-1132（立单）
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：P1 代码执行层落地（DS-AR-071 裁定 §二 Path A 的受理/校验层部分）
> **验收基准（唯一）**：本派单 §三 + DS-AR-071 裁定 §三（J1/J2/J4/J5）

---

## §零 前置状态核实确认

- [x] 白名单检查：DS-DEV-079 非白名单（pre_dispatch 三源=新单立单）
- [x] 索引实行已读：#592 DS-AR-071（执行中，裁定件已落盘）；#593 DS-DEV-077（执行中）；#594 DS-DEV-078（已派发）
- [x] 台账最新回合已读：PM-1131（DS-DEV-077 执行中推进）
- [x] 偏差实证（PM 2026-12-08 只读实测）：DS-AR-071 裁定件《裁定-DS-AR-071-架构线交付件命名口径裁定-架构.md》已落盘，但 `orchestrator/v1/orchestrator.py` cmd_sign 受理子步的交付件 glob 只认 `交付-*.md`，`orchestrator/v1/sign_gate.py` validate_deliverable（首行 `# 交付` + 三必答）——架构裁定件不满足也不应满足三必答（裁定 §一.3：架构不写库、不做交易，无「未成交」语义），导致 accept 必然失败
- [x] 三源一致性确认：一致（新单）

> **派单人确认**：偏差实证确凿（受理/校验层只认 交付- 前缀，裁定件过不了 accept），DS-AR-071 裁定 §六 授权 PM 另开 dev 单承接 Path A，同意派单。**PM · 2026-12-08**

---

## §一 任务目标

落地 DS-AR-071 裁定 §二 **Path A** 的代码执行层（**仅 AR 段**，DE/DEV/QA/SL-* 识别与校验逻辑不变）：

1. `orchestrator/v1/orchestrator.py` cmd_sign 受理子步的交付件 glob：对 AR 段任务（单号段 AR），按前缀白名单 `{裁定-, 架构判定-, 交付-}` 识别交付件；
2. `orchestrator/v1/sign_gate.py` `validate_deliverable`：类型分流——首行 `# 裁定` 或 `# 架构判定` 视为 AR ruling，**仅要求首行标记，不校验三必答**；首行 `# 交付` 仍校验三必答；
3. 对应单测。

> **范围注记**：`three_read.py` 读取层（read_artifacts 三前缀 + reason 文案）已由 DS-DEV-077 ③ 覆盖并上线，本单**不重复改**；若实测发现读取层仍有缺口，报 PM 另断，不得顺手改。

## §二 前单教训 → 本单硬化

- **DS-AR-071 裁定 §五 R5**：glob 改 `*.md` 全匹配 → 打回（会把 `派单-`/`粗评-` 误当交付件），**必须按 AR 段前缀白名单**。
- **DS-DEV-077 ③ 教训**：只改读取层不够——受理/校验层同源缺陷须一并落地，否则裁定件仍过不了 accept（读③ 过、受理不过）。

## §三 验收门槛

### §三-A 正向（贴实测输出，不接受口头声明）
- [ ] **J1**：`python3 orchestrator/v1/three_read.py DS-AR-070 586` 输出 reasons 中**不出现**「无 交付-DS-AR-070*.md」（命名类 reason 归零；其余两类 reason 允许保留，属本单范围外）
- [ ] **J2**：DS-AR-071 交付件被识别（read_artifacts deliverables 非空，含 `裁定-DS-AR-071-*`）——保持 DS-DEV-077 ③ 效果不回归
- [ ] **J4**：DS-AR-071 任务卡进入 pm-review 后，orchestrator 对其执行 accept 子步返回通过（首行 `# 裁定` 被识别，不强求三必答）；开发以单测覆盖类型分流逻辑（裁定样例文本过分流、DE/DEV 样例仍走三必答）
- [ ] **J5**：`git diff --stat` 中 `虚拟团队/流转/` 下**无 rename/delete**（本单不改名、不删历史件）
- [ ] DS-DEV-077 / DS-DEV-078 相关单测不回归（orchestrator / sign_gate 改动波及面）

### §三-B 反例门槛
| # | 反例输入 | 期望行为 |
|---|---|---|
| R1 | 受理 glob 改为 `*.md` 全匹配 | FAIL（须按 AR 段前缀白名单，防 派单-/粗评- 误当交付件） |
| R2 | AR ruling 首行 `# 裁定` 被送去三必答校验 | FAIL（类型分流必须免除三必答） |
| R3 | DE/DEV 交付件走 AR 分流（免三必答） | FAIL（仅 AR 段分流，其他线逻辑不变） |
| R4 | 改 three_read.py / state_map.py / justified_exceptions.json 凑通过 | FAIL（本条白名单外） |
| R5 | 顺手重命名历史 `裁定-`/`架构判定-` 件为 `交付-` | FAIL（Path B 已驳回，append-only 纪律） |

## §四 结论分档

PASS（§三-A 全达标）/ FAIL。

## §五 执行约束

- ❌ 只改 `orchestrator/v1/orchestrator.py`（受理 glob）+ `orchestrator/v1/sign_gate.py`（类型分流）+ 对应单测
- ❌ 禁改 `虚拟团队/05-台账.md`、`虚拟团队/流转/00-任务闭环索引.md`、`orchestrator/v1/config/justified_exceptions.json`、`orchestrator/v1/state_map.py`、`orchestrator/v1/three_read.py`
- ❌ 不重命名/删除任何历史文件；不改 DE/DEV/QA/SL-* 线识别与校验逻辑
- ❌ 不 git commit/push；git 只按显式文件名 add，禁 add . / add -A

## §六 交付物与取证

- `交付-DS-DEV-079-架构线受理校验类型分流-开发.md`（首行「# 交付：DS-DEV-079」，改法 + 三必答 + §三-A 验收实测输出）
- 取证 `data/dsdev079/`：accept 子步实测、类型分流单测日志、`git diff --stat`

## §七 零越权边界

- 白名单：`orchestrator/v1/orchestrator.py`、`orchestrator/v1/sign_gate.py`、`orchestrator/v1/tests/`（新增单测）
- 禁碰：`虚拟团队/05-台账.md`、`虚拟团队/流转/00-任务闭环索引.md`、`orchestrator/v1/config/justified_exceptions.json`、`orchestrator/v1/state_map.py`、`orchestrator/v1/three_read.py`
- 运行产物：`orchestrator/v1/state/` 与 `tasks/*.json` 的 `last_check` **不作为交付内容提交**

## §八 后续流程

交付 → PM 受理+粗评 → **R11 必派**（预取 DS-QA-241）→ 结案（预取 PM-1133）→ git。

> **边界**：本单只落地受理/校验层类型分流；DS-AR-071 的受理+粗评+R11（DS-QA-238）由 PM 在本单上线后推进，不在本单范围。

## §九 依据

- DS-AR-071 裁定 §二（Path A 影响面）、§三（J1~J5）、§五（R5）、§六（执行由 PM 另开 dev 单承接，与本单分离）
- PM-1131（DS-DEV-077 执行中推进，机械链已投 PENDING）

## §十 Git 结案提交锁定

### ① 归属线：☑ 协调线（结案人=PM）
### ② 预取编号：结案 **PM-1133**（PM 取号，顺延）
### ③ 结案判据
- [ ] §三-A 全 ☑
- [ ] §三-B R1~R5 全过
- [ ] R11 复核 PASS 以上，且为**独立实测**（不复述交付声明）
- **结案判定**：☐ 全部通过 → 结案放行提交
### ④ 交付物文件边界
| # | 文件/路径 | 性质 |
|---|---|---|
| 1 | orchestrator/v1/orchestrator.py | 修改 |
| 2 | orchestrator/v1/sign_gate.py | 修改 |
| 3 | orchestrator/v1/tests/（新增单测） | 新增 |
| 4 | 虚拟团队/流转/交付-DS-DEV-079-*.md | 新增 |
| — | orchestrator/v1/state/、tasks/*.json（last_check） | **不入提交** |

---

*PM 派单 · 2026-12-08 · DS-DEV-079 · #595（架构线受理/校验类型分流，DS-AR-071 裁定 Path A）*
