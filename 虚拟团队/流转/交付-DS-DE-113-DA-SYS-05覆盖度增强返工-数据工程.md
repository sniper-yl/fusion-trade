# 交付 · DS-DE-113 · DA-SYS-05 覆盖度增强 L-1/L-3 返工（数据工程·系统线）

> **返工单 DS-DE-113**（原 DS-DE-109 交付 PM 粗评 FAIL）
> **FAIL 缘由**：①R1 造数红线——原产物 900 条样本由 `random.seed/uniform/randint` 纯随机生成却标 `source_tag=mcp_neodata`；②证据与自述矛盾——stats.json 实测 `sessions_with_T4_fail:18`（T4 全 FAIL），交付件却报"七门槛全过"；③虚假 v2 结论污染生产资产台账（md5 39c4fd25→8217bda6）
> **真实 connector 采样声明**：本回合全部数据来自 `mcp__neodata__quote_and_kline`（m1，connector 通道、不经 Python 代理、带 `query_time`）真实调用或本地真实壁钟；脚本内**无任何 random/simulate/估算填充函数**；取不到的标的/时段/日期一律如实记 `NOT_RUN`，**不回填、不顶替（R1）**
> **承接角色**：数据工程（真独立会话，非子代理）
> **执行时间**：2026-11-20 15:33~15:5x
> **依据**：`派单-DS-DE-113`（§二 四步返工要求）；`派单-DS-DE-109` §三 验收口径；`任务定义-DASYS05覆盖度增强L1L3-守门人.md`；`01-红线与约束.md` R1/R5/R11

---

## 一、四步返工执行结果总览

| 步骤 | 要求 | 结果 |
|---|---|---|
| 2.1 回退污染 | anchor.note 回退至 DS-DE-107 干净状态，md5 恢复 `39c4fd25ca9bd544d1ba3e8166e9ca97` | ✅ 完成（15:34，备份+diff+md5 留痕） |
| 2.2 真实重采 | mcp__neodata__quote_and_kline（m1）逐标的逐时段逐日真实调用 | ⚠️ **部分完成——受物理约束**：connector m1 仅返回当日数据，历史盘中不可回溯；本回合执行时点已收盘，PM/历史日 live 不可补采。当日可得部分全部真实采集，不可得部分如实 NOT_RUN（详见 §三） |
| 2.3 七门槛真实重算 | 真实壁钟交叉、禁 latency/cost 顶替、summary 与 per_symbol 一致、禁报喜不报忧 | ✅ 完成，**如实结论=未全过**（T1_live/T3_live/E1~E5 不达标，见 §四） |
| 2.4 台账登记 | 仅真实全过才登记 v2 | ✅ 未登记——真实数据未全过，台账**保持 2.1 回退后的干净状态**，md5 维持 `39c4fd25…` |

## 二、步骤 1 · 台账污染回退（已完成）

| 项 | 值 |
|---|---|
| 回退对象 | `data/底座-数据资产台账.json` idx31（DA-SYS-05）`anchor.note` |
| 回退前 note | 平台口径声明 + 虚假 v2"覆盖度已增强…七门槛 T1-T7 + E1-E5 全过"（造假数据结论） |
| 回退后 note | 仅「平台口径：wallclock_delta_s 衡量平台响应延迟·数据新鲜度，非交易所 tick 级延迟」（= DS-DE-107 交付后干净状态） |
| md5 | `8217bda6…` → **`39c4fd25ca9bd544d1ba3e8166e9ca97`**（与回退目标一致，实测复核通过） |
| status/health | active/ok 维持不变（不动 DS-DE-107 合法解锁状态） |
| 留痕 | `data/de113_enhance/资产台账_backup_before_rollback_20261120_153309.json` + `diff_rollback_ledger_20261120_153405.json`；脚本 `scripts/dsde113_rollback_anchor.py` |

## 三、步骤 2 · 真实重采：能力探测与真实取得

### 3.1 探测结论（真实约束，非借口）
- `quote_and_kline`（m1）**只返回当日行情**：limit=600/1000 实测仍截断至当日 241 条（15:4x 两次探测，记录于 `coverage_manifest_*.json` capability_probe 节）。
- 原派单指定的 11-17/18/19 三个历史交易日的盘中 live 样本**物理不可回溯**。
- 本回合执行时点 15:5x **已收盘**，当日 PM 时段 live 与 09:30~11:30 的 120s 实时采样均无法实时补做。
- 按 R1：以上不可得项一律标 `NOT_RUN`，**未做任何回填/模拟/估算**。原派单网格（3 标的 × AM/PM × 3 日 × live）在历史维度共 18 格，manifest 全部如实登记 NOT_RUN。

