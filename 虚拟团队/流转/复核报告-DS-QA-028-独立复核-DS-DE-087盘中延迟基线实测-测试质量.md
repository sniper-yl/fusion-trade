# 复核报告 · DS-QA-028 · 独立复核 DS-DE-087（盘中延迟基线交易时段实测）· 测试质量

> **产出会话：测试/质量（真独立会话，非 PM/守门人/数据工程自兼、非编排子代理）**

- 复核报告编号：DS-QA-028
- 复核对象：`交付-DS-DE-087-盘中延迟基线交易时段实测-数据工程.md`（mtime 10:07:49）+ `data/de087/latency_report_20261119_095600.json`（mtime 10:07:31）
- 复核单：`流转/复核单-DS-QA-028-独立复核-DS-DE-087盘中延迟基线实测-测试质量.md`（2026-11-19 10:29）
- 取证目录：`data/qa028/`（全程只读）
- 取证时间：2026-11-19 10:33~10:34

---

## §零 结论（人话版）

**这份盘测交付＝「如实记录了一次失败的测量」，不等于「测量任务达成」。DA-SYS-05 不能据此解锁。**

- ProxyError 根因属实：测试会话独立复跑 `akshare.stock_zh_a_spot_em()` 同报 ProxyError（host=82.push2.eastmoney.com），接口在场、环境不可达，非报告失真
- **关注点 A（核心裁定）**：`sample_count=0`、`iterations=4`、四统计量缺失——派单 §三/§五 要求的「延迟分布四统计量+样本量」未产出。**测量任务未完成**，如实记录失败≠任务达成。DA-SYS-05 仍 lock，不能凭零样本解锁
- **关注点 B**：JSON 重复键 11 处（含嵌套），两个版本内容实质相同（sample_count=0、同 error），不影响结论可信度，但属产物质量缺陷
- **关注点 C**：交付件称"执行窗口 09:30-11:30"系设计窗口，实际仅在 09:56 前后采集 4 次（~12 秒），台账 DE-091 与报告 generated_at 一致，时间线如实但覆盖面描述有误导

**本复核只判交付质量，不解锁 DA-SYS-05、不判 gate。**

---

## §一 独立重跑命令清单（R11 三机械校验之三）

```bash
# V2 trade_calendar
python -c "import sqlite3; c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True); print(c.execute(\"SELECT * FROM trade_calendar WHERE trade_date='2026-11-19'\").fetchone())"

# V4 ProxyError 独立复跑
python -c "import akshare as ak; print(hasattr(ak,'stock_zh_a_spot_em')); ak.stock_zh_a_spot_em()"

# V5 DA-SYS-05 状态
python -c "import json; d=json.load(open('data/底座-数据资产台账.json')); print([a for a in d['assets'] if a['data_id']=='DA-SYS-05'])"

# B JSON 重复键
python -c "
import re, collections
content = open('data/de087/latency_report_20261119_095600.json').read()
keys = re.findall(r'^\s+\"(\w+)\":', content, re.MULTILINE)
dup = {k:c for k,c in collections.Counter(keys).items() if c>1}
print(dup)
"
```

---

## §二 V1~V7 逐项判定

| # | 复核项 | 判定 | 证据路径 |
|---|---|---|---|
| V1 | 报告存在性与首屏署名 | **PASS** | `data/de087/latency_report_20261119_095600.json` 存在（mtime 10:07:31）；交付件首屏署名"数据工程会话" |
| V2 | 交易时段证据 | **PASS** | 独立查询 `trade_calendar`：2026-11-19 is_open=1，与报告一致 |
| V3 | 零样本如实性 | **PASS** | `statistics.sample_count=0`、`error_type=ProxyError`、`error_detail` 含 host=82.push2.eastmoney.com 与独立复跑一致；未虚构延迟数字 |
| V4 | ProxyError 根因可复跑 | **PASS** | 独立复跑 `hasattr(ak,'stock_zh_a_spot_em')=True`（接口在场）→ ProxyError（host=82.push2.eastmoney.com），与报告 `error_detail` 一致 |
| V5 | 零越界自证 | **PASS** | DA-SYS-05 资产台账 `status=lock`、`health=lock`（未改）；registry 无 DA-SYS 写入；未写 src/ |
| V6 | 三必答字段 | **PASS** | 数据口径声明/指标来源声明/未成交记录三项齐全 |
| V7 | 解锁建议权属 | **PASS** | 交付件："DA-SYS-05 解锁建议权属数据工程，采不采纳及解锁由守门人另单"——仅建议、未自称已解锁；DA-SYS-05 仍 lock |

