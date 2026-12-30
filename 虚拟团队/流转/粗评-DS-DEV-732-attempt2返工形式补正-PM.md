# 粗评（含受理补正）：DS-DEV-732 · 盖章检查 patch 已在 HEAD 视为已应用 · PM

> **单号** DS-DEV-732（#751）｜**回合** PM-1756（2026-12-30）｜**被评交付**：outbox `DS-DEV-732.2`（交付 5,452 B/`a0bdee0e…`、patch 2,082 B/`5d70aaeb…`，evidence E1–E5）
> **受理补正项**：有（3 项，纯形式，按 `纲领/05-公共条款.md` §十二 由 PM 在受理时补齐并登记，实质与证据数字未代改）

## 一、受理检查（原交付 → 补正后）

| 项 | 原交付实测 | 判定 | 处置 |
|---|---|---|---|
| 精确 `## Evidence Matrix` 标题 | 原写 `## 四、Evidence Matrix` | FAIL | PM 补正件 `交付-DS-DEV-732-2-PM形式补正.md`（3,802 B/`f35c6565…`）改精确标题 |
| `解释器` 行 | 原缺 `解释器` 行（`interpreter_version_check` FAIL） | FAIL | 补正件在矩阵表头后补 `解释器` 行 `Python 3.14.10` |
| patch 含新增测试文件 | 原 patch 仅 `scripts/queue_ticket.py`（18+/2−），漏 `orchestrator/v1/tests/test_seal_patch_applied.py`；交付件 E4 声明「2 files changed, 214 insertions(+), 2 deletions(-)」 | FAIL | PM 从施工分支 `233cebd3` 重导完整 patch `patch-DS-DEV-732-2-full.patch`（8,984 B/`3f549f15…`，235 行，两件齐全） |
| 主仓绝对路径 | 原交付件含 `/home/super/…` 路径 | FAIL | 补正件剥离主仓绝对路径前缀（改相对仓库根） |
| 三必答 | 齐 | PASS | — |
| 证据矩阵 MD5 | E1/E2/E3/E5 四件与 outbox 逐件一致 | PASS | — |

**补正后机检**：`form_precheck.py --delivery 交付-DS-DEV-732-2-PM形式补正.md --patch patch-DS-DEV-732-2-full.patch` → **5/5 PASS**。原交付件 `交付-DS-DEV-732-2.md` 与 patch `patch-DS-DEV-732-2.patch` 保持原样留档（不改），补正件另存流转根同名两件。

## 二、PM 粗评（实质判据）

| 判据 | 实测 | 判定 |
|---|---|---|
| C1 改动点 | `scripts/queue_ticket.py::_check_patch` 正向 `apply --check` 失败时补跑 `--reverse`，rc=0 判「已应用」PASS，其余 fail-closed；改动 20 行（18+/2−） | ✅ |
| C2 定向测试 | `orchestrator/v1/tests/test_seal_patch_applied.py` 8 例（C1–C3 + R1–R5）全过（PM 亲跑完整 patch 应用后 `8 passed`） | ✅ |
| C3 反例 R1–R5 | 0 字节 patch → FAIL rc=128；缺 patch/缺文件/部分已应用/脏工作区均 fail-closed（E3 复核） | ✅ |
| C4 回归 | 修复 811 passed（基线 803）+8 新增，失败集一致零新增 | ✅ |
| C5 边界 | `PATCH_ROLES` 未变（仍 `("dev","de")`）；patch 两件全在派单 §二边界；干净 HEAD `git apply --check` rc=0 | ✅ |

## 三、结论

**粗评通过（可派 R11）**。形式 3 项已按 05 §十二 由 PM 补齐（不退回），实质判据全过。派 DS-QA-371 R11 独立复核（取件用补正件 + 完整 patch）。

## 四、给下一轮指令

派 DS-QA-371 R11 独立复核 DS-DEV-732（#751，被复核单 #758 预取）：独立复跑 8 测试 + 三反例 + 回归，核补正件与完整 patch 指纹；PASS 后本单结案入库（`queue_ticket.py` + `test_seal_patch_applied.py` 逐文件点名）。
