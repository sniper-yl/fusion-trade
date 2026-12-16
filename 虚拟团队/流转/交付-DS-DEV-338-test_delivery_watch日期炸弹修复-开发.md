# 交付：DS-DEV-338 · test_delivery_watch 日期炸弹修复（夹具真实时钟依赖消除）

> 承接角色：开发　｜　线别：系统线　｜　索引：#663　｜　R11 适用：是（预取 DS-QA-314）
> 派单：`虚拟团队/流转/派单-DS-DEV-338-test_delivery_watch日期炸弹修复-开发.md`（PM-1420）
> 基线：`02c4456`；工作树 `/tmp/dev338-wt`（detach 自 02c4456，未 commit，PM 合入）
> patch：`虚拟团队/流转/patch-DS-DEV-338-test_delivery_watch日期炸弹修复-开发.patch`
> 　MD5 `88d4b3da084b2dc2a3091ebfd46b5229`
> 　SHA256 `34c930cf0a7ec00b656850e92dc27b9a1aee82b2936181791079a484328776a9`
> 　（声明值 = 导出后对落地文件实测值，先例 PM-1418 教训已核）
> 　在 `02c4456` 独立 clone 上 `git apply --check` rc=0（2026-12-16T07:03Z）
> 改动面：**仅** `orchestrator/v1/tests/test_delivery_watch.py`（1 文件，44+/18−）
> 交付时间：2026-12-16

---

## 一、三必答

1. **做完了什么**：消除 `test_delivery_watch.py` 的日期炸弹。夹具时钟统一钉在
   `t0 = 2026-12-16T00:00Z`、判龄时钟钉在 `t0+1h`，16 处裸 `dw.scan(...)` 调用全部注入
   `now=self.now()`，W5 断言中硬编码片段身份串改为由 `self.t0` 推导；生产代码
   `delivery_watch.py` 零改动。真实时钟无论走到哪一天，该测试与全量套件恒绿。
2. **怎么验的**：见 §三-A/B 逐条留证（修复前 11F+1E 复现 → 修复后隔离 17 例 ×3 连跑
   OK、全量 224 例 OK、未来时钟探针 t0=2030 OK、生产零改动 diff 核验、与 337 patch
   零交叠核验、独立 clone `git apply --check` rc=0）。
3. **没做什么 / 边界**：未改 `delivery_watch.py`（`DEFAULT_MAX_AGE_SEC`、staleness
   guard 原样保留）；未删减/弱化任何断言（W7 三处显式 `now=` 判龄断言逐条保留，
   W5 身份断言仅把硬编码日期换成 t0 推导，语义等价）；未新增/删除测试方法
   （仍 17 例）；未动 DS-DEV-337 已交付 12 文件与纲领区；未 commit（PM 合入）。

4. **数据口径声明**：本轮仅改 `orchestrator/v1/tests/test_delivery_watch.py` 测试夹具（冻结时钟 + 注入 `now=`），未触碰 `data/` 行情/复权/因子数据，无数据清洗/填充逻辑，无数据打标记。
5. **指标来源声明**：本轮不产出任何选股/收益指标，无盘后/实时口径同步问题（非指标计算链路）。
6. **未成交记录**：本轮无下单委托动作、无信号触发未成交情形（非交易执行链路）。

---

## 二、修复内容（唯一文件，三类改动）

1. **新增 `_FrozenDateTime(datetime)`**（测试文件内，51-64 行）：子类覆写
   `now()`，类属性 `frozen` 由 `setUp` 钉为 `t0+1h`；`WatchSandbox.setUp` 把
   `dw.datetime` 指向它（addCleanup 双向还原）。这覆盖 **W8/W9 经 `dw.main()` 的
   路径**——main() 内部 `scan(rows, n, max_age_sec)` 不传 now，走的正是模块内
   `datetime.now(timezone.utc)`，patch `dw.datetime` 即命中，main 签名未动（E2 兼容
   要求满足）。
2. **16 处裸 `dw.scan(...)` 注入 `now=self.now()`**（E2）：W1/W2/W3/W4/W5/W6/W7b
   全部调用点显式给时钟；`self.now()` = `t0+1h`（片段龄 1h < 6h，默认路径可告警）。
3. **W5 断言去硬编码**（E1 延伸）：`assertIn("20261216T000000Z", ...)` →
   `assertIn(self.t0.strftime("%Y%m%dT%H%M%SZ"), ...)`——「片段身份落在首因前 80 字」
   的断言语义不变，只是不再依赖具体年份。

**保留原样**：W7 陈旧护栏三处显式 `now=`（t0+1h 告警 / t0+7h 不告警等）判龄逻辑逐条
保留——它们本来就是显式注入，是派单点名的「现成范例」；`fail_run` 以 `self.t0` 为
起点每 5 分钟一轮的事件构造不动。

---

## 三-A 正向判据留证（③-A）

| 判据 | 命令 | 结果 | 时间戳 |
|---|---|---|---|
| P1 隔离跑 ×3 | `cd orchestrator/v1 && python3 -m unittest tests.test_delivery_watch` | `Ran 17 tests … OK` ×3 | 07:02:xxZ（修复后） |
| P2 全量跑 | `python3 -m unittest discover -s tests -p "test_*.py"` | `Ran 224 tests … OK`（基线树 02c4456 未含 337 patch，故 224 例，按派单口径注明） | 07:02:52Z |
| P3 现症前后对比 | 见下方代码块 | 修复前 FAILED(11F+1E) → 修复后 OK | 06:52:29Z / 07:02Z |
| E5 与 337 零冲突 | `grep -c test_delivery_watch patch-…-337….patch` = **0**；337 patch 文件清单 12 项无本文件 | 同树合入无交叠 | 06:59Z |

