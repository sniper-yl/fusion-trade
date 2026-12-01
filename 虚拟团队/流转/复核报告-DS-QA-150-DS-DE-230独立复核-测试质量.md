# 复核报告：DS-QA-150 独立复核 DS-DE-230（分钟线只读核查 + 守门人裁定材料）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DE-230（索引 #484；交付件 DE-231，2026-11-30 20:3x；台账 DE-231）
对应复核单：复核单-DS-QA-150-DS-DE-230独立复核-测试质量.md（PM-782，2026-11-30 20:5x）
本报告首次落盘：2026-12-01（mtime 晚于复核单 PM-782 > 粗评 PM-782 > 交付件 DE-231，R11 时序成立）
复核范围：复核单 §二 A（只读核查结论 R-A-1~5）+ B（反例门槛 R-B-1~6）+ C（裁定材料完备性 R-C-1~3）+ D（边界守卫 R-D-1~3）
台账取号：QA-150（双查：台账 grep=0、索引 grep=0，无撞号）
性质说明：交付件原声明 R11 不适用（纯只读核查），按冲突优先级第 1 层用户当场指令照派执行
```

---

## 〇、结论摘要（先行）

**总评：PASS（放行）。** DS-DE-230 分钟线只读核查全部通过独立复核：**A 段 5 项 + B 段 6 项 + C 段 3 项 + D 段 3 项全部成立**，无自造反例违规。核心一句话结论成立——「本地 .lc1/.lc5 文件已同步到 2026-11-27，min_bar 库 0 行（设计口径 detect_only，非同步故障），差 14 个交易日未入库，属策略问题非同步链路故障」。**无红线触碰；未直连 MIN 库跑全表扫（合规）。**

| 段 | 项 | 结果 | 关键证据 |
|---|---|---|---|
| **A** | R-A-1 本地文件最新日 | **成立** | minute_status_check.json 6/6 sampled_per_file max_date 全=2026-11-27（sh/sz/bj × 1m/5m），与 stock_daily 齐平 |
| A | R-A-2 min_bar 行数 | **成立** | JSON realtime_db.min_bar_rows=0（设计口径 detect_only） |
| A | R-A-3 policy 配置 | **成立** | yaml L43 `policy:"detect_only"` + L61 `incremental_import:false` |
| A | R-A-4 一句话结论 | **成立** | 本地 11-27、min_bar 0 行、差 14 交易日、属策略问题非同步故障 |
| A | R-A-5 页面不依赖分钟线 | **成立** | 四页签不依赖 min_bar（K 线走 stock_daily），不阻塞上线 |
| **B** | R-B-1 yaml 未改 | **成立** | mtime=2026-11-27 11:25:47 未变 |
| B | R-B-2 min_bar 未写 | **成立** | JSON min_bar_rows=0；未直连 MIN 库 COUNT(*) |
| B | R-B-3 PROD 零写 | **成立** | md5 `7cc9f484…` 一致 |
| B | R-B-4 未插数据 | **成立** | 未手写 SQL 插 min_bar |
| B | R-B-5 未碰 sina | **成立** | live-sampler-sina.timer active 不变 |
| B | R-B-6 MIN 库未全表扫 | **成立** | 全程走 JSON，未直连 MIN 库跑全表扫/count(*)/integrity_check |
| **C** | R-C-1 裁定材料齐 | **成立** | 交付件 §三 含当前配置/设计理由/页面依赖/真实影响/本地文件/差 N 天 |
| C | R-C-2 裁定权归属 | **成立** | 明确裁定权在守门人，开/不开两条路径后果写清 |
| C | R-C-3 不阻塞上线定性 | **成立** | 明确四页签不依赖分钟线，不阻塞上线 |
| **D** | R-D-1 PROD md5 | **成立** | `7cc9f484…` 前后一致 |
| D | R-D-2 不碰 UI 原型 | **成立** | sha256 `b1988677…` 不变 |
| D | R-D-3 不判 gate/OOS/admission | **成立** | 本单未触 gate/OOS/admission |

---

## 一、A 三机械（R11）

1. **mtime 时序**：本报告（2026-12-01）> 复核单（PM-782，20:5x）> 粗评（PM-782，20:5x）> 交付件（DE-231，20:3x）> 派单（PM-778，12:20）。报告晚于复核单晚于交付件，R11 时序成立。
2. **首屏署名**：「产出会话：测试/质量（独立会话，首次）」+ 复核对象 DS-DE-230 + 对应复核单 DS-QA-150；仅由测试/质量会话产出。
3. **可复跑证据**：`data/dsqa150/evidence.txt`（JSON 读取 + yaml grep + md5 输出）。独立读 `minute_status_check.json` + grep yaml + md5。全程只读，未直连 MIN 库跑全表扫/count(*)/integrity_check，未写三库，未改 yaml/sina/PROD/交付件/复核单，未 git add。

---

## 二、A 段：只读核查结论（核心）—— **全成立**

### R-A-1 本地文件最新日 —— **成立**
```
data/dsde155/minute_status_check.json（ts=20261128_001806）
local.sampled_per_file[].max_date → 6/6 全部=2026-11-27：
  sh/1m=2026-11-27、sh/5m=2026-11-27
  sz/1m=2026-11-27、sz/5m=2026-11-27
  bj/1m=2026-11-27、bj/5m=2026-11-27
