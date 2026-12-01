# 复核单：DS-QA-151 · DS-DE-231 独立复核（测试质量）

> **单号**：DS-QA-151
> **复核对象**：DS-DE-231（selection/signals 停更修复：postclose pipeline 挂调度）
> **对应交付**：`交付-DS-DE-231-selection-signals停更修复-数据工程.md`（DE-232，14:1x）
> **对应粗评**：`粗评-DS-DE-231-selection-signals停更修复-PM.md`（PM-787，PASS_WITH_CAVEAT）
> **派发角色**：PM（系统线 · 兼产品）　**承接角色**：测试/质量
> **派发时间**：2026-11-30 14:3x
> **台账回合**：QA-151（测试/质量自行追加）
> **性质**：独立复核（含调度变更 + 写库 → R11 适用）

---

## 一、必读清单（按序）

1. `派单-DS-DE-231-selection-signals停更修复-数据工程.md`（PM-786 派）
2. `交付-DS-DE-231-selection-signals停更修复-数据工程.md`（DE-232 交付）
3. `粗评-DS-DE-231-selection-signals停更修复-PM.md`（PM-787 粗评）
4. `scripts/dsde231_postclose_refresh.py`（编排脚本，代码审查）
5. `data/dsde231/` 取证目录（pipeline_*.json + skip_*.json + orchestrate_v2.log + systemd_units/）
6. 纲领/04-红线与约束.md（R1 禁造数、R11 独立复核）
7. 纲领/05-公共条款.md §四（R11 三机械、结案前三问）

---

## 二、复核范围（逐项给通过/不通过）

### A 段：PROD 写库产出（R-2）

| # | 复核项 | 判据 |
|---|--------|------|
| R-A-1 | selection_results 真实产出 | `SELECT COUNT(*) FROM selection_results WHERE date(ts)='2026-11-30' AND source='post_close'` → ≥30 行；`rank` 序列 1~30 |
| R-A-2 | signals 真实产出 | `SELECT COUNT(*) FROM signals WHERE date(ts)='2026-11-30' AND source='post_close'` → ≥30 行 |
| R-A-3 | 非造数验证 | 抽 3 行查 score / confidence，与 pipeline 计算口径一致（source=post_close 非 simulated）；**R1 红线**：不得出现填充/插值/造数 |
| R-A-4 | rank 连续性 | 30 行 rank 从 1 到 30 连续无跳号 |

### B 段：编排脚本代码审查（R-1 + R1 红线）

| # | 复核项 | 判据 |
|---|--------|------|
| R-B-1 | 交易日 gate | `scripts/dsde231_postclose_refresh.py` L43-54：查 `trade_calendar.is_open` 判定交易日，**禁 weekday()**（参照 DS-DE-228 防线） |
| R-B-2 | R1 禁造数 | L101-109：universe codes 为空时写 `empty_universe_*.json` + return 0，**不造数** |
| R-B-3 | adj_factor 预过滤 | L68-74：只取全历史 adj_factor 从未有 NULL 的票（R1 红线保护，pipeline load_hfq 拒绝 NULL） |
| R-B-4 | pipeline 调用 | L112-119：`python -m src.selection.pipeline --codes <codes> --top-n 30`，cwd=仓库根 |
| R-B-5 | 取证写入 | 每次 pipeline 调用写 `pipeline_<timestamp>.json`（stdout/stderr/rc/elapsed） |

### C 段：反例门槛（§三-B R1-R3）

| # | 复核项 | 判据 |
|---|--------|------|
| R-C-1 | R1 非交易日跳过 | gate 单测（11-29/11-28 周六）→ `skip_non_trading_day` exit 0 + skip_*.json 落盘；查 `data/dsde231/skip_*.json` |
| R-C-2 | R2 禁造数 | universe codes 为空时如实 0 行 + JSON + exit 0（代码审查 + 如有测试取证确认） |
| R-C-3 | R3 幂等 | 交付件 §一 R3 已登记「重复触发同日会产生新行（ts 不同）」不阻断；幂等由调度保证（每日 20:30 一次）。复核确认此登记是否充分 |

### D 段：边界守卫

| # | 复核项 | 判据 |
|---|--------|------|
| R-D-1 | 原型 sha256 不变 | `sha256sum ui-prototype/fusiontrader-prototype.html` = `b1988677c15c4df2a0fbfb3d69d1d5ec64333d1647a5ddb83e6f7cf73d51675b` |
| R-D-2 | 未碰 indicators/ | `git status` 不含 indicators/ 改动 |
| R-D-3 | 未碰 S14 模拟链路 | `src/s14/` 零 diff |
| R-D-4 | 未判 gate/OOS/admission | 交付件边界声明确认 |
| R-D-5 | PROD md5 变化合规 | `data/fusiontrader.db` md5 可变（本单是真实业务写入 selection_results/signals），但变化须与 post_close 写入对应，非意外改动 |

### E 段：⚠️ A1 systemd timer（PM 粗评已标注缺口）

| # | 复核项 | 判据 |
|---|--------|------|
| R-E-1 | timer 安装现状 | `systemctl list-timers \| grep postclose` → **当前未安装**（单元文件就绪待 sudo）；复核确认此缺口是否已如实登记 |
| R-E-2 | 单元文件就绪 | `data/dsde231/systemd_units/fusiontrader-postclose.{service,timer}` 存在 |
| R-E-3 | 安装指引正确 | 交付件 §三 sudo cp + daemon-reload + enable --now 指令完整 |

---

## 三、R11 三机械（必须全过）

| # | 机械项 | 方法 |
|---|--------|------|
| 1 | 报告 mtime > 复核单 mtime > 粗评 mtime > 交付 mtime > 派单 mtime | `ls -l --time-style=full-iso` 比对 |
| 2 | 首屏有「产出会话：测试/质量」且非 PM | `head -6` 报告 |
| 3 | 报告指向可复跑证据 | 抽 2 项按命令重跑（PROD 查询 + 代码 Read + ls 取证） |

---

## 四、交付物

- 复核报告：`复核报告-DS-QA-151-DS-DE-231独立复核-测试质量.md`（落 `虚拟团队/流转/`）
- 台账回合：QA-151（测试/质量自行追加）

---

## 五、禁止事项

- ❌ **不得由 PM/开发/数据工程/架构/守门人创建或修改 `复核报告-*.md`**（R11 硬条）
- ❌ 不得代写草稿让测试签名
- ❌ 不得碰前端/原型/indicators/S14 模拟链路/gate/OOS/admission
- ❌ 不得改 PROD 库（只读复核）
- ❌ 不得用「流程走完即 PASS」代替实测
- ❌ 不得以「exit 0 / 行数增加」作为 R1 禁造数的正向证据——须实测 rank 连续性 + score 与 ICIR 口径一致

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

*PM · 2026-11-30 · PM-787 · DS-DE-231 派 R11 DS-QA-151（独立复核）*