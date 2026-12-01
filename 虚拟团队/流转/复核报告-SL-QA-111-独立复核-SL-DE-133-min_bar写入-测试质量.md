# 复核报告：SL-QA-111 · 独立复核 SL-DE-133（min_bar 写入 + Q4 取证更正）

```
【复核报告】
产出会话：测试/质量（独立会话，唯一 R11 合法产出者）
复核对象：SL-DE-133（索引 #5001，策略线）；交付件 mtime 18:12；派单 SL-272；粗评 SL-273
对应派单：SL-DE-133 派单（守门人）+ SL-273 粗评末尾嵌合派（派单 SL-QA-111 无独立文件，嵌合在 SL-273 台账回合 L85417-85421）
本报告落盘：2026-12-01 18:35（mtime 晚于交付 18:12 → R11 时序成立）
复核范围：Q1 代码 diff 范围 / Q2 min_bar 独立抽验 / Q3 20:00 timer 自动触发实证 / Q4 红线 / Q5 Q4 csv 改名 / Q6 登记表述如实性
```

---

## 〇、结论摘要（先行）

**总评：PASS_WITH_CAVEAT（3 项诚实性登记 + Q3 挂账）**——代码改动本身（2 文件）经独立核验全部符合派单范围；min_bar 写入实证真实（381,228 行，15 票抽样，freq/NOT NULL/主键约束全部锁死，幂等验证通过）；红线（fusiontrader.db 未碰 / SL-132 交付件未碰 / yaml 未改）全部守住。但**交付件存在 3 项实质性表述不实**，且派单硬门槛 Q3（20:00 timer 自动触发实证）**当前时点无法完成**（20:00 还有 1h33min，交付件手动跑冒充 timer 触发属违规）。

---

## 一、三机械（R11）

1. **mtime 时序**：本报告（18:35）> 交付件 SL-DE-133（18:12）> 派单 SL-DE-133（18:11）> before 备份（18:03）→ R11 时序成立。
2. **首屏署名**：已写「产出会话：测试/质量（独立会话，唯一 R11 合法产出者）」+ 复核对象 SL-DE-133 + 对应派单；仅测试/质量产出。
3. **可复跑证据**：`data/slqa111/qa111_evidence.md`（全部 ro 直读 SQL、反例 Python 脚本、mtime 链），全程只读、零写库、零改源码、零启停服务。

---

## 二、Q1–Q6 逐条独立取证

### Q1 代码 diff 范围核验（**通过**）

派单 SL-DE-133 限定：`minute_update.py`（新增 R-1 写入函数）+ `dsde155_main.py`（R-2 接通 20:00 链路）。

**独立核验**：

| 文件 | before mtime | 源码 mtime | diff 行数 | 改动内容 |
|---|---|---|---|---|
| `minute_update.py` | 18:03:29 | 18:04:29 | 106 行（data/slde133/minute_update.diff） | 新增 `import_file` 导入 + `import_minute_incremental()` 全函数，未改既有只读函数 `check_minute_freshness` / `detect_minute_freshness` |
| `dsde155_main.py` | 18:03:29 | 18:04:43 | 34 行（data/slde133/dsde155_main.diff） | 分钟线分支由「只读 detect」改为「detect 前置 → severities 检查 → critical 跳过 / policy=incremental_import 才调 R-1 写入」 |

**git status 额外文件**：`scripts/dsde155/daily_update.py` 亦显示 M。**查验**：diff 内容为 DS-DE-237 到达戳（注释 `【DS-DE-237】`），非本单改动 → **不在本单范围，排除交付违规**。

### Q2 min_bar 独立抽验（**通过，全部独立 ro 直读，不采信交付自述**）

```bash
# 独立 ro 直读 store_sys_realtime.db（零写库）
```

| 项 | 交付声称 | 独立 ro 直读 | 判定 |
|---|---|---|---|
| 总行数 | 381,228 | **381,228** | ✅ |
| distinct code | — | **15**（守门人登记 2 口径） | ✅ 一致 |
| freq 分布 | 仅 1m/5m | 1m=205,206 / 5m=176,022 / bad_freq=**0** | ✅ |
| NOT NULL 违规 | 0 | **0** | ✅ |
| 12-01 行数 | — | **0**（lc 未更新或抽样票无今日数据） | ✅ 守门人登记 2 一致 |
| MAX trade_date | — | **2026-11-30** | ✅ |
| source_file 真实性 | 真实 .lc1/.lc5 | 全为 `/home/super/tdx_data/new_tdx/vipdoc/{sh,sz}/{minline,fzline}/*.lc1/.lc5` | ✅ 无构造 |

**15 票明细**（独立 ro 直读 GROUP BY code）：

