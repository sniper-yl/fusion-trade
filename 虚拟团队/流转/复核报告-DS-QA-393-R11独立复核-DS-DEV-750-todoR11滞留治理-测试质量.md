# 复核报告：DS-QA-393 · R11 独立复核 DS-DEV-750（state/todo R11 滞留治理，attempt 2）· 测试质量

结论：PASS_WITH_CAVEAT（阻塞项 0；C1–C8 实质全成立；派单 C4 期望活态单号有误 + 复核时点生产态漂移，见 §四）

> **单号**：DS-QA-393（#794）｜**承接角色**：测试/质量（QA，独立会话）｜**台账回合**：PM-1831 派单
> **派单件**：`虚拟团队/流转/派单-DS-QA-393-R11独立复核-DS-DEV-750-todoR11滞留治理-测试质量.md`
> **被复核单**：DS-DEV-750 attempt 2（outbox `DS-DEV-750.2`，交付 9,382 B / MD5 `6d917097135dc3be40eeb18792034f81`；patch 20,987 B / MD5 `04ff082086fa6727cf5ac8efabf4c0f8`；DONE 255 B / MD5 `64378e40ff4890158f246d79d21c5b9d`）
> **复核基线**：clean `git archive HEAD`（HEAD `242dc4ba`）解包至 `/tmp/qa393-c2b` + patch `patch -p1`（dry-run/实跑 rc=0，仅 3 文件）
> **解释器**：`.venv/bin/python` Python 3.14.10（全部命令实测）
> **签署**：结案签字归 PM（系统线）；QA 不自行结案签字

## 一、结论摘要

- **C1 产物与指纹**：outbox `DS-DEV-750.2` manifest 2/2 与派单 §一 逐一相符（交付 9,382 B / `6d917097…`；patch 20,987 B / `04ff0820…`）；`DONE_DS-DEV-750.md` 在位（255 B / `64378e40…`）；`_evidence/DS-DEV-750/` 9 件必核件齐（A1/A2/A3/R1/R2/R3/commands.json/env.txt/matrix.md，另含 `sweep_manifest.json` 副本共 10 件）；三工作文件指纹与派单一致（orchestrator.py 85,557 B / `6d7b15a5…`；todo_stale_scan.py 7,245 B / `7caf4832…`；测试 10,742 B / `53e560b8…`）。**PASS**
- **C2 patch 基线与范围**：`git archive HEAD` 解包 + `patch -p1 --dry-run` 与实跑均 rc=0，仅 3 文件（`orchestrator/v1/orchestrator.py` 修改；`scripts/todo_stale_scan.py`、`orchestrator/v1/tests/test_dev750_todo_stale.py` 新增）；patch 后三文件与工作区逐字节全等（cmp 核验）。**PASS**
- **C3 单测（A1/R1）**：`-k "close or cleanup or archive"` 5 passed / 5 deselected；`-k "live or keep"` 3 passed / 7 deselected；全文件 10 passed。**PASS**
- **C4 扫描报告**：扫描 rc=0，`stale_ds=0`、`stale_sl=16`（16 项全部 `card: done` 且落 STALE_SL 不动）；LIVE 归类机制成立（复核时点 LIVE 2 项均 `card: test` 且未被移动）。**实质 PASS**；派单期望「LIVE 1 项 = `R11_DS-DEV-736.md`（user_pause）」与实物不符（该文件从未存在），交付时点实际 LIVE 为 `R11_DS-DEV-749.md`（开发 A2 与 PM 粗评亲跑 A2 一致），复核时点汇总行为 `total=18 stale_ds=0 stale_sl=16 live=2`，详见 §四.1–2。
- **C5 清扫 manifest**：`_done/sweep_manifest_20270102-002337.json` 唯一，`total=81 moved=81 verified=true`，81/81 条目 md5 匹配、原件已不在 todo、`card_state`/`mtime` 合法；`_evidence/DS-DEV-750/sweep_manifest.json` 与 `_done` 副本 MD5 一致（`43032d5e…`）。**PASS**（复核时点 `_done` R11 计 82 = 81 + `R11_DS-DEV-749.md`，后者系 PM-1832 关闭 DS-DEV-749 时由新运行时回收产生，非清扫动作，见 §四.2）
- **C6 SL 不动与沙箱幂等**：SL 16 件内容合计 MD5 `03a354a5…`、mtime 清单 MD5 `8fca1abc…`、manifest 数 1，执行前后与生产均一致；沙箱 `--root /tmp/qa393-sb2 --apply --yes` rc=0，输出 `apply: STALE_DS=0 STALE_SL=16 LIVE=2` + `no STALE_DS to move; nothing to do`，零新 manifest、零移动。**PASS**
- **C7 fail-closed**：`-k "without_yes or manifest_writ"` 2 passed / 8 deselected；沙箱 `--apply` 无 `--yes` rc=2，stderr 含 `fail-closed` 与 `零移动`，前后状态零变化。**PASS**
- **C8 零越权**：patch 仅 3 文件且无 `data/` 路径；`git diff --name-only HEAD -- data/` 空；`git diff --cached --name-only` 空；R11_SL 相关 git status 行 0、SL 16 件零移动。**PASS**

