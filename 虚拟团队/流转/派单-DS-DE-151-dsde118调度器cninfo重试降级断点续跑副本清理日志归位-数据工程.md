# 派单 · DS-DE-151 · DSDE118 财报公告日调度器加固（cninfo 有限重试 + 单票降级 + 断点续跑 + 副本清理 + 日志路径归位）

**派单方**：项目经理 PM（PM-510 台账回合）
**承接方**：数据工程
**单号**：DS-DE-151（DE 段下一位，全库前缀查重=0，`pre_dispatch_check.sh DS-DE-151` 三源一致）
**性质**：正式加固单（非粗评返工）

---

**触发原因 1（cninfo 504）**：**2026-11-23 16:00 计划任务 `FusionTrader-DSDE118-DisclosureScheduler` 失败**（LastTaskResult=1）：

- 日志原文 `data/slde090r/error_20261123_162349.json`：`HTTPError 504 Gateway Time-out for url: http://www.cninfo.com.cn/new/hisAnnouncement/query`
- 卡在第 519 行 `build_records(em_df, universe)` → 第 229 行 `fetch_cninfo_active(code6)` → 第 148 行 `r.raise_for_status()`
- 23 分钟备份+东财全市场打底全白做；生产库 md5 **未变**（零写库，✅）
- cninfo 504 是瞬时故障，手工复测已恢复（200 / 0.18s）

**触发原因 2（R-0 print bug，17:27 补跑暴露）**：PM 17:27:08 触发计划任务本体，CNINFO 全量覆盖完成、`stock_disclosure_schedule` 写入 75 行、S5 非空率 100% 达标、生产库 md5 `2a51e350…` → `7620ac73…`——**但脚本崩在成功后的 `print`**，`data/slde090r/error_20261123_175843.json` 记 `KeyError: 'failed_count'`（详见 R-0）。**两个触发原因都要求立即修复**，加固交付一并解决。

## 二、必须修复的五项（R-0~R-5，含 17:27 补跑暴露的 print 字段 bug）

### R-0 print 语句字段访问 bug（17:27 补跑新暴露，必修）

**事实**：17:27:08~17:58:43 计划任务补跑（PID=20112），CNINFO 全量覆盖完成、`stock_disclosure_schedule` 已写入 75 行今日记录（`change_count>0` = 75、`actual_disclosure_date` 非空 = 75、S5 非空率 = **100% 达标**）、生产库 md5 已从 `2a51e350…` 变为 `7620ac73…`——**但脚本在成功后的 `print` 语句崩掉，run log 没落盘**。

**根因**（`scripts/dsde118_disclosure_scheduler.py` 第 563 行）：
```python
print(f"  S5 pass={s5['pass']} detail={s5['S5']} failed={s5['failed_count']}")
```
`failed_count` 实际嵌套在 `s5['S5']['failed_count']`（见 `selfcheck_s5` 第 403 行 `return {"S5": {..., "failed_count": len(failed)}, "pass": ..., "failed_codes": failed}`）；顶层 `s5['failed_count']` 抛 `KeyError: 'failed_count'`，第 575 行 `run_log` 构造前的 `pc.close()` 都没执行到。

**修复要求**：

- 第 563 行 `s5['failed_count']` → `s5['S5']['failed_count']`（与 `selfcheck_s5` 实际返回结构对齐）
- 同步审阅第 575~586 行 `run_log` 字段：`"S5": s5["pass"]`、`"S5_detail": s5["S5"]`、`"S5_failed_count": s5["failed_count"]`——**`s5["failed_count"]` 仍是顶层访问、仍会炸**，一并改为 `s5["S5"]["failed_count"]`
- **顺手加固**：所有 `print(f"... s5[...] ...")` 语句加防御性 `.get()`，避免因字段错位让脚本在**成功写入后**崩溃丢失 run log
- **禁止事项**：不改 `selfcheck_s5` 函数返回结构（那是 S5 契约）；不改 S1~S4 自检逻辑；不改 `stock_disclosure_schedule` schema

### R-1 cninfo 有限重试（必须）

在 `fetch_cninfo_window` 或 `fetch_cninfo_active` 外包一层：

