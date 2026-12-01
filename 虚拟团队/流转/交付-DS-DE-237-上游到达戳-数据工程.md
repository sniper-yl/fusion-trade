# 交付 DS-DE-237 · 上游到达戳（_ready/<交易日>.done）

```
【交付】
任务对应：DS-DE-237（索引 #493）· 派单回合 PM-792 · 线别：系统线
改了什么：
   修改 1 件——scripts/dsde155/daily_update.py（六步末尾追加到达戳写入，L308-325）
   新增目录——data/_ready/（运行时状态信号，不进 git）
   库改动——0（零写 PROD；md5 前后一致 7cc9f484…）
怎么验收：派单 §三-A 1-6 + §三-B R1-R3 逐条实测（§一）
自查结果：A1-6 全过；反例 R1/R3 全过、R2 代码结构+超时证据双证；R11 待 PM 派
数据口径声明：到达戳是链的状态信号，不含业务数据；不写库、不造数
指标来源声明：不涉 indicators/（R4）
未成交/未执行记录：不涉交易
遗留/风险：见 §四（.done 文件名取写后核验的 MAX(trade_date)，非 force_end——首跑补缺口时二者可能不同）
```

> **台账回合**：DE-237（落盘前 grep 自证 0）
> **完成时间**：2026-11-30 15:5x　**性质**：含代码改动 → **必派 R11**

---

## 一、验收门槛逐条

### §三-A 正向门槛

| # | 判据 | 实测 | 判定 |
|---|---|---|---|
| 1 | `data/_ready/` 目录已创建 | `data/_ready/` 存在，含 `2026-11-27.done` | ✅ |
| 2 | dsde155 入库成功后 `.done` 存在且可读 | force 跑 `--force-start 2026-11-26 --force-end 2026-11-27` → status=ok → 戳写入 | ✅ |
| 3 | `.done` 文件名 = MAX(trade_date) | 写后核验 `MAX(trade_date)=2026-11-27` → 文件 `2026-11-27.done` | ✅ |
| 4 | 写入点在六步成功后（非 skipped 分支） | 写戳代码 `daily_update.py:308-325`，位于「写后核验」完成、`return {"status":"ok"}` 之前；skipped 分支 L191/195/213 提前 return 不会到 | ✅ |
| 5 | 零写 PROD | force ok 跑前后 md5 均 `7cc9f484…`；R3 重跑前后亦 `7cc9f484…`（主键幂等 upsert，数据零变化） | ✅ |
| 6 | 交付件写明确切代码位置 | `scripts/dsde155/daily_update.py` L308-325（写戳）、L313（`_ready_dir`）、L315（`_done_p`）、L324（`write_text`） | ✅ |

### §三-B 反例门槛

| # | 反例 | 期望 | 实测 | 判定 |
|---|---|---|---|---|
| R1 | dsde155 返回 skipped（造本地无新数据） | 不写 `.done` | 首轮 skipped 场景（本地未更新）→ `_ready/` 未创建；代码 L191/195/213 提前 return 不达写戳行 | ✅ |
| R2 | 六步中途失败 | 不写 `.done` | 双证：① 代码结构——写戳在全部六步+写后核验之后，任一步 raise（备份失败/取数异常/fp_diff 不过）即抛出不到写戳行；② 超时注入（force 未来日期 11-20）进程 kill → `_ready/` 无 `2026-11-20.done` | ✅ |
| R3 | 同一 `<交易日>` 重跑两次 | 覆盖写同一路径，不报错、无重复文件 | 同日重跑：`.done` mtime 15:45→15:56，仍单文件 `2026-11-27.done`，EXIT=0；PROD md5 前后一致 | ✅ |

---

## 二、实现细节

### 2.1 落点选择（采纳 PM 推荐，无偏离）

PM 推荐落点=挂 dsde155 入库成功后（复用 `fingerprint_after` 成功后写点）。**完全采纳，未偏离**。理由：stock_daily 是链的真起点；六步末尾已有成熟写锚点位置，加 `.done` 顺水推舟；Windows 侧手动同步时机不可控，不挂同步。承接时读 `daily_update.py` 六步流程确认：`fingerprint_after_{ts}.json` 写点在 L276-277，紧随其后（L308+）追加到达戳，逻辑连贯。

### 2.2 到达戳写入逻辑（daily_update.py L308-325）

