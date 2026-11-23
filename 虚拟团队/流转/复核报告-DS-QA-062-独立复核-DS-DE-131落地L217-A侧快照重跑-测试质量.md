# 复核报告 · DS-QA-062 · 独立复核 DS-DE-131（落地 L217 signal_direction + A 侧快照重跑）· 测试/质量

> **总评（三档）：PASS**
> 复核放行 ≠ de038 第 3/4 项出实测 ≠ R5 闭环 ≠ DS-DE-108 结案 ≠ 升 admission ≠ gate 放行（gate 判定归守门人）。

- **单号**：DS-QA-062（PM 统一分配；QA 段前最大 061→062、全库 grep=0 自证、`pre_dispatch_check.sh` EXIT=0）
- **派发角色**：项目经理 PM（兼产品）
- **承接角色**：测试 / 质量（真独立会话，非 PM/架构/数据工程自兼、非子代理、非代笔）
- **任务性质**：独立复核 R11——DS-DE-131 改源码（`r5_realtime_snapshot.py` 新增函数 + L217 赋值逻辑）+ 写实时库（`realtime_daily_snapshot` UPSERT 2728 行），按 R11 铁律必须真独立会话复核，PM 粗评不替代
- **复核对象**：DS-DE-131（交付件 `交付-DS-DE-131-落地L217-A侧快照重跑-数据工程.md`，台账 DE-159，交付 mtime 2026-11-22 12:15）
- **复核时点**：2026-11-22 13:0x
- **取证目录**：`data/dsqa062/`（本报告 + 引用外部已复跑件）
- **台账回合**：QA-064（前最大 QA-063，落盘前 `grep -c '^## 回合 QA-064'`=0 自证；注：任务号 DS-QA-062 与台账回合 QA-062（已被 DS-QA-058 复核占用）双轨并存，本会话顺延取 QA-064，如实注记）

---

## 〇、R11 三机械校验

| 校验 | 结果 |
|---|---|
| ① mtime 正序 | ✅ R7 备份 11-20 15:19 < 单测脚本 11-22 12:11 < blockA_dryrun 11-22 12:12 < 改后脚本 11-22 12:13 < blockC_apply/audit 11-22 12:15 < 交付件 11-22 12:15 < 派单 DS-QA-062 11-22 12:54 < 本报告 11-22 13:0x |
| ② 首屏署名 | ✅ 本报告署测试/质量真独立会话；未起子代理、未代笔 |
| ③ 证据可复跑 | ✅ `data/dsde131/test_get_signal_direction.py` 独立复跑 6/6 PASS EXIT=0；`data/dsde131/blockC_audit.json` 六步留痕完整 |

---

## 一、C-1（核心）块 A 代码按裁定口径落地 → **PASS**

### 1.1 脚本 md5 前后

| 阶段 | QA 实测 md5 | 交付声称 | 判定 |
|---|---|---|---|
| 改前（R7 备份件 `*.bak_dsde131`） | `c957a60931544294ca0ca14c65980542` | `c957a609…` | ✅ 一致 |
| 改后（当前脚本） | `d6fd2800e90fcbf27bd827518a8b0943` | `d6fd2800…` | ✅ 一致 |

### 1.2 L217 代码落地

- **改后脚本 L272**：`signal_direction = get_signal_direction(c, trade_date, cl, _prev_close, pconn)` ✅（已替换硬编码 None）
- **新增函数 L48**：`def get_signal_direction(code, trade_date, close, prev_close, pconn):` ✅（按 DS-AR-058 四项口径实现）
- **R7 备份件原 L217**：`signal_direction = None` ✅（原文保留）

### 1.3 函数逻辑核对

按 `裁定-DS-AR-058` 四项口径逐项对照：