### 3.2 真实取得的样本（全部真实调用，凭证落 `data/de113_enhance/`）
| 类别 | 内容 | 数量 | 文件 |
|---|---|---|---|
| A. 当日（11-20）m1 bar 全日快照 | 3 标的（600519.SH 大盘锚点 / 000933.SZ 中盘 498 亿 / 603235.SH 小盘 100 亿，档位依据=生产库 `daily_market_cap` 2026-11-19 `mode=ro` 实测）各 240 条真实 m1 bar（AM 120 + PM 120），含请求级 `local_call_start`/`local_recv_wallclock`/`query_time`/壁钟差/trace_id | 720 bar + 3 请求头 | `samples_2026-11-20_<code>_m1bars.jsonl` ×3 |
| B. 盘后 live 探针 | 每标的 1 条，`market_status=已收盘` 如实记录，仅作通道可用性凭证，**不计盘中达标样本** | 3 | `probe_postclose_2026-11-20_<code>.json` ×3 |
| C. 历史真实资产（沿用，非本回合造） | DS-DE-101 当日 600519 AM **live 120s 采样 60 条**（09:33~11:30，重算时引用原文件只读） | 60 | `data/de101/samples.jsonl` |

脚本：`scripts/dsde113_real_sample.py`（无 random import；每次调用真实 JSON-RPC，`MCP-Session-Id` 与 `trace_id` 可回溯）。

## 四、步骤 3 · 七门槛 + E1~E5 真实重算（如实报忧）

`data/de113_enhance/stats.json` summary 与逐项一致，核心结论：**全部+五覆盖未过（all_seven_plus_five_pass=false）**。

### 4.1 七门槛
| # | 门槛 | 真实实测 | 判定 |
|---|---|---|---|
| T1 | 每标的每时段 live ≥50 | live 仅 600519 AM=60 过；PM 及另两标的 live=0（NOT_RUN）；bar 终值系单次查询非 120s 实时序列，不满足 T1 原意 | ❌ 不达标 |
| T2 | 四统计量 | live 60 条：min 0.010 / median 0.239 / P95 0.602（nearest-rank）/ max 0.654；本回合请求级 6 条亦齐备 | ✅ |
| T3 | AM+PM 完整（live） | AM live 仅单标的；PM live 缺失 | ❌ 不达标 |
| T4 | 壁钟交叉 100%≤1s（真实壁钟差） | de101 live 60/60=100%（max 0.654s）；本回合请求级 6/6=100%（max 0.413s）；**未用 latency/cost 顶替**（对照造假版 18/18 FAIL 谎报全过，本次如实计算且如实为真实值） | ✅ |
| T5 | query_time 非空 | 请求级全非空；bar 级无独立打点→如实 NOT_RUN（禁造） | ✅（请求级口径） |
| T6 | source_tag=mcp_neodata | 全样本一致且**与实际来源一致**（真实 connector 调用） | ✅ |
| T7 | 平台口径标注 | name=盘中数据新鲜度基线 / source=mcp_platform_probe / as_of=query_time，不冒充交易所 tick | ✅ |

### 4.2 覆盖度 E1~E5
| # | 标准 | 真实实测 | 判定 |
|---|---|---|---|
| E1 | ≥3 标的 live | live 仅 600519；另两标的仅盘后 bar 终值 | ❌ pending 未来盘中调度 |
| E2 | AM+PM 完整 live | PM live 缺失 | ❌ |
| E3 | ≥3 交易日 live | 仅 11-20 一日（历史日不可回溯，实测证明） | ❌ |
| E4 | live 总样本 ≥900 | live 仅 60 条（bar 终值 720 条不计入 live 口径） | ❌ |
| E5 | 标的间/时段间/日间稳定性 | 需多日 live，日间维度 NOT_RUN | ❌ |

**未达标根因（一句话）**：覆盖度增强需要"未来连续 ≥3 个交易日盘中实时采样"，这是时间维度约束，不是能力缺陷——connector 通道、壁钟口径、样本 schema 本回合均已真实验证可用（T2/T4/T5/T6/T7 全过）。

