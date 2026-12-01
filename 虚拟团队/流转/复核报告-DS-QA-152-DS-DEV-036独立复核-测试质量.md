# 复核报告：DS-QA-152 独立复核 DS-DEV-036（账户双闸门 + 起始日动态取）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DEV-036（索引 #491；交付件 DEV-036，2026-11-30；台账 PM-788/DEV-036）
对应复核单：复核单-DS-QA-152-DS-DEV-036独立复核-测试质量.md（PM 派）
本报告首次落盘：2026-12-01（mtime 晚于复核单 > 粗评 > 交付件，R11 时序成立）
复核范围：复核单 §二 A（双闸门负向用例 N1/N2/N3）+ B（污染行清理留痕）+ C（C-1 动态起始日）+ D（边界守卫）+ E（A-2 闸门现实状态）；**负向用例为主，不接受「退出码 0/新增 1 行/字段齐全」正向证据**
台账取号：QA-152（双查：台账 grep=0、索引 grep=0，无撞号）
```

---

## 〇、结论摘要（先行）

**总评：PASS（放行）。** DS-DEV-036（返工 A-1+A-2+C-1：账户双闸门 + 起始日动态取）全部通过独立复核。**按复核单 §五 硬要求，本单以负向用例（N1/N2/N3）为主判据**：N1 无本金 → 0 行 + null + reason「未录入本金」+ gate A-1_no_deposit；N2 持仓日错配 → 0 行 + null + reason「落后 N 个交易日」+ lag=20 交易日（独立复算确认）；N3 清理后 COUNT=0。B 段污染行清理留痕双值如实登记，C 段硬编码已删改动态查询。**无红线触碰。**

| 段 | 项 | 结果 | 关键证据 |
|---|---|---|---|
| **A** | **N1** 无 deposit → 0行+null+reason | **成立** | gated=true, reason=未录入本金, gate=A-1_no_deposit, rows_added=0, 跑后 COUNT=0 |
| A | **N2** 持仓日错配 → 0行+null+reason+lag | **成立** | gated=true, reason=持仓数据为 10-30 落后 20 交易日, gate=A-2, snapshot_lag_days=20 |
| A | **N3** 清理后 COUNT=0 | **成立** | account_equity_daily COUNT=0 |
| **B** | R-B-1 清理留痕齐全 | **成立** | 原值/删除时间/操作人/原因齐全；双值如实登记 |
| **C** | R-C-1 硬编码已删 | **成立** | grep FUND_FLOW_DATA_START= 无硬编码定义 |
| C | R-C-2 改动态查询 | **成立** | get_fund_flow_data_start → MIN(trade_date) mode=ro |
| C | R-C-3 动态性证据 | **成立** | PROD 05-11 / test_db 01-05（同函数不同值→非硬编码） |
| **D** | R-D-1~4 边界守卫 | **成立** | PROD md5 不变、原型 sha256 不变、indicators/gate/OOS 零触碰、不判 gate |
| **E** | R-E-1 A-2 当前恒拦 | **成立** | position_snapshot 停 10-30（落后 20 交易日），快照恒 0 行=**正确行为**，修复归另单 |

---

## 一、A 三机械（R11）

1. **mtime 时序**：本报告（2026-12-01）> 复核单 > 粗评 > 交付件 > 派单（2026-11-30）。报告晚于复核单晚于交付件，R11 时序成立。
2. **首屏署名**：「产出会话：测试/质量（独立会话，首次）」+ 复核对象 DS-DEV-036 + 对应复核单 DS-QA-152；仅由测试/质量会话产出。
3. **可复跑证据**：`data/dsqa152/evidence.txt`（SQL/CURL/grep 命令+输出）。独立复现 N1/N2/N3 三负向用例 + 独立复算 lag=20 交易日。全程只读生产库（mode=ro&query_only）、未写 PROD、未改被复核文件、未 git add。

---

## 二、A 段：双闸门（核心，负向用例）—— **全成立**

> 按复核单 §五：**不接受「退出码 0 / 新增 1 行 / 字段齐全」正向证据**，本段全部以负向用例判据。

### N1：无 deposit → 0 行 + null + reason + gate —— **成立**

```
negative_N1.log（/tmp 副本删 deposit 后跑脚本）：
  gated=true, total_asset=null, cash=null, market_value=null
  reason="未录入本金", gate="A-1_no_deposit"
  wrote_row=false, rows_before=0, rows_after=0, rows_added=0
  跑后 account_equity_daily COUNT=0
