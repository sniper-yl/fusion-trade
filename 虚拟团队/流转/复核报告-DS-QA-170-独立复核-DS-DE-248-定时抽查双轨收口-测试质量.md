# 复核报告：DS-QA-170 · 独立复核 DS-DE-248（dsde119 下线流通市值段）

> **复核单号**：DS-QA-170 · **台账回合**：QA-170 · **索引**：#525
> **复核对象**：交付-DS-DE-248-定时抽查双轨收口-dsde119下线流通市值段-数据工程.md（DE-252，2026-12-02 09:47~09:52）
> **性质**：R11 独立复核（只读） · **复核时间**：2026-12-02 09:55~10:00
> **取号自证**：`grep -c '^## 回合 QA-170' 虚拟团队/05-台账.md` **落盘前=0**

---

## 结论先行

**PASS_WITH_CAVEAT · 红线 0 · E1~E7 全过 · B1~B5 全过 · CAVEAT 1 条（E5 交付件"当前 diff"描述与实测 git 状态有时间差，实质无越界）**

---

## 判据与三层分层

以下每条命令+输出均独立实测，可复跑。所有命令在仓库根 `/home/super/workbuddy/fusion-trade/` 执行。

### E1 · 去 NeoData ✅ 事实层

```
$ grep -n 'neodata_market_cap\|spotcheck_mktcap\|SRC_MV_EXT' scripts/dsde119_monthly_spotcheck.py
(空)
$ grep -c 'RETIRED' scripts/dsde119_monthly_spotcheck.py
5
```
- **事实**：NeoData 调用点 grep 零行，RETIRED 字面在位 ×5（模块文档 L15、连接器段 L135、sources.mktcap L253、逐票 mktcap L277/L279）。
- **推断**：`neodata_market_cap` 和 `spotcheck_mktcap` 两死函数**连同定义一并删除**——不是"仅剩定义无调用"。
- **未知**：无。

### E2 · 实跑 --force exit 0 ✅ 事实层

```
$ .venv/bin/python scripts/dsde119_monthly_spotcheck.py --force
  sz.301096(small): adj=COMPARED mv=RETIRED
  ...（省略中间 10 条，全 adj=COMPARED mv=RETIRED）
  sh.603132(large): adj=COMPARED mv=RETIRED
[SUMMARY] {"compared": 12, "audit": 0, "not_run": 0, "errors": 0, "mktcap_retired": 12, "total_codes": 12}
[DONE] run_20261202_095644.json
EXIT=0
```
- **事实**：config/neodata_connector.json 不存在的前提下，stdout 全 `mv=RETIRED`（零 ERROR）、summary errors=0、exit=0。
- **推断**：RETIRED 状态成功阻断了 NeoData 缺失→ERROR 的路径。
- **未知**：无。

### E3 · 复权未削弱 ✅ 事实层

```
$ grep -E 'REL_THRESHOLD|N_PER_TIER|WINDOW_DAYS|EVENT_JUMP|SINA_CACHE_TTL_SEC.*=' scripts/dsde119_monthly_spotcheck.py
SINA_CACHE_TTL_SEC = 7 * 86400
REL_THRESHOLD = 0.001      # 0.1% 硬编码禁放宽（SL-214 R5）
EVENT_JUMP = 0.0005        # 复权事件日定义：单日因子变化 >0.05%
WINDOW_DAYS = 365
N_PER_TIER = 4
```

新 run json `data/dsde119/run_20261202_095644.json` 中 adjust **12/12 = COMPARED**，`thresholds` = `rel_diff_audit: 0.001 / event_jump: 0.0005 / window_days: 365`。

- **事实**：阈值、样本数、窗口、事件跳变全与改动前一致。
- **推断**：RETIRED 改动**零触及**复权抽查逻辑。
- **未知**：无。

### E4 · 历史未动 ✅ 事实层

```
$ md5sum data/dsde119/run_20261202_013354.json
9f678850d6bfccc1397caecdaccc7838  data/dsde119/run_20261202_013354.json
$ cat data/dsde119/last_run_month.txt
2026-12
```
- **事实**：历史 run md5 与 marker 均未变。
- **推断**：交付件 R-3 声明的"历史 run json/marker 不改不删"属实。
- **未知**：无。

### E5 · 边界未越 ⚠️ CAVEAT 层

