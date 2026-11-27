# 复核单：DS-QA-125 独立复核 DS-DE-211 续令③（F-1 阻断项返工）

> **复核单号**：DS-QA-125　**委托**：PM　**承接**：测试/质量（独立会话）
> **被复核单**：DS-DE-211 续令③（索引 #442）　**签发**：2026-11-27 22:5x
> 📌 提示词见会话正文

---

## §零 对象与交付方结论

| # | 对象 | 路径 |
|---|---|---|
| 1 | 采样器（返工） | `scripts/live_sampler_sina.py`（+82/−14） |
| 2 | 新单测 | `scripts/dsde211/test_l2_contract.py`（8 用例） |
| 3 | 交付件续令③注记 | `虚拟团队/流转/交付-DS-DE-211-sina源live采样器重写与L2接管-数据工程.md` §续令③（交付时间戳 2026-11-27 21:18） |
| 4 | 证据 | `data/dsde211/`（failures 样例、节拍实测、监控输出） |

**交付方结论**：F-1 阻断项、R-2 节拍、R-3 耐久三项必修已完成，R-4 仅文档说明。

**PM 已做的初核**（不作结论）：`split_samples` / `append_samples` 已分离；`append_samples` 对非成功行 `raise ValueError`；`append_failures` 落 `data/dsde211/failures_*.jsonl`；节拍改 monotonic 绝对累加；`os.fsync` 两处；`host` 已参与 URL；`monitor_tasks.py` 未改；PM 实跑单测 **8/8 passed**。口径 diff 无删除行。

---

## §一 复核目的

确认 **DS-QA-122 判定的 F-1 阻断项是否真正消除**，而不是把问题从"写空行"换成"写坏文件"；并确认三项必修未引入新缺陷。

---

## §二 必验点

### A. 三机械
报告 mtime 晚于本单；首屏署名「测试/质量（独立会话）」；结论可复跑。

### B. F-1 是否真消除（**核心**）
- B1 **全失败**：注入两档 host 全 timeout → 断言 `data/dsde116/samples_*.jsonl` **零文件新增**、`failures_*.jsonl` 有对应条数；
- B2 **部分缺票**：3 只只回 2 只 → 断言成功 2 只有文件各 1 行、失败 1 只**无任何 samples 文件**；
- B3 **绕过路径**：直接调用 `append_samples` 传入 `ok=true` 与非 ok 混合列表 → 应抛 `ValueError`，且**不得留下半截文件**；
- B4 **全成功**：不得产生 `failures_*.jsonl`。

### C. 监控联动（证伪「故障不可见」）
- C1 用 B1/B2 产物（可在 `/tmp` 构造）跑 `monitor_tasks.py` 的 `_dsde116`（只读、离线、不得真跑定时器）：
  - B1 → `zero_sample` 应**告警**；
  - B2 → `coverage` 应判 **2/3** 并告警；
- C2 确认 `monitor_tasks.py` 本身未被改动（`git diff` 无该文件）。

### D. 节拍
- D1 `wait_next_tick` 语义：恒为 `INTERVAL`，不受本轮耗时影响；
- D2 独立注入 fake clock 造 3 个 tick，验证间隔均为 120s（含超时重置分支 `PACING_OVERRUN`）。

### E. 耐久与死参
- E1 `os.fsync` 覆盖两处写盘（L2 契约、failures）；用 mock 断言调用；
- E2 `_fetch_once` 的 `host` 已用于 URL 拼接（L141），不再是死参。

### F. 口径未回退（对照 QA-122 已 PASS 项）
- F1 `sample_ts` 仍为**接收时刻**且晚于 `request_ts`；
- F2 `query_time=None`、`caliber='sina_local_rtt'`、`market_status` 盘后为 `closed`；
- F3 `trade_date` 取值未变；
- F4 未写 `data/dsde116/` 既有样本、未改 rt-poll/dsde116/src。

### G. R-4
交付件是否写明「`trade_calendar` 只存开市日 → 不在日历 exit 3」，且**未**插入 `is_open=0` 行。

---

## §三 必答三问

1. 源站全挂时，监控现在会不会**真的报出来**？
2. 失败样本有没有换个地方继续污染（比如写进 failures 后又写回契约）？
3. 三项必修有没有把已 PASS 的口径弄坏？

---

## §四 输出与边界

- 报告落 `虚拟团队/流转/复核报告-DS-QA-125-独立复核-DS-DE-211-续令3-测试质量.md`；
- 结论四选一，每条带命令+输出；须附 B1/B2/C1 的实测证据；
- 只读：不改仓库文件、不写生产库、不写 `data/dsde116/`、不启停 systemd、不 `git add`；
- 允许在 `/tmp` 构造数据。

---

*PM · 2026-11-27 PM-653 · DS-QA-125*
