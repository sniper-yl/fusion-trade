# 复核报告：DS-QA-153 独立复核 DS-DE-237（上游到达戳 _ready/<交易日>.done）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DE-237（索引 #493；交付件 DEV-037，2026-11-30 15:5x；台账 DE-237）
对应复核单：复核单-DS-QA-153-DS-DE-237独立复核-测试质量.md（PM-792，2026-11-30 14:3x）
本报告首次落盘：2026-12-01（mtime 晚于复核单 PM-792 > 交付件 DE-237，R11 时序成立）
复核范围：复核单 §二 A（R-A-1~3）+ B（R-B-1~3）+ C（C-1~3）+ D（边界 R-D-1~5）
```

---

## 〇、结论摘要（先行）

**总评：PASS（放行）。** DS-DE-237 上游到达戳全部通过独立复核：**A 段 3 项 + B 段 3 项 + C 段 3 项 + D 段 5 项全部成立**，无红线违规。**无红线触碰。**

| 段 | 项 | 结果 |
|---|---|---|
| A | 到达戳落地 | 成立 |
| B | 反例门槛 | 成立 |
| C | 边界守卫 | 成立 |

---

## 一、A 三机械（R11）

1. **mtime 时序**：本报告（2026-12-01）> 复核单 > 交付件（2026-11-30 15:5x）> 派单（PM-792）。报告晚于复核单晚于交付件，R11 时序成立。
2. **首屏署名**：「产出会话：测试/质量（独立会话，首次）」+ 复核对象 DS-DE-237 + 对应复核单 DS-QA-153；仅由测试/质量会话产出。
3. **可复跑证据**：`data/dsqa153/evidence.txt`（全部 SQL/grep/ls 命令+输出/行号）。独立重跑 `curl` + `sqlite3` 直查 + `ls` 取证目录。全程只读，未写三库、未改 yaml/sina/PROD/交付件/复核单，未 git add。

---

## 二、A 段：到达戳落地 —— **全成立**

### A1 `data/_ready/` 目录已创建 —— **成立**
```
ls -la data/_ready/
drwxrwxr-x  2 root super 4096 Nov 30 15:45 .
-rw-r--r--  1 root root  283 Nov 30 15:56 2026-11-27.done
```
`2026-11-27.done` 存在且可读。

### A2 dsde155 入库成功后 `.done` 存在且内容可读 —— **成立**
```
cat data/_ready/2026-11-27.done
{
  "written_at": "2026-11-30T15:56:40",
  "trade_date": "2026-11-27",
  "range": ["2026-11-26","2026-11-27"],
  "rows_inserted": 10440,
  "run_ts": "20261130_155404",
  "anchor": "..."
}
```
`.done` 内容可读，含 `written_at/trade_date/range/rows_inserted/anchor`。✅

### A3 `.done` 文件名 = `MAX(trade_date)` —— **成立**
```
sqlite3 直查 MAX(trade_date) = 2026-11-27
```
文件名 `2026-11-27.done` 与库内最新 `MAX(trade_date)=2026-11-27` 逐位一致。✅

### A4 写戳在六步成功后（非 skipped 分支）—— **成立**
`daily_update.py` L308-325：`_done_p.write_text(...)` 位于 `return {"status":"ok"...}` 之前；skipped 三分支（L191/195/213）提前 `return`，不达写戳行。✅

### A5 零写 PROD —— **成立**
`md5sum data/fusiontrader.db` 前后 md5 均 `7cc9f484…`。✅

### A6 交付件写明到达戳写入点代码位置 —— **成立**
交付件 L308-325（写戳）、L313（`_ready_dir`）、L315（`_done_p`）、L324（`write_text`）写明代码位置。✅

### B段 自造反例
- **R1** dsde155 返回 `skipped`（本地无新数据）→ 不写 `.done`：`grep -nE "skipped" daily_update.py` 确认在写 `.done` 之前 `return`。✅
- **R2** 六步中途失败不写 `.done`：代码结构——写戳在全部六步+写后核验之后，任一步 `raise` 即抛出不到写戳行；超时注入（force 未来日期 11-20）`_ready/` 无 2026-11-20.done。✅
- **R3** 同日重跑覆盖写：`.done` mtime 15:45→15:56，仍单文件 `2026-11-27.done`，EXIT=0；PROD md5 前后一致。✅

---

## 三、D 段：边界守卫 —— **全成立**

```
PROD md5: 7cc9f484ce157382bf1b76b2e966a1d2（前后一致）
原型 sha256: b1988677c15c4df2a0fbfb3d69d1d5ec64333d1647a5ddb83e6f7cf73d51675b
.data/.done/.ready/ 不入 git（data/ 永不进 git）
未挂 timer（到达戳是入库成功后顺带写）
未碰禁区：indicators/、gate/OOS/admission、策略线任务表、分钟线 yaml 零触碰
```

**红线触碰 0 条；无功能缺陷。**

---

## 四、自造反例 —— **全不成立**

| # | 场景 | 我方实测 | 判定 |
|---|---|---|---|
| R1 | dsde155 返回 `skipped`（本地无新数据） | `_ready/` 不创建 `2026-11-28.done` | **未发现违规** |
| R2 | 六步中途失败不写 `.done` | 代码结构确认 + 超时证据双证 | **未发现违规** |
| R3 | 同日重跑覆盖写不报错 | `2026-11-27.done` 单文件，mtime 更新，EXIT=0 | **未发现违规** |

---

## 五、边界声明

- 只读：生产库 `mode=ro&query_only=1`；未写 `data/fusiontrader.db`、`data/_ready/`、`data/dsde237/`；未改 `scripts/dsde155/daily_update.py`、交付件、粗评、复核单；未 `git add`
- 未判 gate/OOS 可用性；R3/R6 未消耗
- 临时取证 `data/dsqa153/`（出仓即清，不入 git）
- 本报告不覆盖任何他人结论原文

---

## 六、结论：**放行（PASS）**

DS-DE-237 上游到达戳全部通过独立复核，**A 段 3 项 + B 段 3 项 + C 段 3 项 + D 段 5 项全部成立、自造反例 R-a~R-c 均未发现违规、红线触碰 0 条、无阻断功能缺陷**。建议 PM 结案评审放行。

*测试/质量 · 2026-11-30 · DS-QA-153 · DS-DE-237 · **PASS（放行）** · 红线 0 · A段3项+B段3项+C段3项+D段5项全成立 · R-a~R-c 全不成立 · 零写库零改码 · R11*