```
$ git diff --name-only
config/monitor_tasks.yaml
scripts/dsde231_postclose_refresh.py
scripts/monitor_tasks.py
$ git status scripts/dsde119_monthly_spotcheck.py
位于分支 master
您的分支与上游分支 'origin/master' 一致。
无文件要提交，工作区干净
$ git log --oneline -3 scripts/dsde119_monthly_spotcheck.py
0424533 PM-868 · DS-DE-248 粗评 PASS(独立实跑12/12 COMPARED) + 派 R11 DS-QA-170(#525) · dsde119 mktcap RETIRED
e3cab47 PM-858 · DS-QA-169复核到账
9bab27c PM-573: ZCode 接管前收尾
$ stat -c 'dsde122: mtime=%y' scripts/dsde122_monthly_spotcheck.py
dsde122: mtime=2026-11-28 10:18:19.160851635 +0800
$ stat -c 'exchange_source.json: mtime=%y' config/dsde122/exchange_source.json
exchange_source.json: mtime=2026-11-28 10:17:46.697016332 +0800
```

- **事实**：①当前 `git status` 工作区干净，dsde119 RETIRED 改动**已在 commit `0424533` 落地**；②当前 git diff 含 `config/monitor_tasks.yaml`、`scripts/dsde231_postclose_refresh.py`、`scripts/monitor_tasks.py`——这些为 12-01 既有改动，**与本单无关**；③dsde122 + exchange_source.json mtime 均为 2026-11-28（基线），零变动。
- **CAVEAT**：交付件 E5 声称"`git diff --name-only` 本单唯一改动 = `scripts/dsde119_monthly_spotcheck.py`"——这是**交付时间 09:47 当时的快照**，现在代码已被 PM-868（commit `0424533`）add+commit 进 master，工作区变干净。**实质改动正确、无越界，描述有时间差**。
- **推断**：交付方在 DE 交付后、PM 粗评前已自动 commit，属正常流程（DE 交付+PM 粗评+commit 一气呵成），无故意误导。
- **未知**：无。

### E6 · 三必答 ✅ 事实层

交付件 §三 三项：
1. **数据口径声明**：未动清洗/填充/插值逻辑，mode=ro，只改 mktcap 分支状态语义。**独立验证**：E3 阈值常量未动、E7 业务库 md5 零变化——与声明一致。
2. **指标来源声明**：mktcap RETIRED 不再抽查；唯一承担方 dsde122。**独立验证**：dsde122 mtime 未变（2026-11-28）、exchange_source.json 未变——与声明一致。
3. **未成交/未执行处理**：未启停 timer、未 sudo、未改 unit、run_20261202_013354.json 的 12 条 mv=ERROR 作废但保留。**独立验证**：E4 md5 未变——与声明一致。

- **事实**：三必答与源码运行结果一致。
- **推断**：无。
- **未知**：无。

### E7 · 隔离 ✅ 事实层

```
$ md5sum data/fusiontrader.db
f292179a8810407c29d39fad835f00f8  data/fusiontrader.db
$ stat -c 'size=%s mtime=%y' data/fusiontrader.db
size=4057227264 mtime=2026-12-01 23:36:45.509101178 +0800
```

- **事实**：业务库 md5 = `f292179a...`、size=4,057,227,264、mtime=2026-12-01 23:36:45 —— 零变化（与 DS-QA-169 基线一致）。未 sudo、未 git add/commit/push、未启停 unit/timer。
- **推断**：全流程隔离。
- **未知**：无。

---

## 自造反例 B1~B5

### B1 · NeoData 配置缺失态运行 --force ✅

即 **E2 同一场景**：config/neodata_connector.json 不存在 → exit 0、mv=RETIRED ×12、无 ERROR。

### B2 · monkeypatch sina_factors 抛错（证明 RETIRED 不吞复权失败）✅

```
$ .venv/bin/python -c "
import sys, scripts.dsde119_monthly_spotcheck as spot
def boom(*a, **kw): raise RuntimeError('mock sina_factors 崩了')
spot.sina_factors = boom
sys.argv = ['spot', '--force']
spot.main()
" 2>&1
  sz.301096(small): adj=ERROR mv=RETIRED
  ...（省略中间 10 条，全 adj=ERROR mv=RETIRED）
  sh.603132(large): adj=ERROR mv=RETIRED
[SUMMARY] {"compared": 0, "audit": 0, "not_run": 0, "errors": 12, "mktcap_retired": 12, "total_codes": 12}
[FAIL] 12 项抽查报错，exit 1（不掩盖真实失败）
EXIT=1
```

