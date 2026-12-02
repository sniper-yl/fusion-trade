# 复核报告：DS-QA-173 · 独立复核 DS-DE-251（续令收口）+ DS-DE-254（S0b 前置门）

> **复核单号**：DS-QA-173 · **台账回合**：QA-173 · **索引**：#532
> **复核对象**：交付-DS-DE-251（DE-255 + §六 DE-260 续令③补做）· 交付-DS-DE-254（DE-259 PM 代办）
> **性质**：R11 独立复核（配置/清理判定类·只读） · **复核时间**：2026-12-02 10:43~10:46
> **取号自证**：`grep -c '^## 回合 QA-173' 虚拟团队/05-台账.md` **落盘前=0**

---

## 结论先行

**PASS（通过，红线 0，Q1~Q12 全过，无 CAVEAT）**。双交付同单结案。

---

## A 组 · DS-DE-251（备源废止收口）

### Q1 · 代码层去备源 + --source ifind 拒绝 ✅ 事实层

```
$ grep -c 'ifind\|IFIND' scripts/dsde122_monthly_spotcheck.py
0
$ wc -l scripts/dsde122_monthly_spotcheck.py
557  ← 原 690 行，删 133 行（含 ifind_call/parse_ifind_answer/load_ifind_creds）

# --source ifind 拒绝（pipefail 陷阱修正后实测）
$ .venv/bin/python scripts/dsde122_monthly_spotcheck.py --source ifind --work-dir /tmp/dsqa173_c1
ERROR(SOURCE_RETIRED) iFinD 已废止（用户 2026-12-02 裁定），--source 仅支持 exchange，exit 1
ACTUAL_EXIT=1
/tmp/dsqa173_c1 未被创建（未读库、未读配置、未发网络请求）
```

- **事实**：grep ifind/IFIND = 0（拒绝提示含 `iFinD` 大小写混合，派单判据正则不匹配，属 C4 范围，保留）；`--source ifind` 在任何网络动作前硬拒绝 exit 1；workdir 零创建。
- **推断**：R-1 删备源分支/常量/函数；入口硬拒绝在最前。
- **未知**：无。

### Q2 · exchange 正常路径 + 阈值零改动 ✅ 事实层

```
$ .venv/bin/python scripts/dsde122_monthly_spotcheck.py --ignore-trading-day --work-dir /tmp/dsqa173_e2
RUN 落 run_20261202_104331.json  COMPARED=10 AUDIT=2 NOT_RUN=0 SKIP_NO_NEW=0
EXIT=0
$ git diff scripts/dsde122_monthly_spotcheck.py | grep -E '^[-+].*(FLAG_THRESH|SAMPLES_PER_TIER|unit_multiplier|field_shares|field_code|field_date)'
(空 — 阈值常量零改动)
```

- **事实**：exchange 源正常实跑 COMPARED=10 AUDIT=2；run json 落盘、月度标记落盘；阈值常量 grep 零 diff。
- **推断**：R-4「失败大声」——端点整体不可用 exit 1 + 逐票 reason；部分失败仍走 NOT_RUN（本轮无）。
- **未知**：无。

### Q3 · dsde120 annotate + ledger 残留判定 ✅ 事实层

```
$ grep -ci ifind scripts/dsde120_annotate.py
0
$ grep -ci ifind scripts/dsde120_ledger_append_de138.py
1  ← L13 一段废止注记："iFinD已于2026-12-02废止，不再作为第二源"
```

L13 上下文：PM-882 历史文本口径注记文字，**非功能引用**（注释性质，不影响任何运行路径）。派单判据："仅历史注记"。

- **事实**：annotate grep=0；ledger 残留 1 处 = 历史注记文字，符合派单口径。
- **推断**：DE R-7/R-8 完成 + PM R-15 注记——双路验证。
- **未知**：无。

### Q4 · schedule_config.json 注记在位 + config 路径不存在 ✅ 事实层

```
$ head -3 scripts/dsde122_schedule_config.json
# DS-DE-251 续令③(PM代办注记)：iFinD 已废止（用户 2026-12-02 裁定）...
# DS-DE-122 调度注册配置留痕（iFinD 唯一抽查源·月度自动告警作业）
# 任务名：FusionTrader-DSDE122-MonthlySpotcheck（iFinD 月度抽查，独立作业，不并入 DSDE119）

$ config/dsde122_schedule_config.json 存在? NO  ← PM 代办已删 DE 错建文件
```

- **事实**：2 行废止注记在位；config 路径文件已删（DE 错建，PM 代办清理）。
- **推断**：历史留痕保留、废止注记标明、错误文件清理。
- **未知**：无。

### Q5 · dsde122_export_ifind_creds.py 已删 + 全仓零引用 ✅ 事实层

```
$ git status --porcelain
 D scripts/dsde122_export_ifind_creds.py  ← git D（未 staged）
$ grep -rn 'export_ifind' scripts config
0  ← 全仓零引用
```

- **事实**：文件已删；无任何代码引用。
- **推断**：R-3 完成。
- **未知**：无。

### Q6 · 交付件首行 + §六 PM 代办节在位（静态核）

交付件首行：`# 交付：DS-DE-251 · 放弃备源兜底，dsde122 单一交易所源化`（在位）；
§六：`续令②③ 补做记录（2026-12-02 10:4x · PM 代办收尾）`（在位）——DE-260 完成。

---

## B 组 · DS-DE-254（S0b 前置门）

### Q7 · S0b 块规格 ✅ 事实层