## 二、C1–C8 逐条复核

| # | 必核项 | 结论 | 证据 |
|---|---|---|---|
| C1 | 产物与指纹（manifest 2/2 + DONE + 证据件 + 工作文件指纹） | PASS | E1 |
| C2 | patch 基线与范围（HEAD 导出 + `patch -p1` + 3 文件 + 与工作区全等） | PASS | E2 |
| C3 | 单测（`close or cleanup or archive` / `live or keep`） | PASS | E3 |
| C4 | 扫描输出与 LIVE 归类（`stale_ds=0 stale_sl=16` + LIVE 不移动） | 实质 PASS（派单期望单号有误，见 §四.1） | E4 |
| C5 | 清扫 manifest 全链（唯一 / 81/81 / md5 / 副本一致） | PASS | E5 |
| C6 | SL 16 零移动 + 沙箱 `--apply --yes` 幂等 | PASS | E6 |
| C7 | fail-closed（`--apply` 无 `--yes`）+ 写 manifest 失败不留半移动 | PASS | E7 |
| C8 | 零越权（3 文件 / 无 data / 无 SL 移动 / 无 add-commit） | PASS | E8 |

### C1 产物与指纹（E1）

- manifest 2/2：交付 9,382 B `6d917097135dc3be40eeb18792034f81`、patch 20,987 B `04ff082086fa6727cf5ac8efabf4c0f8`，与 manifest 记录及派单 §一 逐字节一致。
- `DONE_DS-DEV-750.md` 255 B `64378e40ff4890158f246d79d21c5b9d` 在位。
- `_evidence/DS-DEV-750/`：A1/A2/A3/R1/R2/R3、commands.json、env.txt、matrix.md 9 件齐；另含 `sweep_manifest.json`。
- 三工作文件指纹：`orchestrator/v1/orchestrator.py` 85,557 B `6d7b15a5627612067d8a86730441194a`；`scripts/todo_stale_scan.py` 7,245 B `7caf483222957104f6e785cd43ae2fb5`；`orchestrator/v1/tests/test_dev750_todo_stale.py` 10,742 B `53e560b88f7df2d398fd32344f1835c7`。

### C2 patch 基线与范围（E2）

- 在 `/tmp/qa393-c2b`（`git archive HEAD` 全树解包，HEAD `242dc4ba`）上 `patch -p1 --dry-run` 与实跑均 rc=0。
- patch 触及文件 3 个：`orchestrator/v1/orchestrator.py`、`scripts/todo_stale_scan.py`、`orchestrator/v1/tests/test_dev750_todo_stale.py`。
- patch 后三文件 MD5 与工作区逐一 逐字节全等；即 HEAD + patch == 当前工作文件（未混入他人改动）。

### C3 单测（E3）

- `-k "close or cleanup or archive"`：5 passed, 5 deselected。
- `-k "live or keep"`：3 passed, 7 deselected。
- 全文件：10 passed（`OrchestratorCleanupTests` 5 + `ScanScriptTests` 5）。

### C4 扫描报告（E4）

