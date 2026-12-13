# HOLD：DS-DEV-305（索引 #629）

- 时间：2026-12-13T11:18:47Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 4（末判回合：回合 QA-282 · 2026-12-13 · DS-QA-282 DS-DEV-305（通用 DataTable 基建）独立复核 PAS）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 629,
    "section": "DS",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-305**（通用 DataTable 基建 B3-① / item-37：表头排序/条件筛选/列显隐/",
    "remark": "【PM-1338 重写派单·已派发】承接 PM-1336 用户指令（B3-①）与 PM-1337 编号登记；原派单件（PM-1336）首行误写「# 交付」、无派单正文，已改名并由 `派单-DS-DEV-305-通用DataTable基建-开发.md` 整体重写。现状实查：web/src 无 DataTable、全站 40 处 antd `<Table>`、七项能力既有计数均为 0、antd 实装 5.29.3、react-resizable 未装。范围=新建 `common/DataTable.tsx` + 仅 WatchView「模型批次」选股表 1 处试点，其余 39 处不迁移；不新增 npm 依赖；缺失「—」不填 0。判据 E1~E10（E7 虚拟滚动须用真实大数据实测，验不了如实 CAVEAT 禁造数）+ 反例 R1~R5；影响面声明 2 文件（05 §十.1）。依据强度：列显隐+首列冻结为原型基线明确要求；其余为 PM-1336 所载能力清单。R11 预取 DS-QA-279；结案预取 PM-1340；pre_dispatch 放行 【PM-1340 受理·亲跑粗评不过·打回待复核】交付件（03:18 落盘，未入库）与 DEV-074 在位。PM 在现网构建上亲跑：排序三态、筛选、列显隐、拖拽、导出、行点击抽屉、右对齐、console 共 12 项通过；**虚拟模式横向滚动不可用**——260 行时行宽 1094px、可视区 879px，`scrollLeft` 不生效，「20 日 / 量比 / 换手」滚不出来（非虚拟模式同宽度可滚）；原因是 `DataTable.tsx` 固定传 `scroll.x='max-content'`，表格库虚拟模式要求数字。开发因无 ≥200 行真实数据登记为「未 live 触发」，未发现此问题。打回-回到待复核：改为数字列宽后重交。证据 `data/pm1340/取证说明-PM-1340-DS-DEV-305亲跑.md`。【PM-1343 受理·执行角色标识改测试质量】已受理，卡片进 test 态、QA 待办已投，由测试/质量会话依派单 E 项独立复核（通用 DataTable 基建，虚拟模式/横向滚动）。 【PM-1345 补账结案】骨架证据闸门对本批存量交付件机械拒绝（缺 `## Evidence Matrix` 表头），结案结论承 PM-1343/1344 会话与 QA-281~290 报告（PASS），按用户点名动作A手动写回，详见台账 PM-1345。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-305",
    "rounds_mentioning": 8,
    "evidence_level": 4,
    "judged_rounds": [
      {
        "round": "回合 PM-1338 · 2026-12-13 · DS-DEV-304，DS-DEV-305，DS-DEV-306 派单（D1-J 重写 ",
        "level": 1
      },
      {
        "round": "回合 DEV-074 · 2026-12-13 · DS-DEV-305 交付（通用 DataTable 基建 · PASS_WITH_CA",
        "level": 2
      },
      {
        "round": "回合 PM-1340 · 2026-12-13 · DS-DEV-304 受理与粗评不过，退回执行中（未照派单 R7 更正注记） · DS-",
        "level": 2
      },
      {
        "round": "回合 DEV-081 · 2026-12-13 · DS-DEV-305 返工交付（虚拟模式横向滚动修复 · PASS_WITH_CAVEA",
        "level": 2
      },
      {
        "round": "回合 PM-1343 · 2026-12-13 · DS-DEV-304 待复核 · DS-DEV-305 待复核 · DS-DEV-306",
        "level": 3
      },
      {
        "round": "回合 QA-282 · 2026-12-13 · DS-QA-282 DS-DEV-305（通用 DataTable 基建）独立复核 PAS",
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
        "round": "回合 DEV-074 · 2026-12-13 · DS-DEV-305 交付（通用 DataTable 基建 · PASS_WITH_CA",
        "level": 2,
        "rollback": false
      },
      {
        "round": "回合 PM-1340 · 2026-12-13 · DS-DEV-304 受理与粗评不过，退回执行中（未照派单 R7 更正注记） · DS-",
        "level": 2,
        "rollback": true
      },
      {
        "round": "回合 DEV-081 · 2026-12-13 · DS-DEV-305 返工交付（虚拟模式横向滚动修复 · PASS_WITH_CAVEA",
        "level": 2,
        "rollback": false
      },
      {
        "round": "回合 PM-1343 · 2026-12-13 · DS-DEV-304 待复核 · DS-DEV-305 待复核 · DS-DEV-306",
        "level": 3,
        "rollback": false
      },
      {
        "round": "回合 QA-282 · 2026-12-13 · DS-QA-282 DS-DEV-305（通用 DataTable 基建）独立复核 PAS",
        "level": 4,
        "rollback": false
      }
    ],
    "peak_level": 4,
    "last_judged_round": "回合 QA-282 · 2026-12-13 · DS-QA-282 DS-DEV-305（通用 DataTable 基建）独立复核 PAS",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-305",
    "deliverables": [
      {
        "name": "交付-DS-DEV-305-通用DataTable基建-开发.md",
        "mtime": "2026-12-13T01:22:27Z",
        "epoch": 1797124947.5033286,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-282-独立复核-DS-DEV-305-通用DataTable基建-测试质量.md",
        "mtime": "2026-12-13T06:33:36Z",
        "epoch": 1797143616.7576773,
        "qa_order": "DS-QA-282",
        "order_timing": "no_order_file"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