修复前（真实时钟 06:52Z，已越 t0+6h）：

```
$ python3 -m unittest tests.test_delivery_watch
Ran 17 tests in 0.111s
FAILED (failures=11, errors=1)        # 与 PM 06:39 UTC 留证同症状
```

修复后同命令：`Ran 17 tests … OK`；全量 `Ran 224 tests … OK`。

## 三-B 稳健判据留证（③-B）

| 判据 | 做法 | 结果 |
|---|---|---|
| R1 现症→全绿 | 同一工作树、同一命令，改前 11F+1E、改后 OK（上表） | ✓ 时钟依赖已消除而非躲开 |
| R2 无裸调用 | `grep -n 'dw.scan(' tests/test_delivery_watch.py` 共 19 行调用点，**19/19 全含 `now=`**（16 处本次注入 + W7 原有 3 处显式） | ✓（0 行缺 now） |
| R3 无真实时钟 | 测试文件内除 `_FrozenDateTime.now` 回落分支外无裸 `datetime.now()` 参与判龄；`dw.main` 路径由 `dw.datetime` patch 覆盖 | ✓ |
| R4 未来时钟探针 | 临时把夹具 `t0` 改 `datetime(2030,1,1,…)` 后隔离跑 | 首轮 1 例红（W5 身份串硬编码）→ 改 t0 推导后 **OK (17)**；探针后已还原为 2026-12-16 夹具 |
| E3 生产零改动 | `git diff --stat` = 仅 `orchestrator/v1/tests/test_delivery_watch.py | 44+/18−`；`delivery_watch.py` diff 零命中 | ✓ |
| E4 断言零删减 | 含 `self.assert` 的行数改动前后 **42 = 42**（diff 中被删的 4 行 assert 均为同一断言行注入 `now=` 的等价重写）；测试方法数 17→17 | ✓ |

---

## 四、遗留 / 风险

- 夹具 `t0` 仍是固定日期（2026-12-16）——这是**事件相对时序的锚**，不是时钟依赖；
  判龄已全走显式/冻结时钟，t0 取任何日期 R4 探针已证恒绿。不改成 `now()` 起点是为
  保持与既有 W7 显式 `now=t0+7h` 断言的可读性一致。
- 观察项：本修复不改变 `delivery_watch` 生产行为，定时 cron 无需任何配套动作。
- `/tmp/dev338-wt` 结案同批清理由 PM 合入后执行。

---

## Evidence Matrix

> 回边补充（PM-1424 close 闸门硬校验）：既有 303/311/312/313/316/336 交付件同款表，本次补齐。
> **全部数值 `stat` / `md5sum` 实取于 2026-12-16 17:10 ±5min，无任何估算值。**

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `git apply --check 虚拟团队/流转/patch-DS-DEV-338-test_delivery_watch日期炸弹修复-开发.patch`（HEAD 归档解包树） | rc=0；单文件 `orchestrator/v1/tests/test_delivery_watch.py` 44+/18−，`delivery_watch.py` diff 零命中 | `虚拟团队/流转/patch-DS-DEV-338-test_delivery_watch日期炸弹修复-开发.patch` | 2026-12-16 15:03:27.604 +0800 | 9993 B | `88d4b3da084b2dc2a3091ebfd46b5229` |
| E2 | PM 主仓合入态全量回归：`python3 -m unittest discover -s tests`（v1 目录，338+337 均已合入） | `Ran 247 tests … OK`；另 `python3 -m unittest test_done_guard` → `Ran 12 tests … OK` | `orchestrator/v1/tests/test_delivery_watch.py` | 2026-12-16 17:09 +0800 | 44+/18− 合入后 | 与 E1 patch 同源 |
| E3 | R11 独立复核（QA-314）结案依据：回执 `DONE_DS-DEV-338_20261216090502.md` | QA 判 **PASS**：基线 12 红→修复 17/17 绿；2030 未来时钟探针 OK；全量 224 OK；断言 42→42 零弱化 | `orchestrator/v1/state/receipts/DONE_DS-DEV-338_20261216090502.md` | 2026-12-16 17:04:25.534 +0800 | 1327 B | `55c971bfcc836767dc4883e1120bc9e7` |
| E4 | 日期炸弹闭环探针：`grep -n 'dw.scan(' tests/test_delivery_watch.py` | 19/19 调用点全含 `now=`（16 处注入 + W7 3 处显式）；测试文件内无裸 `datetime.now()` 参与判龄；`_FrozenDateTime` 冻结时钟生效 | `orchestrator/v1/tests/test_delivery_watch.py` | 2026-12-16 15:03:27.604 +0800 | 44+/18− 合入后 | 与 E1 patch 同源 |
| E5 | dev 补交付轮 DONE 回执（含三必答字面量） | 回执 `role: dev / status: delivered / r11: applicable`；正文含 `数据口径声明`/`指标来源声明`/`未成交`（4 命中） | `orchestrator/v1/state/receipts/DONE_DS-DEV-338_20261216083002.md` | 2026-12-16 16:25:33.550 +0800 | 1879 B | `72c23d10414c0d4480d297ffda2c1da0` |

*开发（本会话） · 2026-12-16 · DS-DEV-338 交付；请转 DS-QA-314 独立复核。*
