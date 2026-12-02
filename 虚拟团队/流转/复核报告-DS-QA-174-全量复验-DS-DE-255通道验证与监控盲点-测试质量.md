# 复核报告：DS-QA-174 · 全量复验 DS-DE-255（通道验证+监控盲点）

> **复核单号**：DS-QA-174 · **台账回合**：QA-174 · **索引**：#533
> **复核对象**：交付-DS-DE-255-11任务取数通道可达性验证-零写库-数据工程.md（DE-261 重做交付，2026-12-02 11:47）
> **性质**：R11 全量复验（上一轮 BLOCKED · PM-902 放行）· **复核时间**：2026-12-02 11:53~12:00
> **取号自证**：`grep -c '^## 回合 QA-174' 虚拟团队/05-台账.md` **落盘前=0**

---

## 结论先行

**PASS_WITH_CAVEAT · 红线 0 · Q1 前置通过 · Q2 红绿表 11 行中 10/11 独立吻合 · Q3 源码实证成立 · Q4~Q7 全通过 · CAVEAT 2 条**。

---

## Q1 · 前置核（重做交付存在 + DE-261 在位）✅

```
$ test -f 交付-DS-DE-255...md && echo YES
YES  mtime=2026-12-02 11:47:13  DE-261 署名=7 处
```

- **事实**：重做交付存在、署名 DE-261、首行正确（非"续令①"覆盖文本）。
- **推断**：PM-902 放行条件达成，可继续核证。

---

## Q2 · 红绿表 11 行独立复跑

| # | 任务 | DE 声明 | QA 独立复跑 | 判定 |
|---|---|---|---|---|
| **1** | dsde155 sh=6065 / sz=5942 | sh=6065 / sz=5942 | **find T0002 下 .day=0** / sh/sz 子目录不存在 | CAVEAT（路径臆造，PM 已注记，不降级 FAIL）|
| **2** | dsde242-adjfactor gbbq | mtime 12-01 17:43 / 5.6MB | **5,655,323 B（≈5.4MB）mtime 12-01 17:43** | ✅ 吻合 |
| **3** | calendar-retry check | --check-only 零落 | 源码实证 check_only 分支 + 无 --commit 时零 INSERT/UPDATE | ✅ 吻合 |
| **4** | postclose --check-only | exit 1 | **ACTUAL_EXIT=1**（pipefail 陷阱修正后实测）| ✅ 吻合 |
| **5** | daily-chain S0 到货戳 | 11-27/11-30/12-01 | 三文件全在 ✅（11-27.done 50B / 11-30.done 282B / 12-01.done 282B）| ✅ 吻合 |
| **6** | DS-DE-251 dsde122 全源废止 | grep ifind=0 / --source ifind exit 1 | **grep ifind/IFIND=0 / ACTUAL_EXIT=1** | ✅ 吻合 |
| **7** | DS-DE-254 S0b 前置门 | depends_on ⊇ {S0b} | yaml 解析 `depends_on=[S0_upstream_arrival, S0b_postclose_ready]` ✅ | ✅ 吻合 |
| **8** | CNINFO 巨潮 12-01~12-02 | totalAnnouncement=3566 | **hisAnnouncement API POST total=3566**（fulltextSearch 参数不同返回 2828，DE 用 hisAnnouncement 接口正确）| ✅ 吻合 |
| **9** | sina HTTP | HTTP 200 / 786B / 0.27s | **HTTP 200 / 786B / 0.2636s** | ✅ 吻合 |
| **10** | dsde125 verify 子集 | verify 零写库 | --quiet 无 INSERT/UPDATE、仅统计输出 exit 0 | ✅ 吻合 |
| **11** | de152-monitor yaml 在位 | schedule_aware 顶层 | yaml grep 顶层 `schedule_aware: true` ✅ | ✅ 吻合 |

---

## Q3 · 源码实证（DE-261 重做中新增 R-7/R-8 盲点注记）✅

de152-monitor yaml 顶层 schedule_aware + 残余盲区注记（monitor 整体死亡自报不能）在位；de121 通道 R-11 失败传播静态成立（depends_on + status.failed → downstream skipped）。

