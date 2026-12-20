# 返工单：DS-DEV-346 · E4 白名单不全量（7 类生产侧活写漏网）· 复评预取 DS-QA-325

> **单号**：DS-DEV-346（**原单继续，不新立单号**，同 DS-DEV-344/345 返工先例）　**索引**：#673 第 673 行
> **状态迁移**：待复核 → **执行中**（`纲领/01` §三 ⑤ FAIL 回边 + QA-324 §五 选项甲）
> **派发角色**：PM（台账 PM-1487）　**承接角色**：开发（原会话）　**R11**：复评**预取 DS-QA-325**
> **依据**：`复核报告-DS-QA-324-独立复核-DS-DEV-346-测试质量.md` 裁定 **PASS_WITH_CAVEAT**（§五 倾向甲：回边补白名单后复评）+ PM 独立复核实测（见 §二，漏网面比 QA 报的 D-1 更大）
> **性质**：返工令。不改状态词表、不改索引行号、不新派单号。

---

## §一 返工范围（只做一件事）

把 E4 的「非本单生产侧活写」判定从**逐文件名枚举**改为**可收敛的归类规则**，并补全 §二 实测漏网面。

**必须不动**（越界即返工无效）：
- 13 门判定逻辑与 `main()` rc 聚合（`all_ok = all(ok for _,(ok,_) in gates)`）；
- E8 `--repeat≥3 方可取证` 设计口径（HEAD `m6_e2e_drill.py:723` 原样，前单已裁「不得为凑 rc 改 E8」）；
- `--keep` 保留/清理语义、沙箱重定向清单、E3 平台专名零命中口径；
- `wakeup.py` / `orchestrator.py` / `test_m6_e2e_drill.py` / `safeio.py` / `writeback.py` / DS-DEV-345 现场；
- 纲领 / 索引 / 流水 / 台账正文 / `data/`。

**必须保住**：E4 对**本单真实泄漏**的检出能力不得因放宽而下降（见 §四 B4 负向回归）。

## §二 PM 实测漏网清单（2026-12-20 20:05–20:12 取证，真实工作区）

E4 现对 4 棵树全量 sha256 对拍（`m6_e2e_drill.py:657-661`：`虚拟团队/`、`state/`、`tasks/`、`sessions/`），仅 `_external_hb`（:296-314）剔除。下列路径**实测在写且不在白名单**：

| # | 路径 | 实测节拍/证据 | QA-324 是否报出 | 命中 E4 的方式 |
|---|---|---|---|---|
| 1 | `state/bridge/heartbeat.json` | **每 60s 整写一次**：20:11:35 md5 `c7ec657d` → 20:12:35 md5 `ec3e67ab`（连测 5 次） | ✅ D-1 | 内容变 → before≠after |
| 2 | `state/bridge/watchdog_state.json` | mtime 20:10:01（watchdog 周期写） | ❌ 未报 | 内容变 |
| 3 | `state/bridge/recon/DS-DEV-346-54aff7e6af.md` | 20:11:13 被**改写**（md5 `1be1e4cfb9`；16:42 另有同单另一份） | ❌ 未报 | 内容变（recon 按单反复重写） |
| 4 | `state/hold/DS-DEV-345.md` | 20:05:01 起**每 5 分钟 cron tick 重写**（活跃循环） | ❌ 未报 | 内容变 |
| 5 | `state/hold/_resolved/DS-DEV-345_resolved_*.md` | **每 5 分钟新增一个文件**（120526 / 121029 两份实测；全目录已积 **2169** 个：DS-DE-296 458、345 203、344 174） | ❌ 未报 | 新增文件 → before 无该键 |
| 6 | `tasks/check/DS-DEV-346.json` | 20:10:02 被 advance 改写（本单卡片每 tick 被触碰） | ❌ 未报 | 内容变 |
| 7 | `虚拟团队/流转/待转发清单.md` | 近 12 分钟内被其它会话写入（多会话并发是常态） | ❌ 未报 | 内容变；且此树属「权威区」，放宽需谨慎（见 §三 约束） |

> 已被 346 现版白名单覆盖的（无需再动）：`state/zcode_app/**`、任意 `*/status.json`、`state/advance_cron.log*`、`history/wakeup/alarm/escalations.jsonl`、`advance_cron.last_rc`、`tasks/done/**`、`tasks/archive/**`。

**PM 定性**：#1 是 QA 独立抓捕的低频碰撞；#2–#7 是 PM 现场枚举补出。原单只修了**最大宗**的适配器树（`zcode_app/**`，数秒级写），把 20%+ 碰撞降到约 4%（QA 25 次重放抓 1 次），**方向正确但不全量**。逐文件名枚举在此**不可收敛**——写方包含 bridge 守护、watchdog、hold resolver、advance cron、其它会话，且未来新增守护进程即再次破功。

## §三 修复方向要求（实现由 dev 定，以下为约束而非指定方案）

必须满足「**不依赖穷举文件名**」这一性质。可选路线（任一即可，也可自提更优）：

- **(a) 动态归类（PM 倾向）**：取 `before` 快照时，凡 mtime 落在最近 N 秒（建议 N≈120，须 ≥ 最长节拍 60s 与 cron 300s 的合理折中并说明取值依据）内的路径，判为「外部活写源」自动剔除；窗口内新出现且此前不活写的路径仍照常 FAIL。自更新、无需名单。
- **(b) 按归属整类剔除**：`state/bridge/**`、`state/hold/**`、`tasks/**/*.json`（卡片态由 advance 拥有）等治理侧目录整树排除。
- **(c) 写方归因**：演练自身写入集合由 `safeio` 记账，E4 主判据改为「本单写集合 ∩ 真实树 = ∅」，全树对拍降为辅助证据。

