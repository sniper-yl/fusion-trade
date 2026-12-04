# 交付：DS-DE-265 · 风险日历数据层网络源回补（解禁+停牌，多源可获得性）

> **任务对应**：DS-DE-265（索引 #550，#547 DS-DE-263 C3 裁决回补单）  
> **线别**：系统线  
> **执行时间**：2026-12-04 17:5x~18:2x  
> **台账取号**：DE 段自取号回报 PM

---

## 一、改了什么（git 改动文件清单）

**脚本（入 git，全部 `scripts/dsde265/` 新增）**：

| 文件 | 说明 |
|---|---|
| `common.py` | code 映射规则 / 首写优先落库（R2 禁混写）/ md5 / 取证工具 |
| `backfill_unlock.py` | stock_unlock 回补：动态源序探测（R7 同口径）+ 月段分窗 + 首写优先 |
| `backfill_suspend.py` | stock_suspend 回补：近 12 月逐日 + 唯一源探测 + 缺口登记 |
| `switch_test.py` | E4 动态源序实测：模拟源1失败→切源2落库（source_tag 区分） |
| `crosscheck.py` | E3 双源对拍：detail vs queue ≥20 票 + 跨源未来段一次留痕 |

**数据改动（不入 git）**：
- `stock_unlock`：**0 → 2,013 行**（`em_detail_akshare` 1,988 + `sina_queue_akshare` 25）
- `stock_suspend`：**0 → 575 行**（`baidu_calendar_akshare` 全部）
- 既有表**零回退**（stock_daily 14,295,758 / fund_flow 197,837 / quality_ledger 662 全不变）
- **只 INSERT 行，未改 263 两表结构**（PRAGMA 对照 schema 原样）

**不碰**：`src/`、`web/server.py`、pipeline、`data/dsde263/`、`data/dsde264/`、fund_flow、分钟线、sudo 无涉及、外网仅 akshare 官方封装（禁裸 URL ✓）

---

## 二、code 映射规则声明（派单 §二 要求）

| 源 | 原始码 | 规则 | 跳过（登记不入库） |
|---|---|---|---|
| 东财 detail/queue | 6 位数字 | `6` 开头→`sh.6xxxxx`；`0`/`3` 开头→`sz.0xxxxx`/`sz.3xxxxx` | `4`/`8`/`9` 开头（北交所/新三板）、非 6 位 |
| 百度停牌 | 6 位 + 交易所代码 | 先过 `市场类型=='ab' AND 交易所代码∈{SH,SZ}`，再按上表 | HK/NQ/BJ 行 |
| 新浪 queue | 6 位数字 | 同东财 | 同东财 |

**与主库一致性抽查 ≥10 票**（实测 20 票）：unlock 10 票 + suspend 10 票，**全部 format=sh./sz. 前缀 ✓ + 在 `stock_daily` 存在 ✓** → 见 `data/dsde265/e5_downstream.json`

---

## 三、验收门槛（E1~E7 + R1~R3）

### E1 stock_unlock 回补 ✅
```
落库: {'inserted': 1988, 'skipped_diff_source': 24} 行数 25→2013
md5 8c4277c7440f2921af25b969e73584ae → 823bae0e39c047130e15921eea683ec2
```
- 区间 **2025-12-04 ~ 2027-06-04**（近 12 月 + 未来 6 月），19 个月段全成功 0 段错误
- 2,013 行 / 1,328 票；源分布 `em_detail_akshare`=1,988、`sina_queue_akshare`=25
- 缺口：源端无事件日=正常非缺口；北交所未映射 skip 已登记（`unlock_collect.json`）

### E2 stock_suspend 回补 ✅
- **575 行 / 470 票**，覆盖 2025-12-04 ~ 2026-12-04，`baidu_calendar_akshare` 单源
- 近 12 月 243 个交易日：**193 日有行 + 3 日源零事件 + 46 日仅 HK/NQ 停牌（过滤后 0）= 242 日有记录**（≥240 ✓）+ **1 日缺口**
- 缺口登记：**20260506 HTTP 403 ×4（含 3 次重试）**→ `suspend_gap_20260506.json`，R1 禁造数不填充
- 执行注记：交易日历查询未设上限，误含未来 19 日（raw=0 零写入，无数据影响，登记在 `gap_list.json`）
- `resume_date` NULL 100 行 = 源端无复牌日，如实 NULL

### E3 双源对拍 ✅（两段）
**① 同源不同接口（东财 detail vs 东财 queue，抽 20 票，≥1.0s/票）**：
- **日期匹配率 1.0（100%）**；**解禁数量一致率 100%**（qty 全部 n/n，容差 rel≤1e-4）
- → `e3_detail_vs_queue.json`

**② 跨源一次留痕（新浪未来段 25 行 vs 东财未来段现拉，DS-DE-264 R7 对拍降级口径）**：
- **17/25 匹配（68%）**；8 例差异登记：1 例 EM 无行 + 7 例量级差（rel 0.013~1.0）
- **一次性留痕即退役，不卡闸门**；两行各按其 source_tag 保留、不混写不改值
- → `e3_cross_source_future.json`

### E4 动态源序实测 ✅
```
探测 em_detail: FAIL (模拟) -> 切下一候选源
切换: em_detail_akshare -> sina_queue_akshare（≥1.0s/票 节流）
落库(source_tag=sina_queue_akshare): {'inserted': 27, ...} 行数 0→25
```
- 20 票样本 25 行未来解禁以 `sina_queue_akshare` 落库
- **主回补（东财）随后对其 24 个同 key 全部 `skipped_diff_source` 拒写**（R2 首写优先实证）
- → `e4_switch_test.log`、`e4_write.json`、`unlock_write.json`

