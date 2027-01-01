# 粗评：DS-QA-393 · R11 独立复核 DS-DEV-750（state/todo R11 滞留治理，attempt 2）（PM 亲跑）

- 单号：DS-QA-393｜索引 #794｜被复核单：DS-DEV-750（#792，attempt 2）｜粗评回合：PM-1837（2027-01-02）｜承接角色：测试质量｜粗评人：PM
- 交付：outbox `DS-QA-393.1`（attempt 1，manifest 1/1）
- 结论：**PASS（阻塞 0）**；复核结论 `PASS_WITH_CAVEAT`（阻塞项 0）经 PM 亲跑抽查成立；C1–C8 实质全成立，C4 派单期望单号误已由 QA 记录并由 PM 更正粗评，C6 摘要行两处哈希为笔误（以 E6 为准），均不阻断。

## 一、机器门槛（PM 实测）

| 项 | 实测 | 结果 |
|---|---|---|
| manifest 对齐 | outbox 复核报告 25,769 B / `54a411b744a9c202cf1cc8e786b38e55`；与流转根同 MD5 | ✅ |
| evidence_gen --check | rc=0（生成器产物，标记/指纹/摘要一致） | ✅ |
| evidence_precheck | 放行：Evidence Matrix 逐项产物/size/MD5/rc 机检通过 | ✅ |
| 交付件首行 | `# 复核报告：DS-QA-393 · R11 独立复核 DS-DEV-750（state/todo R11 滞留治理，attempt 2）· 测试质量` | ✅ |
| 结论行 | 行首 `结论：PASS_WITH_CAVEAT（阻塞项 0；C1–C8 实质全成立；派单 C4 期望活态单号有误 + 复核时点生产态漂移，见 §四）`（受理检查识别 L3） | ✅ |
| 三必答 | 数据口径声明 / 指标来源声明 / 未成交·未执行记录声明 均在场 | ✅ |
| 证据矩阵 | E1–E8 连续 + `解释器` 七列行（3.14.10）；`_evidence/DS-QA-393-R11/` E0–E8 齐全 | ✅ |

## 二、PM 亲跑（粗评）

| 项 | PM 实测 | 与 QA 报告一致 |
|---|---|---|
| 工作文件指纹 | orchestrator.py 85,557 B / `6d7b15a5…`；todo_stale_scan.py 7,245 B / `7caf4832…`；test_dev750_todo_stale.py 10,742 B / `53e560b8…` | ✅ 与 C1 一致 |
| 单测 | 全文件 10 passed；`-k "close or cleanup or archive"` 5 passed / 5 deselected；`-k "live or keep"` 3 passed / 7 deselected | ✅ 与 C3 一致 |
| 扫描输出 | `todo_stale_scan.py` rc=0：`total=18 stale_ds=0 stale_sl=16 live=2`（LIVE=R11_DS-DE-301.md→DS-DE-301、R11_DS-DEV-750.md→DS-DEV-750，均 card:test 未被移动） | ✅ 与 C4 一致（live 数随在途变化） |
| 清扫 manifest | `_done/sweep_manifest_20270102-002337.json`：total=81 moved=81 verified=true；81/81 条 md5+size 与 `_done/` 实物逐一相符；manifest 自身 MD5 `43032d5e69f9c48c0cf50d5ac8569873` 与 `_evidence/DS-DEV-750/sweep_manifest.json` 一致；`_done/` R11 计 82 | ✅ 与 C5 一致 |
| SL 不动 | todo 根 `R11_SL-*.md` 16 件内容合计 MD5 `875aa8d65fac2496a36019ebd99584a1`（与 E6 同源） | ✅ 与 E6 一致 |
| patch 基线 | 干净 HEAD 导出 + `patch -p1 --dry-run` rc=0（3 文件）；应用后与工作区 3 文件 `cmp` 逐字节一致 | ✅ 与 C2 一致 |
| 改动边界 | `git diff --cached` 空；`git diff -- data/` 空；QA 未 add/commit | ✅ 与 C8 一致 |

## 三、与 QA 报告逐项核对

- C1 产物/指纹：PASS（manifest 2/2、DONE、证据 10 件、工作文件指纹）— PM 亲跑一致。
- C2 patch 基线与范围：PASS（HEAD 导出 `patch -p1`，3 文件，与工作区全等）— PM 亲跑一致。
- C3 单测：PASS（5/5、3/7、10 passed）— PM 亲跑一致。
- C4 扫描与 LIVE 归类：**实质 PASS**；派单期望「LIVE=1 项 `R11_DS-DEV-736.md`（user_pause）」与实物不符（该文件从未存在），交付时点实际 LIVE 为 `R11_DS-DEV-749.md`（当时在途）。QA 如实记录并判实质 PASS，处理恰当。
- C5 清扫 manifest 全链：PASS（唯一 manifest、81/81、`_done` 副本同 MD5、`_done` R11=82=81+749 结案回收）— PM 亲跑一致。
- C6 SL 不动与沙箱幂等：PASS（E6 沙箱 `--apply --yes` 零移动零新 manifest；SL 16 内容 `875aa8d6…`、mtime 清单 `6d433c0a…`）— PM 亲跑 SL 内容哈希一致。
- C7 失态 fail-closed / C8 范围：PASS（QA 报告记录，PM 未逐条复跑，范围类与 PM 亲跑 C2/C8 互证）。
- 形式项：报告 25,769 B 与 manifest 一致；粗评/派单/复核报告三件均须 tracked（结案前随提交入库）。

## 四、Caveat 与 PM 处置

1. **报告 §一 C6 摘要行两处哈希笔误**：写「SL 16 件内容合计 MD5 `03a354a5…`、mtime 清单 `8fca1abc…`」，而 E6 实测为 `875aa8d6…` / `6d433c0a…`（§三 C6 正文与 E6 一致，PM 复算亦为 `875aa8d6…`）。属摘要抄录笔误，不影响 C6 结论，以 E6 为准；不阻断。
2. **C4 派单期望单号有误**（`R11_DS-DEV-736.md` 不存在）：已按 QA §四.1 建议在 `粗评-DS-DEV-750-todoR11滞留治理-PM.md` caveat ① 就地更正为 `R11_DS-DEV-749.md` 并注明更正回合 PM-1837；派单件不改（历史留痕）。
3. **复核时点生产态漂移**：复核期间 `_done` R11 从 81→82（PM-1832 关闭 DS-DEV-749 回收 `R11_DS-DEV-749.md`）；QA 已在 C5 说明，非本单改动。
4. 证据位置：QA 证据在 `虚拟团队/流转/_evidence/DS-QA-393-R11/`（E0–E8），outbox 无 `evidence/` 副本；矩阵产物路径可复核，不阻断。

## 五、受理链与结案

- ①受理：`sign accept` PM-1837（结论行 L3 识别通过）。
- ②粗评：本文件 PASS 阻塞 0 → `sign review`。
- ③R11：QA 卡即 R11 单（DS-QA-393 卡五步：受理/粗评/R11 完成）→ `sign close --who pm`；同时 DS-DEV-750 五步齐（受理/粗评 PM-1831、R11 报告 PASS_WITH_CAVEAT）→ `sign close --who pm`。
- 源码入库：orchestrator.py（+30）、scripts/todo_stale_scan.py、tests/test_dev750_todo_stale.py 随结案提交（PM-1837）。
