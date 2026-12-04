# 派单：DS-DE-261 · 统一 run manifest（链每步一行 + 监控扫出昨晚链全景）

- 线别：系统线 · 角色：数据工程 · 索引 #544 · 派发回合 PM-957 · pre_dispatch EXIT=0
- 依据：对标评估件 `虚拟团队/流转/对标评估-业界-系统线-PM.md` §三 Top2（P0）+ §四排期（Top1 已结案 #543，触发「Top1 结案后」条件）
- 业界对标：Airflow/Dagster 的 run manifest 概念——每次 run 可审计、全局可读；我们现状 json 分散落 6 目录（dsde155/231/258…），要翻多个目录才知道昨晚链跑成没成

## §一 任务目标

**新增统一 run manifest**：链（daily_chain）每步执行完追加一行到 `data/monitor/run_manifest.jsonl`，监控读该 manifest 输出「昨晚链全景」——一眼看 N 步、几 ok/几 fail/几 skip、各步耗时。

### 1. manifest 写入方（`scripts/run_daily_chain.py`）

- **每 step 完成追加一行 JSON**，字段：`trade_date` / `step_id` / `status`(ok|fail|skip) / `elapsed_s` / `ts` / `note`（可选，失败原因等）
- **只追加不覆盖**（JSONL，行式）；链重跑按 `trade_date` 过滤（昨晚 vs 今晚的 run 分清）
- **幂等**：同一 trade_date 同 step 重跑 → 追加新行（用 ts 区分），不删旧行

### 2. 监控消费（`scripts/monitor_tasks.py`）

- 新增一项 check（或扩展现有 L2 业务指标）：**只读扫 `run_manifest.jsonl`**，取指定 trade_date（昨晚）的行，聚合输出「链全景」：
  - 总步数 / ok 数 / fail 数 / skip 数
  - 失败步骤清单（step_id + status + note）
  - **任一 ok 步骤缺失 → 告警**（链跑漏步）
- manifest 缺失/为空 → 明确报「无链记录」（禁静默，R5/N-5 同源）
- **只读**：监控侧只读 manifest，不写

### 3. 既有输出保留

- 现有各 step 的 json 输出（dsde155/231/258 等）**全部保留**——manifest 是**并行新增**，不删不改既有 json，避免破坏现有链与监控的既有消费

## §二 执行约束

- **只改** `scripts/run_daily_chain.py`（追加 manifest 写入）+ `scripts/monitor_tasks.py`（新增/扩展消费，最小 diff）；**链判定/阈值/调度逻辑禁动**
- manifest 写入**避链窗口**：写入是链内 step 末尾追加，随链自然发生，无需额外窗口，但**不在 19:30~21:30 链执行时段跑验收触发**（验收用 `--once`/隔离跑）
- 零写生产库（manifest 是新文件、monitor 只读扫）；不碰在办单（#541/#542/#529/#505）
- `data/` 不入 git（manifest 属 data）；config 判定阈值零改动
- 不 git commit

## §三 取证与交付

- 交付件首行「# 交付：DS-DE-261 · 统一 run manifest」
- 验收 E1~E5 + 反例 C1~C3：
  - E1 写入：`run_daily_chain.py` 改造后，`--once` 或隔离跑 → manifest 每步一行（原样输出）
  - E2 格式：每行 JSONL 合法、字段齐全（`wc -l` 行数=步数、逐行解析）
  - **E3 监控全景**：监控读指定 trade_date → 输出 N 步/ok/fail/skip 聚合 + 失败清单（原样输出）
  - **E4 漏步告警**：造「某步缺失」的 manifest → 监控告警（非静默）
  - E5 manifest 缺失 → 明确「无链记录」不静默
  - C1 既有 json 被删/改 → 驳回；C2 manifest 行覆盖旧行 → 驳回；C3 监控写 manifest → 驳回
- 台账回合 DE-2xx（落盘前 grep 自证=0；DE 段水位 DE-272，从 DE-273 起只增不复用）
- 三必答

R11：预取 **PM-958**（代码改动；QA 重点抽验 E1 写入幂等 + E3 监控全景聚合 + E4 漏步告警）。

*PM · 2026-12-03 · PM-957 · DS-DE-261 · 统一 run manifest（Top2 P0） · 待执行*