- 重试 3 次，指数退避 `1s, 2s, 4s`（可选加 jitter ±500ms）
- 仅对 `HTTPError` 且 `response.status_code in (502, 503, 504)` 与 `requests.exceptions.Timeout` / `ConnectionError` 触发重试
- 3 次全失败 → 抛 `RetriesExhausted`（带末次响应码与 code6），由 R-2 决定后续
- **业界通行做法**：requests `Retry` + `urllib3.util.retry.Retry`；不要硬 sleep 轮询（占资源）

### R-2 单票失败降级（核心，不得整单崩）

在 `build_records` 循环体内：

- 单票 `RetriesExhausted` 或任何未预期异常 → **记 error log + 跳过该票继续**，不抛出中断
- 主流程结束后汇总打印：`cninfo_fail_n=N failed_codes=[...]`
- 失败票必须如实写入 error log（含 code、异常类型、末次响应码），禁止静默丢弃
- **禁止事项**：不得把"跳过"伪装成"成功"；run log 里必须有 `cninfo_fail_codes` 字段

### R-3 断点续跑（run_id 幂等）

- 现有 `is_idempotent_skip` 按日判幂等，但失败后的重跑仍会重跑全部 5222 只
- 改为：以 `run_id`（时间戳）为单位记录"已成功写入主库的 code 集合"（落盘到 `data/dsde118/progress_{run_id}.json`）
- `--force` 且存在 `progress_*.json` 时，自动跳过已入库票、只跑剩余
- 全量完成后再写 `run_*.json`，幂等判定仍以最终 run log 为准
- **目的**：避免下次 504 后再手工重跑 25 分钟

### R-4 副本清理策略（磁盘告急）

`data/dsde118/` 当前占 **12G**：

```
backup_dsde118_20261123_160001.db  3.8G  （16:00 失败场遗留）
replica_dsde118_20261123_160001.db 3.8G  （16:00 失败场遗留）
backup_dsde118_20261123_170421.db  3.8G  （17:04 补跑遗留）
replica_dsde118_20261123_170421.db 3.8G  （17:04 补跑遗留）
（171517/172605 同样会新增）
```

加固要求：

- **成功写入主库后**，自动删除本次的 `backup_dsde118_*.db` 与 `replica_dsde118_*.db`
- **失败**时保留（备取证）
- 保留近 **2 场**失败残留，超过则按 mtime 从旧到新清理（用 `pathlib` + `os.unlink`，禁止 `rm -rf` 通配）
- 落盘一个 `cleanup_log.txt`（每次清理的文件名与释放字节数）

### R-5 日志路径归位（治理口径）

- `scripts/dsde118_disclosure_scheduler.py` 第 38 行：
  ```python
  WORK = ROOT / "data" / "slde090r"  # 沿用 V3 留痕目录
  ```
- 改为 `WORK = ROOT / "data" / "dsde118"`，让 DSDE118 自己的 run/error log 落在自己的目录
- **不要碰** `data/slde090r/` 里既有的 SL-DE-105 / SL-QA-055 等策略线证据文件
- 同步更新 README/说明文档里的日志路径引用（如有）

## 三、边界（不得越界）

- ❌ 不改 `stock_disclosure_schedule` 表结构（不新增字段、不改 schema）
- ❌ 不改东财 `stock_yysj_em` 取数逻辑
- ❌ 不改交易日判定 `is_trading_day`
- ❌ 不碰生产库 `data/fusiontrader.db` 的其它表
- ❌ 不碰策略线 `data/slde094/` / `stock_l4_fund_flow_eastmoney` / `data_source_registry`
- ❌ 不改任务计划程序的触发器（周一/三/五 16:00 不变）
- ⚠️ **生产库零写库判据失效**：基准 md5 `4c316448…` 已被策略线 SL-DE-094 15:49:48 写库打破，本单**禁止**拿它当判据；必须按"本单改前 = 本单改后"自取，写进取证

## 四、验收口径（测试 R11 将逐项独立复跑）