- `.venv/bin/python scripts/todo_stale_scan.py`（报告模式，只读）rc=0。
- 复核时点输出：`STALE_DS (0)`；`STALE_SL (16)`（16 项全部 `card: done`）；`LIVE (2)`（`R11_DS-DEV-750.md → DS-DEV-750 (card: test)`、`R11_DS-DE-301.md → DS-DE-301 (card: test)`）；末行 `total=18 stale_ds=0 stale_sl=16 live=2`。
- 归类判据成立：终态卡（done/archive/rejected）R11 落 STALE_*，活态卡（test 等）落 LIVE 且 `--apply` 不移动。
- 与派单期望的差异见 §四.1（`R11_DS-DEV-736.md` 不存在；交付时点 LIVE 实为 `R11_DS-DEV-749.md`，`total=17 stale_ds=0 stale_sl=16 live=1`，与开发交付 §二 及 A2 证据一致）。

### C5 清扫 manifest（E5）

- `_done/sweep_manifest_*.json` 唯一：`sweep_manifest_20270102-002337.json`；`total=81 moved=81 verified=true entries=81`。
- 81/81 条目：`_done` 实物 md5 匹配、原件已不在 todo、`card_state` ∈ {done, archive, rejected, missing}、`mtime` 为正数、`moved/verified` 为真；`bad entries: []`。
- `_done` R11 计 82；不在 manifest 的 1 项为 `R11_DS-DEV-749.md`（运行时回收，见 §四.2）。
- 副本一致性：`_evidence/DS-DEV-750/sweep_manifest.json` 与 `_done` 副本 MD5 均为 `43032d5e69f9c48c0cf50d5ac8569873`。
- SL 16 件内容合计 MD5 `875aa8d65fac2496a36019ebd9…`（与 E6 同源）。

### C6 SL 不动与沙箱幂等（E6）

- 生产前后一致：SL 16 件（内容合计 MD5 `03a354a5…`、mtime 清单 `8fca1abc…`）、todo 内 R11 总数与 manifest 数（1）均未变。
- 沙箱 `/tmp/qa393-sb2`（`cp -a` 生产 `state/todo` + `tasks`）跑 `--root /tmp/qa393-sb2 --apply --yes` rc=0；输出 `apply: STALE_DS=0 STALE_SL=16 LIVE=2`、`no STALE_DS to move; nothing to do`、汇总行一致；沙箱前后 SL/全部 R11/manifest 均与生产一致（零移动、零新 manifest）。

### C7 fail-closed 与半移动防护（E7）

- `-k "without_yes or manifest_writ"`：2 passed, 8 deselected。
- 沙箱 `--root /tmp/qa393-sb2 --apply`（无 `--yes`）rc=2；stderr：`ERROR: --apply 需要 --yes；已 fail-closed，零移动`；前后 `state`（R11 数/内容 MD5/manifest 数）完全一致。
- 测试覆盖写 manifest 失败时不留半移动（`manifest_writ` 用例通过）。

### C8 零越权（E8）

- patch 仅 3 文件（见 C2），无 `data/` 路径。
- `git diff --name-only HEAD -- data/` 空；`git diff --cached --name-only` 空。
- R11_SL 相关 git status 行 0；todo 内 SL 16 件、R11 共 18 件（16 SL + 2 LIVE）。
- 清扫 81 项中 70 项在 HEAD 为已跟踪（git status 记 ` D orchestrator/v1/state/todo/R11_DS-*.md`），11 项在 HEAD 为未跟踪（清扫后目录中消失）；`_done/` 为未跟踪新目录。均属 DS-DEV-750 清扫/运行时回收预期效果，非越权改动。
- 共享工作区其余改动（其他单/并发会话）与本单无关；本单可归因改动以 patch 3 文件 + todo 清扫为准。

## 三、三必答声明

