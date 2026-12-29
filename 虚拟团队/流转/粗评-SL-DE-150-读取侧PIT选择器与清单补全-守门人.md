# 粗评：SL-DE-150 · SL-DE-147 遗留收尾：读取侧 PIT 选择器 + 落点清单三要素 + requirements 补登 · 守门人（attempt 4）

> 单号：SL-DE-150（#5077，策略线）｜回合：SL-432｜粗评人：守门人（用户 2026-12-29 指定：attempt4 交付后粗评由守门人做）
> 被评交付件：`虚拟团队/流转/交付-SL-DE-150-读取侧PIT选择器与清单补全-数据工程.md`（9,715 B / MD5 `10acd82e938d755e3dab49972eb6e71e`，outbox/SL-DE-150.4 同稿）
> 本件覆盖本文件 09:35 版 attempt1 粗评（旧版 5,462 B / `eee35be61df56ecd9657d2a200a0767b`），为 attempt 4 重评。
> 结论：**PASS** —— attempt4 为真改（与 attempt1/attempt3 逐字节不同），QA-155 FAIL 三项（F-1/F-2/F-3）全部闭合；放行 R11 复测轮。

## 一、取件指纹

| 件 | size(B) | MD5 |
|---|---|---|
| `虚拟团队/流转/交付-SL-DE-150-读取侧PIT选择器与清单补全-数据工程.md` | 9,715 | `10acd82e938d755e3dab49972eb6e71e` |
| `虚拟团队/流转/patch-SL-DE-150-pit-selector.patch` | 20,413 | `f593c9dd8cfa8500af455f650ab8fd60` |
| `虚拟团队/流转/_queue/outbox/SL-DE-150.4/attach-前视落点清单-终稿.md` | 7,962 | `03954059a744c150abb550e2ed9b93f7` |
| `虚拟团队/流转/派单-SL-DE-150-读取侧PIT选择器与清单补全-数据工程.md` | 12,290 | `11ecfa28f7803e5f0c917dfe0c78e92d` |

> 与 attempt1（交付 `455de22d…` / patch `566713e4…`，17,485 B）及 attempt3（与 attempt1 逐字节相同）均不同；patch 增加 2,928 B。

## 二、守门人独立复测（不复用 DE 自述）

1. **形态门**：`validate_deliverable_head` True、`validate_evidence_matrix` (True, [])、`preclose_integrity_gate` (True, '交付链 tracked + 源码清单核对通过')。
2. **单测实跑**（本会话 `.venv/bin/python -m pytest tests/test_slde150_pit_snapshot.py -q`）：**7 passed in 0.04s**。
3. **patch 干净应用**：`git archive HEAD` 临时副本上 `git apply --check` / `git apply` 均 rc=0，四文件 MD5 与当前工作区一致：`src/data/pit_snapshot.py` `ef181a61…`、`tests/test_slde150_pit_snapshot.py` `7aaa4fc7…`、`web/server.py` `7b0def91…`、`requirements.txt` `5e66867f…`。
4. **代码实读**：`src/data/pit_snapshot.py::select_concept_membership` 已按 `(code, block_code)` 去重（代表行按 `(source_tag, vendor)` 字典序取最小），返回 `vendor_conflict_cnt` / `source_row_cnt` / 每条 `vendor_conflicts`；单测断言 `concept_cnt==1`、`vendor_conflict_cnt==1`、`source_row_cnt==2` 并有 `test_reverse_3b` 无冲突对照。

## 三、对照 QA-155 FAIL 项（F-1/F-2/F-3）

| FAIL 项 | attempt4 闭合证据 | 判定 |
|---|---|---|
| F-1 判据 1 子项 4「同日同 (code, block_code) 多 source_tag 去重为 1」不满足 | selector 去重逻辑 + `test_reverse_3` 断言 `concept_cnt==1`（复跑 7 passed） | ✅ 闭合 |
| F-2 生产影响：web 端点 `concept_cnt` 虚高（bj.920000 修复后=2） | E3：`/api/sector`-style 端点 status=200，bj.920000 as_of=2026-12-28 `concept_cnt=1`、`vendor_conflict_cnt=1`、`source_row_cnt=2`、`vendor_conflicts=2`；`E3_WEB_SMOKE_PASS` | ✅ 闭合 |
| F-3 判据 3「修复后正确值」不成立 | E2：3 code（bj.920000 / sh.600000 / sz.000001）selector 与手工 SQL 逐格 MATCH=True；生产只读复现冲突 46,631 组 / 5,445 codes / 93,262 行，去重后 `concept_cnt=1` | ✅ 闭合 |

## 四、其余判据（派单 §四 判据 1–6）

- 判据 2 / 4 / 5（落点清单三要素、requirements 补 PyYAML/croniter、零越界零写）：交付 §一 对照表 + E4/E5 + `attach-前视落点清单-终稿.md`（7,962 B）齐备；patch 仅 4 文件、无 data/ 改动；本轮零写库。
- 口径注记：当前工作区含 attempt4 代码改动（未提交），结案评审时由守门人按 SL-* 入库规则随交付链一并 commit（close_release 已核通过）。

## 五、结论

**PASS**：attempt4 实质修复 QA-155 三项 FAIL，无新阻断项；无返工要求。放行 R11 复测轮（新取 SL-QA-161 / #5088，被复核件为 attempt4）。

*守门人（本会话） · 2026-12-29 · 粗评 SL-DE-150 attempt4 · PASS*
