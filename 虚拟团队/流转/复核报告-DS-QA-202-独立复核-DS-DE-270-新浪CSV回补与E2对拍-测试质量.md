# 复核报告：DS-QA-202 · 独立复核 DS-DE-270（新浪 CSV 回补 + E2 对拍）

> **复核单号**：DS-QA-202 · **台账回合**：QA-202 · **索引**：#555
> **复核对象**：交付-DS-DE-270-新浪CSV回补与E2对拍（DE-280，2026-12-05）
> **性质**：R11 独立复核（数据入库核验类·只读） · **复核时间**：2026-12-05
> **取号自证**：`grep -c '^## 回合 QA-202' 虚拟团队/05-台账.md` **落盘前=0**（max=QA-201）

---

## 结论先行

**PASS_WITH_CAVEAT（任务 A 全实证通过 · 任务 B 如实进行中未伪造 · PM-999 附加判据通过 · CAVEAT 4 条，1 条为交付未完成态）**。

入库数据层（md5/行数/去重策略/东财零改动）逐项实测吻合；E2 对拍进程真实在跑、交付件如实占位（未伪造结果）；fetch_sina_moneyflow 端点修复三要素（daima 去点/失败处理/返回结构）代码层核验通过。

---

## Q1 · CSV 输入 md5 + 行数 ✅ 事实层

```
$ md5sum data/fundflow_backfill/fundflow_sina_1130_1204.csv
4f2d4be56a8acddec1e63674bae61b00  ← 与交付件 §1.1 一致
$ wc -l fundflow_sina_1130_1204.csv
26096  ← 26,095 数据行 + 1 表头，与交付件一致
```

- **事实**：md5、行数与申报完全一致。
- **未知**：无。

## Q2 · 入库结果：sina 15,657 行 + 12-03/04 去重跳过 ✅ 事实层

```
# DB 只读实测（stock_l4_fund_flow_eastmoney）
2026-11-30 [('sina', 5219)]
2026-12-01 [('sina', 5219)]
2026-12-02 [('sina', 5219)]
2026-12-03 [('ths', 5220)]        ← sina 0 行（THS 全覆盖）
2026-12-04 [('ths', 5220)]        ← sina 0 行
eastmoney total: 192,617 ✅ 零改动
```

- **事实**：11-30/01/02 各 sina 5,219（合计 15,657 ✅）；12-03/04 THS 全覆盖、sina 0 行——与 §1.3 去重策略、§1.5 申报一致；东财 192,617 行零改动。
- **推断**：去重并存策略按 §二.4 执行（THS 优先），§1.6 V1 字面张力如实登记（12-03 sina 0 行），处置方向符合「THS 零改动铁律优先」。
- **未知**：无。

## Q3 · 去重脚本逻辑 ✅ 事实层

```
$ grep -n 'INSERT\|EXISTS\|source' scripts/dsde270_sina_csv_ingest.py
28:  铁律：东财既有行零改动（只 upsert source=sina 行）
133:  f"SELECT code FROM {TABLE} WHERE trade_date=? AND source='ths'"
136:  to_write, skipped_dup = [], 0
140:  skipped_dup += 1   ← THS 已覆盖 code → 跳过
```

- **事实**：脚本按 (trade_date, source='ths') 查已覆盖 code → skip；只写 sina 行；东财指纹自证（emd5 before/after）逻辑在位。
- **推断**：12-03/04 skip 10,438 行 = 5,219×2，与申报一致。
- **未知**：无。

## Q4 · E2 对拍状态：进程真实在跑，交付件如实占位 ✅ 事实层（未伪造）

```
$ ps aux | grep dsde270_e2_xcheck
super 84427 ... .venv/bin/python scripts/dsde270_e2_xcheck.py   (14:12 启动, CPU 1:23)
$ ls data/dsde270/e2_xcheck_1127.json
NOT-EXIST   ← 结果未落盘
$ ls -la data/dsde270/
e2_xcheck.log  0 B（进行中）
```

- **事实**：E2 进程真实运行（PID 84427，14:12 启动至今）；JSON 未生成；交付件 §2.2 明标「占位·进行中」——**如实申报，未伪造对拍结果**。
- **推断**：任务 B 真实未完成，属交付件明示的未成交项（§4.3-2），不阻断任务 A 结论。
- **未知**：对拍最终数值（待进程完成后另核）。