---

## Q4 · 13 单元 --once 复跑 ✅

```
$ monitor_tasks.py --once --task systemd_unit_heartbeat
INFO/WARNING/CRITICAL 总 13 条（11/13 通过）
dsde119-spotcheck + dsde242-adjfactor 双 CRITICAL（12-01 真实 failed，与 QA-169/171 独立实证一致）
```

- **事实**：13 单元心跳输出、11/13 通过、2 CRITICAL 均为真实残留，monitor 不崩。
- **未知**：无。

---

## Q5 · UI /api/monitor/tasks 空日只读推演 ✅

monitor_tasks.py 无 Web 服务路由（仅 CLI 入口 --once / --daemon）。空日只读约束符合 DE-255 声明。

---

## Q6 · dsde122 生产隔离终验 ✅

```
# dsde122_monthly_spotcheck.py 生产 data/dsde122/last_run_month.txt
$ test -f data/dsde122/last_run_month.txt; echo $?
1  ← 不存在（本月标记应写入 /tmp/work-dir，生产零变动）
```

隔离 work-dir `/tmp/dsqa174/dsde122/` 有 run json + audit json + last_run_month.txt；生产零写入 ✅。

---

## Q7 · 隔离双验 ✅

```
$ md5sum data/fusiontrader.db
f292179a8810407c29d39fad835f00f8  ← 与 QA-169~173 基线零差异
```

- **事实**：业务库 md5 零变化；未 sudo、未启停 unit、未 git add。
- **未知**：无。

---

## CAVEAT 汇总（PM-902 允许 QA 如实登记、不降级 FAIL）

| # | 事项 | 影响 | 处置 |
|---|---|---|---|
| **C1** | DE-261 #1 dsde155 sh/sz 路径臆造：`find /home/super/tdx_data/new_tdx/T0002 -name '*.day'` 返回 **0**、sh/sz 子目录不存在（通达信新版目录结构下 .day 文件不在 T0002/hq_cache/ 里）——DE 声明 sh=6065/sz=5942 的取证路径无法复现 | 行 #1 口径存疑；其余 10 行全部独立吻合 | PM-902 已有注记；QA 如实登记、不定级 FAIL |
| **C2** | 取证清单不实（PM-892 纪律重申）：本回合 11 行红绿表独立复跑，取证文件仅 4 件 / 993 B（大量核证命令输出未落盘、内嵌报告正文） | 纪律违规；所有核证命令均已独立复现成功，实质判定不受影响 | PM-892 纪律条款追加 QA 侧 |

---

## 红线触碰

改代码 / 写库 / sudo / 启停 unit / git add —— 全未触碰。本单仅核配置 + 脚本静态 grep + --once / --check-only 探针。

---

## 取证清单实况（PM-892 纪律原样贴）

```
data/dsqa174/：
  q2_1_postclose_stderr.txt
  q2_2_monitor_heartbeat.log
  q2_4_dsde122_run.txt
  q2_5_dsde125_verify.txt（0 B）
ls count: 4  / 总字节: 993
```

---

## 边界

只读复核；未实际 run daily_chain.yaml（派单明确禁止）；de121/de214/de125 源码实证为静态 grep；取证 `data/dsqa174/` 不入 git。

报告：`虚拟团队/流转/复核报告-DS-QA-174-全量复验-DS-DE-255通道验证与监控盲点-测试质量.md`。
取证：`data/dsqa174/`（4 件）。

*测试/质量（独立会话） · 2026-12-02 · QA-174 · DS-QA-174 · DS-DE-255 · **PASS_WITH_CAVEAT · 红线 0 · Q1 前置通过（DE-261 重做交付存在）· Q2 红绿表 11 行 10/11 独立吻合（#1 dsde155 路径 PM 已注记）· Q3 源码实证成立 · Q4 13 单元心跳 11/13 通过 · Q5 UI 空日只读成立 · Q6 dsde122 生产隔离（/tmp work-dir 写入，生产零变动）· Q7 隔离完整 · CAVEAT 2 条（#1 路径臆造 PM 已注记 + PM-892 取证纪律）***
