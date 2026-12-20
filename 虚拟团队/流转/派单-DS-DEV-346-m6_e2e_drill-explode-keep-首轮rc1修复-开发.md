# 派单：DS-DEV-346 · m6_e2e_drill.py `--mode explode --keep` 首/二轮 rc=1 历史 flaky 修复

> **单号**：DS-DEV-346　**索引**：#673（新建）　**台账回合**：PM-1482（派单）
> **派发角色**：PM　**承接角色**：开发　**任务性质**：新派单（代码，**R11 适用**，必派独立复核，预取 DS-QA-324）
> **上游依据**：DS-QA-323 R11 裁定 FAIL 的判据 1——`test_explode_keep_diagnostic_no_keyerror` 在真实 root `--mode explode --keep` 下 repeat=1/2 rc=1、repeat=3 rc=0（PM-1481 实测）。故障属 `orchestrator/v1/drill/m6_e2e_drill.py` 历史遗留（PM-1375/PM-1463b 入库），**非 DS-DEV-345 代码缺陷**（345 未碰 drill/wakeup/test_m6）。
> **基线**：PM 主仓 `HEAD`（派单时水位，结案签批前重算）；工作区含 DS-DEV-345 已入库代码，本单不得回退。
> **优先级**：P1（恢复 R11 判据 1「标准 pytest 全量 0 失败」的可信度，解锁 345 结案链）

---

## §一 目标（阶段边界：只修 rc 稳定性，不改业务语义）

`orchestrator/v1/drill/m6_e2e_drill.py` 的 `main()`：
- 现象：真实 root（含 `state/wakeup.jsonl` 历史 1412 条 skipped）下 `--mode explode --keep --repeat N`，repeat=1/2 返回 rc=1、repeat=3 返回 rc=0（13/13 门表均 PASS，rc 与门表不一致）。
- 目标：repeat=1/2/3 均 rc=0（首轮即稳定通过），rc 与门表结果一致。
- **不改** `--mode explode --keep` 的业务语义、不改 13/13 门表判定逻辑、不改 `wakeup.py`/`orchestrator.py`/`test_m6_e2e_drill.py`。

## §二 根因排查方向（dev 须先定位再修，给出证据）

- 疑点：`main()` 末尾 `return 0 if all_ok else 1`（约 854 行）的 `all_ok` 聚合，与 `--repeat` 多轮循环的 rc 传递/门表缓存有关；首轮可能因 `--keep` 保留的根目录残留（上轮产物）触发某门 FAIL，后续轮次自愈。
- dev 须实测定位：分别跑 repeat=1/2/3 打印每轮 13 门明细，找出首轮哪门 FAIL、为何后续轮次过。

## §三 验收口径（逐项给命令+实测）

| 项 | 验收判据 |
|---|---|
| A1 标准 pytest 全绿 | `PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q` → 收集零 error、全量 passed、0 失败（含 test_m6_e2e_drill 2 例） |
| A2 explode 首轮稳定 | 真实 root `m6_e2e_drill.py --mode explode --keep --repeat 1` → rc=0（连续 3 次实测） |
| A3 二/三轮稳定 | repeat=2/3 均 rc=0 |
| A4 rc 与门表一致 | 13/13 门 PASS 时 rc 必为 0（不再出现「门全过但 rc=1」） |
| A5 --keep 语义不变 | `--keep` 保留根目录、不清已有文件（前后文件集一致） |
| A6 边界 | 只动 `drill/m6_e2e_drill.py`（+ 可选新增单测）；不改 wakeup.py/orchestrator.py/test_m6_e2e_drill.py/纲领/索引/流水/data/DS-DEV-345 现场；禁 git add . / -A |

## §四 执行约束

- 只动 `orchestrator/v1/drill/m6_e2e_drill.py`（如需补单测，新增 `tests/test_m6_346.py`，不改 `test_m6_e2e_drill.py`）。
- 不碰 DS-DEV-345 已入库代码、不回退 99dae9d。
- 不改索引/流水/纲领/data/；不改 `wakeup.jsonl`（只读）。
- 交付：按 §三 A1–A6 全过，写交付件（Evidence Matrix 实测）+ 台账回合（顺延 DEV-095，345 已占 DEV-094）+ patch + DONE；禁 git add . / -A；代码入库待粗评成立 + R11 PASS。

---

## §五 五要素提示词（05 §一 场景 B）

```
📌 提示词（给 开发，DS-DEV-346）：
① 身份：你是 FusionTrader 的开发
② 文件：虚拟团队/流转/派单-DS-DEV-346-m6_e2e_drill-explode-keep-首轮rc1修复-开发.md
③ 性质：新派单
④ 必读：AGENTS.md（末尾 R7 更正注记口径优先于正文）、纲领/00-术语表.md、纲领/01-状态与流程定义.md、纲领/05-公共条款.md §一/§四、虚拟团队/agents/开发.md、流转/00-任务闭环索引.md #673 行、台账 PM-1481 + PM-1482、复核报告-DS-QA-323 §判据1+§五.1、派单 §二/§三
⑤ 交付：
   ⑤-1 工作区/分支/commit（基线）：PM 主仓工作区就地完成 · branch=master · 基线 commit=当前 HEAD（结案签批前重算）；DS-DEV-345 已入库代码不回退
   ⑤-2 PM 主仓落点：虚拟团队/流转/（交付件 交付-DS-DEV-346-m6-explode-keep-rc1修复-开发.md；QA 复核=DS-QA-324 预取）
   ⑤-3 patch 路径 + MD5：有代码，必填；patch==工作区（reverse --check 工作区 rc=0、基线正向 rc=0），附 MD5
   ⑤-4 「未导出到 PM 可读落点 = 未交付给 PM」
   ⑤-5 §二 根因定位证据（每轮 13 门明细）+ §三 A1–A6 逐项命令+实测
   ⑤-6 台账新回合顺延 DEV-095（345 已占 DEV-094）；DONE_DS-DEV-346.md mtime 晚于 PENDING 登记
   ⑤-7 只动 drill/m6_e2e_drill.py（+可选 test_m6_346.py）；不改 wakeup.py/orchestrator.py/test_m6_e2e_drill.py/纲领/索引/流水/data/DS-DEV-345 现场；禁 git add . / -A；代码入库待粗评成立 + R11 PASS
注：执行范围以派单文件为限，超出即停手报 PM。
```

---

**派单状态**：DS-DEV-346 · 承接角色=开发 · 提示词已附 · 索引 #673 标「已派发」· R11 预取 DS-QA-324（待粗评成立后派发）。