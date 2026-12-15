# 结案评审：DS-DEV-330 · 全自动流转架构 P1~P3 收尾（返工轮）

> 单号：DS-DEV-330　索引 #655　收口单号 **PM-1386**
> 承接角色：开发　R11：DS-QA-307（测试/质量独立复核）
> 评审人：PM（本会话）　评审日期：2026-12-15
> 结论：**结案（放行）** —— C1/C2/C3 文案更正（DS-DEV-332，PM 粗评 PASS）已全部到位；330 代码 + 332 更正稿一次入库。原「有条件结案（代码放行）」为更正前置状态，现前置已消除。
> 【PM-1387 补充】入库以 **332 更正后的工作区**为准；patch sha256 保持 `e59d179d…f327` 不动（QA-307 证据链基线）；E6「逐字节一致」对两份 P1-2 文档自 332 起不再成立，见 §六 末段。
> 前置：QA-305 判 FAIL（PM-1382 回边执行中 → 本单返工轮）

---

## 一、流程链齐备性核对

| 环节 | 证据 | 判据 |
|---|---|---|
| ① 派单 | `流转/派单-DS-DEV-330-全自动流转架构-P1P3收尾-开发.md`（mtime 2026-12-14 17:28:15），台账 PM-1380 | 通过 |
| ② 执行（返工轮） | `流转/交付-DS-DEV-330-全自动流转架构-P1P3收尾-开发.md`（mtime 13:10:53，24036B，原 6280B）+ `流转/DS-DEV-330.patch`（mtime 12:32:40，48530B，38 路径/38 hunk，sha256 `e59d179d34436a9626a9e5554ebd632d0b1646459b0d2c53865161d80484f327`）+ 证据 `data/dsdev330/`（E1/E2/E3/E4/E5/E5b/E8 七件 + manifest） | 通过 |
| ③ 受理检查 | PM-1384 三读一核（索引 #655 / 台账 / 交付件 mtime + patch 指纹三源一致；manifest `sha256sum -c` 全成功） | 通过 |
| ④ PM 粗评 | `流转/粗评-DS-DEV-330-全自动流转架构-P1P3收尾-返工-PM.md`，**PASS**（B1/B2/B3 全归零；附录记录 QA-305 的目录口径混用） | 通过 |
| ⑤ R11 独立复核 | `流转/复核报告-DS-QA-307-独立复核-DS-DEV-330-测试质量.md`（mtime 14:00:23，26138B），**PASS_WITH_CAVEAT**（独立性声明齐备；三个独立 worktree 复跑：base / patch / head） | 通过 |
| R11 回边 | QA-305 FAIL → PM-1382 裁决 + 回边执行中 → 返工轮 → QA-307 复核 → 放行 | 通过 |

## 二、PM 独立复验（不采信自述）

| 项 | 复验命令 | 结果 |
|---|---|---|
| patch 指纹 | `sha256sum 虚拟团队/流转/DS-DEV-330.patch` | `e59d179d…f327`，与 QA-307 记录**逐字符一致** ✅ |
| 新增文件封包 | `grep "new file mode" DS-DEV-330.patch` | `orca_cli.py` / `advance_cron.sh` / 等价性文档 / 删除手册 4 件齐全 ✅ |
| `zcode_bridge.py` 行数 | `git diff --cached --numstat` | **+9 / −36**（交付件声明 +9/−35 → 差 1 行，**纯计数笔误**，见 C3）✅ |
| `orca_cli.py` 行数 | 同上 | **+193**，与交付件声明一致 ✅ |
| `collect_done` 残留 | `grep -c collect_done orchestrator/v1/drill/m6_e2e_drill.py` | **0**（patch 后 / `125f7e3` / `8b63280` 三处均 0）→ 交付件 §五 D-3「`m6_e2e_drill` 对 `collect_done` 历史引用未净空」**与事实不符**；真实残留仅 `m6_e2e_drill.py:74` 等处 fixture 路径串 `DS-DEV-3190`（非 `collect_done` 引用）→ **C2** ✅ |
| CAVEAT-1 口径 | `P1-2-hold_wakeup-deletion-manual.md:12` | 前提表第 1 条仍写「194/198，4 失败为 orca_cli 注册预期后果」——**该口径正是 QA-305 判失真的作废旧 E1**，实测干净基线为 **207 passed + 6 subtests 零失败**；等价性文档亦停留在「advance_cron.sh 待 P1-3 实现」，而 P1-3 本单已交付 → **C1** ✅ |

## 三、验收门槛对照（QA-305 三项阻断 + PM-1382 立法边界）

| 项 | 判据 | R11 实测 | 判定 |
|---|---|---|---|
| B1 | 回归 4 守卫测试归零 | 基线 `orchestrator/v1/tests` **207 passed + 6 subtests** = patch 后 **207 passed + 6 subtests**；4 守卫测试逐项 OK | ✅ 归零 |
| B1 边界 | 不删测试、不放宽其他断言、`PLATFORM_WORDS` 强度不变 | 唯一改动为 PM-1382 授权的**白名单断言扩展**（`zcode_*` + `orca_cli`）；`test_unknown_type_still_placeholder` 样本由 `orca_cli` 置换为 `never_registered`（实测 `adapters/` 下无 `never_registered.py`，仍是真·未知类型，**断言语义未被偷换**） | ✅ 未突破 |
| B1 架构 | 新通道注册的合法路径 | `loader.py:64-80` `_adapter_class()` 以 `importlib.import_module(f"adapters.{typ}")` 动态导入 → `orca_cli.py` 导出 `ADAPTER_CLASS` 是唯一合规路径 → PM-1382「立法死锁（非实现 bug）」判定成立 | ✅ |
| B2 | patch 封包完整 | 38 路径/38 hunk；含 `scripts/advance_cron.sh` + 两份 P1-2 文档；`data/` 按硬规矩 2 以 manifest sha256 + 复现步骤替代 | ✅ 归零 |
| B3 | 证据真实性 | 新 E1/E5 在 clean worktree 产出含 totals；`sha256sum -c` 全成功；QA-305「598/597 不可复现」的指控源于**目录口径混用**（仓库根 `tests/` vs `orchestrator/v1/tests`），PM 已独立双向复跑印证 | ✅ 归零 |
| 越权 | 零越权 | 交付件 §一 影响面声明 + §二 Evidence Matrix + §三 子任务 + §五 D-1~D-5 齐全 | ✅ |

