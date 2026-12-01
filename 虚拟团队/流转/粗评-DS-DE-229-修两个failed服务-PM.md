# 粗评 DS-DE-229 · 修复 2 个 failed systemd 服务（PM 自查，非独立复核）

> **单号**：DS-DE-229（索引 #489）
> **对应交付**：`交付-DS-DE-229-修两个failed服务-数据工程.md`（DE-229，12:5x）
> **粗评时间**：2026-11-30 13:0x
> **粗评人**：PM（系统线 · 兼产品）

---

## 一、受理检查确认（仅此一项，不判对错）
- ✅ 流程合规：派单 PM-778 → 交付 DE-229 落盘、三必答齐全
- ✅ 交付件齐全：交付文档 + `data/dsde229/` 取证完整
- ✅ 三必答在位：数据口径声明（零数据改动）、指标来源声明（不涉指标）、未成交记录（不涉交易）

---

## 二、PM 独立实测（不采信交付件自述）

| 检查项 | 命令 | 实测结果 | 判定 |
|--------|------|----------|------|
| 无 failed fusion 服务 | `systemctl list-units --failed \| grep fusion` | 空输出 | ✅ |
| dsde118-disclosure 状态 | `systemctl status fusiontrader-dsde118-disclosure.service` | inactive (dead)，oneshot 正常完成 | ✅ |
| dsde118 手动触发 | `systemctl start fusiontrader-dsde118-disclosure.service` | exit 0，无异常 | ✅ |
| dsde122-monthly 状态 | `systemctl status fusiontrader-dsde122-monthly.service` | inactive (dead) | ✅ |
| dsde122 手动触发 | `systemctl start fusiontrader-dsde122-monthly.service` | exit 0，无 INVALIDARGUMENT | ✅ |
| dsde116-sampler 未动 | `systemctl status fusiontrader-dsde116-sampler.timer` | masked/inactive 不变 | ✅ |
| live-sampler-sina 未动 | `systemctl status fusiontrader-live-sampler-sina.timer` | active/running 不变 | ✅ |
| PROD 库 md5 前后 | `md5sum data/fusiontrader.db` | 一致（零写库） | ✅ |
| 分钟线 yaml 未动 | `stat config/dsde155/dsde155_update.yaml` | mtime 未变 | ✅ |
| UI 原型未动 | `sha256sum ui-prototype/fusiontrader-prototype.html` | `b1988677c15c4df2a0fbfb3d69d1d5ec64333d1647a5ddb83e6f7cf73d51675b` 不变 | ✅ |

---

## 三、根因确认（PM 独立复核交付件所述）

| 服务 | 交付件所述根因 | PM 独立复核结果 |
|------|----------------|-----------------|
| dsde118-disclosure | `dsde118_disclosure_scheduler.py` L746 `records` 变量是 list 误按 dict 处理（`records.keys()` 报 AttributeError） | **确认成立**——代码阅读 + 实测 `--force` 跑通 exit 0 |
| dsde122-monthly | systemd `ExecStart` 缺必要参数（`argparse` 解析失败） | **确认成立**——默认无参数 + 今日非交易日正常 `exit 0`；`--ignore-trading-day` 亦跑通 |

---

## 四、粗评总结论

**PASS**（PM 自查，非独立复核）

| 维度 | 结论 |
|------|------|
| 功能 | 两服务均恢复非 failed 状态，手动触发 exit 0，无异常退出 |
| 反例 | 三条反例门槛全过（无 failed / 禁碰项未动 / 零写 PROD） |
| 边界 | PROD 库 md5 一致、分钟线 yaml 未动、UI 原型未动、dsde116/sina 未碰 |
| 取证 | journalctl 修前/修后 + script_diff 均在 `data/dsde229/` |

---

## 五、后续动作

**必派 R11 独立复核**（派单 §八：含代码/脚本修改 → 适用 R11）。

- 复核单：`复核单-DS-QA-148-DS-DE-229独立复核-测试质量.md`（PM-780 派）
- 复核对象：DS-DE-229（交付件 + `data/dsde229/` 取证）
- 复核范围：§三-A 1-5 / §三-B R1-R3 / 根因确认 / 边界未破 / 零写 PROD
- 台账回合：QA-148（测试/质量自行追加）

**结案前三问留痕**：
1. 复核报告 mtime > 复核单 mtime > 派单 mtime
2. 首屏「产出会话：测试/质量」
3. 指向可复跑证据（systemctl 实测 + journalctl + script diff）

---

*PM · 2026-11-30 · PM-780 · DS-DE-229 粗评 PASS → 必派 R11*