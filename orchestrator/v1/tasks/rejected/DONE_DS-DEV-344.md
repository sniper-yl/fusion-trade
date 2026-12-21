---
task_id: DS-DEV-344
role: dev
---

# DONE · DS-DEV-344 · 三读回退棘轮主语排除修复

> **单号**：DS-DEV-344　**索引**：#671　**台账回合**：DEV-092（本回合）
> **派发角色**：PM　**承接角色**：开发　**派发时间**：2026-12-19
> **优先级**：P1（三读一核回退棘轮「他单回退误判本单回退」修复）
> **R11 适用**：是（three_read.py 代码改动 + 新增测试）→ **预取 DS-QA-322**（dev 不代判）
> **交付件**：`虚拟团队/流转/交付-DS-DEV-344-三读回退棘轮主语排除修复-开发.md`
> **patch**：`虚拟团队/流转/patch-DS-DEV-344-三读回退棘轮主语排除修复.patch`
> 　MD5 `3d65e2260a9ab0317c5186ba87038461`
> 　SHA256 `570d3722dd14b0a8263c9bea4b5dbac7538228635c9c5c7ab9958cf0384a06d0`
> **改动面**：2 文件——`orchestrator/v1/three_read.py`（+106/−4）+ `orchestrator/v1/tests/test_three_read_344.py`（+108，新增）
> **基线**：`f9ba9b8`（patch 在该基线 worktree `APPLY_CHECK_OK`）；工作区 PM 主仓就地完成（先例 DS-DEV-329）

---

## 一、交付内容

修复 `_is_genuine_rollback(block, tid)` 的回退主语归属判定（A7 确定性文本，禁语义推理）：

- **核心**：新增 `_RB_COMPOUND_RE`（中文复合词内回退词，如任务名「三读回退棘轮」→ 不算回退事件，A4-b/B6）、`_RB_REF_RE`（引用行「依据/复核报告/裁定…」他单号是引用来源，A4/B2）；`_compound_at`/`_standalone_rb` 辅助；docstring 编号 DS-DEV-079→344。
- **证据汇总**：正文 `body_own`/`body_other` 分离，**本单真回退证据优先于他单证据**（修草案 early-return 遮蔽缺陷）；标题/署名回退词前最近任务号判主语，省略主语保守 True。
- **接线**：`read_ledger` 的 `_rb` 判定改调 `_is_genuine_rollback(block, tid)`；block 增 `rollback_lines` 字段与累积。
- **测试**：`tests/test_three_read_344.py` 10 例——A1–A4/B1–B6 + A6 集成。

## 二、取证摘要

- **双向运行证据**：基线 f9ba9b8（无该函数）→ 10 tests `FAILED (failures=1, errors=9)`；基线应用 patch 后 → `Ran 10 tests OK`；当前工作区 → 10/10 OK。
- **A1 集成**：`read_ledger('SL-AR-031')` evidence_level=5，SL-330 rollback=False；`three_read.py SL-AR-031 5021` → `ok=True, reasons=[]`。
- **A5 零回归**：干净基线 315 tests / 7 failures（环境基线）；修复后 325 tests / 7 failures（同款环境项），零新增红。**本会话 21:15 干净环境复跑：325 tests OK（零失败）**，7 项环境基线未触发（交付件 E7）。
- **A6 零级联**：subject_level/read_index/r11_exempt 对拍 md5 均 `6a4f711a…` 逐字节一致。
- **patch 可应用**：基线 worktree `APPLY_CHECK_OK`，应用后新测试 10/10 OK。

## 三、边界与后续

- 未判 gate、未改索引状态、未写复核报告、未消耗 R3、未触 OOS；未改 `ROLLBACK_RE` 词表/`subject_level`/`read_index`/`r11_exempt`/`state_map.py`/`justified_exceptions.json`。
- 未 git add/commit（仅临时 add 测试文件生成 patch 后已 `git restore --staged`）；提交归 PM（派单 §四.4）。
- **下一步**：PM 受理 → 粗评 → 派 DS-QA-322 独立复核 → 结案（索引 #671 由 PM/守门人写）。

*开发（本会话） · 2026-12-19 · DS-DEV-344 交付完成*