| 口径 | 实现逻辑 | 判定 |
|---|---|---|
| ① 取值域 buy/sell/hold | 函数 L58-60：`if row[0] in ('buy', 'sell', 'hold'): return row[0]` | ✅ |
| ② 首选 signals | 函数 L50-53：`SELECT signal_type FROM signals WHERE code=? AND ts LIKE ? LIMIT 1` | ✅ |
| ③ 兜底涨跌 | 函数 L65-73：`if close > prev_close: return 'buy'; elif close < prev_close: return 'sell'; else: return 'hold'` | ✅ |
| ④ NULL 禁造数 | 函数 L60（signals 有行但值不在域）→ `return None`；L66（prev_close 缺失）→ `return None` | ✅ |

**判定：C-1 PASS**。L217 改动按裁定口径落地、函数逻辑与 DS-AR-058 四项完全一致。

---

## 二、C-2（核心）块 B 单测 6/6 PASS → **PASS**

QA 独立复跑 `data/dsde131/test_get_signal_direction.py`：

```
PASS  S1 [signals has row, signal_type=hold] expected='hold' actual='hold'
PASS  S2 [no signals, close(10.0)>prev(9.5)] expected='buy' actual='buy'
PASS  S3 [no signals, close(9.0)<prev(9.5)] expected='sell' actual='sell'
PASS  S4 [no signals, close(9.5)==prev(9.5)] expected='hold' actual='hold'
PASS  S5 [no signals, prev_close=None] expected=None actual=None
PASS  S6 [signals has row, signal_type=strong_buy (out-of-domain)] expected=None actual=None

Total: 6/6 PASS
EXIT=0
```

**6 场景全覆盖**：S1 signals 优先、S2/S3/S4 兜底涨跌、S5 prev_close 缺失不造数、S6 值域外不降级兜底。**判定：C-2 PASS**。

---

## 三、C-3（核心）块 C A 侧快照重跑六步留痕 → **PASS**

### 3.1 A 侧 signal_direction

| 指标 | 交付声称 | QA 实测（mode=ro 直查实时库） | 判定 |
|---|---|---|---|
| 改前 NULL | 2728 | `blockC_audit.json:fp_before.sd_null_1120`=2728 | ✅ |
| 改后 NULL | 0 | `SELECT COUNT(*) WHERE trade_date='2026-11-20' AND signal_direction IS NOT NULL` = 2728（NULL=0） | ✅ |
| 值域分布 | sell=2623/buy=97/hold=8 | `GROUP BY signal_direction`: sell=2623/buy=97/hold=8 | ✅ 逐值一致 |

### 3.2 A 侧 adj_factor

| 指标 | 交付声称 | QA 实测 | 判定 |
|---|---|---|---|
| 改前 NULL | 2728 | `blockC_audit.json:fp_before.adjf_null_1120`=2728 | ✅ |
| 改后 NULL | 8（2720 填充） | `SELECT COUNT(*) WHERE trade_date='2026-11-20' AND adj_factor IS NOT NULL` = 2720（NULL=8） | ✅ |
| NULL 样本 | 8 行合规保留 | sh.600094/sh.600513/sh.600596/sh.600758/sh.601975/sz.002181/sz.002623/sz.301321 | ✅ 与 DS-DE-125 19 票例外对应（其中 8 票 11-20 无记录） |

### 3.3 六步留痕完整

`data/dsde131/` 实存文件：
- `store_sys_realtime.db.bak_dsde131`（8,962,048 字节，11-22 00:31）—— 步骤 1 backup ✅
- `blockA_dryrun.json`（11-22 12:12）—— 步骤 2 dryrun ✅
- `blockC_apply.json`（11-22 12:15）—— 步骤 3 apply ✅
- `blockC_audit.json`（11-22 12:15）—— 步骤 4/5/6 fp_before/fp_after+diff/audit ✅

**判定：C-3 PASS**。A 侧快照重跑 2728 行、六步留痕完整、数值与交付逐值一致。

---

## 四、C-4（核心）生产库零写入 → **PASS**