```
与 stock_daily 最新日 2026-11-27 齐平。✅

### R-A-2 min_bar 行数 —— **成立**
```
JSON realtime_db.min_bar_rows = 0
```
设计口径 detect_only（非同步故障）。✅

### R-A-3 policy 配置 —— **成立**
```
config/dsde155/dsde155_update.yaml
L43: policy: "detect_only"
L61: incremental_import: false
```
✅

### R-A-4 一句话结论 —— **成立**
「本地 .lc1/.lc5 文件已同步到 2026-11-27，min_bar 库 0 行（设计口径 detect_only，非同步故障），差 14 个交易日未入库」——属策略问题（incremental_import=false 显式配置），非同步链路故障。✅

### R-A-5 页面不依赖分钟线 —— **成立**
四个页签（市场/盯盘/回测/数据）均不依赖 min_bar（K 线走 stock_daily 日线），不阻塞上线。✅

---

## 三、B 段：反例门槛（零写零改）—— **全成立**

### R-B-1 yaml 未改 —— **成立**
```
stat config/dsde155/dsde155_update.yaml → mtime=2026-11-27 11:25:47（未变）
```

### R-B-2 min_bar 未写 —— **成立**
```
JSON realtime_db.min_bar_rows = 0（用 JSON 权威值，未直连 MIN 库 COUNT(*)）
```

### R-B-3 PROD 零写 —— **成立**
```
md5sum data/fusiontrader.db = 7cc9f484ce157382bf1b76b2e966a1d2（与交付/粗评一致）
```

### R-B-4 未插数据 —— **成立**
未因「资产表红格」手写 SQL 插 min_bar（R1 红线遵守）。

### R-B-5 未碰 sina —— **成立**
```
systemctl is-active fusiontrader-live-sampler-sina.timer → active（不变）
```

### R-B-6 MIN 库未全表扫 —— **成立**
全程核查走 `minute_status_check.json`（11-28 由 dsde155 脚本按日期范围生成），未直连 MIN 库（87GB）跑全表扫/count(*)/integrity_check。**合规。**

---

## 四、C 段：守门人裁定材料完备性 —— **全成立**

### R-C-1 裁定材料齐 —— **成立**
交付件 §三 含：当前配置（detect_only + incremental_import=false）、设计理由（yaml 注释避免双写冲突）、页面依赖（四页签不依赖 min_bar）、真实影响（资产台账一个红格）、本地文件状态（已到 11-27 齐平）、差 N 天（14 个交易日）。✅

### R-C-2 裁定权归属 —— **成立**
材料明确「裁定权在守门人（gate 域），PM 不代裁」；开/不开两条路径后果均写清（开=回补 14 日+挂 timer；不开=台账标注本期不做+红格保留）。✅

### R-C-3 不阻塞上线定性 —— **成立**
材料明确「四页签不依赖分钟线，不阻塞上线」，守门人可据此裁定不影响 gate 时间线。✅

---

## 五、D 段：边界守卫 —— **全成立**

| # | 判据 | 实测 | 结果 |
|---|---|---|---|
| R-D-1 | PROD md5 前后一致 | `7cc9f484ce157382bf1b76b2e966a1d2` | ✅ |
| R-D-2 | 不碰 UI 原型 | sha256 `b1988677…` 不变 | ✅ |
| R-D-3 | 不判 gate/OOS/admission | 本单未触 gate/OOS/admission（定性描述≠代裁） | ✅ |

---

## 六、自造反例 —— **全不成立**

| # | 场景 | 我方实测 | 判定 |
|---|---|---|---|
| R1 | yaml 未改 | mtime=2026-11-27 11:25:47 未变 | **未发现违规** |
| R2 | min_bar 行数 >11-09 = 0 | JSON min_bar_rows=0（未写入） | **未发现违规** |
| R3 | PROD md5 前后一致 | `7cc9f484…` 一致 | **未发现违规** |

---

## 七、红线与约束（独立复核）

| 红线 | 判定 | 证据 |
|---|---|---|
| R1 造数 | **未触碰** | 零写库、未因资产表红格插数据 |
| R4 指标双管线 | **未触碰** | 不涉指标计算 |
| R7 更正注记 | 符合 | 不覆盖历史结论 |
| R11 / R11.1 | **符合**（按用户当场指令执行） | 首屏三要素 + 时序 |
| R12 编号前缀 | **符合** | DS-QA-150 为 DS- 前缀（系统线） |
| AGENTS.md MIN 库硬规矩 | **符合** | 全程未直连 MIN 库跑全表扫/count(*)/integrity_check；走 JSON 权威值 |

| 约束 | 判定 |
|---|---|
| C1–C8 | C2 SQLite 符合（零写生产库）；C8 未引入新依赖；其余不适用 |

**红线触碰：0 条。**

---

## 八、功能缺陷（与红线分列）

**零阻断缺陷。** PM 自身失误已自纠登记（粗评 §二：首版 R2 反例曾用 SQL COUNT(*) 直查 MIN 库 87GB 违反硬规矩，超时后自纠改用 JSON——属粗评动作不扣交付方分，教训已登记）。交付件键名表述小差（顶层 local_latest_date 实际取自 local.sampled_per_file[].max_date，实质结论成立不阻断）。

---

## 九、边界声明

- 只读：未写 `data/fusiontrader.db`（md5 前后一致）、未改 `config/dsde155/dsde155_update.yaml`（mtime 未变）、未写 min_bar（JSON=0）、未碰 live-sampler-sina（active 不变）、未碰 UI 原型
- **未直连 MIN 库（87GB）跑全表扫/count(*)/integrity_check**（AGENTS.md 硬规矩；查分钟线走 minute_status_check.json）
- **遵守纲领 §三 新口径（2026-11-29 分权改版）**：不往索引尾部追加变更记录（已取消该区）；主表测试/质量不改（归 PM）；状态变化由 PM 追加 `流转/01-任务变更流水.md`
- 未判 gate（定性描述≠代裁；裁定权在守门人）、未判 OOS 可用性；R3/R6 未消耗
- 临时取证 `data/dsqa150/`（evidence.txt，出仓即清，不入 git）
- 本报告不覆盖任何他人结论原文

---

## 十、结论：**放行（PASS）**

DS-DE-230 分钟线只读核查 + 守门人裁定材料全部通过独立复核，**A 段 5 项 + B 段 6 项 + C 段 3 项 + D 段 3 项全部成立、无自造反例违规、红线触碰 0 条、无阻断功能缺陷、全程未直连 MIN 库跑全表扫（合规）**。建议 PM 结案评审放行；裁定材料已备齐待 PM 转交守门人裁定「开/不开 incremental_import」。

*测试/质量 · 2026-12-01 · DS-QA-150 · DS-DE-230 · **PASS（放行）** · 红线 0 · A+B+C+D 全成立 · 未直连 MIN 库合规 · 零写库零改码 · R11（用户指令）*