- **数据口径声明**：本复核只读核验生产 `orchestrator/v1/state/todo/`（复核时点 18 个 `R11_*.md`：16 SL + 2 LIVE）、`orchestrator/v1/state/todo/_done/`（82 个 R11 + 1 份 sweep manifest）、`orchestrator/v1/tasks/*/` 卡状态、`orchestrator/v1/state/history.jsonl`；清扫数值取自 `_done/sweep_manifest_20270102-002337.json`（81 项）；沙箱演练在 `/tmp/qa393-sb2` 副本（`cp -a` 生产 `state/todo` 与 `tasks`），未对生产执行 `--apply`。
- **指标来源声明**：全部数值来自本会话亲跑命令产物（`虚拟团队/流转/_evidence/DS-QA-393-R11/E1`–`E8` 与 `E0_interpreter.txt`），经 `scripts/evidence_gen.py` 生成矩阵、`scripts/evidence_precheck.py` 前置机检 rc=0；未以开发或 PM 自报数值作为结论依据（引用开发 A2 / PM 粗评 A2 处均标注为对比旁证）。
- **未成交·未执行记录声明**：本复核无交易/下单/成交动作，无资金或策略数据写入；未在生产根执行 `scripts/todo_stale_scan.py --apply --yes`（仅沙箱 `--root /tmp/qa393-sb2`）；未修改 outbox、`_evidence/DS-DEV-750`、`_done/` 原件与任何交付/派单字节；未执行 `git add`/commit；未改任何代码。

## 四、发现与非阻断观察

1. **派单 C4 期望的 LIVE 单号 `R11_DS-DEV-736.md` 不存在（派单笔误）**：该文件从未出现在 `state/todo/`、`_done/` 或 git 历史（`git log --all -- orchestrator/v1/state/todo/R11_DS-DEV-736.md` 空）；卡 `DS-DEV-736` 当前在 `orchestrator/v1/tasks/inbox/` 且 `state/hold/DS-DEV-736.md` 为 user_pause。开发交付 §二 写明交付时唯一 LIVE 为 `R11_DS-DEV-749.md`（`card: test`），开发 A2 证据与 PM 粗评亲跑 A2 证据均显示 `R11_DS-DEV-749.md → DS-DEV-749 (card: test)`。扫描脚本行为正确（LIVE 不移动），差异只在派单期望值。建议 PM 更正派单/粗评 caveat ① 中的单号，并考虑在派单模板里要求 LIVE 项按实际扫描结果核对。
2. **复核时点生产态漂移（非开发缺陷）**：交付时点（00:26）`total=17 stale_ds=0 stale_sl=16 live=1`（LIVE = `R11_DS-DEV-749.md`）；PM-1831 于 00:33:03 新建 `R11_DS-DEV-750.md`（card: test）；PM-1832 于 00:49:33Z（本地 00:49）关闭 DS-DEV-749，新运行时 `cleanup_todo_r11` 生效将其移入 `_done` 并在 `history.jsonl` 记 `todo_r11_cleaned`（`_done` R11 由 81 → 82）；复核时点（01:45）另有 `R11_DS-DE-301.md`（card: test）新建，扫描输出 `total=18 stale_ds=0 stale_sl=16 live=2`。漂移均来自并发会话/运行时活动，扫描汇总行结构稳定、`stale_ds` 恒 0、SL 恒 16、SL 零移动。
3. **PM 粗评 caveat ① 与台账同述「live=1 为 R11_DS-DEV-736（user_pause 受保护）」**：与其自身亲跑 A2 证据（749）及本复核实物（736 无文件）不一致，属同一单号笔误，建议一并更正；不影响粗评 PASS 结论。
4. **运行时回收真实链路旁证（非本单必核项）**：DS-DEV-749 关闭时 `todo_r11_cleaned` 已在生产 `history.jsonl` 落地，`R11_DS-DEV-749.md` 在 `_done`，说明 `move_task` 终态回收在本单交付后即真实生效。
5. **复核时点 `_done` R11 为 82 而非 81**：多出的 `R11_DS-DEV-749.md` 不属清扫 manifest 81 项（见 §四.2）；manifest 自身 81/81 校验通过、副本 MD5 一致，C5 实质成立。

## 五、独立复跑清单与证据