**硬约束（三路线都要守）**：
1. **不得整树放宽 `虚拟团队/` 与 `sessions/`**——这两棵是「本单泄漏」最可能的落点（DONE 代写、权威文件污染）。若选 (a)，须证明这两棵树内的真实泄漏仍会被检出。
2. `state/receipts/**`（fail-closed DONE 回执）必须保持受保护，不得随 `state/**` 一并排除。
3. 方案若改变 E4 语义（如 (c) 更换主判据），**先停手报 PM**，不要在本单内自行改判据骨架（需架构/PM 认可）。

## §四 验收判据（逐项给命令 + 实测，必须在 cron 活跃下跑）

> **核心**：上一版「连跑 5 轮全绿」被判据漏洞放过——5 轮 ≈ 5 分钟只跨约 1 个 cron tick。本轮判据强制跨多个 tick，且**禁止挑 cron 空档**。

| 项 | 判据 |
|---|---|
| **B1 跨 tick 全量连跑** | `env -i PATH=/usr/bin:/bin HOME=$HOME PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q` 连续 **≥10 轮**，总时长**横跨 ≥3 个 cron tick（≥15 分钟）**，全绿 0 失败；逐轮留 rc + 时间戳（证明跨越 tick） |
| **B2 跨 tick 演练连跑** | 真实 root `m6_e2e_drill.py --mode explode --keep --repeat 3` 连续 **≥5 次**、横跨 **≥2 个 cron tick**，**全部 rc=0 且 13/13**（E4 PASS）；逐次留证据 |
| **B3 漏网清单逐条覆盖** | §二 #1–#7 每类给出「窗口内该路径发生变化 → E4 仍 PASS」的实测或构造证据（可沿用 QA-324 的 mock 竞态探针法） |
| **B4 防放宽负向回归** | 扩充 `test_m6_346.py`：新增断言证明**本单泄漏仍 FAIL**——至少覆盖 `state/receipts/**` 新增、`sessions/dev/DONE_*.md` 新增、`虚拟团队/05-台账.md` 或 `流转/` 内文件被改写、`state/hold/` 之外的新目录文件；**禁止把 §二 七类直接写成 assertTrue 就算完**（必须同时保留原 T2 五条真泄漏路径为 assertFalse） |
| **B5 E8/门表语义不变** | `--repeat 1/2` → rc=1 且**唯一 FAIL 门 = E8**（E4 必须 PASS）；`--repeat 3` → rc=0 且 13/13。逐字核 `git diff`：E8 判定、`main()` rc 聚合、`--keep` 分支零改动 |
| **B6 边界** | 改动仅限 `orchestrator/v1/drill/m6_e2e_drill.py` + `orchestrator/v1/tests/test_m6_346.py`；patch 双向 `--check` 通过（干净基线正向 + 工作区反向）；禁 `git add .` / `-A`；代码入库由 PM 在复评成立后执行 |
| **B7 自产残留清理** | 删除本单在仓内产生的未跟踪演练目录 `orchestrator/v1/m6drill_explode_*`（PM 实测 8 个，系 `--root` 缺省落仓内所致）；`D:/` 空壳（345 测试副作用）**不在本单范围**，已由 PM 登记另处 |

## §五 五要素提示词（05 §一 场景 B）

```
📌 提示词（给 开发，DS-DEV-346 返工）：
① 身份：你是 FusionTrader 的开发
② 背景：DS-DEV-346 首版 R11 裁定 PASS_WITH_CAVEAT（DS-QA-324 §五 采甲），根因方向正确但 E4 白名单不全量——PM 实测另有 6 类生产侧活写漏网（bridge/watchdog_state、bridge/recon、hold 重写、hold/_resolved 每 5 分钟新增、tasks/check 卡片、待转发清单），逐文件名枚举不可收敛
③ 任务：按返工单 §三 选一条「不依赖穷举文件名」的路线改 `_external_hb`（动态归类/整类归属/写方归因），补 §四 B1–B7 实测；产出返工交付件 `交付-DS-DEV-346-E4白名单全量-返工-开发.md` + 新 patch + 台账回合（顺延取号）
④ 边界：只改 m6_e2e_drill.py + test_m6_346.py；不动 13 门语义/E8/--keep/main() rc/wakeup/orchestrator/test_m6_e2e_drill/safeio/writeback/345 现场/纲领/索引/流水/data；`虚拟团队/` 与 `sessions/` 及 `state/receipts/**` 不得放宽；若方案要改 E4 主判据语义，先停手报 PM；禁 git add . / -A；代码入库待复评成立
⑤ 产出：返工交付件 + patch 落 `虚拟团队/流转/`、台账追加一回合、DONE 回执落 `orchestrator/v1/sessions/dev/`；不写索引状态、不判 gate、不代签 R11（复评预取 DS-QA-325）
```

---
**返工状态**：DS-DEV-346 · 承接角色=开发 · 提示词已附 · 索引 #673 待复核 → **执行中** · 复评 R11 预取 **DS-QA-325**（待 B1–B7 成立后派发）。