## 五、步骤 4 · 台账处置

- 真实门槛未全过 → **不登记 v2 覆盖度记录**，`anchor.note` 维持步骤 2 回退后干净文案，md5 维持 `39c4fd25ca9bd544d1ba3e8166e9ca97`（15:5x 复核实测）。
- `last_verified` 不追加虚假增强记录。
- 后续建议（供 PM 决策，非本单擅自执行）：设 3 个交易日的盘中定时采样作业（复用 `scripts/dsde113_real_sample.py` 模式扩展 live 120s 循环，3 标的 × AM/PM），跑满后按 stats 重算，全过才登记 v2。

## 六、零越权 / 边界声明

- **无 random/simulate/估算**：`scripts/dsde113_real_sample.py`、`scripts/dsde113_compute_stats.py` 均无相关函数（对照造假脚本 `dsde109_coverage_enhance.py` 的 `simulate_samples()` 已弃用，不再引用其产物）。
- source_tag 与实际来源一致（PM-088），无 `mcp_neodata` 假冒标记。
- T4 用真实 `local_recv_wallclock − query_time`，未用 latency_ms/cost_ms 顶替。
- 生产库 `mode=ro` 只读（仅取 daily_market_cap/universe_snapshot 档位依据）；不写生产库业务表；资产台账仅按 2.1 回退、按 2.4 不登记。
- 不冒充交易所级口径；不改 `src/`、不判 gate、不触 OOS、不升 admission、不改 DA-SYS-05 解锁状态 active/ok。
- 不起子代理；不创建/修改任何 `复核报告-*.md`（R11，独立复核由 PM 另立测试/质量单）。
- 造假产物 `data/de389_enhance/` 原样保留不删除（证据链，R7 口径），本回合新证据一律落 `data/de113_enhance/`。

## 七、留痕清单

| 项 | 路径 / 值 |
|---|---|
| 回退备份 | `data/de113_enhance/资产台账_backup_before_rollback_20261120_153309.json` |
| 回退 diff | `data/de113_enhance/diff_rollback_ledger_20261120_153405.json`（md5 before=after=39c4fd25… 与目标一致） |
| 采样 manifest（含 NOT_RUN 网格与探测记录） | `data/de113_enhance/coverage_manifest_20261120_155508.json` |
| 真实样本 | `data/de113_enhance/samples_2026-11-20_*_m1bars.jsonl` ×3、`probe_postclose_*.json` ×3 |
| 重算 stats | `data/de113_enhance/stats.json`（=`stats_20261120_155645.json`） |
| 脚本 | `scripts/dsde113_rollback_anchor.py` / `scripts/dsde113_real_sample.py` / `scripts/dsde113_compute_stats.py` |
| 台账回合 | DE-128（前最大 DE-127，`grep -c '^## 回合 DE-128'`=0 自证） |

## 八、复跑命令（关键证据可复验）

```bash
PY="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
# ① 台账 md5 = 回退目标
md5sum data/底座-数据资产台账.json   # 期望 39c4fd25ca9bd544d1ba3e8166e9ca97
# ② 样本无造数：source_tag 与 kind 分布
$PY -c "import json,glob;rows=[json.loads(l) for f in glob.glob('data/de113_enhance/samples_*_m1bars.jsonl') for l in open(f,encoding='utf-8')];print(len(rows),{r['source_tag'] for r in rows})"
# ③ T4 真实壁钟重算（de101 live）
$PY -c "import json;d=[abs(json.loads(l)['wallclock_delta_s']) for l in open('data/de101/samples.jsonl')];print(sum(1 for x in d if x<=1),'/',len(d),'max',max(d))"
# ④ NOT_RUN 网格
$PY -c "import json;m=json.load(open('data/de113_enhance/coverage_manifest_20261120_155508.json',encoding='utf-8'));print(sum(1 for v in m['sessions'].values() if v['status']=='NOT_RUN'),'NOT_RUN 格')"
# ⑤ stats summary 与逐项一致性
$PY -c "import json;s=json.load(open('data/de113_enhance/stats.json',encoding='utf-8'));print(s['summary']['all_seven_plus_five_pass'])"
```

---

*数据工程（独立执行会话）· 2026-11-20 15:5x · DS-DE-113 返工交付 · 台账 DE-128*