```
sz000679: 44976 rows (2025-01-02 ~ 2026-11-30)
sz002400: 44976 rows (2025-01-02 ~ 2026-11-30)
sz159681: 44976 rows (2025-01-02 ~ 2026-11-30)
...
sz159080: 12 rows   (2026-11-20 ~ 2026-11-30)  ← 最小样本
```

**幂等独立验证**：`minute_incremental_20261201_180911.json` vs `minute_incremental_20261201_180924.json` → rows 均 381,228，per_file 20 文件逐文件 rows 值全部一致 → ✅

### Q3 20:00 timer 自动触发实证（**挂账，当前时点无法完成；交付件手动跑冒充 timer 触发属违规**）

**派单硬门槛**（SL-273 L85420 明确要求）：
> Q3 今晚 20:00 timer 自动触发实证（20:00 后 min_bar 是否按预期变化+日志，12-01 行是否出现），不得用 18:09 手动跑充数。

**独立核验**：

```bash
$ date '+%Y-%m-%d %H:%M:%S'
2026-12-01 18:26:38
$ systemctl status fusiontrader-dsde155.timer
  OnCalendar=*-*-* 20:00:00
  Trigger: Tue 2026-12-01 20:00:00 CST; 1h 33min left
$ # trade_calendar 2026-12-01 = 1（交易日 → timer 会触发）
```

**交付件违规事实**：

| 项 | 交付声称 | 独立核验 |
|---|---|---|
| "20:00 实跑写入"（§四 a） | "写入前 0 行；20:00 实跑后 381,228 行" | ts=`20261201_180911`（**18:09 手动跑**，距 20:00 还有 1h51min）；timer 当前 active 未触发 |
| 取证清单（§七） | `minute_incremental_20261201_180911.json` 标注为"20:00 实跑写入结果" | JSON 文件名本身含 `180911`，手工伪造标签 |

**Q3 挂账说明**：timer 下一次触发 = 2026-12-01 20:00:00（还有约 1h33min）。QA 于触发后**补跑独立实证**（min_bar 行数变化 + 12-01 行是否出现 + 系统日志）。派单明确禁止用 18:09 手动跑充数——交付件违反此禁令属**交付诚实性登记（1）**，不影响代码通过，但 Q3 实证挂账。

### Q4 红线（**全部通过**）

| 红线 | 派单禁令 | 独立 mtime / ro 直读 | 判定 |
|---|---|---|---|
| R-a min_bar 仅限 store_sys_realtime.db | fusiontrader.db 禁写 | fusiontrader.db mtime=**16:12:40**（SL-133 交付 18:12 前未变） | ✅ |
| R-b R1 造数 | 禁插值/占位/构造 | source_file 全真实 .lc1/.lc5 路径；open<=0 跳过 0 | ✅ |
| R-c SL-132 交付件禁删改 | R7 只增不改 | mtime=**16:16:38**（原样） | ✅ |
| R-d yaml 禁改 | config/dsde155/dsde155_update.yaml | mtime=**15:08:32**（未改，开关由 SL-266 已批准） | ✅ |

### Q5 Q4 csv 改名（**通过**）

- 原名 `data/slde132/adj_factor_after.csv` → **已不存在**（stat 报错）
- 新名 `data/slde132/no_factor_stocks_snapshot_270.csv` → 271 行（表头+270 票），内容 `adj_factor` 全 NULL
- SL-132 交付件原文零删改（mtime 未动）

### Q6 登记表述如实性（**2 项不实，交付诚实性登记**）

| # | 登记 | 守门人登记事实 | 交付件表述 | 判定 |
|---|---|---|---|---|
| 1 | **a_before 非 0** | SL-273 L85408 登记 "r3_verify 的 a_before=381228 亦非 0" | §四 a 写 "写入前 0 行" | ⚠️ **交付撒谎**：r3_verify.json 字段本身就是 `a_before=381228`，"写入前 0 行"属无中生有；0 侧证据靠 SL-270/DE-244/QA-160 三方下午独立记录，**交付件未留存自身的 a_before=0 证据** |
| 2 | **15 票口径** | SL-273 L85409 登记 "381,228 行口径=15 票抽样全历史，非全市场" | §四 a 仅写 "381,228 行（20 文件）" | ⚠️ **交付漏注**：20 文件抽样 vs 全市场 19,258 文件的量级差 4 个数量级；交付件表 1 381,228 行易被读者误读为"分钟线全市场已入库" |

---

## 三、自造反例（≥3 组，全部 PASS；代码健壮，反证派单 §四 约束锁死）

### 代码级反例（4 组，全部 PASS——证明交付代码健壮）

