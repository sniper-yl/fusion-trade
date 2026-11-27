# 复核单：DS-QA-124 独立复核 DS-DEV-024（dsde118 收尾路径崩溃修复）

> **复核单号**：DS-QA-124　**委托角色**：PM　**承接角色**：测试/质量（独立会话）
> **被复核单**：DS-DEV-024（索引 #445）　**签发时间**：2026-11-27 21:3x
> **性质**：R11 独立复核（生产采集脚本 + 提交范围异常）
> 📌 提示词见会话正文

---

## §零 复核对象

| # | 对象 | 路径 | 入库状态 |
|---|---|---|---|
| 1 | 缺陷修复 | `scripts/dsde118_disclosure_scheduler.py`（L746） | 已在 commit **`c5ddcee`**（见 §零-2 异常说明） |
| 2 | 离线回归用例 | `scripts/dsde118/test_progress_codes.py` | PM 本次入库 |
| 3 | 交付件 | `虚拟团队/流转/交付-DS-DEV-024-dsde118收尾路径崩溃修复-开发.md` | PM 本次入库 |
| 4 | 清理干跑清单 | `data/dsdev024/cleanup_dryrun_210302.txt` | 不入 git |

### §零-2 ⚠️ 必须复核的提交范围异常（PM 主动申报）

`scripts/dsde118_disclosure_scheduler.py` 的修复**并非由 PM 验收后单独提交**，而是被 PM 在 commit `c5ddcee`（DS-DE-211 交付入库）中用 `git add -u` **误卷入**。该 commit 的说明文字写的是「排除 dsde118 在办文件」，与实际内容不符。

**复核时必须确认**：
1. `git show c5ddcee --stat` 中该文件的实际改动，与「仅修 L746 一行」是否一致；
2. `c5ddcee` 中是否还混入了其他不该出现的文件；
3. 该文件是否存在**未被声明的额外改动**（本单只授权修 L746）。

---

## §一 复核目的

独立确认：修复正确、回归有效、边界未破，且**没有借修复之名做范围外的代码改动**。

---

## §二 必须独立验证的点

### A. 三机械

- A1 报告 mtime 晚于本复核单；
- A2 首屏署名「产出会话：测试/质量（独立会话）」；
- A3 结论指向可复跑命令。

### B. 修复正确性

- B1 `git show c5ddcee -- scripts/dsde118_disclosure_scheduler.py` —— 变更**仅限 L746 附近**，不得有其他逻辑改动；
- B2 修复语义：从 `records`（list of dict）取 `code` 字段、筛 `sh./sz./bj.` 前缀，结果与「本次 A 股代码集合」等价；
- B3 `grep -n "records\.keys()" scripts/dsde118_disclosure_scheduler.py` 为空；
- B4 `build_records` 返回结构（list of dict）、`do_upsert` 入参、`keep_latest=2`、R-3→R-4 顺序**均未变**；
- B5 `python -m py_compile` 通过。

### C. 回归有效性

- C1 独立执行 `python scripts/dsde118/test_progress_codes.py`，必须 `ALL PASS`（4 例）；
- C2 逐例审查断言是否**真的能捕获原缺陷**（例如把修复回退成 `.keys()`，用例是否必然失败——可临时复制到 /tmp 验证，**不得改仓库文件**）；
- C3 `_save_progress` 落盘验证是否使用临时目录，**未写 `data/dsde118/`**。

### D. 边界

- D1 `data/dsde118/` 下 7 个文件 mtime 是否仍为 11-27 10:14–17:07（未被触碰）；
- D2 未写库、未发 CNINFO 请求、未安装 systemd 单元；
- D3 交付过程是否留下其他未申报的文件改动。

### E. 清理预期（PM 派单曾写错，需以源码为准）

PM 原派单称「修复后下一次成功运行将自动回收 7.6G」。开发在交付件 §五 指出：`keep_latest=2` 是**保留最近 2 对**，当前仅 1 对 → 下次运行变 2 对（约 15 GiB），**第 3 次成功运行起才开始删最旧的**，稳态约 15 GiB，不会回到 7.6G。

- E1 请独立核对 `_cleanup_old_replicas` 实现，确认上述判断是否正确；
- E2 若正确，请明确：**要真正压降占用，必须调整 `keep_latest` 或单独决策存量清理**，本单不包含。

---

## §三 必答三问

1. 修复是否只改了该改的那一行？有没有夹带？
2. 回归用例是真能防复发，还是只跑通？
3. `c5ddcee` 这个提交有没有污染其他范围？

---

## §四 输出要求

- 报告落 `虚拟团队/流转/复核报告-DS-QA-124-独立复核-DS-DEV-024-dsde118修复-测试质量.md`
- 结论四选一：`PASS` / `PASS_WITH_CAVEAT` / `FAIL` / `无法复核`
- 每条结论带命令 + 输出或行号
- 只读复核；可跑离线用例；**不得**运行真实全量、不得写库、不得改仓库文件、不得 `git add`

---

*PM · 2026-11-27 PM-646 · DS-QA-124*
