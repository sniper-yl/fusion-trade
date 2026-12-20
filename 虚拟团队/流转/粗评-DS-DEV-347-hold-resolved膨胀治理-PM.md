# 粗评｜DS-DEV-347 · hold/_resolved 膨胀治理·幂等清理脚本 + resolve_hold 同名覆盖 + D:/ 空壳删除· PM 自查，非独立复核 · PM

> **单号**：DS-DEV-347 · **索引**：#674 · **粗评回合**：PM-1490 · **承接角色**：开发（DEV-097，00:09:20）· **R11 适用**：是（代码改动，预取 DS-QA-326）
> **粗评时间**：2026-12-21 · **交付件**：`交付-DS-DEV-347-hold-resolved膨胀治理-开发.md`（9716B，00:09:20，DEV-097）
> **patch**：`patch-DS-DEV-347-hold-resolved膨胀治理-开发.patch`（22248B，21:47:44，MD5 `f24877e1a0a79302a5c8da396279d156`）
> **三读一核**：索引 #674 已派发 ✅ 台账 PM-1488 派单 + DEV-097 ✅ 交付件 mtime 晚于派单 ✅
> **声明**：本件 PM 自查非独立复核；R11 复评由测试/质量产出。

---

## 一、判据逐项核验（PM 独立实测，不采信自述）

| # | 判据 | PM 实测 | 结论 |
|---|---|---|---|
| 1 | **B1 `resolve_hold` 归档去重** | `git diff orchestrator.py` 仅 3 处改：`rename({ts}.md)` → `replace(_latest.md)`（同名覆盖，幂等）、注释更新；`hold_resolved` `log_event` **仍在位**（未削弱检测）；advance 状态机零改动 | ✅ |
| 2 | **B2 存量清理** | `_resolved/` 2169 → **109 文件 = 单号种类数**（每单号 1 份 latest）；`CLEANUP_SUMMARY_2026-12-20.md` 已落盘；`D:/` 0B+12K 空壳**已删** | ✅ |
| 3 | **B3 幂等 + `--dry-run`** | `hold_cleanup_347.py --help` 三参数齐（`--dir`/`--dry-run`/`--no-summary`）；`test_hold_cleanup_347.py` 5 例全绿 | ✅ |
| 4 | **B4 `_resolved/` 不增长（决定性，live 验证）** | before=109 → 跨 1 个 cron tick（6 分钟）→ after=**109（差 0）**；345 `_latest.md` mtime 06:35（更新，同名覆盖生效）；循环停了 | ✅ |
| 5 | **A1 全量 pytest** | `env -i` 干净环境 → **380 passed / 89 subtests / rc=0**（含新增 5 例 25 subtests） | ✅ |
| 6 | **B5 patch 双向** | 干净 HEAD 基线正向 `apply --check` rc=0；已应用态反向 `-R --check` rc=0；MD5 吻合 | ✅ |
| 7 | **范围边界** | patch 3 文件：`orchestrator.py`（+11/−3 归档分支）+ `hold_cleanup_347.py` 新增 + `test_hold_cleanup_347.py` 新增；**零语义改动**（advance/three_read/状态机零触达）；纲领/索引/流水/台账未动 | ✅ |
| 8 | **硬约束** | 未删在办单 hold（`DS-DEV-318.md` 活跃）；未碰 `sessions/`/`tasks/` 非归档树；脚本全程 tempfile + monkeypatch，零实盘写入 | ✅ |

## 二、因果链自洽性

| 节点 | 状态 | 证据 |
|---|---|---|
| 345 drift-hold 循环 | **停止** | `_resolved/` 6 分钟内 109→109；`_latest.md` 06:35 被更新（覆盖而非新增） |
| `hold` 事件本身 | **仍在写** | `hold_resolved` `log_event` 零改动；advance 状态机零改动 → tick 检测到漂移仍打 `hold` 但**归档不新增**（覆盖同名） |
| 346 返工 E4 耦合项 | **已解除** | 345 不再每 tick 写 `hold/*.md` + 新增 `_resolved/*.md`；347 回边后 346 返工白名单不再需要 cover 「hold 重写 + 归档累积」这条路径 |
| 三读 345 | **ok=True** | evidence=3（PM-1481 更正）vs 索引 待复核，无漂移；循环停止改善三读 |

## 三、登记事项

1. **347 与 346 返工耦合项**已解除（§二 第三行），346 返工 v4 白名单中的 `state/hold/**` 整树剔除现在**只需覆盖 _latest 重写**（非累积新增），压力减半。
2. **双会话隔离核销**：346/347 patch 各含自己的 3 文件（v4 无 orchestrator.py，347 无 drill），工作区 diff 两边相加 = 两 patch 之和——零交叉。
3. **345 drift-hold 循环**停了但卡片 done 机械残留仍在——循环停≠闭环成立；闭环仍待 346 收口 + 三读自动漂移复位（或 PM 手动解除）。

## 四、粗评结论

**粗评通过（PM 自查）**。

- 修复方向正确：`rename({ts})` → `replace(_latest)` 彻底切断增量（同名覆盖幂等，不再滚雪球）。
- **live 验证 B4 决定性通过**（6 分钟跨 tick 零增长）。
- 范围边界收敛：仅改 `write_hold` 归档分支 + 幂等清理脚本 + 沙箱单测；零语义改动。
- 对 346 返工的正外部性已核（§二 §三）。

**建议派 DS-QA-326 复评**（代码改动必派；判据沿用派单 §三 B1–B7，新增 §三 B4 live 验证口径）。

---

*PM（本会话） · 2026-12-21 · PM-1490 · DS-DEV-347 粗评*