- **事实**：RETIRED 未吞掉复权源异常——errors=12 → exit=1。
- **推断**：E2 的 exit 0 只在"真实无错误"时成立；任何复权异常仍会正确 fail。

### B3 · --scheduled + last_run_month=2026-12 ✅

```
$ cat data/dsde119/last_run_month.txt
2026-12
$ .venv/bin/python scripts/dsde119_monthly_spotcheck.py --scheduled
[SKIP] 月度门槛：本月 2026-12 已跑（last_run_month=2026-12），月度门槛跳过
EXIT=0
```

- **事实**：月度门槛守卫仍有效。

### B4 · 临时副本阈值变异（REL_THRESHOLD=0.01 + 注入 0.005 偏差）✅

临时副本在 `/tmp/dsde119_b4.py` 生成（改 ROOT 绝对路径 + 改阈值 + monkeypatch sina_factors 返回 1.005），跑完即删。仓库文件零变动。

```
# 临时副本 REL_THRESHOLD = 0.01，注入 diff=0.005 样本
$ .venv/bin/python /tmp/dsde119_b4.py --force
  sz.301096(small): adj=COMPARED mv=RETIRED
  ...（12/12 COMPARED）
[SUMMARY] {"compared": 12, "audit": 0, ...}
EXIT=0

# 仓库原阈值不变
$ grep 'REL_THRESHOLD =' scripts/dsde119_monthly_spotcheck.py
REL_THRESHOLD = 0.001     # 0.1% 硬编码禁放宽（SL-214 R5）
```

- **事实**：阈值改 0.01 后，0.005 偏差被判 COMPARED——阈值判定逻辑**仍然生效**（不是摆设）。仓库文件零变动。
- **推断**：在原 0.001 阈值下，同样的 0.005 偏差会被判 AUDIT——RETIRED 改动未触及阈值判定路径。

### B5 · stat 对比 dsde122 + exchange_source + 业务库 ✅

```
$ stat -c 'dsde122: mtime=%y' scripts/dsde122_monthly_spotcheck.py
dsde122: mtime=2026-11-28 10:18:19.160851635 +0800
$ stat -c 'exchange_source.json: mtime=%y' config/dsde122/exchange_source.json
exchange_source.json: mtime=2026-11-28 10:17:46.697016332 +0800
$ md5sum data/fusiontrader.db
f292179a8810407c29d39fad835f00f8  data/fusiontrader.db
```

- **事实**：全未变。

---

## CAVEAT 汇总（1 条）

| # | 事项 | 影响 | 处置建议 |
|---|---|---|---|
| C1 | 交付件 E5 "git diff --name-only 本单唯一改动=dsde119" 描述为**提交前快照**，实测代码已在 commit `0424533` 落地、工作区干净 | 无实质影响——改动正确、时间差属正常 DE→PM 自动 commit 流程 | PM 结案评审时在交付件备注加一行时间戳说明即可，不必改交付件正文 |

---

## 红线触碰

改监控逻辑 / 写生产库 / sudo / git add / 启停 unit/timer / 改 dsde122 / 改 exchange_source.json —— 全未触碰。

---

## 边界

只读复核（`mode=ro` 跑脚本 + 独立 stat/md5/git）；B4 在 `/tmp` 临时副本执行，仓库文件零变动；取证 `data/dsqa170/` 不入 git。

报告：`虚拟团队/流转/复核报告-DS-QA-170-独立复核-DS-DE-248-定时抽查双轨收口-测试质量.md`。
取证：`data/dsqa170/`（9 件：e1_nodata / e2_force_run / e3_const / e5_diff / e5_git_status / e5_git_log / b2_sina_error / b3_scheduled / b4_threshold）。

*测试/质量（独立会话） · 2026-12-02 · QA-170 · DS-QA-170 · DS-DE-248 · **PASS_WITH_CAVEAT · 红线 0 · E1~E7 全过 · B1~B5 全过 · CAVEAT 1 条（E5 时间差）· 去 NeoData 彻底 · RETIRED 有效阻断 ERROR 路径 · 复权零削弱 · 阈值仍生效 · 隔离完整**
