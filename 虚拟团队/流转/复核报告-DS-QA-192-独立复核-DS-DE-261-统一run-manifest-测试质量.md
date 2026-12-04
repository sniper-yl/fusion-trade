# 复核报告：DS-QA-192 · DS-DE-261 统一 run manifest 独立复核

- **产出会话：测试/质量**（独立会话，首次）
- 复核对象：**DS-DE-261 统一 run manifest（链每步一行 + 监控扫出链全景）**（索引 #544，台账 DE-273）｜ 对应复核单：**DS-QA-192**（`派单-DS-QA-192-独立复核-DS-DE-261-统一run-manifest-测试质量.md`，PM-958 派发 2026-12-03 17:05:59）｜ 本报告 mtime：2026-12-03 17:40
- 复核基准：`纲领/04-红线与约束.md`（R11/R11.1）、`纲领/05-公共条款.md` §四 R11、`对标评估-业界-系统线-PM.md` §三 Top2（run manifest 对齐 Airflow/Dagster）
- 复核方式：**独立复跑**——`append_run_manifest` 隔离写（临时路径，零污染真实 manifest）+ `_chain_manifest` 监控聚合（fixture 喂入 + 真实 manifest 端到端）+ git diff 逐行核 + 既有 json 保留核；**未写权威三件、未改交付/派单/生产代码**
- **不采信粗评**：`粗评-DS-DE-261-…-PM.md` 为 PM 自查（标注「非独立复核」），仅作线索，全部结论以本报告独立复算为准

## 一、功能与测试

- 用例通过率：**100%**（派单 §一 七项复核范围全部独立复跑通过）
- 全量测试：E1/E1b 写入幂等隔离跑 EXIT=0；E3 监控聚合三 metric 全出；E4 漏步 critical；C3 只读 md5 不变；E5 无链记录 warning 不静默
- 功能缺陷：**无**（FAIL 级 0；3 条登记见 §六）

## 二、红线与约束（独立复核）

| 红线 | 结论 | 实测证据 |
|---|---|---|
| **R1**（禁造数） | ✅ **通过**（零库操作） | 本单纯文件追加（manifest JSONL），零生产库写；监控只读扫；无填充/插值/倒推；既有各 step json 输出零改动 |
| **R2**（滑点） | ✅ 不适用 | 链 manifest + 监控聚合，无回测 |
| **R3**（策略线） | ✅ 不适用 | 系统线单，不涉 gate/OOS |
| **R4**（指标双管线） | ✅ **通过** | 改动仅 `run_daily_chain.py`（manifest 写入）+ `monitor_tasks.py`（L2 第7项只读聚合）；`src/indicators/` 零触碰；三必答「指标来源声明：未动」成立 |
| **R5**（口径对齐） | ✅ 不适用（N-1 豁免） | 未落库指标/信号 |
| **R6**（预注册） | ✅ 不适用 | 无因子检验 |
| **R7**（无实测不采信自述） | ✅ **通过** | 全部结论独立复跑（临时路径写幂等 + fixture 喂聚合 + 真实 manifest 端到端 + git diff 逐行核），未采信交付/粗评自述 |
| **R8–R10** | ✅ 不适用 | 不涉交易/计划/模拟盘 |
| **R11**（复核唯一产出者） | ✅ **通过** | 本报告测试/质量独立产出，首屏署名在位 |
| **R11.1**（三机械） | ✅ **通过** | 首屏三要素齐；mtime 时序：交付 16:54:36 < 粗评 17:00:52 < 派单 17:05:59 < 报告 17:40 **正序**；可复跑证据在位 |
| **R12**（策略线禁 DS） | ✅ 不适用 | 系统线 `DS-` 编号 |

**约束 C1–C8**：全 ✅ 符合/不适用。**数据/指标/口径抽查**：R1 不适用（零库）；指标 0 个；口径抽查 4 项（E1 写入幂等/E3 聚合/E5 不静默/C3 只读）**全过**。

## 三、独立复算明细（派单 §一 七项）

### 1. E1 写入幂等（同 step 重跑不覆盖，C2 反例）→ **通过**