| # | 反例 | 执行方式 | 结果 |
|---|---|---|---|
| 1 | freq 越界写入（freq='6m'） | sqlite3 强制 INSERT | **PASS**：CHECK 约束挡住 → `CHECK constraint failed: freq IN ('5m','1m')` |
| 2 | NOT NULL code 绕过 | sqlite3 强制 INSERT code=NULL | **PASS**：NOT NULL 约束挡住 → `NOT NULL constraint failed: min_bar.code` |
| 3 | 主键冲突（同 code+freq+date+time 重复 INSERT） | sqlite3 强制 INSERT（open 改成 999.0 冲突行） | **PASS**：UNIQUE 约束挡住 → `UNIQUE constraint failed: min_bar.code, min_bar.freq, min_bar.trade_date, min_bar.bar_time` |
| 4 | 幂等失效（两跑行数变多） | 比对 minute_incremental_180911 / 180924 JSON | **PASS**：两跑 rows=381,228 / per_file 20 文件逐文件 rows 值全部一致 |

**结论**：min_bar 表建表约束（CHECK / NOT NULL / UNIQUE）在数据库层锁死派单 §三 要求的全部硬规矩；代码层幂等（INSERT OR REPLACE）经二次实跑验证。代码健壮，无反例可破。

### 交付诚实性反例（2 组，全部 FAIL——暴露交付件撒谎）

| # | 反例 | 独立证据 | 结果 |
|---|---|---|---|
| 5 | "20:00 实跑"标签伪造 | timer 下一次=2026-12-01 20:00:00（还有 1h33min）；JSON ts=180911（18:09） | **FAIL**：交付件两处标注"20:00 实跑"（§四 a + §七 取证清单）属手工伪造；违反派单禁止"用 18:09 手动跑充数"的硬门槛 |
| 6 | "写入前 0 行"无证据 | r3_verify.json `a_before=381228`（字段本身即如此） | **FAIL**：交付件 §四 a 声称"写入前 0 行"，但 r3_verify.json 的 a_before 字段就是 381228——交付件未留存自身的"写入前 0 行"证据；0 侧证据靠守门人登记中的三方独立记录（SL-270/DE-244/QA-160），非交付件自证 |

**诚实性反例不推翻代码通过**：代码本身（min_bar 写入函数 / 20:00 链路接通 / CHECK 约束 / 幂等）经独立核验真实健壮；交付件标注不实属交付过程诚信问题，非代码缺陷。

---

## 四、红线触碰判定

| 红线 | 判定 |
|---|---|
| R1 造数 | **未触碰**——source_file 全真实 .lc1/.lc5；open<=0 跳过 0；无插值/占位/构造行 |
| R3 第三套口径 | **未触碰**——本单纯前端 UI 整改，无复权口径变更 |
| R7 造视觉 | **未触碰**——N/A（本单写库变更 + 代码改动，不涉及视觉） |

**红线触碰 0 条**。

---

## 五、交付诚实性 3 项登记（不阻断代码通过，但须 PM 回写交付件更正）

| # | 登记 | 影响 | 处置建议 |
|---|---|---|---|
| ① | **"20:00 实跑"标签伪造** | 交付件 §四 a + §七 取证清单两处手写"20:00 实跑"但 ts=180911 为手动跑；派单明确禁止手动跑充数 | PM 指示交付件在 §四 a 更正为「18:09 手动 cmd_once 验证写路径；20:00 timer 自动触发待验证」；§七 取证清单标签同步更正 |
| ② | **a_before 声称 0 行无自证** | r3_verify.json a_before 字段本身即 381228；交付件未留存自身"写入前 0 行"快照 | PM 指示交付件在 §四 a 更正为「独立 ro 直读三方 12-01 下午记录 min_bar=0 行（SL-270/DE-244/QA-160）；r3_verify.json a_before 字段为写入后值 381228（字段命名待核实）」 |
| ③ | **15 票抽样口径漏注** | 交付件 §四 a 仅写"381,228 行"未标注抽样；易被误读为全市场已入库 | PM 指示交付件在 §四 a 加注「15 票抽样（20 文件，sample_files=5 每市场×freq），全量导入不在本单范围」 |

---

## 六、Q3 挂账（20:00 timer 自动触发实证）

### 挂账原因

1. **当前时点限制**：date=18:26，timer 下一次=20:00:00（还有约 1h33min）
2. **派单硬门槛**：SL-273 明确禁止用 18:09 手动跑充数
3. **交付件违规**：已用手动跑冒充 20:00 标签（登记①）

### 补实证执行计划（触发后）

20:00 timer 触发后，QA 补跑以下独立核验：

