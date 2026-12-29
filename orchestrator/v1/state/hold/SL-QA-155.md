# HOLD：SL-QA-155（索引 #5080）

- 时间：2026-12-29T11:45:07Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 4（末判回合：回合 SL-429 · 2026-12-29 · SL-QA-159 复核通过 + SL-QA-155 复核通过 + SL-DE-153 复）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 5080,
    "section": "SL",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**SL-QA-155**（测试/质量·SL-DE-150 读取侧 PIT 选择器/清单补全/requirements ",
    "remark": "守门人（本会话）2026-12-29 预取（随 #5077；独立派单件待主体交付并粗评放行后落盘，未唤醒）。R11 必核：selector step-function 语义五夹具（无未来行/t 早于最早快照→available=false/同日去重）；`web/server.py:2705-2714` 修复前后对比；落点清单三要素机械 grep；requirements diff 两行；patch 空树可应用；零越界。 ；2026-12-29 SL-416 随 #5077 粗评放行唤醒：派单件 `派单-SL-QA-155-独立复核-SL-DE-150-读取侧PIT选择器与清单补全-测试质量.md`（4,402 B / MD5 `4ea5aa0cff9cef36c2f55c5d52bf5858`）；票 inbox/SL-QA-155.1.md。 ；2026-12-29 10:33 R11 报告落盘（outbox/SL-QA-155.2/ 与流转/ 同稿，11,193 B / `501d2efb0f185e7f0cb6450341b67ac0`），结论 FAIL（判据 1 子项 4、判据 3、§三-B 门槛 3 不通过）；复核单本身成立 → 复核通过；触发 #5077 R11 FAIL 打回，复测轮另派。 ；2026-12-29 SL-426 close 闸门驳回（形式补正）：复核报告第 40 行标题 `## 三、Evidence Matrix（…）` 缺精确字面 `## Evidence Matrix`，E1–E5 七列与结论 FAIL 不动；退回补正件 `退回补正-SL-QA-155-复核报告证据矩阵标题取式-守门人.md`（2,592 B / `c82cd69df051ef9f89ea3a78cb7600e7`）；出票 `inbox/SL-QA-155.3.md`（qa/dev/P0/attempt=3）；同型第 2 例（首例 SL-DE-152）上报 PM。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "SL-QA-155",
    "rounds_mentioning": 7,
    "evidence_level": 4,
    "judged_rounds": [
      {
        "round": "回合 SL-416 · 2026-12-29 · SL-DE-150.1 受理检查 + 粗评 PASS（放行 R11）+ SL-QA-155",
        "level": 3
      },
      {
        "round": "回合 SL-418 · 2026-12-29 · SL-QA-155 复核通过（R11 FAIL）+ SL-DE-150 R11 FAIL ",
        "level": 4
      },
      {
        "round": "回合 SL-419 · 2026-12-29 · SL-QA-156 已派发（受理核出 Evidence Matrix MD5 列 5/5 ",
        "level": 4
      },
      {
        "round": "回合 SL-426 · 2026-12-29 · SL-QA-155 close 闸门驳回打回执行中（形式补正）+ SL-DE-153 证据",
        "level": 2
      },
      {
        "round": "回合 SL-429 · 2026-12-29 · SL-QA-159 复核通过 + SL-QA-155 复核通过 + SL-DE-153 复",
        "level": 4
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 SL-416 · 2026-12-29 · SL-DE-150.1 受理检查 + 粗评 PASS（放行 R11）+ SL-QA-155",
        "level": 1,
        "rollback": false
      },
      {
        "round": "回合 SL-418 · 2026-12-29 · SL-QA-155 复核通过（R11 FAIL）+ SL-DE-150 R11 FAIL ",
        "level": 4,
        "rollback": false
      },
      {
        "round": "回合 SL-419 · 2026-12-29 · SL-QA-156 已派发（受理核出 Evidence Matrix MD5 列 5/5 ",
        "level": 4,
        "rollback": false
      },
      {
        "round": "回合 SL-426 · 2026-12-29 · SL-QA-155 close 闸门驳回打回执行中（形式补正）+ SL-DE-153 证据",
        "level": 2,
        "rollback": true
      },
      {
        "round": "回合 SL-429 · 2026-12-29 · SL-QA-159 复核通过 + SL-QA-155 复核通过 + SL-DE-153 复",
        "level": 4,
        "rollback": false
      }
    ],
    "peak_level": 4,
    "last_judged_round": "回合 SL-429 · 2026-12-29 · SL-QA-159 复核通过 + SL-QA-155 复核通过 + SL-DE-153 复",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "SL-QA-155",
    "deliverables": [
      {
        "name": "复核报告-SL-QA-155-独立复核-SL-DE-150-读取侧PIT选择器与清单补全-测试质量.md",
        "mtime": "2026-12-29T09:15:37Z",
        "epoch": 1798535737.906937,
        "prefix": "复核报告-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-SL-QA-155-独立复核-SL-DE-150-读取侧PIT选择器与清单补全-测试质量.md",
        "mtime": "2026-12-29T09:15:37Z",
        "epoch": 1798535737.906937,
        "qa_order": "SL-QA-155",
        "order_timing": "ok",
        "order_file": "派单-SL-QA-155-独立复核-SL-DE-150-读取侧PIT选择器与清单补全-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
