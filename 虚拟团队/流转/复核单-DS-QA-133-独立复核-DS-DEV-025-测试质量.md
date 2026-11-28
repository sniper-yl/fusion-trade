# 复核单：DS-QA-133 · 独立复核 DS-DEV-025（test_slde241 回归防线迁移 — 收尾返工）

> **单号**：DS-QA-133　**索引**：#454-1　**签发回合**：PM-693
> **签发**：PM　**承接角色**：测试/质量（**必须真独立会话**，不得由 PM/开发代写）
> **复核对象**：`流转/交付-DS-DEV-025-测试资产迁移返工-开发.md`（2026-11-28 17:51）
> **被复核交付**：[tests/test_slde241_adj_baseline.py](file:///home/super/workbuddy/fusion-trade/tests/test_slde241_adj_baseline.py)
> **优先级**：P2　**时限**：12-11 前闭环
> **签发时间**：2026-11-28 18:29

---

## §一 背景（复核方必读）

1. 本单前身 `DS-DEV-016` **已作废**——该号被 PM-539（2026-11-24）「window_end 信息闭合日字段实装」单占用并经 DS-QA-105 复核 PASS。本事项正式号为 **DS-DEV-025**（PM-691 纠正）。
2. 上一轮交付（DS-DEV-016 名义下，16:05）被 PM 粗评**打回**：违反 PM-688 §二.5——保留了原第 4 条合成用例 `test_event_before_first_date_skipped_no_broken_state`（改名保留）。
3. 本轮（17:51）只做一件事：**删除该函数**。
4. 原破损：`tests/test_slde241_adj_baseline.py` L24-26 `import slde241_backfill` → `ModuleNotFoundError`，因 `data/slde241/` 目录整体不存在、未入 git、不可恢复。

---

## §二 必验项（E1–E8，须独立取证，不得采信 PM 粗评结论）

| # | 必验项 | 判据 | 建议取证方式 |
|---|---|---|---|
| **E1** | 函数数与被删函数 | `grep -c "^def test_"` = **4**；`test_event_before_first_date_skipped_no_broken_state` 命中 **0** | 直接 grep 源码 |
| **E2** | 测试全绿 | `pytest tests/test_slde241_adj_baseline.py -v` → **7 passed**，EXIT=0，零 skipped / 零 xfailed | 独立重跑 |
| **E3** | 变异测试有效 | 自建变异体（映射段 `while j<n and ev_cum[j][0] <= t` → `== t`），核心用例必须 **FAIL**（至少 `carryforward` 与 `window_event` 两条） | 独立构造变异体于 `/tmp`，**不得改仓库生产文件** |
| **E4** | 生产公式未改 | `scripts/dsde200_backfill_adjfactor_routeA.py` 的 `compute_factor_series` 函数体与 **HEAD** 逐字节一致 | `git diff -U0` 中 `compute_factor_series` 出现次数 = 0；或 AST 比对（注意 §五 隔离要求） |
| **E5** | 真票锚点正确 | 4 只（sz.000001/000831/002129/002623）主锚 **2026-11-25**，`sz.002129`/`sz.002623` 追加 **2026-10-30** 双锚；`rel=1e-6`；断言**动态只读查库**（`mode=ro`），非硬编码 | 读测试源码 + 直查库对照：000001 `11-25=394.3208479722221`、000831 `11-25=4.946062760976181`、002129/002623 两日同值 |
| **E6** | 假实现未重建 | `data/slde241/` 目录**不存在**；文件内无 `slde241_backfill` 引用 | `ls -d data/slde241`；grep |
| **E7** | 核心断言语义保留 | 3 条合成用例断言仍要求：窗口前事件参与累乘 → 2.0（**不得为 1.0**）；无事件 → 1.0；窗口内事件 → 2.0×1.5=3.0 | 读源码 + 变异测试交叉验证 |
| **E8** | 交付件合规 | 逐条映射表、改前 ImportError 原文、改后 pytest 输出、变异 FAIL 证据齐全；文末含「`data/slde241/ 取证永久缺失，不得再被任何单引用为证据来源`」 | 读交付件 |

---

## §三 红线（触碰任一即判 FAIL）

| # | 红线 | 判定方式 |
|---|---|---|
| R1 | `data/slde241/slde241_backfill.py` 出现 | `ls` / `git status` 检查 |
| R2 | 用例 skip / xfail ≥1 条 | grep `@pytest.mark.skip` / `xfail`（注意：`pytest.fail("...禁止 skip 掩盖")` 的**报错文案**不算） |
| R3 | Route A 生产公式被改 | E4 |
| R4 | 删真票回放 | E5 中 4 只须全在 |
| R5 | 断言放宽（窗口前事件允许写 1.0） | E3 + E7 |
| R6 | `test_event_before_first_date_skipped_no_broken_state` 仍存在 | E1 |

---

## §四 反例门槛（复核方须逐条独立构造，缺一即视为复核不完整）

| # | 反例输入 | 期望 |
|---|---|---|
| C1 | 重建 `slde241_backfill.py` 让旧用例通过 | 若有人这么做，本复核应识别并判 FAIL（当前应为「未重建」） |
| C2 | 把核心断言改成 `== 1.0` | 用例应立即 FAIL（证明防线未松动） |
| C3 | 变异体（摘掉窗口前事件累乘） | 至少 2 条核心用例 FAIL |
| C4 | 删除真票回放 | 用例数应降为 3，本复核应识别 |
| C5 | 真票锚点改回 10-30 | 000001 / 000831 会 FAIL（394.32 vs 127.66 / 4.946 vs 4.193）——**这正是 PM 裁定改 11-25 的原因**，不应被误判为缺陷 |

---

## §五 环境隔离要求（重要，避免误判）

当前工作区存在**他线未提交改动**，复核时**不得算入本单**：

| 文件 | 来源 | 说明 |
|---|---|---|
| `scripts/dsde200_backfill_adjfactor_routeA.py`（M，+311/-49） | **SL-DE-129** 数据工程线 | 含 `SL-DE-129` 注释；其中 `compute_factor_series` 与 HEAD 一致（PM 已用 `git diff -U0 \| grep -c compute_factor_series` = 0 验证），但复核方须自行确认 |
| `scripts/dsde218/`、`scripts/slde094_daily_ingest.py`、`fusiontrader-fundflow-daily.{service,timer}`、`install_all_units.sh`（M） | **DS-DE-218** 数据工程线 | 与本单无关 |
| `虚拟团队/` 下 SL-AR-025 / SL-DE-129 相关件 | 他线 | 与本单无关 |

**本单只应改动 1 个文件**：`tests/test_slde241_adj_baseline.py`。

---

## §六 R11 三机械（复核报告必须自证）

1. **mtime 时序**：复核报告 mtime > 本复核单 mtime（18:29）> 交付件 mtime（17:51）。
2. **首屏真独立署名**：报告首屏须写明「产出会话：测试/质量（独立会话）」+ 复核对象 + 本复核单号；不得由 PM 或开发代写。
3. **取证可复跑**：给出可复跑命令与临时产物路径；**不得**修改仓库源码来制造证据。

---

## §七 结论口径（三选一）

| 结论 | 条件 |
|---|---|
| **PASS** | E1–E8 全过 + R1–R6 零触碰 + C1–C5 全按预期 |
| **PASS_WITH_CAVEAT** | 功能全过，但存在不影响回归防线有效性的瑕疵（须逐条列明） |
| **FAIL（打回）** | 任一红线触碰、或核心断言被削弱、或真票缺失 |

**已知且 PM 已接受的缺口（不得据此打回）**：Route A `if i==0: continue`（事件早于上市首日）分支无专门单测覆盖。这是 PM-688 裁定「第 4 条当真票」的直接结果，责任在 PM。

---

## §八 边界

- 只读：不得改源码、不得写库、不得 `git add/commit/push`、不得装包、不得启停服务；
- 可自由使用 `/tmp` 构造变异体与临时证据，但**不得污染** `data/`；
- 复核结论与报告落 `流转/复核报告-DS-QA-133-独立复核-DS-DEV-025-测试质量.md`。

---

*PM · 2026-11-28 18:29 · PM-693 · DS-QA-133 · R11 · 待复核*
