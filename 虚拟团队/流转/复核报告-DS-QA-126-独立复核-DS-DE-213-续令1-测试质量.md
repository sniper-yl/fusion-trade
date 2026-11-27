# 复核报告 · DS-QA-126 · 独立复核 DS-DE-213 续令①（闸门大空档否决 + 跨年连续性 + DB 回滚）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-QA-126 / DS-DE-213 续令①（commit 81d5b37）｜ 对应复核单：复核单-DS-QA-126-独立复核-DS-DE-213-续令1-测试质量.md（mtime 2026-11-27 22:55）｜ 本报告 mtime：2026-11-27 23:02 (+0800)
```

> **结论：PASS_WITH_CAVEAT**
> QA-123 阻断项（闸门放行大空档）已修复且**未误杀**；跨年连续性显式断言生效；DB 失败回滚经本会话独立注入验证（JSON sha 复原、库不变、日志落痕）；口径常量与六步写库未动；timer 未装；生产库/JSON 未变。4 条 CAVEAT 不阻断。

---

## §零 三必答

**1. 大空档/跨年断档现在能挡住了吗？——能，且未误杀正常日历。**
本会话自造：2027=241 条 + 连挖 8 个工作日（**13 天空档**）→ `complete=False`、`gap_veto=True`；2027 仅从 02-01 起（**跨年 32 天**）→ `complete=False`、`cross_veto=True`。不误杀：2027 形状 243 条 / 240 / 250 均 `complete=True`，最大空档 11 天、跨年 4 天。

**2. `--commit` 遇到坏日历会不会偷偷写？——不会。**
沙箱内把 `fetch_source` 注入坏数据并真跑 `main --commit --ignore-window`：B2/B3 均 `branch=B / status=source_not_ready`，JSON sha 前后一致、库行数 `8797→8797`。

**3. 写库失败会不会留下 JSON/库不一致？——不会（库未变分支）。**
注入 `commit_to_db` 抛 `RuntimeError`：`status=db_failed_rolled_back`、`rollback.verified=True`、JSON sha 恢复为原备份、库行数不变、`retry.log` 有「已用备份回滚 JSON」留痕。

---

## §一 A 三机械

| 项 | 证据 | 结果 |
|---|---|---|
| A1 报告 mtime 晚于复核单 | 23:02 > 22:55 | ✅ |
| A2 首屏署名 | 「产出会话：测试/质量（独立会话，首次）」 | ✅ |
| A3 可复跑 | `data/dsqa126/` 4 份证据（含交付方自测、本会话反例、库/JSON 快照、重拉） | ✅ |

## §二 B 结论判据逐项

| # | 判据 | 本会话做法 | 实测 | 判定 |
|---|---|---|---|---|
| B1 | 正常 243 条不误杀 | 真实 2026 + 平移 364 天形状 | 2027=243、跨年=4、最大空档=11 → True | ✅ |
| B2 | 年内 13 天 → False 且不写库 | 挖 8 个连续工作日（条数补齐 240–250） | 2027=241、gap_veto=True、`complete=False`；沙箱 commit 分支 B、JSON/库未变 | ✅ |
| B3 | 跨年 32 天 → False 且不写库 | 删除 2027 年 1 月 | 2027=240、跨年=32、cross_veto=True；沙箱 commit 分支 B、JSON/库未变 | ✅ |
| B4 | 三例同屏对照 | 同脚本输出 | 243/241/240 三条并列，见 `O_own_cases.txt` | ✅ |
| B5 | DB 失败回滚 | `/tmp` 注入 `commit_to_db` 抛错 | `db_failed_rolled_back`、sha 复原文、verified、日志留痕 | ✅ |
| B6 | 无节假日源已声明 | 核查交付件 §三/§四-R4 | 明示「只做结构+计数+跨年连续」「不假装能验节假日」「闸门通过≠日历正确」 | ✅ |
| B7 | 自测增补 ≥2 反例 | 独立执行 `scripts/dsde213/gate_selftest.py` | `6/6 passed`、`EXIT=0`（新增 13 天/32 天否决 + 不误杀） | ✅ |
| B8 | 未改口径/六步/未装 timer/未写库 | `git diff 54117cb 81d5b37` + 只读核 | `TARGET_*` 常量无改动；`scripts/dsde155/` 无 diff；`/etc/systemd` 无 calendar-retry；库 `(4128, 2026-12-31, 4128)`、JSON sha `00525d39…928c8` 未变 | ✅ |

## §三 逐项证据要点

**B2/B3 关键日志（沙箱真跑）**

```
分析 max=2027-12-31 2027=241 complete=False → 分支B
分支B：源未完整覆盖（大空档否决：目标年前后存在 13 天空档（>12 天），判定为挖洞日历）——不写库、不造数
[PASS] JSON 与库均未变 → json_eq=True rows=8797→8797
```

**B5 关键日志**

```
新 JSON 已落盘（旧件备份 …/backup/trade_calendar_hist_20261127_230123.json）
写库失败（库未变更）：已用备份回滚 JSON，verified=True sha256=b8b3bc61…
[PASS] JSON 恢复原内容、库未变 → sha_eq=True rows=8797->8797
```

**B1 不误杀对照**：真实 2026 空档实测最大 11 天（春节 02-13→02-24）；2027 形状最大空档 11 天，未触否决。

**独立重拉源**：`count=8797 / max=2026-12-31 / 2027=0 / 0.71s` → 仍分支 B，佐证 sandbox 之外的现实未变。

## §四 代码审查要点

| 点 | 结论 |
|---|---|
| `gap_veto` 范围 | 仅 2027 及前一年 2026 的 ≥4 天空档；1990s 不参与（避免历史长假永久否决） | ✅ 设计合理 |
| `cross_veto` | 用 `d_tgt[0] - d_prev[-1]`；任一侧缺失 → `True`（fail-closed） | ✅ |
| `complete` | 结构 + MAX + 条数区间 + `not gap_veto` + `not cross_veto` | ✅ |
| 回滚触发条件 | 仅当 `db_state()` 前后一致（`rows,max`）才回滚 JSON；库已变更则保留新 JSON 并标 `db_partial_manual` | ✅ 语义正确 |
| `write_new_json` | 临时文件 `.json.tmp` → `replace` 原子换；备份带 sha | ✅ |

## §五 CAVEAT（不阻断）

1. **C-1 阈值余量仅 1 天**：真实 2026 最大空档 11 天，阈值 12 天。若 2027 春节休假安排形成 13 天自然日空档（概率低但非零），闸门会否决并阻塞分支 A，只能人工介入（无 override，属 fail-closed）。建议在 2026-12-28 双源复核时把此项列为必核。
2. **C-2 2026 源洞会连带否决 2027**：`gap_veto` 覆盖前一年，若上游对 2026 某段缺日，即使 2027 完整也会被否决。属"源质量警报"而非误判，但排障时需能区分（当前 reasons 已写明年份与日期区间，可接受）。
3. **C-3 回滚判据是 `rows+max` 而非全表哈希**：当前六步只 `INSERT OR IGNORE`，行数必变，判据足够；若未来改为 `ON CONFLICT UPDATE`（改 `is_open` 而不改行数），`db_state` 会误判"库未变"而回滚 JSON，造成反向不一致。建议届时同步升级判据。
4. **C-4 沙箱日志文本固定写 `data/dsde213/…`**：`EVID` 被替换到临时目录时日志仍显示仓库相对路径（仅日志文案，不影响行为）。

## §六 本会话改动与边界

- 新增：本报告、`data/dsqa126/`（`B7_gate_selftest.txt`、`O_own_cases.txt`、`B8_B6.txt`、`refetch.txt`）、台账 QA-119。
- 未改 `scripts/dsde213/` 任何代码；未装/未启 timer；未写生产库；未 `git add`；沙箱全部在 `/tmp`，生产 JSON/库仅只读核验。
- 编号：台账 QA 回合水位 117；**QA-118 已被 DS-QA-118 单（#439）占用**，按只增不复用取 **QA-119**。

---

*测试/质量 · 2026-11-27 23:02 · DS-QA-126 · PASS_WITH_CAVEAT*