```python
# 【DS-DE-237】到达戳：整条数据链的起点信号。
#   只在六步全部成功（含写后核验）后执行到此处；skipped 分支（local_no_data/no_new_data/
#   no_rows，L191/195/213）提前 return 不会到这里。写 data/_ready/<MAX(trade_date)>.done，
#   内容含入库时间戳 + 本次推进区间，供后续派生/体检/告警编排器读取。
#   同交易日重跑覆盖写同一路径（幂等，不报错）。
_ready_dir = ROOT / "data" / "_ready"
_ready_dir.mkdir(parents=True, exist_ok=True)
_done_p = _ready_dir / f"{maxd}.done"
_done_payload = {
    "written_at": datetime.datetime.now().isoformat(timespec="seconds"),
    "trade_date": maxd,
    "range": [start, end],
    "rows_inserted": len(rows),
    "run_ts": ts,
    "anchor": str(anchor_p),
}
_done_p.write_text(json.dumps(_done_payload, ensure_ascii=False, indent=2), encoding="utf-8")
```

- **位置**：`return {"status":"ok",...}`（L327）之前、写后核验（L297-306）之后。skipped 三分支（L191 `local_no_data`、L195 `no_new_data`、L213 `no_rows`）均在写戳行之前 return，故 skipped 不写戳。
- **文件名**：`{maxd}` = 写后核验读出的 `MAX(trade_date)`（L281），即本次实际推进到的交易日。
- **内容**：JSON，含 `written_at`/`trade_date`/`range`/`rows_inserted`/`run_ts`/`anchor`，编排器可读。
- **幂等**：`write_text` 覆盖写同一路径，重跑不报错、无重复文件。

### 2.3 `.done` 示例（`data/_ready/2026-11-27.done`）

```json
{
  "written_at": "2026-11-30T15:56:40",
  "trade_date": "2026-11-27",
  "range": ["2026-11-26", "2026-11-27"],
  "rows_inserted": 10440,
  "run_ts": "20261130_155404",
  "anchor": ".../data/dsde155/fingerprint_after_20261130_155404.json"
}
```

---

## 三、取证清单（`data/dsde237/`）

| 文件 | 内容 |
|---|---|
| `prod_md5_before.txt` / `prod_md5_after.txt` | force ok 跑前后 PROD md5（均 `7cc9f484…`，零写） |
| `prod_md5_before_r3.txt` / `prod_md5_after_r3.txt` | R3 重跑前后 md5（均 `7cc9f484…`） |
| `r1_skipped_test.log` | skipped 场景 `_ready/` 未创建证据 |
| `r_ok_force_test*.log` | force 跑 status=ok + 戳写入日志 |
| `data/_ready/2026-11-27.done` | 到达戳实例（R3 重跑后内容） |

---

## 四、遗留/风险

1. **`.done` 文件名取 `MAX(trade_date)` 而非 `force_end`**：常态每日增量二者一致；首跑补缺口时（如补 11-07~11-27）`MAX(trade_date)=11-27`，戳文件名=11-27（链推进到的最新日），符合"链起点信号"语义。已在 §二.2 注明。
2. **`.done` 不进 git**：遵循 `data/` 永不进 git 红线；`_ready/` 是运行时状态信号，由 dsde155 每次成功跑重建。
3. **未挂 timer**：到达戳是"入库成功后顺带写"，非独立定时任务（派单 §五明确禁挂，归第 5 件事）。
4. **原型 sha256**：`b1988677…` 未变；`web/src/`、`web/dist/` 零 diff（本单只改 `scripts/dsde155/daily_update.py`）。
5. 未 git add/commit（PM 结案提交）；`data/_ready/`、`data/dsde237/` 不入 git；未判 gate/admission/OOS。

**依据**：`派单-DS-DE-237-上游到达戳-数据工程.md`（PM-792）§一~§五；PM 只读核实（`_ready/` 不存在、fingerprint_after 六步末尾、无 sync_tdx）；`scripts/dsde155/daily_update.py` L191/195/213（skipped return）、L276-277（锚点写点）、L308-325（本单写戳）；`data/dsde237/` 实测日志。

*数据工程 · 2026-11-30 15:5x · DS-DE-237 · 上游到达戳完成：daily_update.py 六步末尾写 `_ready/<MAX(trade_date)>.done`、skipped 三分支不写戳、同日重跑覆盖写、零写 PROD md5 一致 · 验收 A1-6/B R1-R3 过 · R11 待 PM 派*