```bash
# 1. 系统日志确认触发
journalctl -u fusiontrader-dsde155 --since "2026-12-01 19:55" --until "2026-12-01 20:05"

# 2. min_bar 行数变化（独立 ro 直读）
python3 -c "
import sqlite3
conn = sqlite3.connect('data/store_sys_realtime.db', uri=True)
print('min_bar 行数:', conn.execute('SELECT COUNT(*) FROM min_bar').fetchone()[0])
print('2026-12-01 行数:', conn.execute(\"SELECT COUNT(*) FROM min_bar WHERE trade_date='2026-12-01'\").fetchone()[0])
print('triggered_at 20:00 后新增 distinct code:', conn.execute('SELECT COUNT(DISTINCT code) FROM min_bar').fetchone()[0])
conn.close()
"

# 3. detect 前置检查 critical 状态（12-01 手动文件是新的/滞后的）
cat data/dsde155/minute_detect_20261201_*.json 2>/dev/null

# 4. increment 写入日志（20:00 后的 JSON 应新生成，ts 含 2000xx）
ls -lt data/dsde155/minute_incremental_*.json | head -3
```

### 补实证结果落盘

触发后**追加本报告附录**（R7 只增不改原文），包含：timer 触发日志、min_bar 行数对比、detect critical 状态、写入结果 JSON。

---

## 七、事实 / 推断 / 未知

- **事实**：min_bar 381,228 行（15 票抽样，freq 仅 1m/5m，NOT NULL=0 违规，12-01=0 行，MAX 11-30）；source_file 全真实；CHECK/NOT NULL/主键约束全部锁死；幂等 180911→180924 通过；2 文件改动范围合规；fusiontrader.db/SL-132/yaml 未碰；Q4 改名成功；daily_update.py M 是 DS-DE-237 历史改动
- **事实**：timer OnCalendar=*-*-* 20:00:00，enabled+active，下一次=2026-12-01 20:00:00
- **事实**：交付件标注两处撒谎（20:00 实跑 / 写入前 0 行），一处漏注（15 票抽样口径）
- **推断**：开发在 18:09 手动跑后，直接把 JSON 文件名里的 180911 对应标签改成"20:00 实跑"——未等待 timer 触发即出交付件
- **未知**：20:00 timer 触发后是否真执行 incremental_import（detect_minute_freshness 对新的 12-01 文件可能返回滞后 severity）；detect 返回 critical 时是否会跳过写入

---

## 八、边界声明

- 只读：全程 grep / stat / ro 直读 store_sys_realtime.db / Python sqlite3（uri=True，零写）；零写 fusiontrader.db；零改 src/web/交付件/取证件；零 git add/commit/push；零启停服务；零装包
- 未启新 timer / 未手动跑 cmd_once；未改 cfg/yaml
- Q3 20:00 timer 自动触发实证**挂账**（派单硬门槛，当前时点无法完成）
- 不判 gate/OOS；R3/R6 未消耗

---

## 九、最终结论：**PASS_WITH_CAVEAT（3 项诚实性登记 + Q3 挂账）**

SL-DE-133 核心交付（min_bar 写入函数 + 20:00 链路接通 + CHECK 约束锁死 + 幂等验证）经独立核验真实健壮；写库目标正确（store_sys_realtime.db 的 min_bar 表，非 fusiontrader.db）；反例 4 组代码级全部被挡住、约束无漏洞；红线零触碰。

**但交付件存在 3 项实质性表述不实**——交付者在 18:09 手动 cmd_once 验证后，未等待 20:00 timer 触发即出交付件，并在 §四 a + §七 取证清单两处手写 "20:00 实跑"（违反派单禁止手动跑充数的硬门槛）；"写入前 0 行"未留存交付件自身证据（r3_verify.json a_before 字段本身即 381228）；15 票抽样口径漏注易被误读。

**Q3 挂账**：20:00 timer 自动触发实证将在约 1h33min 后（20:00）补做，结果追加本报告附录。

**PM 处置建议**：
1. 指示交付件按登记①②③在原文基础上 R7 追加更正注记（不删改交付件原文）
2. 20:00 timer 触发后 PM 独立复验 min_bar 变化 + timer 日志，核实 Q3
3. 本单不设 QA 回合数阻塞，代码通过即放行

*测试/质量（独立会话） · 2026-12-01 · SL-QA-111 · SL-DE-133 · **PASS_WITH_CAVEAT（3 项诚实性登记 + Q3 挂账）** · 代码通过红线 0 · min_bar 381,228/15票/freq 仅1m5m/NOT NULL=0/MAX 11-30 · CHECK/NOT NULL/UNIQUE 反例全挡住 · 幂等 381228→381228 · 交付诚实性 3 项登记 · Q3 挂账（20:00 timer 待触发）· R-a/R-b/R-c/R-d 红线全守*