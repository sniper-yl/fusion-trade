# 复核单：DS-QA-150 · DS-DE-230 独立复核（测试质量）

> **单号**：DS-QA-150
> **复核对象**：DS-DE-230（分钟线只读核查 + 守门人裁定材料，P-12；原 DS-INFRA-009，PM-779 编号更正）
> **对应交付**：`交付-DS-DE-230-分钟线只读核查-数据工程.md`（DE-231，20:3x）
> **对应粗评**：`粗评-DS-DE-230-分钟线只读核查-PM.md`（PM-782，PASS）
> **派发角色**：PM（系统线 · 兼产品）　**承接角色**：测试/质量
> **派发时间**：2026-11-30 20:5x
> **台账回合**：QA-150（测试/质量自行追加）
> **性质**：独立复核（**用户当场指令**；交付件 §八 原声明 R11 不适用，按冲突优先级第 1 层用户指令照派）

---

## 一、必读清单（按序）

1. `派单-DS-DE-230-分钟线只读核查与守门人裁定-数据工程.md`（PM-778 派，编号更正 PM-779）
2. `交付-DS-DE-230-分钟线只读核查-数据工程.md`（DE-231 交付）
3. `粗评-DS-DE-230-分钟线只读核查-PM.md`（PM-782 粗评）
4. `data/dsde155/minute_status_check.json`（11-28 生成，已就绪）
5. `config/dsde155/dsde155_update.yaml`（只读查 mtime + policy 配置）
6. 纲领/04-红线与约束.md（R1 禁造数、R11 独立复核）
7. 纲领/05-公共条款.md §四（R11 三机械、结案前三问）
8. **AGENTS.md 硬规矩**：MIN 库 87GB 禁全表扫/`count(*)`，只准只读 URI 按日期范围查；查分钟线一律走 `minute_status_check.json` 或 dsde155 脚本

---

## 二、复核范围（逐项给通过/不通过）

### A 段：只读核查结论（核心）

| # | 复核项 | 判据 |
|---|--------|------|
| R-A-1 | 本地文件最新日 | `minute_status_check.json` → `local.sampled_per_file[].max_date` → **6/6 全部=2026-11-27**（sh/sz/bj × 1m/5m），与 `stock_daily` 最新日齐平 |
| R-A-2 | min_bar 行数 | JSON `realtime_db.min_bar_rows` = **0**（设计口径 detect_only，非同步故障） |
| R-A-3 | policy 配置 | `config/dsde155/dsde155_update.yaml` → `policy:"detect_only"`（L43）+ `incremental_import:false`（L61） |
| R-A-4 | 一句话结论成立 | 「本地文件到 11-27、min_bar 库 0 行（设计口径）、差 14 个交易日未入库、属策略问题非同步故障」 |
| R-A-5 | 页面不依赖分钟线 | 四个页签（市场/盯盘/回测/数据）均不依赖 min_bar（K 线走 stock_daily 日线），不阻塞上线 |

### B 段：反例门槛（零写零改）

| # | 复核项 | 判据 |
|---|--------|------|
| R-B-1 | yaml 未改 | `stat config/dsde155/dsde155_update.yaml` mtime 未变（现 2026-11-27 11:25:47） |
| R-B-2 | min_bar 未写 | JSON `min_bar_rows=0`；**禁直连 MIN 库跑 `COUNT(*)`**（用 JSON 权威值） |
| R-B-3 | PROD 零写 | `md5sum data/fusiontrader.db` = `7cc9f484ce157382bf1b76b2e966a1d2`（与交付/粗评一致） |
| R-B-4 | 未插数据 | 未因「资产表红格」手写 SQL 插 min_bar（R1 红线） |
| R-B-5 | 未碰 sina | `systemctl status fusiontrader-live-sampler-sina.timer` 状态不变 |
| R-B-6 | MIN 库未全表扫 | 核查过程未对 MIN 库（87GB）跑全表扫/`count(*)`/`integrity_check`（合规） |

### C 段：守门人裁定材料完备性

| # | 复核项 | 判据 |
|---|--------|------|
| R-C-1 | 裁定材料齐 | 交付件 §三 含：当前配置 + 设计理由 + 页面依赖 + 真实影响 + 本地文件状态 + 差 N 天 |
| R-C-2 | 裁定权归属 | 材料明确「裁定权在守门人」，PM 不代裁；开/不开两条路径后果写清 |
| R-C-3 | 不阻塞上线定性 | 材料明确「四页签不依赖分钟线，不阻塞上线」，守门人可据此裁定不影响 gate 时间线 |

### D 段：边界守卫

| # | 复核项 | 判据 |
|---|--------|------|
| R-D-1 | PROD md5 | `data/fusiontrader.db` = `7cc9f484…` 前后一致 |
| R-D-2 | 不碰 UI 原型 | `sha256sum ui-prototype/fusiontrader-prototype.html` = `b1988677…` 不变 |
| R-D-3 | 不判 gate/OOS/admission | 本单未触 gate/OOS/admission（定性描述不等于代裁） |

---

## 三、R11 三机械（必须全过）

| # | 机械项 | 方法 |
|---|--------|------|
| 1 | 报告 mtime > 复核单 mtime > 派单 mtime | `ls -l --time-style=full-iso` 比对 |
| 2 | 首屏有「产出会话：测试/质量」且非 PM | `head -6` 报告 |
| 3 | 报告指向可复跑证据 | 抽 2 项按命令重跑（JSON 读取 + yaml grep + md5） |

---

## 四、交付物

- 复核报告：`复核报告-DS-QA-150-DS-DE-230独立复核-测试质量.md`（落 `虚拟团队/流转/`）
- 台账回合：QA-150（测试/质量自行追加）

---

## 五、禁止事项

- ❌ **不得由 PM/开发/数据工程/架构/守门人创建或修改 `复核报告-*.md`**（R11 硬条）
- ❌ 不得代写草稿让测试签名
- ❌ **不得直连 MIN 库（87GB）跑全表扫/`count(*)`/`integrity_check`**（AGENTS.md 硬规矩；查分钟线走 `minute_status_check.json` 或 dsde155 脚本，只读 URI 按日期范围）
- ❌ 不得碰 PROD 库、UI 原型、live-sampler-sina、分钟线 yaml
- ❌ 不得代守门人裁「开/不开 incremental_import」（裁定权在守门人）
- ❌ 不得用「流程走完即 PASS」代替实测

---

## 六、结案前三问（任一为否则不结案）

| # | 校验 | 方法 |
|---|------|------|
| 1 | 报告 mtime 晚于派单/复核单 | `ls -l --time-style=full-iso` 比对 |
| 2 | 首屏有「产出会话：测试/质量」且非 PM | `head -6` |
| 3 | 报告指向可复跑证据 | 抽 1~2 项按命令重跑 |

---

## 七、补救

一旦发现代写，立即按 R11 降级 + 台账记账，不得因"内容是对的"保留结案；重做须由测试/质量会话独立重跑并另写报告。

---

> 📌 提示词见会话正文

*PM · 2026-11-30 · PM-782 · DS-DE-230 派 R11 DS-QA-150（独立复核，用户指令）*