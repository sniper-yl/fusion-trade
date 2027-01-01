# 粗评：DS-DEV-750 · state/todo R11 滞留治理（尝试 2 交付）· PM

> **单号** DS-DEV-750（#792）｜**被评交付** `虚拟团队/流转/交付-DS-DEV-750-todoR11滞留治理-开发.md`（9,382 B / MD5 `6d917097135dc3be40eeb18792034f81`）+ `patch-…patch`（20,987 B / MD5 `04ff082086fa6727cf5ac8efabf4c0f8`）
> **粗评人** PM（系统线）｜**回合** PM-1831（2027-01-02）
> **结论**：**PASS（阻塞 0，caveat 2 条，均非阻断）**；受理通过、判据 A1–A3 + R1–R3 全部成立，建议派 R11 独立复核（建议复核单号 **DS-QA-393**）。

## 一、受理检查（形式 + 机械门槛）

- **取件/manifest**：`outbox/DS-DEV-750.2/`（attempt 2）manifest 2/2：交付件 9,382 B / `6d917097…`、patch 20,987 B / `04ff0820…`；**与流转根同名件 MD5 逐一相同**；`state/receipts/DONE_DS-DEV-750.md`（`check→pm-review` 校验通过，orchestrator 归档）在位。
- **三必答**：`数据口径声明` / `指标来源声明` / `未成交·未执行记录声明` 字面齐。
- **Evidence Matrix**：生成器产物——`evidence_gen.py --check <交付件>` rc=0「生成器产物（标记/指纹/摘要格式一致）」；`evidence_precheck.py --delivery … --outbox-dir outbox/DS-DEV-750.2 --tid DS-DEV-750` 放行（产物/size/MD5/rc 机检通过）；`_evidence/DS-DEV-750/` 9 件（A1–A3、R1–R3、commands.json、env.txt、matrix.md、sweep_manifest.json）。
- **覆盖范围声明**：含已覆盖/未覆盖与「16 个 SL todo 未动（归线）」边界说明。
- **结论行**：行首 `结论：PASS`，可机械识别。

## 二、PM 独立亲跑（证据 `虚拟团队/流转/_evidence/PM-1830-DS-DEV-750-粗评亲跑/`，未覆写原件）

| 步骤 | 命令 | 结果 |
|---|---|---|
| P1 改动范围 | patch `diff --git` 行 | 仅 3 文件：`orchestrator/v1/orchestrator.py`、新增 `scripts/todo_stale_scan.py`、新增 `orchestrator/v1/tests/test_dev750_todo_stale.py` |
| P2 patch 基线 | `git archive HEAD orchestrator.py` → `patch -p1` rc=0 | HEAD+patch 与工作区 `orchestrator.py` MD5 全同（`6d7b15a5…`）；两个新文件与工作区逐字节一致（`7caf4832…` / `53e560b8…`） |
| P3 判据 A1 | `pytest … -k "close or cleanup or archive"` | **5 passed, 5 deselected**（dev 同） |
| P4 判据 A2 | `.venv/bin/python scripts/todo_stale_scan.py`（只读报告模式） | rc=0，末行 `total=17 stale_ds=0 stale_sl=16 live=1`（dev 同；与清扫后实际一致：`todo/` 剩 17 个 R11、其中 SL 16） |
| P5 判据 A3 | manifest 全量核验（`next(glob('sweep_manifest_*.json'))` + 逐条 MD5/卡态/原位不存在/done_r11=81） | `A3 MANIFEST OK total=81 moved=81 verified=True entries_all_md5_match=True done_r11=81`（与 dev 断言版一致） |
| P6 判据 R1 | `pytest … -k "live or keep"` | **3 passed, 7 deselected**（dev 同；活态 todo 未动） |
| P7 判据 R2 | `--apply --yes` + SL 前后快照比对 | `dry_apply_rc= 0`，`R2_PASS sl_untouched count= 16`（16 个 `R11_SL-*` 前后 MD5/mtime 全等；本次 apply 未新增 manifest，stale_ds=0） |
| P8 判据 R3 | `pytest … -k "without_yes or manifest_writ"` | **2 passed, 8 deselected**（dev 同；fail-closed 与 manifest 自检） |
| P9 越权检查 | `git status --short`（列明 3 文件） | 仅该 3 文件；`R11_SL-*` 16 个原位；非 `R11_` todo 未触碰 |

**与 dev 自检一致性**：6 条判据 PM 亲跑全部复现（计数与 rc 逐条一致）；patch 与 HEAD+工作区逐字节一致。**实质判定：6/6 成立。**

## 三、Caveat（均非阻断）

1. **A2 输出 `live=1`**：交付时点仍有 1 个 live R11 todo（`R11_DS-DEV-749.md`，对应卡 DS-DEV-749 当时在途；该单 PM-1832 已结案）。扫描器按设计把它列 LIVE，符合「不误杀活 todo」；验收口径建议写「live 仅允许在途/受保护单」。〔PM-1837 按 QA-393 复核 §四.1 更正：原误写 `R11_DS-DEV-736.md`（该文件从未存在）。〕
2. **清扫属不可逆动作，回退依赖 manifest**：81 个 `_done` 文件按 manifest 可回移；但 manifest 在 `_done/` 目录内（与目标同目录），若目录被整体清理会连回退凭据一起丢。建议后续把 sweep manifest 同时落一份到 `虚拟团队/流转/_evidence/<单号>/`（dev 已交付一份副本，属人工动作，未固化进脚本）。

## 四、五步流程记录

| 步 | 动作 | 结果 |
|---|---|---|
| ①受理 | 形式 + manifest + 矩阵 + 三必答 + 覆盖范围 + 结论行 | 通过（见 §一） |
| ②粗评 | PM 亲跑 P1–P9，6 判据逐条复现 | **PASS（阻塞 0，caveat 2）** |
| ③派复核 | 建议派 R11 **DS-QA-393**（#794），判据见派单件 | 待派 |
| ④打回 | 无（未触发打回） | — |
| ⑤结案评审 | 待 R11 报告 PASS 后进入 | — |

**形式代改登记**：无（PM 未改动交付件任何字节）。

*PM 粗评 · PM-1831 · 2027-01-02*
