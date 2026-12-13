# HOLD：DS-DEV-304（索引 #628）

- 时间：2026-12-13T11:15:17Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 索引态倒退：当前 done（结案）vs 索引「复核通过」——视为漂移，停单

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 628,
    "section": "DS",
    "status_raw": "**复核通过**",
    "status_word": "复核通过",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-304**（D1-J / item-36：留白列原因说明 tooltip → 测试质量，P1）",
    "remark": "【PM-1338 派单·重写】原派单件（PM-1335，以「D1-J」名义）首行误写「# 交付」、无派单正文、文件名串 #626 的单，且任务定义只在仓库外 Orca 临时附件；本回合先按未开工挂起入索引，用户点名授权读取后，方案原件已逐字节落主仓 `流转/方案-UI数据完备与同花顺交互对标-重做-2026-12-10.md`（MD5 275180036584dee7fe37a89424701753），旧件改名并由 `派单-DS-DEV-304-D1-J留白列原因说明tooltip-开发.md` 整体重写。范围按 PM 逐处实查更正，不照抄方案清单：覆盖 9 组（情绪雷达评分·裁定 DS-AR-070；跌停·接口报 missing_table，**非「当日无跌停」**；最高连板与昨日涨停表现·后端 pending；催化与主因·无源；因子研究结论列·设计基线 §3.2 禁输出；因子相关性；收益归因；告警规则），界面文字逐字锁定；数据可得、只差接线的留白不在本单。影响面至多 4 文件；判据 E1~E9 + 反例 R1~R7；与 #629 共用 WatchView.tsx，同一工作区须串行。依据 `流转/取证-PM-1338-现网留白实查-PM.md`；R11 预取 DS-QA-281；收口预取 PM-1342。当前状态：已派发 【PM-1339 范围更正】依用户同日裁决「UI 上的展示不影响策略线 gate 判定，可以放开」，派单件文末加 R7 更正注记：原因对照表 #6（因子表现 IC 三列、因子明细两处）移出本单、转入 #632；#7 因子相关性文字改为「无数据源」；覆盖范围 9 组改 8 组。更正落盘时已有开发在主仓施工（03:02 最后写入，做的是原版 9 组，尚无 DONE），已出补充指令；根目录下其「交付-DS-DEV-304」件位置与内容不合格，未受理。【PM-1340 受理·粗评不过·打回待复核】交付件（03:07 落盘，流转目录内，未入库）与台账 DEV-073 在位，但按 02:57 之前的 9 组口径做，未照派单尾部 R7 更正注记执行：03:18 复查 `web/src/components/WatchView.tsx`，`constraint:baseline-3.2` 7 处仍在（因子表现 IC 三列、因子相关性两处、因子明细抽屉两处），因子相关性说明与卡 Note 仍写「禁输出 / R-C1 禁上前台」。PM 打回-回到待复核：去掉 #6 的 5 处说明、#7 改「无数据源」口径、证据与交付件重出后重交；重交须按骨架要求落标准 DONE 回执（本次是把 PENDING 文件改写成了交付说明，骨架收不到）。【PM-1343 受理·执行角色标识改测试质量】已受理，卡片进 test 态、QA 待办已投，由测试/质量会话依派单 E 项独立复核（留白列原因说明，8 组口径，R7 #6 已移出）。当前状态：复核通过",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-304",
    "rounds_mentioning": 11,
    "evidence_level": 4,
    "judged_rounds": [
      {
        "round": "回合 PM-1338 · 2026-12-13 · DS-DEV-304，DS-DEV-305，DS-DEV-306 派单（D1-J 重写 ",
        "level": 1
      },
      {
        "round": "回合 DEV-073 · 2026-12-13 · DS-DEV-304 交付（D1-J 留白列原因说明 tooltip · PASS_WI",
        "level": 2
      },
      {
        "round": "回合 PM-1340 · 2026-12-13 · DS-DEV-304 受理与粗评不过，退回执行中（未照派单 R7 更正注记） · DS-",
        "level": 2
      },
      {
        "round": "回合 DEV-080 · 2026-12-13 · DS-DEV-304 返工交付（按 R7 更正注记 · 9 组→8 组 · PASS）",
        "level": 2
      },
      {
        "round": "回合 PM-1343 · 2026-12-13 · DS-DEV-304 待复核 · DS-DEV-305 待复核 · DS-DEV-306",
        "level": 3
      },
      {
        "round": "回合 QA-281 · 2026-12-13 · DS-QA-281 DS-DEV-304（D1-J 留白列原因说明 tooltip）独立复",
        "level": 4
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1338 · 2026-12-13 · DS-DEV-304，DS-DEV-305，DS-DEV-306 派单（D1-J 重写 ",
        "level": 1,
        "rollback": true
      },
      {
        "round": "回合 DEV-073 · 2026-12-13 · DS-DEV-304 交付（D1-J 留白列原因说明 tooltip · PASS_WI",
        "level": 2,
        "rollback": false
      },
      {
        "round": "回合 PM-1340 · 2026-12-13 · DS-DEV-304 受理与粗评不过，退回执行中（未照派单 R7 更正注记） · DS-",
        "level": 2,
        "rollback": true
      },
      {
        "round": "回合 DEV-080 · 2026-12-13 · DS-DEV-304 返工交付（按 R7 更正注记 · 9 组→8 组 · PASS）",
        "level": 2,
        "rollback": false
      },
      {
        "round": "回合 PM-1343 · 2026-12-13 · DS-DEV-304 待复核 · DS-DEV-305 待复核 · DS-DEV-306",
        "level": 3,
        "rollback": false
      },
      {
        "round": "回合 QA-281 · 2026-12-13 · DS-QA-281 DS-DEV-304（D1-J 留白列原因说明 tooltip）独立复",
        "level": 4,
        "rollback": false
      }
    ],
    "peak_level": 4,
    "last_judged_round": "回合 QA-281 · 2026-12-13 · DS-QA-281 DS-DEV-304（D1-J 留白列原因说明 tooltip）独立复",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-304",
    "deliverables": [
      {
        "name": "交付-DS-DEV-304-D1-J留白列原因说明tooltip-开发.md",
        "mtime": "2026-12-12T20:12:31Z",
        "epoch": 1797106351.6340199,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-281-独立复核-DS-DEV-304-D1-J留白列原因说明tooltip-测试质量.md",
        "mtime": "2026-12-13T06:33:36Z",
        "epoch": 1797143616.6736805,
        "qa_order": "DS-QA-281",
        "order_timing": "no_order_file"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