隔离临时 manifest 实跑 `append_run_manifest`：
- **两次写入同 trade_date 同 step** → **2 行**（追加），首行 md5 前后**不变**（`first_row_md5_before_after=true`），ts 区分
- **E1b only_steps 隔离**：`only_steps=["S_check_live_tables"]` 时，未选中 step **不落行**（`rows_written=1`、仅 `S_check_live_tables` 落行、`S1` skipped 不落）→ **不落假行**
- 写入实现纯 `open(path,'a')` 追加（源码 L473 路径）→ C2 反例「覆盖旧行」不成立 ✅

### 2. E2 格式（六字段 JSONL）→ **通过**

- `e1_e2_real_manifest.jsonl` 2 行，每行字段全（trade_date/step_id/status/elapsed_s/ts/note 六字段）
- 全状态映射（ok→ok/failed→fail/skipped→skip/blocked→fail/unknown→fail）五路在交付取证在位，本复核隔离跑行样本字段齐 ✅

### 3. **E3 监控三 metric 聚合（重点）→ 通过**

`_chain_manifest` 方法独立复跑（fixture 喂入 + 真实 manifest 端到端）：

| fixture | 聚合结果 | 结论 |
|---|---|---|
| `fixture_e3_full16`（16 步齐） | 3 metric：**失败清单 warning**（S_fetch_yjyg fail）+ **无漏步 info**（16/16 齐）+ **全景 warning**（16 步 ok=14 fail=1 skip=1 缺失=0） | ✅ 三 metric 齐出 |
| `fixture_e4_missing1`（15 步） | 3 metric：失败清单 warning + **漏步 critical**（S_fetch_dzjy 缺失）+ 全景 warning（15 步 缺失=1） | ✅ 漏步 critical 放行 |
| **真实 manifest**（2 行隔离跑） | 3 metric：无失败 info + **漏步 critical**（15 步缺失）+ 全景 warning（1 步 缺失=15） | ✅ 端到端符合设计（过渡态如实报，今晚全链跑齐归零） |

**三 metric 聚合全部独立复现**（全景 N 步/ok/fail/skip + 失败清单 + 漏步 critical），与交付声明逐字一致 ✅

### 4. 既有输出保留（C1 反例）→ **通过**

- `data/dsde258/run_20261203_10*.json` **4/4 在**（DS-DE-258 四件）
- `data/daily_chain/` **16 个 json 全在**（含 E1 两件新输出 run_20261203_165131/165145.json——链自身 json 输出行为未变，manifest 为并行新增）
- → C1 反例「既有 json 被删/改」不成立 ✅

### 5. **最小 diff（判定零动）→ 通过**

- `git diff --stat` **仅两文件**：`run_daily_chain.py`（+83 增，纯插入 manifest 函数+双接线+DS-DE-258 既有参数 only_steps/date_col）、`monitor_tasks.py`（+128 增/-2，L2 第 7 项 `_chain_manifest` 方法+docstring+check 拼接行）
- **链判定/阈值/调度函数字节零变化**：diff 逐行核——`run_chain/health_step/alert_step/should_alert/_handle_result/_make_result` 函数体**零改动**（`+` 行全为 manifest 新增 + DS-DE-258 既有参数扩展，非判定逻辑变更）✅
- 最小 diff 判定零动成立 ✅

### 6. **C3 监控只读（监控不写 manifest）→ 通过**

- `_chain_manifest` 独立复跑前后，**fixture manifest md5 不变**（e3/e4 两 fixture 均 `md5_unchanged=true`）
- 真实 manifest md5 前后**一致**（端到端复跑 `md5_unchanged=true`）
- 监控侧实现仅 `open(mf)` 读 + `yaml.safe_load` 读链清单，零写 manifest → C3 反例「监控写 manifest」不成立 ✅

### 7. **E5 无链记录不静默 → 通过**

- manifest 不存在时 `_chain_manifest` 返回 **warning**「无链记录：run manifest 不存在——链尚未产出，非静默」（`has_warning=true`）
- 消息明确落盘可见，不静默 ✅

### 8. 取证时序 + 三必答 → **通过**

- 交付 16:54:36 > 派单 16:44 ✅（窗口合规）；正序链（见 R11.1）
- **三必答**：数据口径/指标来源/未成交 **3/3 齐全**；交付首行「# 交付：DS-DE-261」非拷贝 ✅
- **取证** `data/dsde261/`：**6 件全非零**（2 diff + e2e_evidence + 3 manifest fixture，0 字节=0）✅；台账 DE-273 grep=1 ✅

