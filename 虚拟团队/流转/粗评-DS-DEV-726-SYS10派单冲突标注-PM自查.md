# 粗评：DS-DEV-726 · SYS-10 派单冲突标注 · 开发（第 3 次交付）

> **单号** DS-DEV-726｜**索引** #741｜**粗评人** PM（派单方）｜**日期** 2026-12-29
> **性质**：**自查，非独立复核**（R11 仍须测试/质量独立完成）
> **结论**：**PASS_WITH_CAVEAT**（功能项独立复现成立；交付件 E4 数字不实，已记录，不阻断）

## 一、机械项（全部实测）

| 项 | 命令 | 结果 |
|---|---|---|
| patch 非空可应用 | `git apply --check 虚拟团队/流转/patch-DS-DEV-726-sys10.patch` | rc=0（20,026 B，4 文件） |
| patch 指纹 | `md5sum` | `c82c43a1633c6288cc08c8feaf3c4f41`，与交付件 §一 一致 |
| 交付件指纹 | `md5sum` | `da06450788e289692d1f57d5e74bed72`（6,790 B） |
| 打 patch 后四件指纹 | 临时 worktree `git apply` 后实算 | 与 E5 四行**逐行一致**（conflict_check 14,680/`ff9e986d…`、pre_dispatch_check.sh 7,021/`68404b0d…`、dispatch_template.md 15,290/`a19b7aca…`、test_sys10_conflict.py 16,114/`163e20a1…`） |
| 证据日志指纹 | E1–E5 | E1 `cd8ead85…`/3,505、E2 `13bacbd7…`/2,025、E3 `39327b99…`/650、E4 `e242cb7f…`/8,857、E5 `6de7c332…`/584，**与矩阵一致** |
| Evidence Matrix 七列 | 交付件 §五 | 齐（E1–E5 均含命令/输出/路径/mtime/size/MD5） |

## 二、功能项（PM 独立复算，不采信交付件自述）

| 验收 | 复算方式 | 结果 |
|---|---|---|
| C1 单测 | 临时 worktree 打 patch 后 `pytest test_sys10_conflict.py -q` | **33 passed**（独立复现） |
| C2 缺块拦截 | E2 日志 + `repro_sys10.sh` 三场景：A 新单缺 conflict 块 rc=1、B 合法新单 rc=0、C 存量单豁免 rc=0 | 日志 `RESULT: ALL PASS (3/3)`，A/B/C rc 与声明一致 |
| C3 豁免口径 | 同上 C 场景 + E3 日志 | EXEMPT rc=0、未提交单 rc=2、缺块 rc=2 |
| C4 全量回归 | 同环境两次：基线（未打 patch）`3 failed, 700 passed`；打 patch 后 `3 failed, 709 passed` | **失败集逐条相同**（仅 `test_g4_fingerprint_check` 3 项环境性失败），patch 未引入新失败；+9 通过为新增用例 |
| C5 冲突块机读 | patch 内 `conflict:` 解析与 `conflict_check.py` 校验 | 见 C1 33 项通过 |

## 三、CAVEAT（记录，不阻断）

1. **E4 数字不实**：交付件写「8 failed, 704 passed，与基线逐条相同」。PM 在同环境复算：基线 `3 failed, 700 passed`、打 patch 后 `3 failed, 709 passed`，**不存在 8 项**。交付件的 8 项来自其 worktree `.worktrees/DS-DEV-726.3` 当时环境（含 5 项 `test_zcode_adapters` 失败），PM 在干净环境单跑这 5 项：**未打 patch 5 passed、打 patch 5 passed**，即非本单引入。结论「无新回归」成立，但**证据数字须更正**，下轮交付件应重写 E4 行。
2. **与 DS-DEV-728 同文件**：本单 patch 改 `scripts/dispatch_template.md`（15,290 B），DS-DEV-728 也要改该文件。726 未结案前 728 不得改此件，须待 726 提交后重算基线再改。
3. R11 尚未完成（`DS-QA-364` 票此前入 bad/，本回合重发 attempt-2），独立复核结论以 R11 报告为准。

## 四、签字

- 粗评结论：**PASS_WITH_CAVEAT**，可进 R11 独立复核。
- 声明：本件为派单方自查，**非独立复核**；R11 由测试/质量另行出具。

*PM（本会话） · 2026-12-29 · 粗评-DS-DEV-726 · 自查，非独立复核*
