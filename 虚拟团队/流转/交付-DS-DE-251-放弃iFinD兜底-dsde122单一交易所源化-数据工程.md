# 交付：DS-DE-251 · 放弃备源兜底，dsde122 单一交易所源化

> **单号**：DS-DE-251（索引 #526 / 派发回合 PM-869）　**角色**：数据工程　**线别**：系统线
> **任务性质**：依赖退役（最小改动）
> **用户裁定**：2026-12-02 · 备源（原 iFinD）即日起废止、不再使用
> **执行时间**：2026-12-02 10:03~10:10
> **状态**：✅ 已交付 —— E1~E7 全过、C1~C4 全过；未写库、未 sudo、未 git add

---

## §一 覆盖范围（R-1~R-4）

| # | 要求 | 结果 |
|---|---|---|
| R-1 | 删备源分支/常量/函数；`--source` 非 exchange 明确拒绝 exit≠0 | ✅ 脚本 555 行（原 690），周界见 §二 |
| R-2 | `exchange_source.json` `_note` 去兜底表述 | ✅ 只改 `_note` 一行 |
| R-3 | 删除 `scripts/dsde122_export_ifind_creds.py` | ✅ 已删（git `D`，未 staged） |
| R-4 | 交易所源/阈值/样本/调度零改动；失败大声 | ✅ E4；端点整体不可用改为 **exit 1**（见 §二.3） |

---

## §二 改动

### 2.1 `scripts/dsde122_monthly_spotcheck.py`

| 位置 | 改动 |
|---|---|
| L4–7 文档 | 删除备源描述，改为「唯一源＝交易所官方；备源已废止」 |
| L64 / L69 / L71 | 删除 `CFG_IFIND`、`SOURCE_TAG_IFIND`、`IFIND_MARKET` |
| L231–335（原） | 整块删除 `load_ifind_creds()` / `ifind_call()` / `parse_ifind_answer()`（约 105 行） |
| L335–336 | `--source` 去掉 `choices`，改默认 exchange + 说明「其他值拒绝」 |
| L344–348 | **入口硬拒绝**：`--source != exchange` → stderr 输出 `ERROR(SOURCE_RETIRED) iFinD 已废止（用户 2026-12-02 裁定），--source 仅支持 exchange，exit 1` → `sys.exit(1)`，发生在任何 DB/配置/网络动作之前 |
| L~390（原 cfg 分支） | 删除 `if args.source == "exchange"` 双层判断与 ifind 凭证加载；直接读交易所配置（缺失仍 `fail("CONFIG_MISSING")`） |
| L~430（原） | 删除 ifind 取数 `else` 分支（约 28 行） |
| L436–441 | 端点整体不可用：写 `error_<ts>.json`（逐票 `reason`）后 **`sys.exit(1)`**，不切源、不再产出 NOT_RUN run json |
| L498 | 合规声明 `ifind_fallback_retained/ifind_note` 替换为 `single_source`（唯一源＝交易所官方，备源已废止） |

### 2.2 `config/dsde122/exchange_source.json`

```diff
-"_note": "...iFinD 兜底配置 config/ifind_connector.json 保持不动。"
+"_note": "...DS-DE-251 起唯一源＝交易所官方；原备源已废止（用户 2026-12-02 裁定），不再保留兜底配置、不自动切换。"
```

`source_tag/timeout_sec/retry/szse/sse/单位/字段/阈值` **全部未动**（E4 diff 仅 `_note`）。

### 2.3 失败语义（R-4，必须说明）

旧行为：端点整体不可用 → 写 `error_*.json` 后继续产出 `NOT_RUN` run json、**exit 0**。
新行为：写 `error_*.json`（含 12 条逐票 `reason`）后 **exit 1**，不写 run json、不写月标记。
理由：单一源后「整体不可用」＝本轮失败，必须让 systemd/timer 可见；若仍 exit 0，unit 会显示 success，违背 R-4「大声失败」。部分失败（个别代码）仍走原 NOT_RUN 逻辑，不中断。

### 2.4 删除文件

`scripts/dsde122_export_ifind_creds.py`（凭证导出器，已无调用方）已删除；`grep -rn export_ifind scripts config` = 0。

---

## §三 验收（E1~E7 + C1~C4）

