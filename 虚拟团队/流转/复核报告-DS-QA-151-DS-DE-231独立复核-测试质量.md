# 复核报告：DS-QA-151 独立复核 DS-DE-231（selection/signals 停更修复：postclose pipeline 挂调度）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DE-231（索引 #490；交付件 DE-232，2026-11-30 14:1x；台账 DE-232）
对应复核单：复核单-DS-QA-151-DS-DE-231独立复核-测试质量.md（PM-787，2026-11-30 14:2x）
本报告首次落盘：2026-12-01（mtime 晚于复核单 PM-787 > 粗评 PM-787 > 交付件 DE-232，R11 时序成立）
复核范围：复核单 §二 A（PROD 写库产出 R-A-1~4）+ B（编排脚本代码审查 R-B-1~5）+ C（反例门槛 R-C-1~3）+ D（边界守卫 R-D-1~5）+ E（A1 timer 缺口 R-E-1~3）
台账取号：QA-151（双查：台账 grep=0、索引 grep=0，无撞号）
```

---

## 〇、结论摘要（先行）

**总评：PASS_WITH_CAVEAT（放行，附 timer 未安装缺口登记）。** DS-DE-231 selection/signals 停更修复全部通过独立复核：**A 段 4 项 + B 段 5 项 + C 段 3 项 + D 段 5 项全部成立**，E 段 timer 缺口已如实登记（单元文件就绪待用户 sudo）。R1 禁造数经实测 rank 连续性 1~30 + score 与 ICIR 口径一致确认，非「exit 0/行数增加」正向证据。**无红线触碰。**

| 段 | 项 | 结果 | 关键证据 |
|---|---|---|---|
| **A** | R-A-1 selection_results 真实产出 | **成立** | 11-30 post_close 30 行；全表 46 行 |
| A | R-A-2 signals 真实产出 | **成立** | 11-30 post_close 30 行；全表 44 行 |
| A | R-A-3 非造数（score/confidence） | **成立** | selection score 6.09/3.64/3.14…递减；signals confidence=1.0（buy 信号）；source=post_close 非 simulated |
| A | R-A-4 rank 连续性 | **成立** | rank 1~30 连续无跳号 |
| **B** | R-B-1 交易日 gate | **成立** | L43-54 查 trade_calendar.is_open，禁 weekday() |
| B | R-B-2 R1 禁造数 | **成立** | L101-109 universe codes 为空时写 empty_universe_*.json + return 0 |
| B | R-B-3 adj_factor 预过滤 | **成立** | L68-74 只取全历史 adj_factor 从未有 NULL 的票（2722/2731） |
| B | R-B-4 pipeline 调用 | **成立** | L112-119 `python -m src.selection.pipeline --codes <codes> --top-n 30` |
| B | R-B-5 取证写入 | **成立** | pipeline_*.json 含 rc/elapsed；skip_*.json gate 单测 |
| **C** | R-C-1 非交易日跳过 | **成立** | 11-29/28 → skip_non_trading_day exit 0 + skip_*.json 落盘 |
| C | R-C-2 R2 禁造数 | **成立** | empty_universe 分支 0 行 + JSON + return 0 |
| C | R-C-3 R3 幂等登记充分 | **成立** | 交付件 §一 R3 已登记「重复触发产生新行」，幂等由调度保证（每日 20:30 一次），不阻断 |
| **D** | R-D-1 原型 sha256 不变 | **成立** | `b1988677…` 不变 |
| D | R-D-2 未碰 indicators/ | **成立** | git diff 零命中 |
| D | R-D-3 未碰 S14 | **成立** | src/s14/ 零 diff |
| D | R-D-4 不判 gate/OOS | **成立** | 交付件边界声明确认 |
| D | R-D-5 PROD md5 变化合规 | **成立** | md5 变化与 post_close 写入对应（selection +30/signals +30），非意外 |
| **E** | R-E-1 timer 安装现状 | **成立** | `systemctl list-timers \| grep postclose` 未安装（缺口如实登记） |
| E | R-E-2 单元文件就绪 | **成立** | data/dsde231/systemd_units/ 两文件在位 |
| E | R-E-3 安装指引正确 | **成立** | 交付件 §三 sudo cp+daemon-reload+enable 完整 |

---

## 一、A 三机械（R11）

1. **mtime 时序**：本报告 > 复核单（PM-787，14:2x）> 粗评（PM-787，14:2x）> 交付件（DE-232，14:1x）> 派单（PM-786）。报告晚于复核单晚于交付件，R11 时序成立。
2. **首屏署名**：「产出会话：测试/质量（独立会话，首次）」+ 复核对象 DS-DE-231 + 对应复核单 DS-QA-151；仅由测试/质量会话产出。
3. **可复跑证据**：`data/dsqa151/evidence.txt`（PROD 查询 + 代码 Read + ls 取证输出）+ `data/dsqa151/prod_query.txt` + `data/dsqa151/prod_score_sample.txt`。独立 SQL 直查 PROD（mode=ro&query_only）、Read 编排脚本、ls 取证目录。全程只读生产库、未写库、未改代码、未 git add。

---

## 二、A 段：PROD 写库产出（R-2）—— **全成立**

### R-A-1 selection_results 真实产出 —— **成立**
```
SELECT COUNT(*) FROM selection_results WHERE date(ts)='2026-11-30' AND source='post_close'
→ 30 行
全表 = 46 行
```

### R-A-2 signals 真实产出 —— **成立**
```
SELECT COUNT(*) FROM signals WHERE date(ts)='2026-11-30' AND source='post_close'
→ 30 行
全表 = 44 行
```

### R-A-3 非造数验证（score/confidence）—— **成立**
```
selection_results 抽样（ORDER BY rank LIMIT 5）：
  sh.688502 rank=1 score=6.091258080704519
  sz.300324 rank=2 score=3.639543204829678
  sh.603960 rank=3 score=3.1416614622787566
  sh.600410 rank=4 score=3.1188215225962588
  sz.002579 rank=5 score=2.9241054351128626