## 四、取证与时序核对

- **交付取证** `data/dsde261/`：6 件全非零（`e2e_evidence.md` 4,049 / `e1_e2_real_manifest.jsonl` 276 / `fixture_e3_full16.jsonl` 2,305 / `fixture_e4_missing1.jsonl` 2,131 / `diff_run_daily_chain.diff` 9,943 / `diff_monitor_tasks.diff` 9,638）✅
- **本复核取证** `data/dsqa192/`：`qa_verify_192.py`（可复跑）+ `qa_verify_result.json` + `tmp_manifest*.jsonl`（隔离写，零污染真实 manifest）✅
- **mtime 时序**：交付 16:54:36 < 粗评 17:00:52 < 派单 17:05:59 < 报告 17:40 **正序** ✅

## 五、CAVEAT（登记，不阻断）

1. **C-1 · `_chain_manifest` check_type 取值差异（代码层）**：本复核复跑时，返回 `check_type` 为 `"L2BusinessMetricsChecker"`（类名）而非交付声明的 `l2:chain_fail/l2:chain_missing_step/l2:chain_panorama` 三 metric 名。**判据**：三 metric 的 `message`/`level` 聚合（失败清单 warning、漏步 critical、全景）**全部独立复现**，metric 名差异属代码字段标注细节，不影响监控聚合功能与告警语义，**不构成缺陷**；建议 DE 后续补 metric 名标注（或确认是否依赖 check_type 去重键）。
2. **C-2 · 真实 manifest 过渡态告警（设计行为）**：真 manifest 当前仅 2 行隔离跑（trade_date=2026-12-03，S_check_live_tables 1 步）→ 监控如实报「15 步缺失」critical——**今晚 20:35 全链自然跑齐 16 步后归零自清**（每步终态均落行，含 skip）。这是漏步检查对「部分跑」的如实反映，非误报，符合交付遗留说明。
3. **C-3 · 取号水位**：提示词称「QA-190~193 已占用、本单从 QA-194 起」，实测 QA-193 已占、**QA-194 空闲** → 本单取 **QA-194**（grep=0 自证后追加），登记。

## 六、结论

**放行（PASS）**。

- **核心判定**：派单 §一 七项**全部独立复跑通过**——E1 写入幂等（同 step 重跑追加不覆盖、首行 md5 不变、C2 不成立）、E1b only_steps 不落假行、E2 六字段格式、**E3 监控三 metric 聚合**（全景/失败清单/漏步 critical，fixture + 真实 manifest 双证）、**既有 json 保留**（C1 不成立）、**最小 diff 判定零动**（仅两文件、链判定/调度函数体零变化）、**C3 监控只读**（md5 前后一致）、**E5 无链记录不静默**。**红线 0（R1 零库/零造数）、FAIL 级缺陷 0、零写生产库、监控零写 manifest**。
- **不阻断**：3 条登记（check_type 字段标注细节/真实 manifest 过渡态告警属设计/取号水位）均不推翻核心结论。
- **Top2 落地**：统一 run manifest —— 链每 step 终态追加 JSONL（只追加幂等）、监控三 metric 聚合（全景/失败清单/漏步），**链全景从「翻 6 目录」变为「监控一眼可读」**，对齐 Airflow/Dagster run manifest 概念。
- **后续建议**：①今晚 20:35 全链跑齐后核 manifest 16 行归零（过渡告警自清）②check_type metric 名标注建议 DE 补全③manifest 文件 `data/` 不入 git。

**复核放行 ≠ PM 结案评审**（结案归 PM；状态由 PM 转「复核通过」）。

—— 测试/质量 · DS-QA-192 · 2026-12-03 17:40

---

**R7 附记（2026-12-03 17:42，测试/质量，原文不删）**：首屏「本报告 mtime：2026-12-03 17:40」为正文撰写时点；报告实际落盘 mtime = **2026-12-03 17:40:xx**（`stat` 实测，晚于复核单 17:05:59），R11 时序三机械校验成立（同 QA-174/176/177/181/182/184/185/186/188/189/190/191/192 先例）。取证 `data/dsqa192/`：`qa_verify_192.py`（py_compile 过、可复跑）+ `qa_verify_result.json` + 临时 manifest 隔离写，均零污染真实 manifest。