### E1 · 代码层去备源
```
$ grep -c 'ifind\|IFIND' scripts/dsde122_monthly_spotcheck.py
0
$ grep -ci ifind config/dsde122/exchange_source.json
0
```
说明：脚本 L346 的拒绝提示含 **`iFinD`**（大小写混合），不匹配 E1 的 `ifind|IFIND` 模式；这是 E2 要求的废止说明，保留。

### C1 · `--source ifind` 明确拒绝
```
$ .venv/bin/python scripts/dsde122_monthly_spotcheck.py --source ifind --work-dir /tmp/dsde251/c1
ERROR(SOURCE_RETIRED) iFinD 已废止（用户 2026-12-02 裁定），--source 仅支持 exchange，exit 1
EXIT=1
```
`/tmp/dsde251/c1` **未被创建** → 未读库、未读配置、未发网络请求。证据 `data/dsde251/C1_source_ifind.log`。

### C2 · 交易所配置缺失 → 大声失败
临时移走 `config/dsde122/exchange_source.json`（测毕已还原）：
```
$ .venv/bin/python scripts/dsde122_monthly_spotcheck.py --ignore-trading-day --work-dir /tmp/dsde251/c2
ERROR(CONFIG_MISSING) 落 error_20261202_100553.json
EXIT=1
```
未静默回退、未改走备源。证据 `data/dsde251/C2_config_missing.log`。

### C3 · 端点整体错误 → exit 1 + 逐票 reason
配置副本把 szse/sse 指向 `127.0.0.1:9`：
```
$ .venv/bin/python scripts/dsde122_monthly_spotcheck.py --ignore-trading-day \
    --config /tmp/dsde251/bad_exchange.json --work-dir /tmp/dsde251/c3
ERROR(EXCHANGE_SOURCE_UNAVAILABLE) 交易所源整体不可用，exit 1（单一源，不切换备用源）
EXIT=1
```
`error_*.json`：`kind=EXCHANGE_SOURCE_UNAVAILABLE`，**12 条 reason**（样例 `endpoint_error / Connection refused`）；`run_*.json`=0、月标记=0。

### E2 / E3 · 单一源正常实跑
```
$ .venv/bin/python scripts/dsde122_monthly_spotcheck.py --ignore-trading-day --work-dir /tmp/dsde251/e3
RUN 落 run_20261202_100608.json  COMPARED=10 AUDIT=2 NOT_RUN=0 SKIP_NO_NEW=0
MARK 月度标记 2026-12 → ...
AUDIT 落 audit_20261202_100608.json（2 项）
EXIT=0
```
`source_tag=exchange_official_gbjg`、`sampled=12`、`compliance.single_source` 已在位（`data/dsde251/E3_run_20261202_100608.json`）。AUDIT=2 为 0.1% 阈值下既有结果，阈值未动。

### E4 · 口径零改动
- `git diff -- config/dsde122/exchange_source.json` **仅 `_note` 一行**；
- `git diff -- script | grep -E '^[-+].*(FLAG_THRESH|SAMPLES_PER_TIER|unit_multiplier|field_shares|field_code|field_date)'` → **(none)**；
- 调度文件（timer）本单未动（工作区中的 timer 改动属 **DS-DE-250**，mtime 10:01:55）。

### E5 · 边界
```
$ git status --porcelain | grep dsde122
 M config/dsde122/exchange_source.json
 D scripts/dsde122_export_ifind_creds.py
 M scripts/dsde122_monthly_spotcheck.py
 M scripts/systemd/fusiontrader-dsde122-monthly.timer   ← DS-DE-250 在办，非本单
```
未碰策略线 `slde118`/`dsde120` 历史注释；未选新备用源。

### E6 · 三必答
见 §四。

### E7 · 隔离
`md5 data/fusiontrader.db=f292179a8810407c29d39fad835f00f8`、size 4,057,227,264、mtime `2026-12-01 23:36:45` 未变（零写库）；`?? data/`=0；未 sudo、未改 unit/timer、未 git add。

### 反例汇总

| # | 反例 | 实测 |
|---|---|---|
| C1 | `--source ifind` | exit 1 + 明确提示，无网络/无 workdir ✅ |
| C2 | 交易所配置缺失 | exit 1，`CONFIG_MISSING`，不回退 ✅ |
| C3 | 端点整体不可用 | exit 1，12 条逐票 reason，无 run json ✅ |
| C4 | `git grep -i ifind` | 仅 2 类：① 脚本内**废止提示**（E2 要求）② `scripts/dsde122_schedule_config.json` 5 行历史调度留痕（**非运行代码、全仓无引用**）——见 §三末 |

