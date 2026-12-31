# HOLD：DS-DEV-736（索引 #760）

- 时间：2026-12-31T08:13:05Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 已派发(1) ≠ 台账证据级 5（末判回合：回合 PM-1763 · 2026-12-30 · DS-DEV-736 立项暂缓（#760，SL-443 两件尾项治本，前置 733 结案）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 760,
    "section": "DS",
    "status_raw": "**已派发**",
    "status_word": "已派发",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-736**（PM 派·系统线 回执生命周期治本 = SL-443 两件尾项 + SL-446 值班员机",
    "remark": "【PM-1801 暂缓解除·立刻派】前置 DS-DEV-733 已结案入库；用户 2026-12-31 指令第 1 顺位立刻派发（基线 master@998d9dfb，parallel_ok=true，SYS-10 冲突照判）。原备注：【PM-1763 立项暂缓】来源=策略线守门人 SL-443 跨线提报 `提报-PM-SL-DEV-065-旧回执误收与同轮退件死信-守门人.md` §二（用户确认两类缺陷合并登记治本）；受理标准照提报 §二 C1–C5/R1–R5（D1 同单同阶段同 attempt 重新 seal 成功 → 旧退件/旧回执退出活动盘且保留审计、当前有效回执恰消费一次、封章失败/他单他阶段他轮次/封章后有效新退件不得误清；D2 上一轮真实 DONE 与接缝回执先后到达时签回后再扫不得当新交付、不得作废有效返工票、无法证明归属的旧回执不得推进；R3 `route_skipped` 不得作为无交付/无 patch 校验的合法通道）；**派单时点**：733 结案入库后 PM 取 HEAD 指纹出派单文件 + 票（`v1bridge.py` 若同时被 735 占用，按 735→736 顺序）。 【PM-1766 并入 SL-446（值班员机械退件绕过 05 §十二）】来源=守门人 `提报-PM-值班员机械退件绕过05形式补齐与seal重试-守门人.md` §四（SL-446；实证 SL-DEV-065.3 12:41 手写 DONE、12:42:05 值班员体检 2 项纯形式不过即入 bad+销票，05 §十二 受理人没机会补）。并入 DS-DEV-736（同被 733 占用 queue_ticket.py/queue_monitor.py，不另开单抢文件）；**验收标准 = SL-443 §二 C1–C5/R1–R5 + SL-446 C1–C4 两套同时可追溯**（已写派单文件 §三）：C1 受理前机械门不得以 E 表格式/表头命名/三必答字段名/解释器行等纯形式项作为入 bad 依据（实算 mtime/size/MD5、E1–E5 证据缺失等红线仍硬拦；纯形式项改提示受理人补齐/自动补正并留痕，与 734 C7 form_precheck 三档同源）；C2 无合法 seal 回执/`.accepted_manifest.json` 的手写 DONE 不得触发 monitor 一次失败即入 bad 销票（复用 seal 失败保留 claimed 语义或告警 PM）；C3/D1 seal 成功清同 attempt 失效退件/旧回执（保留审计）；C4/D2 防跨轮回执误收 + `route_skipped` 不得静默放行；C5 纯形式退件不计入补交次数（实质失败才计次，历史 bad 纯形式件不回溯、台账注明不计次）；派单文件已备 `派单-DS-DEV-736-回执生命周期治本-开发.md`（§七 指纹待 733 结案后以 HEAD 重取）；**状态仍暂缓**（前置 733 结案入库后 PM 取指纹出票）。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-736",
    "rounds_mentioning": 8,
    "evidence_level": 5,
    "judged_rounds": [
      {
        "round": "回合 PM-1763 · 2026-12-30 · DS-DEV-736 立项暂缓（#760，SL-443 两件尾项治本，前置 733 结案",
        "level": 5
      },
      {
        "round": "回合 SL-445 · 2026-12-30 · PM-1763 回执核收：形式补正三处文档 3/3 一致，DS-DEV-736 立「暂缓」",
        "level": 0
      },
      {
        "round": "回合 PM-1766 · 2026-12-30 · 核处 SL-446（值班员机械退件绕过 05 §十二）：并入 DS-DEV-736（#7",
        "level": 1
      },
      {
        "round": "回合 PM-1801 · 2026-12-31 · DS-DEV-736 已派发（暂缓解除立刻派）+ 业务认领暂停（069.2/155.4/",
        "level": 1
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1763 · 2026-12-30 · DS-DEV-736 立项暂缓（#760，SL-443 两件尾项治本，前置 733 结案",
        "level": 5,
        "rollback": false
      },
      {
        "round": "回合 SL-445 · 2026-12-30 · PM-1763 回执核收：形式补正三处文档 3/3 一致，DS-DEV-736 立「暂缓」",
        "level": 0,
        "rollback": false
      },
      {
        "round": "回合 PM-1766 · 2026-12-30 · 核处 SL-446（值班员机械退件绕过 05 §十二）：并入 DS-DEV-736（#7",
        "level": 1,
        "rollback": false
      },
      {
        "round": "回合 PM-1801 · 2026-12-31 · DS-DEV-736 已派发（暂缓解除立刻派）+ 业务认领暂停（069.2/155.4/",
        "level": 1,
        "rollback": false
      }
    ],
    "peak_level": 5,
    "last_judged_round": "回合 PM-1763 · 2026-12-30 · DS-DEV-736 立项暂缓（#760，SL-443 两件尾项治本，前置 733 结案",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-736",
    "deliverables": [],
    "reports": [],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