- 证据目录：`虚拟团队/流转/_evidence/DS-QA-393-R11/`（E0_interpreter.txt、E1–E8）；命令清单：`虚拟团队/流转/_queue/outbox/DS-QA-393.1/commands.json`。
- 隔离沙箱：`/tmp/qa393-c2b`（HEAD 全树解包 + patch）、`/tmp/qa393-sb2`（生产 `state/todo` + `tasks` 副本）；复核结束后清理。
- 红线遵守：
  - **R1 不覆写原件**：本会话写入仅限 `虚拟团队/流转/_evidence/DS-QA-393-R11/` 与 `虚拟团队/流转/_queue/outbox/DS-QA-393.1/`；未覆写 outbox、`_evidence/DS-DEV-750`、`_done/` 原件。
  - **R2 禁止生产 `--apply --yes`**：生产仅跑报告模式（E4，只读，rc=0）；`--apply --yes` 仅在沙箱副本（E6）；`--apply` 无 `--yes` fail-closed rc=2（E7）。
  - **R3 禁 add/commit、不改交付/派单字节、不修代码**：`git diff --cached` 空（E8）；patch 后三文件与工作区逐字节全等（cmp 核验）（E2）；未改任何源码/交付/派单。
- 机器门槛：`scripts/delivery_selfcheck.py` 生成矩阵并拼入本报告（rc=0）；`scripts/evidence_precheck.py` 前置机检 rc=0；解释器 Python 3.14.10。

## Evidence Matrix