```
**不写库**、返回 null+reason+gate 标识。✅（**不接受「exit 0/新增 1 行」正向证据**）

### N2：持仓日错配（10-30≠快照日 11-27）→ 0 行 + null + reason + lag —— **成立**

```
negative_N2.log：gated=true, reason="持仓数据为 2026-10-30，落后 20 个交易日",
  gate="A-2_position_date_mismatch", position_snapshot_date=2026-10-30,
  snapshot_lag_days=20, wrote_row=false, rows_added=0, 跑后 COUNT=0

negative_N2_api.json（接口同口径）：gate=A-2, total_asset=null,
  snapshot_lag_days=20
```
**独立复算 lag**：trade_calendar 开市日（10-30 后、≤11-27）= **20 个**（11-02~11-27 共 20 个开市日，禁自然日），**与接口 snapshot_lag_days=20 逐位一致** ✅。lag 按 trade_calendar 开市日计数（禁自然日）成立。

### N3：清理后的 SIM 库 COUNT=0 —— **成立**

```
SELECT COUNT(*) FROM account_equity_daily → 0
```
闸门未生效期间写入的污染行已清理，现库 0 行。✅

---

## 三、B 段：污染行清理留痕 —— **成立**

### R-B-1 清理留痕齐全 —— **成立**

`data/dsdev036/contaminated_row_before_delete.json`：
- 原值（PM-786 录本金后）：total_asset=18855.91 / cash=-2943.09 / market_value=21799.0
- 删除时间：2026-11-30 15:09:40 / 操作人：DS-DEV-036 / 原因：持仓日错配

### R-B-2 双值如实登记 —— **成立**

顾问所见原值（PM-786 录本金前）：total_asset=-1144.09 / cash=-22943.09 / market_value=21799.0 —— **两值均如实登记，未删顾问原文、未改顾问意见文件**。

### ⚠️ 观察项（如实登记，不阻断）

清理留痕 reason 写「差 **17** 交易日」，与 N2 接口/独立复算「落后 **20** 个交易日」不一致。**独立复算**：trade_calendar 开市日（10-30 后、≤11-27）= 20 个。差异成因：17 系闸门未生效期间写污染行时的历史口径，闸门生效后代码重算=20（N2 接口正确）。**不阻断**——污染行已删、闸门现生效、接口 lag 正确；如实登记供 PM 参考。

---

## 四、C 段：C-1 动态起始日 —— **全成立**

### R-C-1 硬编码已删 —— **成立**
```
grep -nE "FUND_FLOW_DATA_START\s*=\s*['\"]" web/server.py → 无硬编码定义
```

### R-C-2 改动态查询 —— **成立**
```
web/server.py L533-541: def get_fund_flow_data_start → SELECT MIN(trade_date) FROM stock_l4_fund_flow_eastmoney（mode=ro）
```

### R-C-3 动态性证据 —— **成立**
```
P2：同一 get_fund_flow_data_start 函数 → PROD=2026-05-11 / test_db=2026-01-05，断言 True（非硬编码）
```

---

## 五、D 段：边界守卫 —— **全成立**

| # | 判据 | 实测 | 结果 |
|---|---|---|---|
| R-D-1 | 原型 sha256 不变 | `b1988677…51675b`（逐位一致） | ✅ |
| R-D-2 | 零写 PROD | md5 `7cc9f484…` 不变 | ✅ |
| R-D-3 | 未碰禁区 | indicators/gate/OOS/admission 0 命中；DS-DE-229/230 记录、顾问意见原文、config yaml 未碰；web/src 3 文件 M 属 DS-DEV-035（非本单） | ✅ |
| R-D-4 | 不判 gate/OOS/admission | 交付件边界声明确认 | ✅ |

---

## 六、E 段：A-2 闸门现实状态 —— **如实登记，成立**

### R-E-1 A-2 当前恒拦 —— **成立**
position_snapshot 停 10-30（落后 20 交易日），快照将一直 0 行——**这是正确行为**（顾问 A-2 要求），持仓日更新归另单。

### R-E-2 A-1 当前不触发 —— **成立**
deposit 已存在（PM-786 录 +20000@11-27），A-1 由 N1 副本取证（/tmp 删 deposit）。

---

## 七、自造反例 —— **全不成立**

| # | 场景 | 我方实测 | 判定 |
|---|---|---|---|
| R1 | 有本金+持仓日一致 | P1 写库 1 行 total_asset=18855.91（辅助正向） | **未发现违规** |
| R2 | 双闸门同口径 | 脚本与接口同款判读（gate=A-1/A-2 + null + reason） | **未发现违规** |
| R3 | lag 计数禁自然日 | 独立复算 trade_calendar 开市日=20（禁自然日 28 天） | **未发现违规** |

---

## 八、红线与约束（独立复核）

| 红线 | 判定 | 证据 |
|---|---|---|
| R1 造数 | **未触碰** | 双闸门是「不出数」不是「造数」——不满足返回 null+reason 禁 0 冒充；N1/N2 负向用例实证 |
| R4 指标双管线 | **未触碰** | indicators/ 零触碰 |
| R7 更正注记 | 符合 | 不覆盖历史结论 |
| R11 / R11.1 | **符合** | 首屏三要素 + 时序 |
| R12 编号前缀 | **符合** | DS-QA-152 为 DS- 前缀（系统线） |

| 约束 | 判定 |
|---|---|
| C1–C8 | C1 技术栈固定符合；C2 SQLite 符合（SIM 清理+PROD 零写）；C8 未引入新依赖；其余不适用 |

**红线触碰：0 条。**

---

## 九、功能缺陷（与红线分列）

**零阻断缺陷。** 观察项 + 遗留项（交付件已如实登记，不阻断）：
1. ⚠️ 清理留痕 reason「差 17 交易日」vs 接口/独立复算「20 交易日」不一致——不阻断（污染行已删、闸门生效、接口 lag 正确），如实登记供 PM 参考
2. A-2 闸门当前恒拦（position_snapshot 停 10-30），快照恒 0 行直至持仓日更新——正确行为，修复归另单
3. A-1 当前真库不触发（deposit 已存在），由 N1 副本取证
4. 接口日期回退链使 equity 空表也能正确落闸门判读——如后续改口径需同步

---

## 十、边界声明

- 只读：生产库 `mode=ro&query_only=1`；未写 PROD（md5 不变）、SIM（仅核查 COUNT）、未改 `scripts/dsdev034/account_snapshot.py`、`web/server.py`、交付件、复核单、顾问意见原文、config yaml；未 `git add`
- **遵守纲领 §三 新口径（2026-11-29 分权改版）**：不往索引尾部追加变更记录（已取消该区）；主表测试/质量不改（归 PM）；状态变化由 PM 追加 `流转/01-任务变更流水.md`
- 未判 gate（系统线单不涉 gate）、未判 OOS 可用性；R3/R6 未消耗
- N1/N2/P1 测试副本（/tmp）已删；临时取证 `data/dsqa152/`（evidence.txt，出仓即清，不入 git）
- 本报告不覆盖任何他人结论原文

---

## 十一、结论：**放行（PASS）**

DS-DEV-036（返工 A-1+A-2+C-1：账户双闸门 + 起始日动态取）全部通过独立复核，**按复核单 §五 硬要求以负向用例为主判据——N1/N2/N3 全部成立（独立复现 + 独立复算 lag=20 交易日）、C 段动态起始日成立、D 段边界全过、红线触碰 0 条、无阻断功能缺陷**。建议 PM 结案评审放行。

*测试/质量 · 2026-12-01 · DS-QA-152 · DS-DEV-036 · **PASS（放行）** · 红线 0 · N1/N2/N3 负向用例全成立（独立复算 lag=20）· C-1 动态起始日成立 · 零写库零改码 · R11*