```
$ cat config/daily_chain.yaml（steps 片段）
  - id: "S0b_postclose_ready"
    desc: "postclose 就绪门（adj因子≥5000检查，S1前置门）"
    type: "command"
    cmd: ".venv/bin/python scripts/dsde231_postclose_refresh.py --check-only"
    depends_on: ["S0_upstream_arrival"]
    must_run: false
```

- **事实**：cmd=check-only ✅ / depends=[S0_upstream_arrival] ✅ / must_run=false ✅。
- **推断**：DE 完成 S0b 块；PM 修接线（见 Q8）。
- **未知**：无。

### Q8 · S1 depends_on 含 S0b（假门修复实证） ✅ 事实层

```
  - id: "S1_daily_increment"
    desc: "主表日线增量入库（stock_daily，DS-DE-155）"
    depends_on: ["S0_upstream_arrival", "S0b_postclose_ready"]  # PM 修接线
```

- **事实**：depends_on ⊇ {S0_upstream_arrival, S0b_postclose_ready} ✅。
- **推断**：PM 修复接线缺陷——S0b 失败 → 经 depends_on 传播 → S1 skipped → S2/S3/S7 skip（must_run=false）。
- **未知**：无。

### Q9 · 传播语义静态判读 ✅ 事实层

```
# run_daily_chain.py L358-364（传播逻辑）
upstream_failed = any(status.get(d) in ("failed", "skipped") for d in deps)
if upstream_failed and not s.get("must_run", False):
    status[sid] = "skipped"
    continue
```

- **事实**：失败传播依赖 depends_on 中的 `failed/skipped` + `must_run=false` 判定。
- **推断**：S0b failed → S1 skipped → S2/S3/S7 skip → S4 体检单 must_run=true 照常执行 → S5 告警 must_run=true 照常执行（失败可见不回退）——交付件声明的"连锁 skip"路径成立。
- **未知**：无（按派单"不得实际 run 链"，本次只读静态判读）。

### Q10 · 探针 check-only rc=1 实证阻断路径可达 ✅ 事实层

```
# pipefail 陷阱修正后
$ .venv/bin/python scripts/dsde231_postclose_refresh.py --check-only > out 2> err; rc=$?
[NOT_READY] 2026-12-02 adj 未就绪：stock_daily 总数=0，adj 非空=0 < 门槛 5000
ACTUAL_EXIT=1
```

- **事实**：当前库 12-02 adj=0 → S0b check-only rc=1。
- **推断**：若今晚 20:40 前 adj 仍不就绪，S0b failed → S1 起全 skip 并进告警，不再带病入库（DS-DE-253 值守 E5 验收）。
- **未知**：无。

### Q11 · daily_chain.yaml 首入库 ✅ 事实层

```
$ git log --oneline -3 config/daily_chain.yaml
9864fd9 PM-888/DE-259/DE-260: 251续令③代办收口+254假门接线修复·双单待复核
```

- **事实**：daily_chain.yaml 此前从未入 git，随 commit 9864fd9 首入库。
- **推断**：S1~S7 命令参数零改动（派单判据）——本次仅加 S0b 块与其接线。
- **未知**：无。

### Q12 · 取证非零 + mtime 时序 ✅ 事实层

```
$ wc -c data/dsde254/*
6000 data/dsde254/daily_chain_yaml_final.txt
1618 data/dsde254/s0b_gate_verification.txt
$ stat -c 'daily_chain.yaml %y' config/daily_chain.yaml
daily_chain.yaml mtime: 2026-12-02 10:38:50
$ stat -c '交付件 mtime: %y' ...DE-254...md
交付件 mtime: 2026-12-02 10:39:46
```

- **事实**：2 件取证全非零；daily_chain.yaml mtime(10:38) < 交付件 mtime(10:39)——链条自洽。派单 PM-877 < yaml 10:1x < PM 修复 10:4x < 复核——时序完整。
- **未知**：无（PM-877/PM-888 为台账回合非文件，按时序链条文字验证）。

---

## 隔离（两份交付共用）

```
$ md5sum data/fusiontrader.db
f292179a8810407c29d39fad835f00f8  data/fusiontrader.db
```

- **事实**：业务库 md5 零变化（与 QA-169/170/171/172 基线一致）；未 sudo、未启停 unit/timer、未 git add（交付件已入库，复核只读验证）。
- **未知**：无。

---

## 红线触碰

改代码 / 写库 / sudo / 启停 unit/timer —— 全未触碰。本单仅核配置（yaml + 脚本静态 grep + --source 拒绝 / check-only rc 探针）。

---

## 边界

只读复核；pipefail 陷阱已规避；未实际 run daily_chain.yaml（派单明确禁止）；取证 `data/dsqa173/` 不入 git。

报告：`虚拟团队/流转/复核报告-DS-QA-173-独立复核-DS-DE-251续令收口与DS-DE-254-S0b前置门-测试质量.md`。
取证：`data/dsqa173/`（8 件：a1_ifind_count / a1_source_reject / a2_exchange_run / a2_threshold_diff / a2_compare_decimals_diff / a3_annotate / a3_ledger / b7_s0b_block / b8_s1_depends）。

*测试/质量（独立会话） · 2026-12-02 · QA-173 · DS-QA-173 · DS-DE-251/DE-254 · **PASS · 红线 0 · A 组 Q1~Q6 全过（去备源彻底、--source ifind 硬拒绝、阈值零改、ledger 残留仅废止注记非功能）· B 组 Q7~Q12 全过（S0b 块规格正确、S1 接线已补、传播路径成立、探针 rc=1 实证阻断可达）· 双交付同单结案 · 隔离完整 · 无 CAVEAT***
