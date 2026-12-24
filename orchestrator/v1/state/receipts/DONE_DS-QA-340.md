---
task_id: DS-QA-340
stage: test
role: qa
status: done
line: DS
index_row: 697
delivered_at: 2026-12-24
verdict: FAIL
---

# 完成回执：DS-QA-340（test 阶段，角色 qa）—— R11 独立复核 DS-DEV-357 自流转框架修复批

- **复核对象**：DS-DEV-357（索引 #696，D1–D8 + R7 追加 D9）——测试隔离 / 回执 stage 口径 / 三守卫 / 指针兼容 / 落盘闸门 / 告警外发 / QA 交付件 / close_release 归属 / oneshot 常驻唤醒自愈。
- **复核单**：`虚拟团队/流转/派单-DS-QA-340-独立复核-DS-DEV-357自流转框架修复批-测试质量.md`（PM-1567 派）。
- **复核报告（唯一详版）**：`虚拟团队/流转/复核报告-DS-QA-340-独立复核-DS-DEV-357自流转框架修复批-测试质量.md`（本回执落盘晚于报告 → 三查顺序合规）。
- **独立产出声明**：独立会话产出，不采信开发/PM 自述；全部数字由本轮命令重跑或自写探针取得。取证物 `/tmp/qa340r/`：`v357`（基线 689d8be + patch）、`base357`（基线纯净）、`probe_mine/qa340_probe.py`（自写 22 项探针）、A/B 全量日志、真实卡 sha 快照、`probe_realformat.log`（C4 阻断复现）。
- **总评**：**FAIL**。7 项通过（C1/C3/C5/C6/C7/C9/C10）、2 项带注通过（C2/C8）、**1 项阻断不通过（C4）**。

## 判据结论一览

| 判据 | 结论 | 关键证据 |
|---|---|---|
| C1 三件齐/MD5/patch apply | ✅ | 交付 `46cdf261…`/patch `b149dcf2…`/回执 `e2d78957…` 与自述一致；689d8be 干净 worktree apply rc=0；23 文件；apply 后 23/23 与主仓 HEAD 同哈希 |
| C2 D1 测试隔离 | ✅（CAVEAT） | base 437/5 红 → patch 447/5 红；失败集完全相同（`test_zcode_adapters`，host 不可用）；无新增 skip/删用例；worktree 719 真实卡 sha 前后 diff=0。CAVEAT：rc=0 在本环境不可复现（基线同红），按 A/B 等值判 |
| C3 D2 stage 口径 | ✅ | code+template+06 三处 `stage: <当前阶段实值>` + 「禁写 done」；`stage: done` → `stage_mismatch` 拒收且卡片不动；无 DONE 有产物 → `no_receipt_but_artifact` 留痕不推进 |
| C4 D3 三守卫 | ❌ **阻断** | `done` 与 `no_receipt_but_artifact` 两守卫在生产 `pending_at`（epoch float，`orchestrator.py:295`）下经 `parse_iso(str(epoch))`（`wakeup.py:448/490`）恒返回 None → 空转；ISO 对照命中。`claim`/`paused`/跨阶段 `done_landed` 正常 |
| C5 D4 指针兼容 | ✅ | 仅复核单命中 / 仅派单命中 / 并存取派单 / test 取 R11、dev 不取 |
| C6 D5 落盘闸门 | ✅ | 无件与 120B → `rejected_no_artifact` 卡片不动；足量 → accepted+done_inbox；resp.md 4,226B、二次调用不重写 |
| C7 D6 告警外发 | ✅ | L3/L4 各 1 条共 2 条，L0–L2 无；二次 0 新增；dry-run 不写；escalations 字节不变；levels.py 未改 |
| C8 D7 QA 交付件 | ✅（CAVEAT） | 前缀/三处 glob/报告优先/仅指针判缺件/矩阵未放宽全过；重放 #689、#695 均命中；#695 报告无矩阵表 → 矩阵不过（存量形态，无回溯影响） |
| C9 D8 close_release | ✅ | `_belongs_to_task` 两种写法识别、他线不识别；run() 他线新源码 rc=0 仅警告、本单新源码 rc=1 硬失败 |
| C10 域与纲领 | ✅ | 23 文件全在 orchestrator/v1+scripts+纲领06；零 data/、零 SL-*、六词映射未动；06 仅 +13 行示例；06 33312e9e 已登记；9 份逐文件+合计 76cd7559 一致 |

## 需 PM 承接的阻断项与建议

1. **C4 阻断（F1）— 返工**：新增 `_epoch_or_iso(value)`（数值/数字串 → `datetime.fromtimestamp(..., tz=utc)`；ISO 原样），替换 `wakeup.py:448` 与 `wakeup.py:490` 的 `parse_iso(str(epoch))`。复现与修法见报告 §四 与「可复跑命令」。
2. **F2 — 补测试**：`guard=done` / `guard=paused` / `guard=no_receipt_but_artifact` 各 1 正 1 反用例，夹具必须用 epoch float 真实卡格式；现仅 `claim` 有用例。
3. **不阻断**：F3（#695 存量报告无矩阵，无回溯影响）、F5（D9 的 -32004 未真宿主实测，mock+代码路径核验通过；建议后续补一次端到端）。
4. **流程**：按派单 §四，索引 #696/#697 状态与台账回合由 PM 维护；本会话未改索引/台账/交付件正文。

## 三必答声明（摘要，详版见报告）

- **数据口径**：纯文档/只读复核；未读 `data/`、未写库、未改码；未在主仓跑写卡套件。
- **指标来源**：无交易指标；全部数字来自报告 Evidence Matrix 所列命令当场重跑。
- **未成交/未执行**：未执行任何交易/选股/信号；未触发 oneshot 真会话；探针全在 `/tmp` 沙箱。

**未成交声明**：本复核不产生任何成交或委托。