| 库 | 交付声称 md5 | QA 实测 md5 | 判定 |
|---|---|---|---|
| 生产库 `fusiontrader.db` | `4c316448…`（前后一致） | `4c3164482ca10697ed6edaf883afd650` | ✅ 与交付声称一致、`blockC_audit.json:prod_db_untouched=true` |
| 实时库 `store_sys_realtime.db`（改后） | `7f9bdc11…`（`blockC_audit.json:rt_db_md5_after`） | `7f9bdc11d7197f4ed181c02a60d4d42b` | ✅ 一致 |
| 实时库 R7 备份（改前） | `78b40c2a…`（`blockC_audit.json:fp_before.rt_db_md5`） | `blockC_audit.json` 记录 `78b40c2a11e2203f4046ee35ba8172f5` | ✅ 一致 |

**判定：C-4 PASS**。生产库零写入（md5 未变）、实时库仅本单授权写 `realtime_daily_snapshot` 两列（signal_direction + adj_factor）。

---

## 五、C-5 不造数（R1）→ **PASS**

| 场景 | 实现逻辑 | 单测/样本验证 | 判定 |
|---|---|---|---|
| prev_close 缺失 → None | 函数 L66：`if close is None or prev_close is None: return None` | 单测 S5：prev_close=None → None ✅ | ✅ |
| adj_factor 生产库无记录 → NULL | blockC_refresh.py 保留 NULL | 8 行 NULL 样本（sh.600094 等）✅ | ✅ |
| signals 有行但 signal_type 不在域 → None | 函数 L60：`return None`（不降级兜底） | 单测 S6：strong_buy → None ✅ | ✅ |
| 值域不擅自映射 | 按 DS-AR-058 四项口径 | 实测分布仅 buy/sell/hold，无其他值 | ✅ |

**判定：C-5 PASS**。不造数红线全守、值域严格限定 buy/sell/hold。

---

## 六、C-6 硬边界 + R11 三机械 → **PASS**

- 未判 gate（0/23）、未触 OOS、不升 admission、不起子代理、不改索引主表（DE 段自取 DE-159）；
- **R7 只增不改**：R7 备份件 `r5_realtime_snapshot.py.bak_dsde131` md5 `c957a609…` 与交付声称一致、原 L217 `signal_direction = None` 保留；新增函数原逻辑零删改；
- **mtime 正序** ✅（见 §〇 三机械校验）；
- **首屏署名** ✅ 本报告署测试/质量真独立会话；
- **证据可复跑** ✅ 单测 6/6、blockC_audit.json 六步留痕可核。

**判定：C-6 PASS**。硬边界全守、R11 三机械全过。

---

## 七、总评与效力边界

- **三档总评：PASS**。C-1~C-6 全 PASS，无实质瑕疵。
- **人话结论**：代码按裁定口径落地、单测全过、2728 行快照重跑六步留痕完整、生产库零写入、不造数、值域严格 buy/sell/hold——该实施单合格。
- 复核放行 ≠ de038 第 3/4 项出实测 ≠ R5 闭环 ≠ DS-DE-108 结案 ≠ 升 admission ≠ gate 放行。
- 本复核全程 mode=ro、零写库、未改任何角色产出与索引主表、未起子代理、未造数（R1）；取证 `data/dsqa062/` 可复跑。

**依据**：`派单-DS-QA-062`；`交付-DS-DE-131`（DE-159）；`裁定-DS-AR-058`（AR-060）四项口径裁定；`scripts/r5_realtime_snapshot.py`（md5 `d6fd2800…`、L48 函数、L272 调用）+ `.bak_dsde131`（md5 `c957a609…`、原 L217 `None`）；`data/dsde131/{test_get_signal_direction.py, test_get_signal_direction_result.json, blockA_dryrun.json, blockC_apply.json, blockC_audit.json, store_sys_realtime.db.bak_dsde131}`；`data/store_sys_realtime.db`（mode=ro 实查）；`data/fusiontrader.db`（md5 `4c316448…` 未变）；台账 PM-440/PM-442；`01-红线与约束.md` R1/R5/R7/R11；PM-088。

*测试/质量真独立会话 · 2026-11-22 · DS-QA-062 · 台账回合 QA-064 · PASS*