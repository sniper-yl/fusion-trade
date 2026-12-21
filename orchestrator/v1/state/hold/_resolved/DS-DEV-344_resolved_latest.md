# HOLD：DS-DEV-344（索引 #671）

- 时间：2026-12-20T04:30:02Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 待复核(3) ≠ 台账证据级 2（末判回合：回合 DEV-093 · 2026-12-20 · DS-DEV-344 返工交付补正（PM-1473 三项到齐）· 开发）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 671,
    "section": "DS",
    "status_raw": "**待复核**",
    "status_word": "待复核",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-344**（三读回退棘轮主语排除修复：`three_read.read_ledger` 回退判定按主语",
    "remark": "【PM-1468 派单·用户 2026-12-19 转交 dsh 桥侧《80 治理提交》提示词】现象：SL-AR-031 因 SL-330 标题含「撤回」被回退棘轮误判、证据级 5→1 长期 drift；草案（PM 主仓工作区未提交，+68/−4，MD5 c4ef5aca…）已解 031（只读 check ok=True、证据级 5），但 PM 探针发现遮蔽缺陷（标题本单真回退 + 正文行含他单号 → 误判 False）与 docstring 误标 DS-DEV-079，须修后交付；全量测试基线 324 passed；R11 预取 DS-QA-322、收口预取 PM-1469；派单 `流转/派单-DS-DEV-344-三读回退棘轮主语排除修复-开发.md`；【PM-1470 受理检查+粗评：**PM打回-回到执行中**（回边表第 1 行·派单方打回·需重新派原承接角色继续全链）】dev DEV-092 交付（21:19）；PM 亲核通过项：patch 与 `f9ba9b8→工作区` 逐字节等价（`git apply --reverse --check` 通过、基线正向应用通过）、全量 pytest 334 passed / 10 subtests / 0 失败、A1 真实形态达成（SL-AR-031 证据级 1→5、SL-330 回合 `rollback=False`）、A6 零级联（改动仅在 `_is_genuine_rollback`/`read_ledger`）。粗评**不成立**四点（均可复现，反例见台账 PM-1470）：① A2 削弱旧重置——真实台账 `回合 PM-1183`「DS-DEV-086 …回退执行中返工」是本单真回退，修复后不再重置（复合词判定把「后回退执」当词组跳过），回边表标准词形态被吞，属安全侧倒退；② A4-b/B6 未达——派单回合 PM-1468 在真实台账上仍 `rollback=True`（标题括号内「回退判定」非复合词过闸 + 正文 6 条含回退词行按省略主语计本单），且交付件未按要求给出 `read_ledger(\"DS-DEV-344\")` 对账输出；③ A4 次序未守——标题本单真回退 + 正文非引用行他单回退 → 判 False，遮蔽仍在（与 ①② 同源：判定次序为 正文本单 > 正文他单 > 标题）；④ 三源一致不符——台账 DEV-092 记录交付件 MD5 `31c0f477…`，实件 `41b6cfb9…`（8171 B / 21:19:00）。返工要求与反例清单见台账 PM-1470；R11（DS-QA-322）暂缓未派，本单不进入待复核；【PM-1473 返工亲核 12-20】代码达标（真实台账 A2 真回退 `PM-1183`→rollback=True、B6 任务名 `PM-1468`→False、A1 他单 `SL-330`→False 且 SL-AR-031 证据级 5；patch==工作区、15 测试 / 339 passed 实测）——**但交付不全暂缓受理**：缺 `DONE_DS-DEV-344.md`、缺新 DEV-093 回合（仅在已拒收 DEV-092 追加更正段）、`unit_after/full_suite_after` 仍为返工前旧件且交付件自记 MD5 `8f457e71`≠实件 `9ec72852…`；补正三项到齐即受理→粗评→派 R11【PM-1476 受理+粗评+派复核 DS-QA-322】dev DEV-093 三项补正到齐（DONE 归档 11:56:50>PENDING 22:44；unit_after f22e73ca/pytest_after 99d416d5/full_suite_after 63a4362f 登记=实测；交付件重签 0ad380ad=12387B 实件；three_read 现场刷新至 bc256f56/+121−5 且 patch==工作区 reverse-check OK、全量 360 passed、15 专项全过）；PM 真实台账亲跑 A2 PM-1183=True、B6 PM-1468/1470/1471=False/True/True、A1 SL-330=False+证据级 5 全过；已派复核 DS-QA-322（独立复核派发 DS-QA-322，派单 `流转/派单-DS-QA-322-DS-DEV-344-三读回退棘轮修复-R11独立复核-测试质量.md`），卡转 test 等 QA 报告+test 段 DONE",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-344",
    "rounds_mentioning": 11,
    "evidence_level": 2,
    "judged_rounds": [
      {
        "round": "回合 PM-1468 · 2026-12-19 · DS-DEV-344 派单：三读回退棘轮主语排除修复（read_ledger 回退判定跨",
        "level": 1
      },
      {
        "round": "回合 DEV-092 · 2026-12-19 · DS-DEV-344 交付 · 三读回退棘轮主语排除修复（开发）",
        "level": 2
      },
      {
        "round": "回合 PM-1470 · 2026-12-19 · DS-DEV-344 粗评不成立，退回执行中（反例 4 条；台账记录 MD5 与实件不符",
        "level": 2
      },
      {
        "round": "回合 PM-1471 · 2026-12-19 · DS-DEV-344 返工单派发（退回执行中原承接角色续链）· PM",
        "level": 2
      },
      {
        "round": "回合 PM-1473 · 2026-12-20 · DS-DEV-344 返工亲核：代码达标但交付不全（缺 DONE / 缺 DEV-093",
        "level": 2
      },
      {
        "round": "回合 DEV-093 · 2026-12-20 · DS-DEV-344 返工交付补正（PM-1473 三项到齐）· 开发",
        "level": 2
      },
      {
        "round": "回合 PM-1476 · 2026-12-20 · DS-DEV-344 受理+粗评成立签批，派 R11 DS-QA-322（卡转 test",
        "level": 3
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1468 · 2026-12-19 · DS-DEV-344 派单：三读回退棘轮主语排除修复（read_ledger 回退判定跨",
        "level": 1,
        "rollback": false
      },
      {
        "round": "回合 DEV-092 · 2026-12-19 · DS-DEV-344 交付 · 三读回退棘轮主语排除修复（开发）",
        "level": 2,
        "rollback": false
      },
      {
        "round": "回合 PM-1470 · 2026-12-19 · DS-DEV-344 粗评不成立，退回执行中（反例 4 条；台账记录 MD5 与实件不符",
        "level": 2,
        "rollback": true
      },
      {
        "round": "回合 PM-1471 · 2026-12-19 · DS-DEV-344 返工单派发（退回执行中原承接角色续链）· PM",
        "level": 2,
        "rollback": true
      },
      {
        "round": "回合 PM-1473 · 2026-12-20 · DS-DEV-344 返工亲核：代码达标但交付不全（缺 DONE / 缺 DEV-093",
        "level": 2,
        "rollback": false
      },
      {
        "round": "回合 DEV-093 · 2026-12-20 · DS-DEV-344 返工交付补正（PM-1473 三项到齐）· 开发",
        "level": 2,
        "rollback": false
      }
    ],
    "peak_level": 3,
    "last_judged_round": "回合 DEV-093 · 2026-12-20 · DS-DEV-344 返工交付补正（PM-1473 三项到齐）· 开发",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-344",
    "deliverables": [
      {
        "name": "交付-DS-DEV-344-三读回退棘轮主语排除修复-开发.md",
        "mtime": "2026-12-20T04:06:23Z",
        "epoch": 1797739583.8250785,
        "prefix": "交付-"
      }
    ],
    "reports": [],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