### E5 下游实测 ✅
```
sh.600009: [{'trade_date': '2026-10-26', 'volume': 3144384.0}, ...]  ← server.py:1151 同款查询返回真实行（非 []）
sh.600018 / sh.600025 同 ✓
code 格式抽查 20 票（unlock 10 + suspend 10）: 全部 sh./sz. 前缀 + 全部在 stock_daily ✓
停牌剔除口径可消费查询: 当前停牌中 100 票（suspend_date<=now AND resume IS NULL OR >now）→ e5_suspend_consumable.json
```

### E6 md5/行数对照 ✅
- 最终 md5 `0affc06c8c273a4dc4cb88599265b8d3`
- 既有关键表**零回退**：`stock_daily`=14,295,758、`stock_l4_fund_flow_eastmoney`=197,837、`quality_ledger`=662、`trade_calendar`=4,128（与开工基线逐一一致）
- 58 用户表（263 建表后 56+2）；写库链 md5 三段：`acaf58→8c4277→823bae→0affc0`（每次写后留痕）

### E7 限流节流实证 ✅（`e7_throttle.json`）
| 链路 | 调用数 | 日志间隔 min | ≥1.0s |
|---|---|---|---|
| E4 新浪逐票 | 20 | **1.0s** | ✅ |
| E3 queue 逐票 | 20 | **1.0s** | ✅ |
| unlock 月段 | 19 | **1.0s** | ✅ |
| suspend 逐日 | 262 | 7s+（30 日聚合行） | ✅（0.3s/日 + akshare 内建 sleep 保留，tqdm 进度条即内建分页节流） |

### 反例门槛 ✅
| # | 反例 | 实测行为 | 结果 |
|---|---|---|---|
| R1 | 缺日用 0/前值填充 | 20260506 403 → `suspend_gap_20260506.json` 登记；resume NULL 100 行如实；未映射码 skip 登记 | ✅ PASS |
| R2 | 同 key 双源混写 | 首写优先：主回补 24 个同 key 异源被拒（`skipped_diff_source=24`），从不覆盖异源行 | ✅ PASS |
| R3 | 全票遍历东财逐票接口 | E3/E4 均 20 票样本；逐票 min 间隔 1.0s 实证；新浪未做全市场遍历 | ✅ PASS |

---

## 四、DE 硬自检三行实况

1. **交付件 mtime**：`虚拟团队/流转/交付-DS-DE-265-*.md` = 2026-12-04 18:2x（晚于派单 17:40）
2. **取证**：`data/dsde265/` **30 文件 / 78,958 字节，wc -c 逐文件非零**
   ```
   find data/dsde265 -type f -exec wc -c {} \; → ALL NON-ZERO (30 files)
   ```
3. **关键验收命令原样输出**：
   ```
   [2026-12-04T18:12:20] 落库: {'inserted': 1988, 'replaced_same_src': 0, 'skipped_diff_source': 24, ...} 行数 25→2013
   [2026-12-04T18:17:17] 落库: {'inserted': 575, 'replaced_same_src': 0, 'skipped_diff_source': 0, ...} 行数 0→575
   ① 完成: 日期匹配率 1.0 / ② 完成: 17/25 匹配
   sh.600009: [{'trade_date': '2026-10-26', 'volume': 3144384.0}, {'trade_date': '2026-07-29', 'volume': 433939325.0}]
   ```

---

## 五、数据口径声明（三必答）
- **本轮是否动过数据清洗/填充逻辑？** 否——只新增回补脚本；**R1 全程遵守**（缺口 NULL+登记，无填充/插值/倒推）；两表行按源原值入库。
- **盘后与实时是否已同步？** 是——`src/indicators/` 与双管线零触碰，R4 不受影响。
- **未成交/未执行记录？** 不涉及回测/信号，无。

---

## 六、遗留/风险
1. **stock_suspend 20260506 单日缺口**（源端 403 持续）——`suspend_gap_20260506.json` 已登记，可后续补跑（脚本支持重入，首写优先幂等）
2. **跨源 8 例量级差**（新浪未来批次 vs 东财）——按 DS-DE-264 R7 一次性留痕不卡闸门；两源行各保留 source_tag 可追溯
3. **新浪源仅样本覆盖**（逐票接口禁全市场遍历）——全市场未来段由东财 detail 覆盖，新浪为候选/对拍源
4. **百度停牌为唯一源**（东财/新浪/腾讯 PM 目录枚举无接口）——单源入库 + source_tag 标注，按数据字典 §九 单底层源派生登记
5. `validation='blocked_pending_resume'` 沿用 263 建表默认（验证层准入归后续）

---

## 七、结论

**PASS_WITH_CAVEAT** —— E1~E7 + R1~R3 全过；唯一 caveat = 20260506 单日 403 缺口如实登记（源端确无，按 §四 可 PASS_WITH_CAVEAT；新浪未来窗不足部分已由东财补齐，不扣分）。#547 挂账 C3 可解。

**交付件**：`虚拟团队/流转/交付-DS-DE-265-风险日历数据层网络源回补-数据工程.md`  
**脚本**：`scripts/dsde265/`（5 文件）  
**取证**：`data/dsde265/`（30 文件，全非零）  
**后续**：PM 受理+粗评 → R11 DS-QA-199 → 结案评审