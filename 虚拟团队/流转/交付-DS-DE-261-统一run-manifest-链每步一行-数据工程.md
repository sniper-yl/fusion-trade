# 交付：DS-DE-261 · 统一 run manifest（链每步一行 + 监控扫出昨晚链全景）

- 线别：系统线 · 角色：数据工程 · 索引 #544 · 派单 PM-957 · pre_dispatch EXIT=0
- 执行范围：派单 §一~§三为限；零写生产库 / 零 gate / 零 admission / 不碰在办单（#541/#542/#529/#505）
- 台账回合：**DE-273**（落盘前 `grep -c '回合 DE-273'`=0 自证；DE 段水位 DE-272）
- R11：预取 **PM-958**（代码改动；QA 重点抽验 E1 写入幂等 + E3 监控全景聚合 + E4 漏步告警）

## 〇、执行摘要

| 项 | 结果 |
|---|---|
| 写入方（§一.1） | `run_daily_chain.py` 新增 `append_run_manifest`：每 step 终态追加一行 JSONL 至 `data/monitor/run_manifest.jsonl`（trade_date/step_id/status(ok\|fail\|skip)/elapsed_s/ts/note 六字段）；**只追加不覆盖**（同 trade_date 同 step 重跑追加新行、ts 区分）；cmd_run/cmd_backfill 双接线 |
| 监控消费（§一.2） | `monitor_tasks.py` L2 扩展第 7 项 `_chain_manifest`（只读扫）：取最新 trade_date 按 step 聚合（同 step 重跑取 ts 最新）→ 全景 N 步/ok/fail/skip + 失败清单（warning）+ 漏步（critical）+ manifest 缺失/为空「无链记录」（warning，禁静默） |
| 既有输出（§一.3） | 各 step json（data/daily_chain/run_*.json、dsde155/231/258）**全部保留零改动**——manifest 并行新增 |
| E1~E5 | E1 写入 ✅ · E2 格式+幂等 ✅ · E3 全景聚合+失败清单 ✅ · E4 漏步告警 ✅ · E5 无链记录不静默 ✅ |
| C1~C3 | C1 既有 json 未动 ✅ · C2 追加不覆盖（首行 md5 不变）✅ · C3 监控零写 manifest（md5 前后一致）✅ |
| 最小 diff | run_daily_chain.py **纯插入 0 删**（+45 行：manifest 函数 + 2 处调用）；monitor_tasks.py +99/-2（L2 第 7 项方法 + docstring 行 + check() 拼接行）——**链判定/阈值/调度逻辑零触碰**（run_chain/health_step/alert_step/should_alert 未动） |

## 一、实施（§二 · 只改两文件）

**写入方 `scripts/run_daily_chain.py`**（纯新增，无删改）：
- `_MANIFEST_STATUS` 映射：ok→ok / failed→fail / skipped→skip / blocked（S0 到达戳未到）→fail（note=到达戳未到）；failed note=输出尾 160 字符；skipped note=reason。
- `append_run_manifest(cfg, run_log, only_steps)`：JSONL 追加（`open(path,'a')`）；路径 `cfg.storage.run_manifest` 可覆写（默认 `data/monitor/run_manifest.jsonl`，config 零改动）；`only_steps` 隔离模式未选中 step **不落行**（未真实执行，避免假全景）。
- 接线：`cmd_run` 与 `cmd_backfill` 链末各一次，`[run_manifest] {...}` 原样输出。

**监控消费 `scripts/monitor_tasks.py`**（L2 六项 → 七项）：
- 新增 `L2BusinessMetricsChecker._chain_manifest`，三个 metric 分路（R-5 去重键独立）：
  - `l2:chain_fail`：失败步骤清单（step_id+note）→ warning；无失败 → info。
  - `l2:chain_missing_step`：对照 `config/daily_chain.yaml` 期望步骤（只读 safe_load），任一步 manifest 无行 → **critical 漏步告警**；链清单不可读 → warning（检查跳过非静默）；齐 → info。
  - `l2:chain_panorama`：全景聚合 `N 步 ok=A fail=B skip=C 缺失=D` → 干净 info / 有缺失或失败 warning。
- manifest 不存在/为空 → warning「无链记录：…链尚未产出，非静默」（E5）。
- **只读**：仅 `open(mf)` 读 + `yaml.safe_load` 读链清单，零写 manifest（C3 实证）。

## 二、验收（§三 · E1~E5 原样输出，详见 data/dsde261/e2e_evidence.md）

