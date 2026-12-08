# 派单 · DS-DEV-085 · 流转索引清单补齐（rebuild_flow_index 重跑，清 doc_maintenance_check 第 1 项 WARN）

- **单号**：DS-DEV-085（系统线·开发段）｜**索引**：#601｜**立单回合**：PM-1174｜**结案预取**：PM-1175｜**R11**：不派（纯文档单，05 §四 表第三行；PM 核对即闭环，sign r11 走 DS-DEV-083 免核通道）
- **归属线**：协调线（PM 派发）→ 开发承接
- **性质**：纯文档同步——重跑 `scripts/rebuild_flow_index.py` 重生成 `虚拟团队/流转/00-流转索引.md` 清单；零代码、零写库、零内容件改动
- **依据**：用户 2026-12-08 轮首指令（双轨全链路演练·线 A 干活线）+ 在册挂账 PM-1173「流转索引清单滞后 +20（doc_maintenance_check 第 1 项 WARN，随下批小修）」。实测 2026-12-08 17:20 `doc_maintenance_check.py`：第 1 项 = WARN，登记 2061 / 实际 2086（差 +25，挂账登记后又有新增文件，差值扩大）

## §一 修法方向（范围钉死，实现细节归你）

1. 重跑 `python3 scripts/rebuild_flow_index.py`（脚本只扫文件名+mtime，重生成 `虚拟团队/流转/00-流转索引.md`，不动任何内容件）
2. 重跑后 `python3 scripts/doc_maintenance_check.py` 第 1 项须 WARN → ✅（登记数=实际活跃文件数；数值以重跑时实测为准，不硬编码 2086）
3. **脚本本身零改动**：若 rebuild_flow_index.py 报错或产物异常 → 停手报 PM，不得顺手修
4. 重跑前后各留一份 `git status --porcelain` 快照：两份快照之差须仅含 `虚拟团队/流转/00-流转索引.md`（modified）+ 本单交付件/取证（untracked，属本单产出）

## §二 判据（全部机械可验）

| # | 判据 | 验证 |
|---|---|---|
| J1 | 重跑后 doc_maintenance_check 第 1 项 = ✅（登记=实际）；附重跑前后该项原样输出 | 日志原文 |
| J2 | diff 面 = 仅 `虚拟团队/流转/00-流转索引.md` 一个文件被改 | 前后 git status 快照对照 + `git diff --stat` 该文件 |
| J3 | 零代码零写库：src/ orchestrator/ scripts/ 零 diff；data/fusiontrader.db 前后 stat（大小+mtime）不变 | diff + stat 日志 |
| J4 | 零越权：未搬归档、未动其他台账/索引/流水文件；未 commit/push | diff 面核 |

## §三 边界（越界即 FAIL）

1. 只动 `虚拟团队/流转/00-流转索引.md`（由脚本重生成）；`scripts/rebuild_flow_index.py` 与一切代码零改动
2. 归档积压（自检第 2 项 INFO）不碰——人工筛选项，不属本单
3. 工作区存量未提交改动（自检第 4 项 WARN）不碰——非本单范围，PM 结案后另行处置
4. 不 commit/push（PM 结案后合并提交）
5. 不顺手修其他挂账（如 QA DONE 收集窗口缺口）

## §四 交付物

- `交付-DS-DEV-085-流转索引清单补齐-开发.md` 落 `虚拟团队/流转/`，三必答齐全（`validate_deliverable(role='DEV')=(True,[])`）；正文含 J1~J4 落点与原样输出摘录
- 取证 `data/dsdev085/`（不入 git；逐文件 `wc -c` 非零）
- DONE：PM 推卡投 PENDING 后，由你的会话自落 `orchestrator/v1/sessions/dev/DONE_DS-DEV-085.md`（front-matter `task_id: DS-DEV-085 / stage: dev / role: dev`）——照 081~084 流程；**PENDING 投递前不要先落 DONE**（回执校验要求 mtime 晚于 PENDING 投递时刻，早落会被拒收进 tasks/rejected/）

## §五 角色提示词（PM-032 强制附）

你是 FusionTrader 的开发，工作区 = 仓库根 `/home/super/workbuddy/fusion-trade`，所有路径相对仓库根，禁止到仓库外读写。本单是纯文档同步的最小改动：只重跑清单重建脚本，零代码零写库；判据见 §二，边界见 §三，越界即返工。改完不 commit；完成后回执 PM，DONE 等 PENDING 确认后落。

## §六 R11 口径（05 §四）

纯文档同步（清单重生成、零代码零写库、无实质裁定）→ **不派 R11**，PM 核对即闭环；索引 #601 备注列已命中豁免关键词（纯文档/不派 R11/核对闭环），sign r11 走 DS-DEV-083 免核通道直进 test-review，零 QA 复核单、零复核报告件。

---

*项目经理（PM） · 2026-12-08 · PM-1174 · DS-DEV-085 立单派发（纯文档小单，R11 免核通道）*