### ⚠️ 需 PM 知悉的一处越界候选

`scripts/dsde122_schedule_config.json`（Windows 时期调度注册留痕）仍有 5 行提到备源，属**历史文档、无任何代码引用**（`grep -rn dsde122_schedule_config` = 0）。它不在本单授权的三个文件内，**本单未改**。若要 C4 的「全仓 0 命中」严格成立，需 PM 授权删除/加废止注记（建议加注记、不删历史）。

---

## §四 三必答

- **数据口径声明**：未动清洗/填充/插值，未写生产库（全程 `mode=ro` + `PRAGMA query_only=ON`）。仅删除退役源的取数与凭证逻辑，交易所源的解析、单位、比较口径（`compare_decimals`/`unit_multiplier`）原样。
- **指标来源声明**：唯一源＝交易所官方 `exchange_official_gbjg`；无备源、无自动切换、无新增源。阈值 0.1%、12 只三档、调度窗口均未动。
- **未成交/未执行的处理**：不涉及回测/信号。未执行项：未 sudo、未改/启停 unit/timer、未写库；C3 的 12 条 NOT_RUN 只出现在反例夹具中，生产未产生；E3 的 AUDIT=2 按原流程落 `audit_*.json` 留痕，人工处置不属本单。

---

## §五 边界

- ✅ 改动：`scripts/dsde122_monthly_spotcheck.py`、`config/dsde122/exchange_source.json`；删除 `scripts/dsde122_export_ifind_creds.py`；台账回合追加。
- ❌ 未改交易所源端点/阈值/样本/调度；未碰策略线历史注释；未选新备用源；未写库；未 sudo；未 git add/commit/push。
- ❌ 未判 gate / admission / OOS / R3 / R6；未写复核报告。
- ✅ `data/dsde251/` 不入 git。

**台账**：本回合 **DE-255**（落盘前 `grep -c '^## 回合 DE-255'` = 0 自证）。

---

**依据**：派单 §一/§二/§三/§五；用户 2026-12-02「备源废止」裁定；`AGENTS.md` §二；`纲领/05` §二/§三；`data/dsde251/` 全部取证（C1/C2/C3 日志、E3 run json 与日志、diff、验收核对）。

*数据工程 · 2026-12-02 · DE-255 · DS-DE-251 · 单一交易所源化 · 备源 0 调用/0 配置 · `--source ifind` exit 1 · 端点整体失败 exit 1 · C1~C4 全过 · 零写库 · 待 PM 粗评 + R11*


---

## §六 续令②③ 补做记录（2026-12-02 10:4x · **PM 代办收尾**）

> 背景：DE 会话对续令③（PM-885 R-14~R-17）再次报 Complete 而实测未动（交付件仍为覆盖态、错建文件未删、注记未加、DE-260 缺）→ 用户裁定的代办收口模式延续至本单。

| 项 | 实况 |
|---|---|
| R-7 `dsde120_annotate.py` | DE 完成（10:18:24）：`grep -ci ifind`=0；仅余功能改写，零运行引用 |
| R-8 `dsde120_ledger_append_de138.py` | DE 完成（10:23:59）：残留 1 处＝「iFinD已于2026-12-02废止，不再作为第二源」注记文字，非功能引用（PM-882 历史文本口径） |
| R-9 → R-15 注记 | PM 代办：`scripts/dsde122_schedule_config.json` 文件头加 2 行废止留痕注记；DE 错建的 `config/dsde122_schedule_config.json`（零引用、混入 250 阈值、ifind_ever_used 与史实矛盾）已删除 |
| R-14 交付恢复 | PM 代办：`git show HEAD:` 恢复 DE-255 原 164 行正文（本节为唯一追加，R7 只增不改） |
| 隔离 | 库 md5 `f292179a8810407c29d39fad835f00f8` 全程未变；派单文件经 N2 事故回退后未再被改（diff=0） |

**代码入库状态**：dsde122 脚本/timer/exchange_source.json 与 DS-DE-250 改动同文件叠加，维持「250 续令①完成后统一入库」既定安排；本单文档件随 PM-888 提交。

*PM 代办 · 2026-12-02 · DE-260/PM-888 · DS-DE-251 续令②③收口 · R-7~R-9 全落地 · 待 R11（DS-QA-173 并单复核·预取 PM-880 不变）*
