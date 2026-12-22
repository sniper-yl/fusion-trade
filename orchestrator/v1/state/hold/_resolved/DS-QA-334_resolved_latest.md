# HOLD：DS-QA-334（索引 #683）

- 时间：2026-12-22T13:35:41Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 读③ 索引「结案」但流转区无 交付-/裁定-/架构判定-DS-QA-334*.md

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 683,
    "section": "DS",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-QA-334**（PM 派·系统线 R11 独立复核 DS-DEV-353：因子准入账务口径根治 O-1 is",
    "remark": "【PM-1533 派单】被复核单 **#682 DS-DEV-353**（受理检查 PM-1533 **通过**→粗评 PM-1533 **PASS**，PM 自查非独立复核）。本单 **B1–B6**：**B1**（必做·最易「测试自证」的一条）**独立建空库**验 A1/A2/R5——须自建 `init_schema` 与生产库只读 URI（`mode=ro`）逐列对拍 `PRAGMA table_info`（`factor_validation_results` 29=29、`custom_factor_registry` 4=4 含 `holding_period`）、幂等连跑两次；**不得只跑**开发自带 `test_ds_dev_353_admission_caliber.py`；口径陷阱：派单写 30 列、实测 **29** 列，以实测为准并独立复核差异归因；**B2**（必做）**自造「静态 gate1 + N 条滚动」多行共存库**验 A3/O-1 消费侧唯一确定（恰一行 / `as_of` 前视过滤 / `window_end IS NULL` 不消费 / h5-h20 互斥）；AR-068 §二 Q2 权威：**不改 is_latest 唯一性约束**、多行共存合法 → **不得**实现表内每因子唯一；**B3**（必做）**独立建空库**验 A5 + R1/R2/R3（registry 无行→pending、040/144 `passed=1` 且 registry 无二者→不计入 admitted 且 `passed` 原值未改写、registry 有行→admitted、caveat 含 `not calibrated`→仍 pending 且 caveat 前置；返回值词表仍只 `admitted`/`pending`）；**B4**（必做·数字时效性）生产库只读亲核 + 独立复现归因——`is_latest=1 AND passed=1` 现为 **0** 行（id 1335/1336/1337 `passed=1` 但 `is_latest=0`），派单 §二-F1/交付件引用的「3 行」**已过期**，归因指向 **DS-DE-299**（#688）2026-12-22 17:17 写生产库降级（其 R11 = DS-QA-337，PASS_WITH_CAVEAT），须用写前快照 `data/backup_dsde299_20261222_171253.db` 独立对拍；**B5**（必做）A7 反查 `grep -rn UNIQUE src/ --include=*.py` 须 **0 命中** + 零写库（mtime `2026-12-22 14:03:29` / size `4,703,735,808` 对拍）+ 零越权（无写库 / 无索引台账改动 / 未 apply patch / 未碰 `SL-*`）；**B6**（必做）全量回归独立复跑（`.venv/bin/python -m pytest tests -q --tb=no -rf -p no:cacheprovider`；系统 `python3` 无 pytest）确认 **新增失败 = 0**（PM 四轮实测 23/586/1/0，须 `sed 's/ - .*$//'` 归一化后比，交付件 §七-2 已自曝对比脚本缺陷），并**独立归因**落在本单改过测试文件的 3 条失败（`test_factor_weight_adaptive` 2 条缺 `data/dsdev013/scores_before.json` / web 缺 `factor_weights_snapshot` 路由、`test_window_end_caliber::test_C5` 断言 `as_of=2026-09-01` h5 应空）；**观察项 O-1~O-4**：`validation_reader` 未接入既有消费方（字面通过 A3，「统一」语义未落地，须判是否另立单）、生产库返回 `pending` 归因 caveat 前置（勿误判缺陷）、生产库 `window_end IS NOT NULL` 现 **604** 行（`b3_pointintime` 597）与旧「12 行」差异（`test_C5` 期望值该由谁更新）、O-4 待 `SL-AR-037`(#5034)+`SL-QA-131`(#5035) 后另立 **DS-DE-298**；**回执双件**：须 `sessions/qa/DONE_DS-QA-334.md`（`stage: check`/`role: qa`）+ `sessions/qa/DONE_DS-DEV-353.md`（`stage: test`/`role: qa`）——缺被复核侧回执致骨架 stage 复合键错配。｜【PM-1539 结案】R11 报告 19,723 B / 21:14，PASS_WITH_CAVEAT，B1–B6 全过，三必答/红线/可复跑证据齐；QA 单走 D3 文档裁定通道（与 PM-1507/PM-1538 同构），卡片由 advance 依索引对齐推 done。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-QA-334",
    "rounds_mentioning": 10,
    "evidence_level": 5,
    "judged_rounds": [
      {
        "round": "回合 · PM-1535 · 2026-12-22 · DS-DEV-353 粗评 PASS（受理检查通过 + 派 R11 DS-QA-33",
        "level": 3
      },
      {
        "round": "回合 · PM-1536 · 2026-12-22 · DS-QA-334 立项派发（对 DS-DEV-353 的 R11 单 · O1O2",
        "level": 1
      },
      {
        "round": "回合 · PM-1539 · 2026-12-22 · 批次一结案：DS-QA-334(#683)+DS-DEV-353(#682) / D",
        "level": 5
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 · PM-1536 · 2026-12-22 · DS-QA-334 立项派发（对 DS-DEV-353 的 R11 单 · O1O2",
        "level": 1,
        "rollback": false
      },
      {
        "round": "回合 · PM-1539 · 2026-12-22 · 批次一结案：DS-QA-334(#683)+DS-DEV-353(#682) / D",
        "level": 5,
        "rollback": false
      }
    ],
    "peak_level": 5,
    "last_judged_round": "回合 · PM-1539 · 2026-12-22 · 批次一结案：DS-QA-334(#683)+DS-DEV-353(#682) / D",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-QA-334",
    "deliverables": [],
    "reports": [
      {
        "name": "复核报告-DS-QA-334-DS-DEV-353因子准入账务口径O1O2-测试质量.md",
        "mtime": "2026-12-22T13:14:29Z",
        "epoch": 1797945269.614714,
        "qa_order": "DS-QA-334",
        "order_timing": "ok",
        "order_file": "派单-DS-QA-334-DS-DEV-353因子准入账务口径O1O2-R11独立复核-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
