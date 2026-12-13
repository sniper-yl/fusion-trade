# HOLD：DS-DE-291（索引 #609）

- 时间：2026-12-12T02:03:09Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 读② 台账无该单任何结论回合，索引却标「结案」（无依据）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 609,
    "section": "DS",
    "status_raw": "****结案****",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DE-291**（adj_factor 口径污染码补真实复权因子：DS-DE-288 发现 154 码 rou",
    "remark": "【PM-1235 立项派发】item #18 用户裁定「立单派数据工程补真实复权因子（走 routeA 通道，R3 守）」。范围：154 污染码（代表 sz.000805/sz.000787/sh.600003）按 DS-DE-288 证据锁清单；走 DS-DE-284 routeA 补真实 adj_factor（NULL-only）；不可补码保留 NULL+unfillable_reason+源端证据，禁默认值/禁造数（R1/R3）；写前快照 db_snapshot.py、写后 before/after 对账。并发：在 DS-DE-289-A 无写库占用后执行，禁并发占用 daily_chain/proc_lock。不阻塞 #603/#602 结案门。R11 适用（写库/数据修补，05 §四），预取 DS-QA-256；结案预取 PM-1238（PM-1237 被本单执行中回合占用顺延）；派单件 `流转/派单-DS-DE-291-adj_factor口径污染码补真实复权因子-数据工程.md`｜**PM-1247 漂移核销+状态同步**：PM 复核 DE-299 交付 PASS（写库量 0 登记单）；漂移核销=派单代表码 sz.000805/sz.000787/sh.600003 实测不在 DS-DE-284 154 码权威清单（`data/dsde291/pollution_code_list.json` 逐码核：154 码 NULL=0；全表 NULL 仅 3 残余码 1573 行，R3 保留 NULL+unfillable_reason）——派单「代表码」系 DS-DE-288 示例口径偏差，数据工程按权威清单分层交付正确，**不返工**；R11 DS-QA-256 已签派发（04:38Z）→ 状态列同步「待复核」｜**PM-1270 补判据派单**：签派时仅落 todo+泛化 PENDING、判据派单件缺失（261/262/263 均有件）→ 补 `流转/派单-DS-QA-265-独立复核-DS-DE-291-adj_factor口径污染码补真实复权因子-测试质量.md`（判据取源派单 §三-A/B 原文不改）；预取 DS-QA-256 与台账 QA-256 回合（DS-QA-264）撞号顺延 **DS-QA-265**；handoff 测试质量接手复核，QA 回执到账后 PM 结案评审",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DE-291",
    "rounds_mentioning": 0,
    "evidence_level": null,
    "judged_rounds": [],
    "subject_rounds": [],
    "peak_level": null,
    "last_judged_round": null,
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DE-291",
    "deliverables": [
      {
        "name": "交付-DS-DE-291-adj_factor口径污染码补真实复权因子-数据工程.md",
        "mtime": "2026-12-10T03:47:03Z",
        "epoch": 1796874423.8138294,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-265-独立复核-DS-DE-291-adj_factor口径污染码补真实复权因子-测试质量.md",
        "mtime": "2026-12-10T13:15:29Z",
        "epoch": 1796908529.7332826,
        "qa_order": "DS-QA-265",
        "order_timing": "ok",
        "order_file": "派单-DS-QA-265-独立复核-DS-DE-291-adj_factor口径污染码补真实复权因子-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
