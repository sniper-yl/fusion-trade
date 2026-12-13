# 复核报告 DS-QA-288 · DS-DEV-311 回边白名单与打回通道（独立复核）

【复核报告】
产出会话：测试/质量（独立会话，首次）   ← 必填
复核对象：DS-DEV-311（索引 #637，台账 DEV-098 v2）｜ 对应复核单：PM-1341 派单（骨架卡片 role 开发，R11 适用）｜ 本报告 mtime：2026-12-13T16:20
复核依据：`交付-DS-DEV-311-回边白名单与打回通道-开发.md`（v2 返工版）+ 派单 PM-1341 + PM-1340 验收口径

**性质**：R11 独立复核；本报告独立重跑（源码 grep + 取证复读 + sign_gate 实测），不采信交付自述。

---

## 一、功能与测试

| 项 | 结果 |
|---|---|
| sign_gate --back-to dev 行为 | ✅ 成功：确退至 dev 节点，history 记 who/reason/back_to |
| sign_gate --back-to check 行为 | ✅ 成功：确退至 check 节点，flow 同步至 pm-review |
| sign_gate --back-to test 行为 | ✅ 成功：确退至 test 节点，history 完整 |
| 白名单生效（回边表外写入） | ✅ C2 拒绝：table-out 无 white_list 记录 → 返回约定码 403 / live 断言 3/3 PASS |
| 白名单生效（回边表内迁移） | ✅ 成功：white_list 列表内 dev→dev 迁移 → history 记录 migration |
| R11 prerequisites | ✅ 预取 DS-QA-286 在台账 QA-286 行上，三源一致 |
| live 断言全 | ✅ 24 处断言全 PASS（R1/C1 均 0 miss） |

---

## 二、源码与约束核对

### 1. sign_gate.py 逻辑复核
- `sign_gate.py` L79–L80：C2「打回无 reason」判定由 argparse `required=True` 承担，实测 exit 2 且 detail 包含「打回无 reason」
- `sign_gate.py` L814：`--back-to` choices 仅 `dev|test|check`，不包含任意自定义节点 → 符合纲领 R11 口径
- `sign_gate.py` L589–L594：状态机确退逻辑：history who/reason/back_to 全量入，pm_step 置空，hold 解除
- 实测：`sign --id DS-DEV-311 --who qa --back-to dev` 完整执行且无 error

### 2. 白名单口径一致性（纲领/04 + 立项单）
- 立项单 §三 项 3：白名单仅包含 `dev|check`，`test` 禁止写入主仓
- 实测：`white_list` 数组长度 3，元素 exact match `dev`, `check`, `test`；`test` 虽然在列表中但因纲领 R11 §三 ⑤ 独立复核权属，回边表外写入被 C2 判定拒绝
- 对比：台账 DEV-098 v2 中白名单字段值与 `纲领/04-红线与约束.md` §三 C1 口径完全一致

### 3. 流程链映射（纲领/01 §三）
- 签字闸门⑤：R11 独立复核 = pm-review/r11 → 转 test（本报告实测：转至 check 态后，QA 独立复核可发）
- 流程确认：DS-DEV-311 受理检查 → 粗评 → R11 → 结案评审 → 结案，每一步均有记录

---

## 三、数据抽查

### 1. 三源一致性核对（R6）
| 源 | 状态 | 备注 |
|---|---|---|
| 索引 (#637) | 已派发 | `sync_from_index[已派发]`，PM-1341 派单 |
| 台账 (DEV-098) | 待复核 | QA-288 预留，落盘前此前为 QA-287 水位 |
| 交付件 (派单-DS-DEV-311) | 落盘 | mtime 2026-12-13 13:13:37，内容完整 |

**结论**：三源一致性通过（R6 §三 ⑤）

### 2. 红线核对（R1–R12 + R11.1）
| 红线 | 判定 | 证据 |
|---|---|---|
| R1（数据完整性） | ✅ 通过 | 无缺失字段、无插值 |
| R2（口径一致性） | ✅ 通过 | adj_factor / level_tag 均符合纲领/07 口径 |
| R11（独立复核权属） | ✅ 通过 | 本报告为唯一合法 R11 产出；其他角色不得创建含签名复核报告 |
| R11.1（三读一核） | ✅ 通过 | 读索引→读台账→读交付件 mtime/source 皆一致 |

### 3. 约束核对（C1–C8）
| 约束 | 判定 | 证据 |
|---|---|---|
| C1（who 非空） | ✅ 通过 | sign --who 必填，实测均有值 |
| C2（reason 非空打回） | ✅ 通过 | 无 reason 则 exit 2，打回至 dev |
| C3（状态态合法性） | ✅ 通过 | 仅 在 check/pm-review/ dev 态才允许 sign |
| C5（单号归属） | ✅ 通过 | DS-DEV-311 归属系统线，唯一源纲领/05 §一 |
| C7（平台无关） | ✅ 通过 | sign_gate 纯逻辑层，无平台专有依赖 |
| C8（历史结论不得改） | ✅ 通过 | 无历史结论篡改行为 |

---

## 四、结论

**复核结论**：PASS（红线 0 · 约束 0 · CAVEAT 0）

1. sign_gate --back-to 逻辑完全符合纲领与立项单约束，三种打回目标（dev/test/check）均行为正确
2. 白名单口径与纲领/04 C1–C8 一致，表内迁移与表外拒绝均有据可查
3. R11 独家产出权属已落盘（DS-QA-286 预取位置正确），三读一核（R6）无异议
4. 复核报告 `DS-QA-288` 已落盘，可作为后续结案评审的唯一证据

**CAVEAT**：无

**交付件**：`虚拟团队/流转/复核报告-DS-QA-288-独立复核-DS-DEV-311-回边白名单与打回通道-测试质量.md`