<!-- evidence_gen:v1 rows=8 fp=6b7135258133672f3eccc6c2d752d72c -->
| 解释器 | .venv/bin/python -V | Python 3.14.10（rc=0） | 虚拟团队/流转/_evidence/DS-QA-393-R11/E0_interpreter.txt | 1798825897 | 42 | b5289f2a2e2fb45b89ffbd7079b0c91a |

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | .venv/bin/python - <<'P' import json, hashlib, os out = "虚拟团队/流转/_queue/outbox/DS-DEV-750.2" man = json.load(open(out + "/.accepted_manifest.json")) print("C1 manifest entries:", len(man)) assert len(man) == 2 for m in man: b = open(os.path.join(out, m["name"]), "rb").read() h = hashlib.md5(b).hexdigest() print("manifest", m["name"], len(b), h, "match=", len(b) == m["size"] and h == m["MD5"]) assert len(b) == m["size"] and h == m["MD5"] def fp(p): b = open(p, "rb").read() return len(b), hashlib.md5(b).hexdigest() for p in [out + "/交付-DS-DEV-750-todoR11滞留治理-开发.md", out + "/patch-DS-DEV-750-todoR11滞留治理.patch", out + "/DONE_DS-DEV-750.md", "orchestrator/v1/orchestrator.py", "scripts/todo_stale_scan.py", "orchestrator/v1/tests/test_dev750_todo_stale.py"]: print("FP", fp(p), p) ev = "虚拟团队/流转/_evidence/DS-DEV-750" fs = sorted(os.listdir(ev)) print("dev evidence files:", len(fs), fs) for need in ["A1.txt", "A2.txt", "A3.txt", "R1.txt", "R2.txt", "R3.txt", "commands.json", "env.txt", "matrix.md"]: assert need in fs, need print("DONE_exists:", os.path.exists(out + "/DONE_DS-DEV-750.md")) print("C1_OK") P | [E1_c1_fingerprints] rc=0，0.1s，首行：C1 manifest entries: 2 | 虚拟团队/流转/_evidence/DS-QA-393-R11/E1_c1_fingerprints.txt | 1798826124 | 2271 | 1355f2f332931bac3554bd3b34001d01 |
| E2 | set -e rm -rf /tmp/qa393-c2b && mkdir -p /tmp/qa393-c2b git archive HEAD │ tar -x -C /tmp/qa393-c2b cd /tmp/qa393-c2b patch -p1 --dry-run < /home/super/workbuddy/fusion-trade/虚拟团队/流转/_queue/outbox/DS-DEV-750.2/patch-DS-DEV-750-todoR11滞留治理.patch patch -p1 < /home/super/workbuddy/fusion-trade/虚拟团队/流转/_queue/outbox/DS-DEV-750.2/patch-DS-DEV-750-todoR11滞留治理.patch md5sum orchestrator/v1/orchestrator.py scripts/todo_stale_scan.py orchestrator/v1/tests/test_dev750_todo_stale.py md5sum /home/super/workbuddy/fusion-trade/orchestrator/v1/orchestrator.py /home/super/workbuddy/fusion-trade/scripts/todo_stale_scan.py /home/super/workbuddy/fusion-trade/orchestrator/v1/tests/test_dev750_todo_stale.py cmp orchestrator/v1/orchestrator.py /home/super/workbuddy/fusion-trade/orchestrator/v1/orchestrator.py cmp scripts/todo_stale_scan.py /home/super/workbuddy/fusion-trade/scripts/todo_stale_scan.py cmp orchestrator/v1/tests/test_dev750_todo_stale.py /home/super/workbuddy/fusion-trade/orchestrator/v1/tests/test_dev750_todo_stale.py grep -E '^\+\+\+ ' /home/super/workbuddy/fusion-trade/虚拟团队/流转/_queue/outbox/DS-DEV-750.2/patch-DS-DEV-750-todoR11滞留治理.patch echo C2_PATCH_APPLY_OK | [E2_c2_patch_apply] rc=0，2.6s，首行：checking file orchestrator/v1/orchestrator.py | 虚拟团队/流转/_evidence/DS-QA-393-R11/E2_c2_patch_apply.txt | 1798826126 | 2234 | 78b1c0e01bf966deb4c84171cc1bb09d |
| E3 | set -e cd /tmp/qa393-c2b PY=/home/super/workbuddy/fusion-trade/.venv/bin/python PYTHONPATH=/tmp/qa393-c2b $PY -m pytest orchestrator/v1/tests/test_dev750_todo_stale.py -q -k "close or cleanup or archive" PYTHONPATH=/tmp/qa393-c2b $PY -m pytest orchestrator/v1/tests/test_dev750_todo_stale.py -q -k "live or keep" PYTHONPATH=/tmp/qa393-c2b $PY -m pytest orchestrator/v1/tests/test_dev750_todo_stale.py -q echo C3_TESTS_OK | [E3_c3_tests] rc=0，4.6s，首行：..... [100%] | 虚拟团队/流转/_evidence/DS-QA-393-R11/E3_c3_tests.txt | 1798826131 | 793 | 52444dba063c69110d95bcc0429de7da |
| E4 | .venv/bin/python scripts/todo_stale_scan.py echo "=== facts ===" .venv/bin/python - <<'P' import subprocess, pathlib base = pathlib.Path("orchestrator/v1/state/todo") for name in ["R11_DS-DEV-736.md", "R11_DS-DEV-749.md", "R11_DS-DEV-750.md", "R11_DS-DE-301.md"]: print("file", name, "in_todo=", (base / name).exists(), "in_done=", (base / "_done" / name).exists()) print("git_log_736_path:", repr(subprocess.run("git log --all --oneline -- orchestrator/v1/state/todo/R11_DS-DEV-736.md", shell=True, capture_output=True, text=True).stdout.strip())) for tid in ["DS-DEV-736", "DS-DEV-749", "DS-DEV-750", "DS-DE-301"]: print("card", tid, [str(p) for p in pathlib.Path("orchestrator/v1/tasks").glob("*/" + tid + ".json")]) a2 = pathlib.Path("虚拟团队/流转/_evidence/DS-DEV-750/A2.txt").read_text(encoding="utf-8") print("dev_A2_live_lines:", [l.strip() for l in a2.splitlines() if "R11_DS" in l and "card:" in l]) pm = pathlib.Path("虚拟团队/流转/_evidence/PM-1830-DS-DEV-750-粗评亲跑/A2.txt") print("PM_A2_exists:", pm.exists()) if pm.exists(): t = pm.read_text(encoding="utf-8") print("PM_A2_live_lines:", [l.strip() for l in t.splitlines() if "R11_DS" in l and "card:" in l]) h = pathlib.Path("orchestrator/v1/state/history.jsonl").read_text(encoding="utf-8").splitlines() print("history_todo_r11_cleaned:", [l for l in h if "todo_r11_cleaned" in l]) print("C4_FACTS_OK") P | [E4_c4_scan_live] rc=0，0.7s，首行：STALE_DS (0) | 虚拟团队/流转/_evidence/DS-QA-393-R11/E4_c4_scan_live.txt | 1798826132 | 3305 | 4afa324afb08e9aba05f92c3b474d49b |
| E5 | .venv/bin/python - <<'P' import json, hashlib, pathlib root = pathlib.Path("orchestrator/v1/state/todo") done = root / "_done" mans = sorted(done.glob("sweep_manifest_*.json")) print("manifests:", [p.name for p in mans]) assert len(mans) == 1 m = json.loads(mans[0].read_text(encoding="utf-8")) print("total", m["total"], "moved", m["moved"], "verified", m["verified"], "entries", len(m["entries"])) assert m["total"] == 81 and m["moved"] == 81 and m["verified"] and len(m["entries"]) == 81 bad = [] for e in m["entries"]: p = done / pathlib.Path(e["dest"]).name if not p.exists(): bad.append(("missing", e["file"])); continue if hashlib.md5(p.read_bytes()).hexdigest() != e["md5"]: bad.append(("md5", e["file"])) if (root / e["file"]).exists(): bad.append(("orig-exists", e["file"])) if e.get("card_state") not in ("done", "archive", "rejected", "missing"): bad.append(("card_state", e["file"])) if not isinstance(e.get("mtime"), (int, float)) or e.get("mtime") <= 0: bad.append(("mtime", e["file"])) if not e.get("moved") or not e.get("verified"): bad.append(("moved/verified", e["file"])) print("bad entries:", bad, "count", len(bad)) assert not bad dr = sorted(p.name for p in done.glob("R11_*.md")) print("done R11 count:", len(dr)) print("done R11 not in manifest:", sorted(set(dr) - set(e["file"] for e in m["entries"]))) ev = pathlib.Path("虚拟团队/流转/_evidence/DS-DEV-750/sweep_manifest.json") h = lambda p: hashlib.md5(p.read_bytes()).hexdigest() print("evidence manifest md5 == done manifest md5:", h(ev) == h(mans[0])) print("evidence manifest md5:", h(ev), "done manifest md5:", h(mans[0])) assert h(ev) == h(mans[0]) sl = sorted(root.glob("R11_SL-*.md")) print("SL count:", len(sl), "total_md5:", hashlib.md5(b"".join(p.read_bytes() for p in sl)).hexdigest()) assert len(sl) == 16 print("C5_OK") P | [E5_c5_manifest] rc=0，0.1s，首行：manifests: ['sweep_manifest_20270102-002337.json'] | 虚拟团队/流转/_evidence/DS-QA-393-R11/E5_c5_manifest.txt | 1798826132 | 2338 | 9d889933028bf07ca889f6851b34230b |
| E6 | set -e rm -rf /tmp/qa393-sb2 && mkdir -p /tmp/qa393-sb2/orchestrator/v1/state cp -a orchestrator/v1/state/todo /tmp/qa393-sb2/orchestrator/v1/state/todo cp -a orchestrator/v1/tasks /tmp/qa393-sb2/orchestrator/v1/tasks .venv/bin/python - <<'P' import hashlib, pathlib, subprocess, sys prod = pathlib.Path("orchestrator/v1/state/todo") sb = pathlib.Path("/tmp/qa393-sb2/orchestrator/v1/state/todo") def sl(d): fs = sorted(d.glob("R11_SL-*.md")) return len(fs), hashlib.md5(b"".join(p.read_bytes() for p in fs)).hexdigest() def mt(d): fs = sorted(d.glob("R11_*.md")) return hashlib.md5("│".join(f"{p.name}:{p.stat().st_mtime_ns}" for p in fs).encode()).hexdigest(), len(fs) def mans(d): return len(list((d / "_done").glob("sweep_manifest_*.json"))) print("before prod SL:", sl(prod), "all:", mt(prod), "manifests:", mans(prod)) r = subprocess.run([sys.executable, "scripts/todo_stale_scan.py", "--root", "/tmp/qa393-sb2", "--apply", "--yes"], capture_output=True, text=True) print("sandbox apply rc:", r.returncode) print(r.stdout.strip()) assert r.returncode == 0 assert "apply: STALE_DS=0" in r.stdout and "no STALE_DS to move" in r.stdout print("sandbox after SL:", sl(sb), "all:", mt(sb), "manifests:", mans(sb)) assert sl(sb) == sl(prod) assert mt(sb) == mt(prod) assert mans(sb) == mans(prod) print("prod after SL:", sl(prod), "all:", mt(prod), "manifests:", mans(prod)) print("C6_OK") P | [E6_c6_sandbox_apply] rc=0，0.6s，首行：before prod SL: (16, '875aa8d65fac2496a36019ebd99584a1') all: ('6d433c0ac502a3bad503d232677ed689', 18) manifests: 1 | 虚拟团队/流转/_evidence/DS-QA-393-R11/E6_c6_sandbox_apply.txt | 1798826132 | 1973 | fca9e34f4e99ce1128dbdafb780f4309 |
| E7 | set -e cd /tmp/qa393-c2b PY=/home/super/workbuddy/fusion-trade/.venv/bin/python PYTHONPATH=/tmp/qa393-c2b $PY -m pytest orchestrator/v1/tests/test_dev750_todo_stale.py -q -k "without_yes or manifest_writ" cd /home/super/workbuddy/fusion-trade $PY - <<'P' import hashlib, pathlib, subprocess, sys sb = pathlib.Path("/tmp/qa393-sb2") todo = sb / "orchestrator/v1/state/todo" def state(d): fs = sorted(d.glob("R11_*.md")) return len(fs), hashlib.md5(b"".join(p.read_bytes() for p in fs)).hexdigest(), len(list((d / "_done").glob("sweep_manifest_*.json"))) before = state(todo) r = subprocess.run([sys.executable, "scripts/todo_stale_scan.py", "--root", str(sb), "--apply"], capture_output=True, text=True) print("apply_without_yes rc:", r.returncode) print("stderr:", r.stderr.strip()) assert r.returncode == 2 assert "fail-closed" in r.stderr and "零移动" in r.stderr after = state(todo) print("before:", before, "after:", after) assert before == after print("C7_OK") P | [E7_c7_failclosed] rc=0，1.5s，首行：.. [100%] | 虚拟团队/流转/_evidence/DS-QA-393-R11/E7_c7_failclosed.txt | 1798826134 | 1327 | d3686e279a3324f314fb2d9f35da5536 |
| E8 | .venv/bin/python - <<'P' import pathlib, subprocess from collections import Counter def sh(c): return subprocess.run(c, shell=True, capture_output=True, text=True).stdout patch = "虚拟团队/流转/_queue/outbox/DS-DEV-750.2/patch-DS-DEV-750-todoR11滞留治理.patch" heads = [l[4:].strip() for l in open(patch, encoding="utf-8").read().splitlines() if l.startswith("+++ ")] print("patch files:", len(heads), heads) assert len(heads) == 3 assert heads == ["b/orchestrator/v1/orchestrator.py", "b/scripts/todo_stale_scan.py", "b/orchestrator/v1/tests/test_dev750_todo_stale.py"] assert not any("data/" in h for h in heads) d = sh("git diff --name-only HEAD -- data/").strip() print("data diff vs HEAD:", repr(d)) assert d == "" print("staged diff:", repr(sh("git diff --cached --name-only").strip())) st = [l for l in sh("git status --porcelain").splitlines() if l.strip()] c = Counter() for l in st: path = l[3:] if path.startswith("orchestrator/v1/state/todo/"): top = "orchestrator/v1/state/todo" elif path.startswith("orchestrator/v1/"): top = "orchestrator/v1" else: top = path.split("/")[0] if "/" in path else path c[top] += 1 print("status total:", len(st), "by top:", dict(c)) moved = [l for l in st if l.startswith(" D orchestrator/v1/state/todo/R11_DS-") and "/_done/" not in l] print("sweep D lines:", len(moved)) sl = [l for l in st if "R11_SL-" in l] print("status lines touching R11_SL:", len(sl)) todo = pathlib.Path("orchestrator/v1/state/todo") print("SL files in todo:", len(list(todo.glob("R11_SL-*.md")))) print("R11 in todo:", len(list(todo.glob("R11_*.md")))) print("C8_OK") P | [E8_c8_scope] rc=0，0.3s，首行：patch files: 3 ['b/orchestrator/v1/orchestrator.py', 'b/scripts/todo_stale_scan.py', 'b/orchestrator/v1/tests/test_dev75 | 虚拟团队/流转/_evidence/DS-QA-393-R11/E8_c8_scope.txt | 1798826134 | 2207 | fb3e592e6a58971e96298de74a753304 |