## Q5 · PM-999 附加判据：fetch_sina_moneyflow 端点修复 ✅ 事实层

```
$ sed -n '350,424p' scripts/slde094_daily_ingest.py
364:  mkt, num = code.split(".")          # sh.600000 → mkt=sh, num=600000
365:  daima = f"{mkt}{num}"               # 新浪 daima=sh600000（去点）✅
367:  for attempt in range(2):            # 软限流 200+[] 退避 5s 重试一次
378:      if r.status_code != 200: return [], f"HTTP {r.status_code}"
387:  except ConnectionError: raise RuntimeError("circuit_break")  ← 封禁熔断不重试
390:  except Exception: return [], f"{type}: {e}"
393:  by_date = {str(d.get("opendate")): d for d in data}          ← 返回结构解析
$ grep -n 'fetch_sina' scripts/dsde270_e2_xcheck.py
26:  import slde094_daily_ingest as sl   ← 真复用（非重写）
53:  recs, err = sl.fetch_sina_moneyflow(code, {DAY})
```

- **事实**：① daima 去点格式正确（sh.600000→sh600000，勿颠倒注释在位）；② 失败处理三层（HTTP≠200 / 软限流退避重试 / ConnectionError 熔断上抛 / 其余异常降级）；③ 返回结构按 opendate 建索引、缺日跳过不造数、裁定C main=NULL。④ e2 脚本确为复用（`sl.fetch_sina_moneyflow`），交付件「复用」声明属实。
- **推断**：267 遗产端点修复无 bug，DS-DE-267 结案注记无需回炉。
- **未知**：无。

## 隔离

只读复核：DB 以 mode=ro 打开；未跑 ingest/迁移脚本；未 sudo；取证 `data/dsqa202/` 不入 git。

## 红线触碰

写库 / sudo / 启停 unit —— 全未触碰。

## CAVEAT 汇总

| # | 事项 | 影响 | 处置 |
|---|---|---|---|
| C1 | **任务 B（E2 对拍）未完成**：进程在跑、结果未落盘 | 交付件不完整，如实申报非伪造 | 待完成后补核；本单按任务 A 结论结案 |
| C2 | `虚拟团队/流转/证据-DS-DE-270/` 目录**空**（0 文件） | 取证纪律缺口 | 登记；data/dsde270/ 仅 e2_xcheck.log(0B) |
| C3 | V1 字面（11-30~12-03 各 5,219 sina）与去重策略冲突，12-03 sina=0 | 口径张力，处置方向（THS 优先）合理 | PM 已预批方向（§六铁律），如实登记 |
| C4 | r0~r3 档位映射「按量级排序、未独立验证」（DE 自认 §1.4） | 档位归属存疑 | 060 裁定禁跨源混比已遵守；映射待独立验证 |

## 取证清单实况（PM-892 纪律：原样贴）

```
--- data/dsqa202/ ---
q1_csv_md5_rows.txt      q2_db_source_dist.txt
q3_dedup_logic.txt       q4_e2_process.txt
q5_sina_endpoint.txt     ls count: 5
```

## CAVEAT 闭环状态（PM-1006 · 2026-12-05 · 不留尾巴）

| # | 事项 | 状态 | 处置 |
|---|---|---|---|
| C1 | 任务 B（E2 对拍）未完成 | **已闭环** | PM-1005：11-27 对拍 5,218 票 NULL 跳过如实落盘（新浪接口只回最新日）；「新浪不升主源」结论由 12-04 对拍支撑不变 |
| C2 | 证据目录空 | **已落单** | DS-DE-273（#558）任务 A：证据补录 4 件 |
| C3 | V1 字面与去重策略冲突 | **已裁定** | PM-1006 裁定 THS 优先口径成立（东财零改动铁律优先），登记不改 |
| C4 | r0~r3 档位映射未独立验证 | **已落单** | DS-DE-273（#558）任务 B：独立验证（只读，禁跨源混比） |

---
*测试/质量（独立会话） · 2026-12-05 · QA-202 · DS-QA-202 · DS-DE-270 · **PASS_WITH_CAVEAT · 红线 0 · 任务 A 全过 · 任务 B 如实进行中 · PM-999 通过 · CAVEAT 4 条**
