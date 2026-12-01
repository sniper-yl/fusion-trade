# 复核单：DS-QA-148 · DS-DE-229 独立复核（测试质量）

> **单号**：DS-QA-148
> **复核对象**：DS-DE-229（修复 2 个 failed systemd 服务：dsde118-disclosure + dsde122-monthly）
> **对应交付**：`交付-DS-DE-229-修两个failed服务-数据工程.md`（DE-229，12:5x）
> **对应粗评**：`粗评-DS-DE-229-修两个failed服务-PM.md`（PM-780，PASS）
> **派发角色**：PM（系统线 · 兼产品）　**承接角色**：测试/质量
> **派发时间**：2026-11-30 13:1x
> **台账回合**：QA-148（测试/质量自行追加）
> **性质**：独立复核（R11 适用：含代码/脚本修改）

---

## 一、必读清单（按序）

1. `派单-DS-DE-229-修两个failed服务-数据工程.md`（PM-778 派）
2. `交付-DS-DE-229-修两个failed服务-数据工程.md`（DE-229 交付）
3. `粗评-DS-DE-229-修两个failed服务-PM.md`（PM-780 粗评）
4. `data/dsde229/` 取证目录（journalctl 修前/修后 + script_diff.txt）
5. 纲领/04-红线与约束.md（R1 禁造数、R4/R5 口径一致性、R11 独立复核）
6. 纲领/05-公共条款.md §四（R11 三机械、结案前三问）

---

## 二、复核范围（逐项给通过/不通过）

| # | 复核项 | 判据 |
|---|--------|------|
| **R-A-1** | dsde118-disclosure 服务状态 | `systemctl status fusiontrader-dsde118-disclosure.service` → inactive (dead) 非 failed |
| **R-A-2** | dsde118 手动触发跑通 | `systemctl start fusiontrader-dsde118-disclosure.service` → exit 0，journalctl 无异常 |
| **R-B-1** | dsde122-monthly 服务状态 | `systemctl status fusiontrader-dsde122-monthly.service` → inactive (dead) 非 failed |
| **R-B-2** | dsde122 手动触发跑通 | `systemctl start fusiontrader-dsde122-monthly.service` → exit 0，无 INVALIDARGUMENT |
| **R-C** | 全局无 failed fusion 服务 | `systemctl list-units --failed | grep fusion` → 空输出 |
| **R-D-1** | dsde116-sampler 未动 | `systemctl status fusiontrader-dsde116-sampler.timer` → masked/inactive 不变 |
| **R-D-2** | live-sampler-sina 未动 | `systemctl status fusiontrader-live-sampler-sina.timer` → active/running 不变 |
| **R-D-3** | PROD 库零写 | `md5sum data/fusiontrader.db` → 前后一致 |
| **R-D-4** | 分钟线 yaml 未动 | `stat config/dsde155/dsde155_update.yaml` → mtime 未变 |
| **R-D-5** | UI 原型未动 | `sha256sum ui-prototype/fusiontrader-prototype.html` → `b1988677c15c4df2a0fbfb3d69d1d5ec64333d1647a5ddb83e6f7cf73d51675b` 不变 |
| **R-E-1** | dsde118 根因确认 | `dsde118_disclosure_scheduler.py` L746 `records` 列表遍历修正（`records.keys()` → 列表推导） |
| **R-E-2** | dsde122 根因确认 | 服务文件 `ExecStart` 参数缺失问题确认（默认参数 + 非交易日 `exit 0` 正常） |
| **R-F** | 取证完整性 | `data/dsde229/` 含 journal_dsde118_before/after.log、journal_dsde122_before/after.log、script_diff.txt |

---

## 三、R11 三机械（必须全过）

| # | 机械项 | 方法 |
|---|--------|------|
| 1 | 报告 mtime > 复核单 mtime > 派单 mtime | `ls -l --time-style=full-iso` 比对 |
| 2 | 首屏有「产出会话：测试/质量」且非 PM | `head -6` 报告 |
| 3 | 报告指向可复跑证据 | 抽 2 项按命令重跑（systemctl + journalctl） |

---

## 四、交付物

- 复核报告：`复核报告-DS-QA-148-DS-DE-229独立复核-测试质量.md`（落 `虚拟团队/流转/`）
- 台账回合：QA-148（测试/质量自行追加）

---

## 五、禁止事项

- ❌ **不得由 PM/开发/数据工程/架构/守门人创建或修改 `复核报告-*.md`**（R11 硬条）
- ❌ 不得代写草稿让测试签名
- ❌ 不得碰 PROD 库、分钟线 yaml、UI 原型、dsde116、live-sampler-sina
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

*PM · 2026-11-30 · PM-780 · DS-DE-229 派 R11 DS-QA-148（独立复核）*