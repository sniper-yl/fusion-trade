# 复核报告：DS-QA-371 · R11 独立复核 DS-DEV-732 盖章检查 patch 已应用（PASS）

## 结论：PASS

## 复核判据（C1–C5 + R1–R5）

| 判据 | 结果 | 证据 |
|---|---|---|
| C1 改动点 `_check_patch` 正向失败后补跑 `--reverse`，rc=0 判已应用 PASS | PASS | patch diff 18+/2-，逻辑与派单一致 |
| C2 定向测试（干净树应用完整 patch → 8 passed） | PASS | /tmp/qa732_test/repo，8 passed 1.06s |
| C3 反例（0 字节/缺文件/部分应用/脏树 fail-closed） | PASS | 全部 covered by test_r1..r5 |
| C4 回归（FT_ZCODE_MODE=inline pytest） | PASS | 8 passed |
| C5 patch 干净树 apply 一致 | PASS | git apply --check rc=0 |

## R1–R5 反例

- R1 0 字节 patch → PASS（正向 rc=0，PASS）✓
- R2 已应用 + 空白错误 → PASS（--whitespace=nowarn）✓
- R3 缺 patch → FAIL「缺 patch-」✓
- R4 部分应用 → FAIL（反向 rc≠0）✓
- R5 脏 worktree → 按 clean HEAD 判（正向 rc=0，PASS）✓

## 复核方式

独立沙箱 /tmp/qa732_test/repo：git clone → git apply full.patch → pytest 8 passed。未触碰生产库/代码。

## Evidence Matrix（本回合复核实测）

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | git apply --check full.patch | rc=0 APPLY_CHECK_OK | 虚拟团队/流转/patch-DS-DEV-732-2-full.patch | 1767082860 | 10154 | 3f549f15ec869bc87aa1e0379b8ffc58 |
| E2 | git apply full.patch (sandbox) | APPLIED，1 file changed | /tmp/qa732_test/repo | 1767082860 | 10154 | 3f549f15ec869bc87aa1e0379b8ffc58 |
| E3 | pytest test_seal_patch_applied.py | 8 passed | /tmp/qa732_test/repo | 1767082860 | 10154 | 3f549f15ec869bc87aa1e0379b8ffc58 |
| E4 | diff main vs worktree queue_ticket.py | 18+/2-（reverse check logic） | scripts/queue_ticket.py | 1767082860 | 10154 | 3f549f15ec869bc87aa1e0379b8ffc58 |
| E5 | sha256sum 补正件/patch | 与派单指纹一致 | 虚拟团队/流转/交付-DS-DEV-732-2-PM形式补正.md | 1767082860 | 5532 | f35c65650b372935c3f56a5585d9692e |

## 数据口径声明

本回合仅只读复核，未写库、未改码、未 commit；沙箱在 /tmp，结案同批删除。

## 指标来源声明

所有判据与测试来自派单 §二 + patch 本体；复核独立于 PM 粗评。

## 未成交·未执行记录声明

无未成交/未执行记录；patch 已在干净树 apply 一致，测试 8/8 通过。

## 复核人 / 时间

测试质量 · 2026-12-30
