# 粗评｜DS-DEV-314 · 信号台账展示放开两列 + 全景页边界文案更正 · PM 自查，非独立复核 · PM

> **单号**：DS-DEV-314　**索引**：#641　**粗评回合**：PM-1533（2026-12-22）
> **承接角色**：开发（DEV）　**线**：系统线 DS-\*
> **交付件**：`流转/交付-DS-DEV-314-信号台账放开两列与全景页文案-开发.md`（9093B，mtime 2026-12-22 18:30:31）
> **patch**：`流转/patch-DS-DEV-314-信号台账放开两列与全景页文案-开发.patch`（3212B / 48 行，**MD5 `138de33c81ab9e74621054ef9906a94b`**，3 文件 = 3 改）
> **回执**：`orchestrator/v1/state/receipts/DONE_DS-DEV-314.md`（`stage: check` / `role: dev`，已由管道收取）
> **三读一核**：索引 #641 「已派发」✅ / 台账 PM-1508 派单 + PM-1516 提示词补发 + PM-1532 骨架投递核实 ✅ / 交付件 mtime 18:30:31 晚于派单文件 16:00 ✅ / patch 反向 apply 校验 rc=0 ✅
> **基线**：`1244466`（派单 R7 注记 PM-1516）　**R11**：适用，预取 **DS-QA-332**

---

## 一、流程 / 交付面（PM 必填）

| 栏 | 结论 | 证据 |
|---|---|---|
| 是否交付齐全 | **是** | 交付件含 §三-A/B/C 验收、§三-D 三必答、§四 自述、§五 MD5 表、§六 自曝项；三必答机器门 `sign_gate.validate_deliverable(role="DEV")` = **ok=True** |
| 是否跑通（PM 亲自验） | **通过** | 见 §五：`tsc --noEmit` rc=0；`vite build --outDir /tmp/pm314_verify` rc=0；产物哈希 `index-BvC9ndmI.js` 2,349,557B / `index-zyhyE8xQ.css` 18,567B 与交付件所报**逐字节同哈希**（可复现） |
| 红线初筛 | **未见** | 无 `data/` 写入、无后端接口改动、无复权/口径改动、无 `git add .`/`-A`；R11 由 DS-QA-332 细核 |
| 产品定义是否被改动 | **否** | `纲领/02-产品定义.md` 无「信号台账 / confidence / trigger_factor / position_suggestion」专属条款（grep 0 命中）；本单仅执行用户 2026-12-13 拍板（PM-1342），决策留痕在索引 #641 |
| 架构/口径是否被绕过 | **否** | 仅展示层；`api.ts` 只改注释（类型/接口零改动）；未新增接口、未改字段契约 |
| 证据复现 | **可复现** | 见 §三～§五 的 PM 实跑命令与输出 |

---

## 二、产品面（PM 以产品视角必填）

| 栏 | 结论 |
|---|---|
| 功能完整性 | **通过**：信号台账 10 列（日期/代码名称/方向/**置信度**/**触发因子**/依据批次/信号价/现价/5日收益/结果），`confidence`、`trigger_factor` 来自既有 `/api/signals`；`position_suggestion` 仍不展示；`copy.ts:303` 去掉「不展示 IC/门槛/通过率等研究结论」一句、前半句原样保留 |
| 易用性 / 可用性 | **通过**：`confidence` 0–1 → 百分比（`0.87 → 87.0%`），`trigger_factor` 原样字符串；null 统一落 `DSH` 占位，不出现 `NaN`/空白破格；列宽 76/110 与既有列一致，未破坏 340px 纵向滚动 |
| 产品定义对照 | **符合**：用户「展示放开取②」= 只放开两列、操作建议列继续不展示；本次未越过该边界（`position_suggestion` 展示层 0 命中） |
| 业界最佳实现对照 | **【适配】**：最小展示层改动（3 文件 +5 −3），字段直取既有只读接口、无后端新增、无 mock；符合「事实列只读可见、研究结论不越界」的既有产品原则 |

---

## 三、§三-A 正向门槛（PM 实测）