## 四、CAVEAT / 📝 处置

| 项 | 性质 | 处置 |
|---|---|---|
| **C1** | P1-2 删除手册前提表第 1 条口径过时（194/198）+ 等价性文档「advance_cron.sh 待实现」 | **文案层，不阻断代码**，但**列为入库前置**：派 **DS-DEV-332** 纯文档更正单，更正到位后随 330 一次入库。**口径必须改为：干净基线 207 passed + 6 subtests 零失败**——该前提表是 PM 执行删除时的核验依据，写错会误导判断 |
| **C2** | 交付件 §五 D-3 与事实不符（`collect_done` 残留实为 0） | **文案层，不阻断代码**，同为 **DS-DEV-332** 更正范围：D-3 改述为「真实残留为 `m6_e2e_drill.py:74` 等处 fixture 路径串 `DS-DEV-3190`」。如实登记错误比错报残留更可取，**不追责** |
| **C3** | `zcode_bridge.py` 行数笔误（声明 +9/−35，实测 +9/−36） | **纯计数笔误**，同为 **DS-DEV-332** 更正范围：以实测 +9/−36 为准 |
| **📝 C4** | `hold_wakeup.py` 删除 + crontab 第 9 行下线 | **本单明确不执行**；另单待办，前置 = advance_cron.sh 上线后连续 7 天无告警 + PM 确认 |
| **📝** | crontab 第 4 行改指仓库 `scripts/advance_cron.sh`（新链路上线） | **PM 运维动作，另单待办**（QA-307 另单待办②），须在 C4 观察期之前完成 |
| **📝** | `test_k5_dispatched_must_move` 偶发失败 | 已实测在 pristine `5e401c1`（无 330）复现且连续 3 跑通过 → **既有 flaky，非本单**，台账 PM-1383 已登记 |
| **📝** | 真实昼夜运行取证 | 沿用 DS-DEV-319 结案 C2 挂账，C4 观察期一并补 |

## 五、Git 结案四字段（§十 锁定）

| 字段 | 值 |
|---|---|
| 单号 | DS-DEV-330（索引 #655） |
| 分支 | master |
| 文件范围 | 330 patch 38 路径对应的代码与文档改动（`orchestrator/v1/adapters/orca_cli.py` +193、`orchestrator/v1/config/agents.yaml` +3、`orchestrator/v1/wakeup.py` +2、`orchestrator/proto/zcode_bridge.py` +9/−36、`orchestrator/v1/orchestrator.py`、`orchestrator/v1/tests/test_adapters.py`、`orchestrator/v1/tests/test_zcode_adapters.py`、`scripts/advance_cron.sh`、`orchestrator/v1/state/done_inbox/*.json` 29 件删除、`虚拟团队/流转/P1-2-*.md` 两份）+ `流转/DS-DEV-330.patch` + 交付/粗评/复核单/复核报告/本结案评审五件 + 共享索引/台账 |
| 禁入 | `data/`（硬规矩 2） |

## 六、结论

**结案（放行）**。QA-305 三项阻断 B1/B2/B3 全部归零，PM-1382 授权的立法边界未被突破、越权为零、零平台回归。QA-307 的 PASS_WITH_CAVEAT 中三项均为**文案/计数层**，不涉及代码正确性与回归结论。

**入库前置已消除**：C1/C2/C3 三处文案更正由 **DS-DEV-332** 完成，PM 粗评 **PASS**（索引 #657 结案；派单四处 + 联动自洽两处全部落盘，A1~A6/B1~B5 全过）。理由同 DS-DEV-331 的 C1：交付物是 PM 与运维执行时的核验依据，错的口径会误导后续判断（删除手册前提表尤其）。330 代码 + 332 更正稿**一次入库**。

**E6 后续差异登记（PM-1387 裁定）**：332 更正后工作区两份 P1-2 文档与 `DS-DEV-330.patch` 内同名文档逐字节不一致（patch 内仍为更正前旧口径 194/198、「待 P1-3 实现」）。成因 = 330 交付（13:10，E6 当时成立）与 332 更正（14:40）先后关系 + A6「patch sha256 不变」硬约束。PM 裁定：**入库以工作区更正版为准；patch sha256 保持 `e59d179d34436a9626a9e5554ebd632d0b1646459b0d2c53865161d80484f327` 不动**（QA-307 证据链基线）；该差异定性为**后续更正造成的文档差异，非 330 代码回归、非 E1/E5 证据失真**。详见 `粗评-DS-DEV-332-交付文案口径更正-C1C2C3-PM.md` §四。

**入库后仍不等于「已切换」**：新链路上线（crontab 第 4 行改指仓库脚本）与 C4 旧链路下线是两个独立运维动作，前置为连续 7 天无告警 + PM 确认。

---

*PM（本会话） · 2026-12-15 · DS-DEV-330 返工轮结案评审：**结案（放行）**（原「有条件结案」前置由 DS-DEV-332 消除，PM 粗评 PASS）；E6 后续差异按 PM-1387 裁定登记；C4 与 crontab 第 4 行改指归另单待办。*
