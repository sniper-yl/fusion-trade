# 派单：DS-QA-188 · DS-DEV-052 独立复核（骨架生产化任务2·DONE 只校验）

- 线别：系统线 · 角色：测试/质量 · 索引 #539 · 派发回合 PM-944
- 依据：PM-944 粗评 PASS（代码改动：新增 v1bridge.py + 修改 safeio/orchestrator/three_read + test_done_guard 12 用例，公共条款 §四必派 R11）
- 复核对象：`交付-DS-DEV-052-骨架生产化任务2-DONE只校验-开发.md`（2026-12-03 13:06，台账 DEV-049）+ `粗评-DS-DEV-052-骨架生产化任务2-DONE只校验-PM.md`（PM 自查，非独立复核）
- 取证目录：`data/dsdev052/`（11 件 14,868B）

## §一 复核范围

1. **E1 DONE 代写路径清零（核心）**：独立 grep `orchestrator/v1/*.py` 生产模块——凡写操作目标为 `DONE_*.md` 的代码路径=0；`v1bridge.py:130` 写 `state/done_inbox/<id>.json`（骨架自身收取流转记录，校验通过后产物）属合规——QA 独立判定该语义边界是否成立
2. **E2/E3/E4 活体独立复跑**：`bash tests/run_evidence_task2.sh`——执行方落盘→收取推进 / 缺失 hold 不伪造 / 校验不过三连拒收
3. **E5 原型不继承**：proto/zcode_bridge.py `done_path.write_text` 命中对照 v1 同型=0；proto mtime 零变化
4. **safeio 守卫代码实读**：DONE_* 绝对禁写（L43-46）+ guard_move 移动语义分离（L68）+ violations.jsonl 留痕——**C1 活体双拒复跑**
5. **单测独立复跑**：`python3 -m unittest test_state_map test_done_guard`（27 用例，含任务1 全 16）
6. **⚠️ 重点抽验（交付遗留 1）**：three_read 读②口径由「历史峰值」校正为「末回合结论」——QA 用多批分单号（DS-DE-256：A/B/C 批多回合 / DS-DE-257：驳回+重做回合）独立核验两口径结论一致性与校正正确性
7. **x1 制度前提回归**：权威三件（索引/台账/流水）md5 全程零变化
8. **x2 任务1 回归**：真单 #535/#538 三源一致对齐结案→done
9. **取证时序**：交付 mtime 13:06:39 > 派单 12:33；三必答齐

## §二 复核约束

- 只读连库/只读权威三件；活体复跑限 v1 内 fixture（不碰真实索引）
- 结论须经测试/质量独立复跑，不采信交付件与 PM 粗评自述
- 复核报告落盘后，由 PM 结案评审

*PM · 2026-12-03 · PM-944 · DS-QA-188 · DEV-052 独立复核*