| # | 验收 | 结果（原样输出摘录） |
|---|---|---|
| E1 | 写入 | `[run_manifest] {"trade_date": "2026-12-03", "rows": 1}` + `{"step_id": "S_check_live_tables", "status": "ok", "elapsed_s": 0.5, "ts": "…16:51:31", …}`（隔离跑只读 step，未选中 15 步不落假行） |
| E2 | 格式 | 2 行逐行 `parse=OK fields_missing=[]` → ALL_FIELDS_COMPLETE；全状态映射单测 ok/fail/skip/blocked→fail/unknown→fail 五路正确 |
| E3 | 全景 | `链全景 trade_date=2026-12-02：16 步 ok=14 fail=1 skip=1 缺失=0` + `链失败步骤 1：S_fetch_yjyg（note）` + `链 16/16 步齐，无漏步` |
| E4 | 漏步 | `🔴 [CRITICAL] 链跑漏步：1 步 manifest 缺失（trade_date=2026-12-02）：S_fetch_dzjy`（合成缺一步 manifest） |
| E5 | 无记录 | `⚠️ [WARNING] 无链记录：run manifest 不存在——链尚未产出，非静默`（状态重置后干净放行；同 metric 30min 窗口内去重属 R-5 既有设计，消息仍落盘可见） |

## 三、反例自查（§三 · C1/C2/C3）

1. **C1（既有 json 被删/改 → 驳回）**：DS-DE-258 四件 `data/dsde258/run_20261203_10*.json` 4/4 在；`data/daily_chain/` 16 个 json 全在（含 E1 两件新输出，链自身行为未变）→ 不成立 ✅
2. **C2（manifest 行覆盖旧行 → 驳回）**：同 step 重跑 1→2 行、首行 md5 前后一致（48077e7c…）、ts 区分；实现纯 `open('a')` 追加 → 不成立 ✅
3. **C3（监控写 manifest → 驳回）**：E4 监控实跑前后 manifest md5 一致（378a36eb…）、行数一致（15）→ 监控只读零写，不成立 ✅

## 四、三必答

- **数据口径声明**：**未动**——本单零生产库写（manifest 是新 JSONL 文件；监控只读扫）；config 判定阈值零改动；既有各 step json 输出与消费零改动；无第三套口径。
- **指标来源声明**：**未动**——`src/indicators/` 与盘后/实时管线零改动；监控新增项只读聚合 manifest，不产生任何新指标口径，R4/R5 不受影响。
- **未成交/未执行记录**：不涉及——无回测、无信号、无交易。

## 五、交付硬自检（PM-892 定版 · 三行）

1. **交付件**：`虚拟团队/流转/交付-DS-DE-261-…-数据工程.md`，首行「# 交付：DS-DE-261 · 统一 run manifest」✅；mtime 晚于派单（PM-957）✅
2. **取证**：`data/dsde261/` 逐文件非零自查=0；清单——`e2e_evidence.md`(4,049) / `e1_e2_real_manifest.jsonl`(276) / `fixture_e3_full16.jsonl`(2,305) / `fixture_e4_missing1.jsonl`(2,131) / `diff_run_daily_chain.diff`(9,943) / `diff_monitor_tasks.diff`(9,638) ✅
3. **关键验收命令原样输出**：`[run_manifest] {"rows": 1}` · `ALL_FIELDS_COMPLETE` · `链全景 …16 步 ok=14 fail=1 skip=1 缺失=0` · `🔴 [CRITICAL] 链跑漏步…S_fetch_dzjy` · `⚠️ [WARNING] 无链记录…非静默` · md5 前后一致（C2/C3）✅

## 六、边界与遗留

- **状态**：**交付件已落盘，待 PM 受理检查→粗评**。有代码改动 → 公共条款 §四 必派 R11（PM-958 预取）。索引 #544 状态行由 PM 本线追加。
- **代码改动**：仅 `scripts/run_daily_chain.py`（+45/-0）与 `scripts/monitor_tasks.py`（+99/-2，L2 区）。未 commit；`data/`（含 manifest）不入 git；config 零改动（manifest 路径用代码默认，storage.run_manifest 预留覆写键）。
- **未碰**：派单文件、unit/timer、sudo、在办单、monitor 判定/去重逻辑（should_alert/_handle_result）、链 run_chain/health_step/alert_step 判定逻辑、既有 json 输出、git commit。
- **过渡态说明（如实）**：真 manifest 当前仅 2 行真实隔离跑（trade_date=2026-12-03 只含 S_check_live_tables）→ 监控现会如实报「15 步缺失」critical——**今晚 20:35 全链自然跑齐 16 步后归零自清**（每步终态均落行，含 skip）；这是漏步检查对「部分跑」的如实反映，非误报。
- **E3/E4 合成 fixture 已撤换**：测试 manifest 均已移除并恢复真实 manifest（e2e_evidence.md 记录全Swap过程）；fixture 文件留存供 QA 复跑。

*数据工程 · 2026-12-03 · DE-273 · DS-DE-261 · 待 PM 受理*