| # | 门槛 | PM 实测 | 结论 |
|---|---|---|---|
| A1 | 新增展示两列、数据来自既有 API、不新增接口 | `BacktestView.tsx:464-465` `dataIndex` = `confidence` / `trigger_factor`；`git diff -- web/src/api.ts` 仅注释 1 行，类型/接口零改动 | ✅ |
| A2 | `position_suggestion` 不展示 | `grep -rn position_suggestion web/src` = **1 命中**，仅 `api.ts:334` 类型声明（后端契约）；展示层 0 | ✅ |
| A3 | `copy.ts:303` 去掉该句、其余文案不变 | 旧：`本页不输出 score/rank/信号方向/买卖指令。不展示 IC/门槛/通过率等研究结论。` → 新：`本页不输出 score/rank/信号方向/买卖指令。`（`git show HEAD:web/src/copy.ts` 对照） | ✅ |
| A4 | `api.ts:325` 注释同步更正 | `grep -n 'DS-DEV-314 起放开' web/src/api.ts` = 325；新注释「DS-DEV-314 起放开展示 confidence/trigger_factor；操作建议列仍禁展示」 | ✅ |

---

## 四、§三-B 反例门槛（PM 独立重做，不引用交付件数字）

| # | 反例输入 | 期望 | PM 实测 | 结论 |
|---|---|---|---|---|
| R1 | `confidence` / `trigger_factor` 为 null/空 | 显示「—」或空，不报错 | `confidence` render = `v != null ? \`${(Number(v)*100).toFixed(1)}%\` : DSH`；`trigger_factor` = `v ?? DSH` → null 均落 `DSH`，`Number(null)` 分支被 `v != null` 拦住，不会走到 `toFixed` | ✅ |
| R2 | 仍尝试读取 `position_suggestion` | 展示层 0 | 同 A2：全 `web/src` 仅 1 处类型声明，无任何渲染/取数 | ✅ |
| R3 | `copy.ts` 改后仍有旧句 | 0 | `grep -rn '不展示 IC' web/src` = **0**；构建产物 grep = **0**；`git diff --stat -- web/src` = 3 文件 / +5 −3，无越界改动 | ✅ |

> **R3 范围说明**：交付件 §六-1 自曝「全仓 6 处引用」在 `虚拟团队/05-台账.md`(1) / `流转/00-任务闭环索引.md`(1) / 派单文件(4)——均为**规则/历史记录引用**，属 PM 领域、执行者不得改写；代码域与产物域 0 命中，成立。

---

## 五、§三-C 回归（PM 亲跑）

| 项 | 命令 | 结果 |
|---|---|---|
| 类型回归 | `cd web && ./node_modules/.bin/tsc --noEmit` | **rc=0** |
| 构建 | `./node_modules/.bin/vite build --outDir /tmp/pm314_verify --emptyOutDir` | **rc=0**（3576 modules，23.07s）；产物 `index-BvC9ndmI.js` 2,349,557B + `index-zyhyE8xQ.css` 18,567B，**与交付件哈希逐字节一致** |
| 产物内容 | `grep -c` on `/tmp/pm314_verify/assets/index-*.js` | 置信度=1 / 触发因子=1 / 不展示 IC=**0** |
| 现网产物 | `ls -la web/dist/assets` | 仍为 `index-D9900GJ6.js`，mtime **2026-12-19 01:45**，本单**未触碰** `web/dist/` ✅ |
| patch 可逆 | `git apply --check --reverse <patch>` | **rc=0** |

---

## 六、待校正项 / 观察项

1. **结案预取回合口径不一（须校正）**：交付件写 `≥PM-1520`；派单 R7 注记写「按实际水位取」；本单受理检查（PM 卡 `pm_accept` reason）已登记为待校正项。**裁定**：以台账实际水位为准，本单结案评审回合取 **≥PM-1534**（粗评回合 PM-1533 之后）；索引 #641 备注本回合同步更正。
2. **R2 字面未满足（不阻断）**：`api.ts` 类型仍声明 `position_suggestion`，属后端 `/api/signals` 契约；派单 §五 明令「禁改后端接口」，故只做展示层不渲染。交付件 §六-2 已自曝，PM 确认成立。
3. **R1 展示格式（观察项，不阻断）**：`confidence` 以百分比呈现（87.0%）。若产品后续希望看原始 0–1 值，属另一轮展示口径微调，不在本单范围。
4. **回执阶段**：回执 `stage: check` 与投递时点卡片一致（PM 已于 18:51 受理通过进入 pm-review）；不构成缺陷。

---

## 七、结论

- **粗评结论：通过（可派 R11 / 可进下一步）** —— §三-A/B/C 全过，改动仅 3 文件 / +5 −3，PM 独立复跑通过且产物可复现。
- **给下一轮指令**：派 **DS-QA-332** 独立复核（R11 适用，前端代码改动），重点核 R1–R3 反例 + 展示层零越界 + 三必答；结案预取 **≥PM-1534**。

> 本件为 **PM 自查，非独立复核**；R11 结论以 DS-QA-332 独立复核报告为准。