---

## §三 三关注点定级

### 关注点 A（核心裁定）：零样本 = 任务是否达成？

**事实**：
- `statistics.sample_count=0`、`iterations=4`、四统计量（最小/中位/P95/最大）全部缺失
- 报告 `generated_at=09:56:30`，距窗口开始 09:30 仅 26 分钟
- 派单 §三/§五 要求：延迟分布四统计量 + 样本量写明

**裁定：测量任务未完成。**

理由：
1. 派单要求的核心交付物是"延迟分布四统计量+样本量"——本次零样本、无四统计量，核心交付物缺失
2. "如实记录零样本"是**诚信表现**（未虚构数据，符合 R1），但诚信≠任务达成
3. DA-SYS-05 的解锁条件是"有有效延迟基线数据"——零样本不构成有效基线，不能解锁
4. DA-SYS-05 资产台账确认仍 `status=lock`、`health=lock`——交付方未自行解锁，权属正确

**DA-SYS-05 能否据此解锁：不能。** 零样本不构成延迟基线，需在网络通畅环境重新采集后方可评估。

### 关注点 B：JSON 重复键

**事实**：
- Top-level 重复键 5 个：`source_interface`/`measurement_method`/`limitation`/`statistics`/`trade_calendar_evidence`
- `statistics` 内部嵌套重复键 6 个：`sample_count`/`note`/`error_type`/`error_detail`/`root_cause`/`interface_status`
- 合计 11 处重复（PM 粗评记 6 处系仅计 top-level）
- 两个版本的 `statistics` 内容实质相同（sample_count=0、同 error_detail、同 root_cause），后者 `limitation` 多了"且受沙箱代理白名单限制无法连通"

**判定：附注。** 重复键系产物生成代码 bug（likely dict 合并时未去重），但两个版本内容一致，不影响结论可信度。建议交付方修正 JSON 生成逻辑，避免下游解析歧义。

### 关注点 C：执行窗口时间线

**事实**：
- 交付件称："执行窗口 09:30-11:30（上午交易时段），采集间隔 3 秒"
- 报告实际：`iterations=4`、`generated_at=09:56:30`
- 4 次 × 3 秒间隔 ≈ 12 秒实际采集，远非 2 小时窗口
- 台账 DE-091："09:56-09:57 采集 4 次"——与报告 generated_at 一致

**判定：附注。** 时间线数字如实（iterations=4、generated_at=09:56:30 均与台账一致），但交付件"执行窗口 09:30-11:30"的表述易被误读为"覆盖了整个 2 小时窗口"，实际仅在窗口开始后 26 分钟做了 4 次采集即因 ProxyError 中止。建议交付件明确区分"设计窗口"与"实际执行覆盖"。

---

## §四 结论

| 维度 | 判定 |
|---|---|
| 交付诚信（未虚构数据、如实记录失败） | ✅ PASS |
| ProxyError 根因 | ✅ 独立复现同错，非报告失真 |
| 零越界 | ✅ DA-SYS-05 仍 lock、未写库/registry/src |
| 测量任务达成 | ❌ 零样本、四统计量缺失——**任务未完成** |
| DA-SYS-05 解锁 | ❌ 不能据此解锁（零样本不构成基线） |
| JSON 产物质量 | ⚠️ 重复键 11 处（附注） |
| 执行覆盖面描述 | ⚠️ 设计窗口≠实际覆盖（附注） |

**最终判定：DS-DE-087 工程交付质量放行（如实记录失败，诚信合规），但测量任务本身未完成。DA-SYS-05 维持 lock，不能据此解锁。**

**本复核只判交付质量，不解锁 DA-SYS-05、不判 gate。** DA-SYS-05 解锁与否由守门人另单裁定。

---

## §五 mtime 校验

| 文件 | mtime |
|---|---|
| 复核单 DS-QA-028 | 2026-11-19 10:29 |
| **本报告** | 2026-11-19 10:34（晚于复核单 ✅） |

---

*测试/质量会话 · 2026-11-19 10:34 · DS-QA-028 独立复核 DS-DE-087 · 交付诚信合规但测量任务未完成 · DA-SYS-05 维持 lock · 只判交付质量不解锁不判 gate*
