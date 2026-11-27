# 复核单：DS-QA-122 独立复核 DS-DE-211 续令②（sina 采样器 + L2 接管）

> **复核单号**：DS-QA-122　**委托角色**：PM　**承接角色**：测试/质量（独立会话）
> **被复核单**：DS-DE-211 续令②（索引 #442）　**签发时间**：2026-11-27 21:1x
> **性质**：R11 独立复核（涉生产采集链路 + systemd 接管，必派）
> 📌 提示词见会话正文

---

## §零 复核对象（均已入库，commit `c5ddcee`）

| # | 对象 | 路径 | 说明 |
|---|---|---|---|
| 1 | sina 源 live 采样器 | `scripts/live_sampler_sina.py`（431 行，新建） | 主交付物 |
| 2 | `sample_ts` 接收时刻单测 | `scripts/dsde211/test_sample_ts_receive_time.py`（132 行） | 5 条断言 |
| 3 | service | `scripts/systemd/fusiontrader-live-sampler-sina.service` | `Type=oneshot` |
| 4 | timer | `scripts/systemd/fusiontrader-live-sampler-sina.timer` | `Mon..Fri 09:30` + `13:00`，`Persistent=false` |
| 5 | 交付件 | `虚拟团队/流转/交付-DS-DE-211-sina源live采样器重写与L2接管-数据工程.md` | 交付时间戳 21:05 |
| 6 | DE-209 R7 注记 | `虚拟团队/流转/交付-DS-DE-209-…-数据工程.md`（+4 行） | 补回 PM-621 / PM-626 两条 |
| 7 | 证据目录 | `data/dsde211/`（6 文件） | 不入 git，可现场复跑 |

**上一轮结论**：DS-QA-121 判 **FAIL**（交付物整体丢失）。本轮为整体重交后的第二次复核，**不得引用 QA-121 结论代替本轮判断**。

---

## §一 复核目的

独立判断续令②交付物是否**真实可用、口径正确、边界未破**，而非复述交付件自述。

---

## §二 必须独立验证的点（逐条给结论）

### A. 存在性（三机械）

- A1 报告 mtime 晚于本复核单；
- A2 首屏署名「产出会话：测试/质量（独立会话）」，**非 PM**；
- A3 结论指向可复跑的本地证据（命令 + 输出）。

### B. 代码级

- B1 `python -m py_compile scripts/live_sampler_sina.py` 通过；
- B2 独立跑单测（`pytest scripts/dsde211/test_sample_ts_receive_time.py` 或直接执行），**不得仅阅读断言**；
- B3 核对 `sample_ts` 取值点：必须是 **fetch 返回后的本地时刻**，不得等于 `request_ts`、不得取行情自带时间；
- B4 核对 `query_time` 恒为 `None`、`caliber` 不得冒充平台打点；
- B5 核对 `market_status` 三态判据是否只依赖「行情时间戳 + 本地时钟窗口 + 价格非 0」，有无前视/硬编码日期；
- B6 核对 host 回退（pool → direct）是否有 `attempts` 留痕，且失败不伪造 `ok=true`。

### C. 边界级（越界检查）

- C1 `src/data/realtime/service.py`、`src/parsers/ws_parsers.py`、rt-poll、`scripts/dsde116*` **未被修改**（`git log --oneline -3 -- <路径>` 与 `git show --stat c5ddcee`）；
- C2 交付过程**未写** `data/dsde116/samples_*`（selftest 中 `counted=false`）；
- C3 未写库（无 fv/ledger 等表变更）；若交付件声称"未写库"，须给可核证据。

### D. systemd 接管合理性

- D1 `Type=oneshot` 是否与"单次拉取即退出"语义相符；
- D2 timer 两个时点（09:30 / 13:00）是否与采样目标一致，`Persistent=false` 是否会导致漏采（如主机宕机恢复后）；
- D3 service 的 `ExecStart` 路径、`User`、日志落点是否与现有 `fusiontrader-dsde116-sampler.*` 同构；
- D4 **必须点明**：新 unit 交付后，`config/monitor_tasks.yaml` 的旧 oneshot entry 仍指向 `fusiontrader-dsde116-sampler`，属**已知待办 DS-DEV-023**，**不计入本单扣分项**，但须在报告中列为遗留。

### E. 口径一致性

- E1 `trade_date` 取 `sample_ts` 的日期部分（跟随接收日）——与现有模块是否有冲突？
- E2 `counted` 语义（正常采集 true / selftest false）是否与下游消费方约定一致。

---

## §三 必答三问（缺一不可）

1. **这份交付能直接用吗？**（能 / 有条件能 / 不能，必须给条件）
2. **口径有没有偷换？**（尤其 `sample_ts`、`query_time`、`caliber`、`market_status`）
3. **有没有越界改动或伪造证据？**（列出核查命令与结果）

---

## §四 输出要求

- 报告落 `虚拟团队/流转/复核报告-DS-QA-122-独立复核-DS-DE-211-sina采样器与L2接管-测试质量.md`
- 结论四选一：`PASS` / `PASS_WITH_CAVEAT` / `FAIL` / `无法复核`；`FAIL` 须给可执行的返工清单
- 每条结论须带**命令 + 输出**或**文件行号**，禁止「经检查符合要求」这类无数证据表述
- 不得修改被复核对象任何文件；只读复核

---

## §五 边界

- 本单只复核，不修复、不重构、不重跑生产采集；
- 可跑单测与只读命令；**不得**写 `data/dsde116/`、不得写库、不得安装 systemd 单元；
- 不装包（缺依赖先报 PM）、不起子代理、不 `git add`。

---

*PM · 2026-11-27 PM-644 · DS-QA-122*
