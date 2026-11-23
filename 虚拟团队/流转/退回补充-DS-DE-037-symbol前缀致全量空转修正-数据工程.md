# 退回补充 · DS-DE-037 · symbol 前缀致全量空转修正（数据工程）

- **编号**：沿用 `DS-DE-037`（索引 #147），不另立新号（先例：`退回补充-SL-DE-006`）
- **发起**：PM-171（2026-11-13 22:5x）
- **性质**：取数逻辑缺陷修正单。**不是造数、不是重做验收口径、不影响既有 4 表/两融库**；只修正取数脚本一个缺陷 + 重排任务队列
- **触发**：用户「梳理下项目进度」→ PM 例行拉进度时发现 `done=97,915 / rows=0` 组合异常 → 三组对照实测实锤
- **止损已做（PM 侧，OS 层可逆操作）**：22:5x 已 `Disable-ScheduledTask` + `Stop-ScheduledTask`，`de037` python 进程已确认退出。修正后由数据工程重新 Enable

---

## 一、缺陷实锤（PM 独立实测，2026-11-13 22:4x~22:5x）

`scripts/de037_fetch_seats.py` 的 `fetch_records(code, trade_date)` 把 **baostock 前缀代码原样传给东财接口** `ak.stock_lhb_stock_detail_em(symbol=code, …)`，而该接口要求**纯 6 位代码**：

| 实测（同参数仅 symbol 格式不同） | 结果 |
|---|---|
| `symbol='sz.002003', date='20050124', flag='买入'` | 抛 `TypeError: 'NoneType' object is not subscriptable` |
| `symbol='002003', date='20050124', flag='买入'` | **返回 3 行** |
| `symbol='601828', date='20180122'` | **返回 3 行** |
| `symbol='603009', date='20180122'` | **返回 5 行** |

**致命组合**：脚本 L100~104 的异常处理把 `TypeError("NoneType…")` **误判为「无席位数据」**（`no_data=True` → `rows=0` → `status="ok"`）——于是每次带前缀调用失败都被记成「该股当日无榜、已成功处理」。

## 二、影响面（如实登记，不夸大不缩小）

1. **`done.jsonl` 全部 97,915 行无效**（ok 86,855 + err 11,060）：ok 行的「无数据」结论不成立（实为 symbol 格式错）；err 行的 ConnectionError 也发生在错误 symbol 的调用上。**该文件不能作为任何 key 的完成依据**。
2. **`seat_batch_p0~p5.jsonl` 全 0 字节**：至今 0 行真实数据落盘。
3. **`progress_seat.json` 的 done/err 计数全部失真**。
4. 11,060 条 ConnectionError 的「网络失败」定性**部分失真**：错误 symbol 调用本身注定 TypeError，ConnectionError 是叠加在网络问题上的，修正后须重新观察。
5. **DE-037 原验收口径不受影响**（252 万行 / 主键唯一 / 前视三锁 / 单源标注仍为 T2 灌库口径），本单只修 T1 取数。
6. **诚实记录**：`DS-DE-042` 复核 C5 只验了 `done` 单调递增、未验 `rows>0`；PM-168 粗评已记录 `rows=0` 但未追问——本缺陷在 15:57 起全程可见，跨 DE-042 复核/粗评/PM-168/PM-170 四个时点均未被拦下，属**复核盲区**（验收条款未含「rows 必须出现非零」），本单一并补上该验收缺口。

## 三、修正任务（T1~T4，按序执行）

### T1 · symbol 去前缀（核心修正）
`fetch_records` 内调用前把 `code` 前缀剥掉：`symbol = code.split('.')[-1]`（或等价实现）。**仅此一处**，不动函数签名、不动写入结构、不动 WORKERS/SLEEP。

### T2 · 区分「真无数据」与「接口异常」
- `no_data` 判定**只允许** `df is None or len(df)==0`；
- `TypeError` 一律走重试/报错路径，**不得**再映射为 `no_data=True`。若确需对特定 TypeError 降级，必须先实测证明该异常语义＝「无数据」并写明证据。

### T3 · 无效 done 队列归档重排
- 现有 `done.jsonl` **改名归档**为 `done_invalid_symbol_20261113.jsonl`（**禁止删除**，历史留痕）；`err_pending.jsonl` 同法归档；
- `progress_seat.json` 重置（done=0/err=0/rows=0），`seat_batch_*.jsonl` 保持空即可；
- 归档后新建空 `done.jsonl` / `err_pending.jsonl`，让幂等续抓从零重新排队。

### T4 · 重启常驻任务 + 30 分钟观察窗
- 重新 `Enable-ScheduledTask -TaskName 'FusionTrader-DE037-SeatFetch'`（配置不动：15 分钟触发 / IgnoreNew / 不限时）；
- 观察窗 30 分钟，记录 `rows>0` 的 key 是否出现。

## 四、验收（V1~V5）

| # | 项 | 判据 |
|---|---|---|
| V1 | symbol 修正 | `grep` 确认调用处已剥前缀；PM 抽 3 个 key 重放对照（修正前后各一次，前=TypeError、后=有行） |
| V2 | no_data 语义 | 脚本内不再存在「TypeError→no_data」映射（grep 证据） |
| V3 | 归档不删除 | `done_invalid_symbol_20261113.jsonl` 存在且行数=97,915±重跑期间增量；原 done.jsonl 重建为空或仅含修正后新增行 |
| V4 | 真实产出 | 重启 30 分钟后：`seat_batch_*.jsonl` 总行数 > 0，且 `done.jsonl` 中 `rows>0` 的 key ≥ 1 |
| V5 | 边界 | WORKERS=5 / SLEEP=0.3 未动；不灌库、不写生产库、不判数据可用性、不碰 DE-042 注册的任务配置 |

## 五、禁止事项

- 禁止删除任何历史文件（只归档不删除）；
- 禁止借机改取数策略/加字段/改写盘结构（超范围须另立单）；
- 禁止擅自提高 WORKERS 或降 SLEEP（akshare 限频）；
- 禁止本单灌库（T2 灌库另行走 `DS-DE-008` 六步）。

## 六、完成回报格式

回 PM：T1~T4 执行结果 + V1~V5 自检证据（命令与输出摘录）+ 重启时间戳。PM 将独立复跑 V1/V4 后回写索引 #147 与台账。