| 项 | 判定方法 |
|---|---|
| R-0 print 字段 | 单测：直接构造 `s5 = selfcheck_s5(...)` 返回值 → 验证 `s5["S5"]["failed_count"]` 存在、`s5["failed_count"]` 不存在；再 monkeypatch `selfcheck_s5` 让 print 语句运行 → 验证无 `KeyError`、print 输出包含正确的 `failed_count` 数值 |
| R-1 重试 | 单测：mock `requests.get` 抛 3 次 504 → 验证 `RetriesExhausted` 抛出、调用计数=4（原+3 重试）、退避间隔≥1s |
| R-2 降级 | 单测：mock 第 1 只票抛 `RetriesExhausted`、其余正常 → 验证 `build_records` 返回 N-1 条、error log 有该票记录、run log 有 `cninfo_fail_codes` |
| R-3 断点 | 单测：写入 3 只到主库 → 中断 → 重跑 → 验证只跑剩余、最终 run log 完整 |
| R-4 清理 | 单测：mock 3 场失败残留 → 验证只清理超过 2 场的、成功场清完、`cleanup_log.txt` 内容正确 |
| R-5 路径 | 验证 `WORK` 常量指向 `data/dsde118/`、跑一次后 run log 落在该目录、`data/slde090r/` 未新增非本单文件 |
| 零误写库 | **注意：本任务是写 `stock_disclosure_schedule` 的调度器，实跑必然改变 md5**。"零误写库"判据为：①单测跑在 `FT_TEST_DB=data/fusiontrader_slim.db`、不触生产库；②加固后首跑使用 `--limit 0`（只走六步验证、不真写数据）或用 `is_idempotent_skip` 命中幂等、跳过写入，此时 md5 不变；③如首跑真写了数据，**md5 变更是预期**，取证应记录 fp_diff 显示"仅目标表变化、`unexpected=[]`"即为零误写库；**不引用 `4c316448…`，以 17:27 补跑后基线 `7620ac73c05de56d2b960b88a63bd00b` 为对照** |
| 单测套件 | `FT_TEST_DB=data/fusiontrader_slim.db python -m pytest tests/test_dsde118*.py -q` 全过 |

## 五、交付物

1. `scripts/dsde118_disclosure_scheduler.py` 加固后版本（含 R-1~R-5）
2. `tests/test_dsde118_hardening.py` 至少 5 个测试用例（覆盖 R-0~R-4）
3. `data/dsde118/` 下：
   - 加固后的首次实跑 run log（证明 R-0~R-5 六项在跑）
   - 加固后首次实跑的备份/副本（应在成功后自动清理，最终目录只剩失败场的旧残留）
   - 首跑 fp_diff JSON（证明"仅目标表变化、`unexpected=[]`"，即为零误写库判据）
4. `data/dsde118/hardening_evidence/` 取证目录：
   - `md5_before.txt`（加固前生产库 md5，**自取实测值**）
   - `md5_after.txt`（加固后）
   - `cleanup_log.txt`
   - `single_ticket_fail_sim.json`（mock 504 一次的降级证据）
5. 交付件落 `虚拟团队/流转/交付-DS-DE-151-dsde118调度器cninfo重试降级断点续跑副本清理日志归位-数据工程.md`

## 六、台账取号规则

- 台账回合号自取 DE 段下一位（落盘前 `grep -oh "DS-DE-[0-9]*" 虚拟团队/05-台账.md | sort | tail -1` 实际最大值，撞号报 PM）
- 索引主表状态行由 PM 维护，数据工程只在文末追加变更记录
- 单号只增不复用

## 七、粗评预判

- ✅ 修复了"单票 504 → 整单崩"和"成功后 print 崩 → run log 丢失"两个真问题，不再靠运气
- ⚠️ R-3 断点续跑的"progress 文件与最终 run log 一致性"是潜在边角，测试复核必查
- ⚠️ R-4 清理策略的"只删 DSDE118 自家文件"是硬约束，代码里应有防御性断言（只删 `backup_dsde118_*.db` / `replica_dsde118_*.db` 两个模式，不碰其它）
- ⚠️ **R-0 修复须连带审阅**：第 575~586 行 `run_log` 构造里 `"S5_failed_count": s5["failed_count"]` 也是顶层访问、**同样会炸**，必须一并改 `s5["S5"]["failed_count"]`
- ⚠️ 验收"零误写库"判据按 §四表格第 6 行执行（fp_diff 判定），不是 md5 前后相等

---

*派单落盘时间：2026-11-23 17:2x，PID 处于补跑中*