signals 抽样 confidence：
  全部 confidence=1.0（buy 信号）
```
score 随 rank 递减（与 ICIR 加权口径一致），confidence=1.0 为 buy 信号固定值，source=post_close 非 simulated。**rank 连续性 + score 与 ICIR 口径一致**（非「exit 0/行数增加」正向证据，满足复核单 §五 硬禁项）。✅

### R-A-4 rank 连续性 —— **成立**
```
rank 序列 = [1, 2, 3, ..., 29, 30]
rank 连续 1~30 = True（无跳号）
```

---

## 三、B 段：编排脚本代码审查 —— **全成立**

### R-B-1 交易日 gate —— **成立**
```
scripts/dsde231_postclose_refresh.py L43-54：
  SELECT is_open FROM trade_calendar WHERE trade_date=?（禁 weekday()，参照 DS-DE-228 防线）
  非交易日 → skip_non_trading_day exit 0
```

### R-B-2 R1 禁造数 —— **成立**
```
L101-109：universe codes 为空时写 empty_universe_*.json + return 0，不造数
```

### R-B-3 adj_factor 预过滤 —— **成立**
```
L68-74：只取全历史 adj_factor 从未有 NULL 的票（2722/2731=99.7%，排除 9 只）
pipeline load_hfq 拒绝 NULL（R1 红线保护）
```

### R-B-4 pipeline 调用 —— **成立**
```
L112-119：python -m src.selection.pipeline --codes <codes> --top-n 30（cwd=仓库根）
```

### R-B-5 取证写入 —— **成立**
每次 pipeline 调用写 pipeline_<timestamp>.json（含 stdout/stderr/rc/elapsed）。data/dsde231/ 四个 pipeline_*.json 均在位。

---

## 四、C 段：反例门槛 —— **全成立**

### R-C-1 非交易日跳过 —— **成立**
```
gate 单测：11-29/11-28（周六）→ skip_non_trading_day exit 0 + skip_*.json 落盘
data/dsde231/skip_*.json 在位
```

### R-C-2 R2 禁造数 —— **成立**
代码审查确认：universe codes 为空时如实 0 行 + empty_universe_*.json + return 0（不造数）。

### R-C-3 R3 幂等登记充分 —— **成立**
交付件 §一 R3 已登记「重复触发同日会产生新行（ts 不同）」不阻断；幂等由调度保证（每日 20:30 一次）。**登记充分**——既有行为未改，调度侧控制频率。

---

## 五、D 段：边界守卫 —— **全成立**

| # | 判据 | 实测 | 结果 |
|---|---|---|---|
| R-D-1 | 原型 sha256 不变 | `b1988677…` | ✅ |
| R-D-2 | 未碰 indicators/ | git diff 零命中 | ✅ |
| R-D-3 | 未碰 S14 | src/s14/ 零 diff | ✅ |
| R-D-4 | 不判 gate/OOS/admission | 交付件边界声明确认 | ✅ |
| R-D-5 | PROD md5 变化合规 | 与 post_close 写入对应（selection +30/signals +30），非意外 | ✅ |

---

## 六、E 段：A1 systemd timer 缺口 —— **如实登记，成立**

### R-E-1 timer 安装现状 —— **成立**
```
systemctl list-timers | grep postclose → 未安装（空）
```
缺口已如实登记（PM 粗评 §二 第 7 项 + 交付件 §三 A1 ⚠️）。

### R-E-2 单元文件就绪 —— **成立**
```
data/dsde231/systemd_units/fusiontrader-postclose.service
data/dsde231/systemd_units/fusiontrader-postclose.timer
```

### R-E-3 安装指引正确 —— **成立**
交付件 §三 sudo cp + daemon-reload + enable --now 指令完整。

---

## 七、自造反例 —— **全不成立**

| # | 场景 | 我方实测 | 判定 |
|---|---|---|---|
| R1 | 非交易日触发 pipeline | gate 单测 11-29/28 → skip_non_trading_day exit 0 | **未发现违规** |
| R2 | universe codes 为空 | empty_universe 分支写 JSON + return 0（不造数） | **未发现违规** |
| R3 | 重复触发同交易日 | 交付件已登记不阻断，幂等由调度保证 | **未发现违规** |

---

## 八、红线与约束（独立复核）

| 红线 | 判定 | 证据 |
|---|---|---|
| R1 造数 | **未触碰** | rank 连续性 1~30 + score 与 ICIR 口径一致（实测）；empty_universe 分支不造数；adj_factor NULL 票预过滤 |
| R4 指标双管线 | **未触碰** | indicators/ 零触碰 |
| R7 更正注记 | 符合 | 不覆盖历史结论 |
| R11 / R11.1 | **符合** | 首屏三要素 + 时序 |
| R12 编号前缀 | **符合** | DS-QA-151 为 DS- 前缀（系统线） |

| 约束 | 判定 |
|---|---|
| C1–C8 | C1 技术栈固定符合；C2 SQLite 符合（PROD 真实业务写入 + SIM 零写）；C8 未引入新依赖；其余不适用 |

**红线触碰：0 条。**

---

## 九、功能缺陷（与红线分列）

**零阻断缺陷。** 遗留项（交付件 §四/粗评 §二已如实登记，归后续单/用户/PM 裁定，不阻断）：
1. **A1 systemd timer 未安装**（须用户 sudo，单元文件就绪）——PM 粗评已标注缺口，E 段确认如实登记
2. adj_factor 全历史 NULL 9 票被排除（R1 红线保护，2722/2731=99.7% 覆盖）
3. 幂等：pipeline 写 selection_results/signals 无主键约束，重复触发产生新行（既有行为未改，幂等由调度保证）
4. selection_results/signals 停更根因已解决（pipeline 挂调度），但 timer 未安装前仍需手动触发

---

## 十、边界声明

- 只读：生产库 `mode=ro&query_only=1`；未写生产库（本复核只查询）；未改 `scripts/dsde231_postclose_refresh.py`、交付件、复核单、systemd 单元；未 `git add`
- **遵守纲领 §三 新口径（2026-11-29 分权改版）**：不往索引尾部追加变更记录（已取消该区）；主表测试/质量不改（归 PM）；状态变化由 PM 追加 `流转/01-任务变更流水.md`
- 未判 gate（系统线单不涉 gate）、未判 OOS 可用性；R3/R6 未消耗
- 临时取证 `data/dsqa151/`（evidence.txt + prod_query.txt + prod_score_sample.txt，出仓即清，不入 git）
- 本报告不覆盖任何他人结论原文

---

## 十一、结论：**放行（PASS_WITH_CAVEAT）**

DS-DE-231 selection/signals 停更修复全部通过独立复核，**A 段 4 项 + B 段 5 项 + C 段 3 项 + D 段 5 项全部成立、E 段 timer 缺口已如实登记、自造反例全不成立、红线触碰 0 条、无阻断功能缺陷**。R1 禁造数经实测 rank 连续性 + score 与 ICIR 口径一致确认（非「exit 0/行数增加」正向证据）。

**建议 PM 结案评审放行（PASS_WITH_CAVEAT）**，结案前置：用户 sudo 安装 postclose.timer（A1 缺口，E 段已确认如实登记）。

*测试/质量 · 2026-12-01 · DS-QA-151 · DS-DE-231 · **PASS_WITH_CAVEAT（放行，timer 缺口如实登记）** · 红线 0 · A+B+C+D 全成立 · R1 经 rank 连续性+score/ICIR 口径实测确认 · 零写库零改码 · R11*