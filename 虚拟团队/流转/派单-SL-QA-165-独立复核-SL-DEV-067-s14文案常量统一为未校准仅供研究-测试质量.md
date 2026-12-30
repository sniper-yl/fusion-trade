# 派单：SL-QA-165 · 独立复核 SL-DEV-067 C-1 小改（s14.py 旧文案常量统一为「未校准，仅供研究」）· 测试质量

> **单号**：SL-QA-165（#5096，策略线）｜**台账回合**：SL-471（本回合新立）｜**立单时间**：2026-12-31
> **派发角色**：策略线守门人｜**承接角色**：测试/质量（QA，SL-QA-* 段，票 role=qa / stage=check）｜**优先级**：P0
> **性质**：R11 独立复核（**纯只读**：不写生产库、不改现役源码、不跑回测/OOS、不消耗试验格/R3）
> **被复核单**：SL-DEV-067（#5095，开发交付，C-1 小改）｜**守门人粗评**：PASS（`粗评-SL-DEV-067-C1小改-s14旧文案常量统一为未校准仅供研究-守门人.md`，SL-471）
> **R11 依据**：SL-DEV-067 派单 §一「待本单交付、守门人受理和粗评 PASS 后另取 `SL-QA-*` 号独立派发（不预取）」。

```yaml
conflict:
  writes_tables: []
  reads_tables: [selection_results, signals]
  external_source: ""
  workspace_paths: [".worktrees/SL-QA-165"]
  parallel_ok: true
```

## §零 前置状态核实确认（守门人，2026-12-31 02:50 起）

| 项 | 结果 |
|---|---|
| 索引三源一致 | #5095 SL-DEV-067 索引「已交付/粗评 PASS」/ 台账 SL-471 粗评 PASS / 交付件与粗评件在流转根 |
| 粗评 | PASS（SL-471） |
| 派单件前置机检 | `pre_dispatch_check.sh SL-QA-165` rc=0；`fingerprint_check.py verify-dispatch --tid SL-QA-165` G-4 5/5 |
| 台账水位 | 末回合 SL-471 |

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`SL-QA-165`（票 `_queue/inbox/SL-QA-165.1.md`，领票后核对 attempt）；
2. **角色**：QA（测试/质量），票 role=qa / stage=check；
3. **指针**：本文件；
4. **交付物目录**：`虚拟团队/流转/_queue/outbox/SL-QA-165.1/`（复核报告 + DONE + `_evidence/SL-QA-165/`）；
5. **盖章**：`seal`（机械体检 fail-closed）。

## §二 取件指纹（G-4）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/派单-SL-DEV-067-C1小改-s14旧文案常量统一为未校准仅供研究-开发.md` | 10570 | 1798650132 | `6c8e172134c9c0c6e13dc204e94a7028` |
| `虚拟团队/流转/粗评-SL-DEV-067-C1小改-s14旧文案常量统一为未校准仅供研究-守门人.md` | 3342 | 1798656873 | `81514b20afd827c348f5f628f1a0aad0` |
| `虚拟团队/流转/_queue/outbox/SL-DEV-067.2/交付-SL-DEV-067-C1小改-s14旧文案常量统一为未校准仅供研究-开发.md` | 6058 | 1798656483 | `473ee2dbf65f58f17b314a973bc9c509` |
| `虚拟团队/流转/_queue/outbox/SL-DEV-067.2/patch-SL-DEV-067-1.patch` | 3857 | 1798656337 | `aab71b26292d87e2fbe978b6d4329025` |
| `虚拟团队/流转/_queue/outbox/SL-DEV-067.2/DONE_SL-DEV-067.md` | 255 | 1798656496 | `6da9611ccc41037ee447a3f0737ba6d0` |

## §三 写作用域

只读：不写生产库、不改源码、不写 `data/`、不跑回测/OOS；可建 `.worktrees/SL-QA-165` 独立复跑（基于 clean HEAD `de2dfb70`）。

## §四 必核项（C1–C10，逐条给 PASS/FAIL + 证据）

| # | 判据 | 方法 |
|---|---|---|
| C1 | 封章件形式与指纹独立复算 | outbox `SL-DEV-067.2` 三件 + `_evidence/SL-DEV-067/` 6 件 MD5 复算；DONE 真实性 |
| C2 | patch 对 clean HEAD 独立复跑 | `git worktree add .worktrees/SL-QA-165 HEAD` + `git apply --check` + `git diff --stat`（2 文件 +58/−2 + 新测试 56 行） |
| C3 | A1 常量统一 | `grep -n UNVERIFIED src/scheduler/s14.py` + `grep -n UNVERIFIED_TEXT src/selection/engine.py`（:29 = 「未校准，仅供研究」） |
| C4 | A2 旧文案清零 | `grep -rn "未验证 · 仅供研究参考" src/scheduler/s14.py` → 0 命中 |
| C5 | A3 使用点输出新文案 | 4 处 `verification_status`（:187/:201/:212/:261）+ 单测 |
| C6 | A4 零逻辑影响回归 | 4 个测试文件全绿（`test_s3_selection.py` + `test_sldev066_outlets.py` + `test_sldev066_scoring.py` + `test_sldev067_s14_copy.py`） |
| C7 | A5 导入分支健壮 | `import src.scheduler.s14` 成功 + try/except ImportError 双分支保留 |
| C8 | A6 范围干净 | 2 文件 + 无其他改动 |
| C9 | B1–B3 负向独立复跑 | 4 处 UNVERIFIED 使用点、按值断言（非变体字符串）、清理重建一致 |
| C10 | 独立性声明 | QA 独立复跑，未采信 dev 自证；结论 PASS / PASS_WITH_CAVEAT / FAIL |

## §五 交付物与验收

- `复核报告-SL-QA-165-R11独立复核-SL-DEV-067-s14文案常量统一-测试质量.md`（含 C1–C10 逐条证据 + 结论）；
- `DONE_SL-QA-165.md` + `_evidence/SL-QA-165/`；
- 结论口径：PASS / PASS_WITH_CAVEAT（列 CAVEAT）/ FAIL（列阻塞项）。
