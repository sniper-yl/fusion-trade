# 交付 · SL-AR-025 · 行使前可复跑证据补件（sl-ar006 scorecard / 脚本 / manifest 落位）

- **产出会话**：架构（真独立会话，未起子代理，非 PM/守门人/开发/数据工程/测试自兼）
- **单号**：SL-AR-025（SR 段归属核对：`*AR-*` → 架构，✅ 本角色）
- **台账回合**：**AR-069**（⚠️ 取号更正见 §零 D-3）
- **执行时间**：2026-11-28 12:4x～12:5x（重建运行 25.9s，交付落盘 12:5x）
- **性质**：**补件**——只恢复行使前可复跑物证，**不重开 OOS 判定、不判 gate/admission、不消耗 R3**
- **关联母单**：#409 `SL-AR-006-OOS-FULL-R`（已执行·拦截待正式行使，非闭环）
- **依据**：`派单-SL-AR-025-行使前可复跑证据补件-架构.md` §一/§二/§三/§四；`交付-SL-AR-006-OOS-FULL-R` §二/§三/§五；台账 SL-245 §四（缺口登记）；`纲领/04-红线与约束.md` R1/R3/R7；`纲领/05-公共条款.md` §三/§四

---

## §零 结论（首屏）

1. **三件实物全部在位**于 `data/sl-ar006/`：`oos_scorecard_full_r.json`、`run_sl_ar006_oos_full_r.py`、`manifest.json`，sha256 与清单一致（§二）。
2. **原产物不可得**（`find /` 全仓 0 命中、git 历史 0 命中、`data/` 不入 git），故按派单 §一.1 允许路径**重跑重建**：标 `run_nature=TRIAL`，**11 项锚点与 AR-067 逐位 MATCH**（§三）。
3. **未熟期零计算**：h5 P3（目标 11-27，adj 全空）skipped；h20 三期全 skipped（P1 目标 11-27 adj 全空、P2/P3 目标 12-11/12-18 越数据前沿）→ **R3 判定权未消耗，本次无任何判定结论**（§三.3）。
4. **零写库**：`data/fusiontrader.db` size=4,045,877,248 / mtime=2026-11-28T00:17:23，运行前后逐字一致（manifest `readonly_selfcheck.unchanged=true`）。
5. **四项反例门槛 R1–R4 均实测拒绝**（命令+输出见 §五）。

**差异登记（不静默）**

| # | 差异 | 处置 |
|---|---|---|
| **D-1** | AR-067 §2.4 文字称剔除清单「含 sh.600185/600567/688798 真停牌退市类」；本次实测剔除 7 票为 **adj 窗口内为 NULL** 的 `sh.600094/600513/600596/600758/601975/sz.002181/sz.301321`。三者实为**在池**（P1 完整入池；P2 因停牌无 reb 行、P3 因 fwd 不足被逐期剔除） | 以**数值为准**：P1 n=2693/IC 与锚点一致（若再多剔 3 票，n 必为 2690，IC 亦不可能逐位吻合）→ 判定 AR-067 §2.4 **清单文字与其自身数值自相矛盾**，本次按实测登记，不回改原文 |
| **D-2** | 派单 §二.4 要求 `mode=ro&immutable=1`；本次改用 `mode=ro&query_only=1` | 库存在活动 WAL（`fusiontrader.db-wal` 30,961,832 B，mtime **09:25** 晚于主库 **00:17**），immutable 会绕过 WAL 读到陈旧页 → 反违反 R1。query_only=1 同样零写，且读到已提交 WAL。已在 manifest `readonly_selfcheck.uri` 留痕 |
| **D-3** | 派单 §五/提示词称「AR 段前最大 AR-067 → AR-068」 | **AR-068 已被占用**：台账 L71703 `## AR-068 · DS-AR-064 滚动重算落地数据模型缺口裁定（架构，2026-11-25）`。按「只增不复用」取 **AR-069**（落盘前 `grep -c 'AR-069'`=0 自证）。派单方需回写本单台账号为 AR-069 |
| **D-4** | 原 scorecard/脚本丢失 | 按 §一.1 允许路径重建；`reconstructed=true` + `reconstruction_note` 写入 scorecard 与 manifest，AR-067 台账数字作为比对锚点保留 |

---

## §一 执行范围与"原件不可得"证据

| 核查 | 命令 | 结果 |
|---|---|---|
| 目录 | `ls -d data/sl-ar006 data/slde241` | 均为「没有那个文件或目录」 |
| scorecard | `find . -name "*scorecard*"` / `find / -maxdepth 6 -name "oos_scorecard_full_r.json"` | 0 命中 |
| 脚本 | `find . -name "run_sl_ar006*"` | 0 命中 |
| git 追索 | `git log --all -- 'data/sl-ar006*'` / `git ls-files \| grep -i scorecard` | 空（`data/` 永不入 git） |

**结论**：原件随工作区迁移丢失，只能按 §一.1 重建；已如实标注，未把重建件冒充原件。

---

## §二 三件实物（`data/sl-ar006/`，不入 git）

| # | 实物 | 大小 | sha256 | 生成时间 | 说明 |
|---|---|---|---|---|---|
| 1 | `oos_scorecard_full_r.json` | 11,587 B | `869f402af02801f199441c41e863e1733c8dc3a9f177ac79b25cb1ff46c537e1` | 2026-11-28T12:53:47 | `run_nature=TRIAL`，含 maturity/pool/h5/h20/comparison |
| 2 | `run_sl_ar006_oos_full_r.py` | 27,777 B | `76b59abd780b53abe7f028adae8477fb4e7e7839dc1e59ceb4a5be32a3e14dc6` | 2026-11-28 12:52 | 可复跑脚本（`--check-maturity` / `--verify-manifest` / `--print-config-sha`） |
| 3 | `manifest.json` | 6,364 B | `f1588d15fef390c8df58a0c0a731dc284eb9437fa9cd04d24002f995d66da946` | 2026-11-28T12:53:47 | git commit / 输入数据版本 / resolved 配置 / 环境 / 产物 sha256 |

**manifest 核心字段（实测值）**

| 字段 | 值 |
|---|---|
| git commit | `12a7313ef461234eabd9ec04a4276e1d1f4931c7`（工作区脏文件 6，属他人 QA 报告与派单） |
| 输入库 | `data/fusiontrader.db`，size=4,045,877,248，mtime=2026-11-28T00:17:23 |
| 行情前沿 | `stock_daily` MAX=**2026-11-27** |
| adj 市场级前沿 | **2026-11-25**（≥5000 票非空；11-26=0 / 11-27=0） |
| resolved 配置 | 期集 {10-30,11-13,11-20} / 因子映射 171→h5、040+144→h20 / 六门阈值 0.03·0.5·2.0·2 期 / BH-FDR α=0.05 分母=有效期 p 数 / fwd=HFQ 复权 close 比值 / 剔除规则（窗口 adj 全非空 + 历史≥60） |
| config_sha256 | `4e6e6c936e210795d716bf704b33fb0efdd56fee593f3e5c3d3e603a831095a7`（R3 防改自校验） |
| 环境 | python 3.14.10 / pandas 3.1.1 / numpy 2.5.5 / scipy 1.18.1 / Linux x86_64 |
| 只读自证 | size 前=后、mtime 前=后，`unchanged=true`，URI=`mode=ro&query_only=1` |

---

## §三 scorecard 关键数字 ⟷ AR-067 逐位比对（11/11 MATCH）

### 3.1 h5 逐期

| 期 | 目标日 | n | IC | RankIC | p |
|---|---|---|---|---|---|
| P1 10-30 | 11-06 | **2693** | **0.0636940993** | **0.19832997** | **9.4243e-4** |
| P2 11-13 | 11-20 | 2692 | **-0.0517404145** | **-0.10891309** | **7.2513e-3** |
| P3 11-20 | 11-27 | — | skipped：`fwd_adj_not_ready:market_adj_coverage_below_5000`（该日 adj 非空 0） | | |

汇总：IC̄=**0.0059768424**、RankIC̄=0.044708、ICIR=**0.07322361**、t=**0.1035538**、胜率 0.5。

### 3.2 与 AR-067 锚点比对（脚本内 `comparison_to_AR067`，11 字段全 MATCH）

| 字段 | 锚点（AR-067） | 重建 | Δ | 容差 | 结论 |
|---|---|---|---|---|---|
| P1 n | 2693 | 2693 | 0 | 0 | ✅ |
| P1 IC | 0.063694 | 0.0636940993 | 9.9e-8 | 1e-6 | ✅ |
| P1 RankIC | 0.1983 | 0.198330 | 3.0e-5 | 5e-5 | ✅ |
| P1 p | 9.4e-4 | 9.4243e-4 | 2.4e-6 | 5e-6 | ✅ |
| P2 IC | -0.0517 | -0.051740 | 4.0e-5 | 5e-5 | ✅ |
| P2 RankIC | -0.1089 | -0.108913 | 1.3e-5 | 5e-5 | ✅ |
| P2 p | 7.3e-3 | 7.2513e-3 | 4.9e-5 | 5e-5 | ✅ |
| IC̄ | 0.0060 | 0.0059768 | 2.3e-5 | 5e-5 | ✅ |
| RankIC̄ | 0.0447 | 0.044708 | 8.5e-6 | 5e-5 | ✅ |
| ICIR | 0.073 | 0.073224 | 2.2e-4 | 5e-4 | ✅ |
| t | 0.10 | 0.103554 | 3.6e-3 | 5e-3 | ✅ |

### 3.3 h20（040/144）

三期零计算：P1 目标 11-27（adj 非空 **0** → `fwd_adj_not_ready`）；P2/P3 目标 12-11/12-18（`fwd_not_mature:target_beyond_data_frontier`）。`valid_periods=[0,0]`，与 AR-067 §2.3 一致。

### 3.4 六门（**TRIAL 参考，非判定**）

G1 ❌（|IC̄|、|RankIC̄| 未同时 ≥0.03）、G2 ❌（ICIR≤0.5）、G3 ❌（|t|<2）、G4 ✅（2 期）、G5 ✅（换手 0.2986，cost 1.79e-4，net=0.005798>0）、G6 pending（期数天然不足）、G7 pending（h20 未熟，040 vs 144 无法互检）、BH-FDR ✅（m=2，两 p 均过）。

> ⚠️ 本节仅为重跑自检输出，**不构成 OOS 判定、不改任何 admission 状态**。scorecard 内已标 `gate_eval_scope="TRIAL_ONLY_NOT_A_JUDGMENT"`。

---

## §四 证据清单映射表（交付件 §二/§五 逐个引用 → 实物）

| # | 被引用处（AR-067 交付件） | 引用内容 | 实物 / 字段 | sha256 | 生成时间 | 可复跑命令 |
|---|---|---|---|---|---|---|
| 1 | §二 正文 | `data/sl-ar006/oos_scorecard_full_r.json` | 同路径文件 | `869f402a…c537e1` | 12:53:47 | `sha256sum data/sl-ar006/oos_scorecard_full_r.json` |
| 2 | §2.1（P1 复算 171） | n=2693 / IC 0.063694 / p 9.4e-4 | `h5.periods[0]` | 同上 | 同 | `.venv/bin/python -c "import json;d=json.load(open('data/sl-ar006/oos_scorecard_full_r.json'));print(d['h5']['periods'][0])"` |
| 3 | §2.2（h5 两期+汇总） | IC̄/ICIR/t/胜率 | `h5.ic_mean/icir/t_value` | 同上 | 同 | §五 命令（见 §五.5） |
| 4 | §2.3（h20 三期 skipped） | 零计算 | `h20[*].valid_periods=[0,0]` | 同上 | 同 | `.venv/bin/python -c "import json;d=json.load(open('data/sl-ar006/oos_scorecard_full_r.json'));print([r['valid_periods'] for r in d['h20']])"` |
| 5 | §2.4（池 2731/2724/7 剔除清单） | 固定池与剔除清单 | `pool.fixed_pool/strict_pass/excluded_list` | 同上 | 同 | `.venv/bin/python -c "import json;d=json.load(open('data/sl-ar006/oos_scorecard_full_r.json'));print(d['pool'])"` |
| 6 | §1.1（成熟度表） | h5/h20 各期目标日与状态 | `maturity` | 同上 | 同 | `.venv/bin/python data/sl-ar006/run_sl_ar006_oos_full_r.py --check-maturity` |
| 7 | §五 代码块 1 | 试算重跑命令 | `run_sl_ar006_oos_full_r.py` | `76b59abd…e14dc6` | 12:52 | `.venv/bin/python data/sl-ar006/run_sl_ar006_oos_full_r.py`（**25.9s**，原 Windows 环境 144s） |
| 8 | §五 代码块 2 | scorecard 结果复核命令 | 同 #2 | — | — | §五.5 |
| 9 | 台账 AR-067 数字溯源 | AR-067 锚点 | `comparison_to_AR067.fields` | — | — | `.venv/bin/python -c "import json;d=json.load(open('data/sl-ar006/oos_scorecard_full_r.json'));print(d['comparison_to_AR067']['status'])"` → `MATCH` |
| 10 | 可复现三件套（派单 §一.3） | 代码+配置+数据版本+sha256 | `manifest.json` | `f1588d15…6da946` | 12:53:47 | `.venv/bin/python data/sl-ar006/run_sl_ar006_oos_full_r.py --verify-manifest` → 通过 |

> 说明：AR-067 §五 原命令写死 Windows Python 路径 `C:/Users/.../pythoncore-3.14-64/python.exe`，本机不可用；已替换为仓库内 `.venv/bin/python`（3.14.10 / pandas 3.1.1 / numpy 2.5.5，与 AGENTS.md 技术栈一致）。

---

## §五 反例门槛证据（R1–R4，逐条命令+输出）

### R1 · scorecard 数字与 AR-067 不一致但未登记 → 必须判 FAIL

做法：把脚本复制到 `data/_tmp/r1_test.py`（临时目录，测后删除），仅把锚点 P1 IC 由 0.063694 改为 0.070000（模拟"数字对不上"），配置未动。

```
$ .venv/bin/python data/_tmp/r1_test.py --out-dir data/_tmp/out1
  AR-067 比对: MISMATCH
    差异 {'period': '2026-10-30', 'field': 'ic', 'anchor': 0.07,
          'rebuilt': 0.06369409931601003, 'delta': -0.006305900683989979,
          'tol': 1e-06, 'match': False}
R1 exit=4
```

✅ 拒绝路径生效：退出码 **4**，差异逐字段落 scorecard（非静默）。

### R2 · 用未成熟期（fwd20 未熟 / adj 全空）冒充成熟 → 必须拒绝并留痕

实测（真库，11-27 的 adj 非空=0）：

```
$ .venv/bin/python data/sl-ar006/run_sl_ar006_oos_full_r.py --check-maturity
  "2026-11-20": { "h5": {"target": "2026-11-27", "status": "skipped",
                 "reason": "fwd_adj_not_ready:market_adj_coverage_below_5000",
                 "target_adj_non_null": 0},
                 "h20": {"status": "skipped", "reason": "fwd_not_mature:target_beyond_data_frontier"} }
```

反例注入（伪造市场档案：目标日 adj=0，强行把 11-06 作为候选）：

```
$ .venv/bin/python -c "…import 脚本模块…; t=m.apply_maturity(None, m.resolve_targets(cal), market); print(t['2026-10-30']['h5'])"
R2 伪造目标日 adj=0 → {'target': '2026-11-06', 'status': 'skipped',
  'reason': 'fwd_adj_not_ready:market_adj_coverage_below_5000', 'target_adj_non_null': 0}
```

✅ 未熟期被判 skipped 并写明原因，**不进入任何 IC 计算**（scorecard `h5.periods[2]`、`h20[*]` 留痕）。

### R3 · 重跑脚本被改动判据/期集/门槛 → 必须告警并回退

做法：复制到 `data/_tmp/r3_test.py`，期集加入 `2026-11-06`（判据实质变更），配置哈希不变。

```
$ .venv/bin/python data/_tmp/r3_test.py --out-dir data/_tmp/out
[R3-GUARD] 判据配置被篡改：期望 4e6e6c93…1095a7，实算 8c0b18d6…a80f85
[R3-GUARD] 拒绝运行：期集/因子/门槛/口径任一改动即不得作为复跑证据。
R3 exit=3
```

✅ 退出码 **3**、零产物写入。

### R4 · 实物只留工作区未落 `data/sl-ar006/`，或清单缺 sha256 → 判「未交付」

```
$ .venv/bin/python data/sl-ar006/run_sl_ar006_oos_full_r.py --verify-manifest
[R4-GUARD] 清单校验通过：1 个产物 sha256 全一致           (exit=0)

$ … --verify-manifest --manifest /tmp/mf_bad_sha.json     # sha256 改为全 0
[R4-GUARD] 清单校验失败：[('data/sl-ar006/oos_scorecard_full_r.json','sha256_mismatch')]   (exit=5)

$ … --verify-manifest --manifest /tmp/mf_missing.json     # 追加一个不存在的产物
[R4-GUARD] 清单校验失败：[('data/sl-ar006/__not_exist__.json','missing')]                  (exit=5)
```

✅ 缺 sha / 缺文件均判「未交付」（退出码 **5**）。

> 临时文件（`data/_tmp/`、`/tmp/mf_bad_sha.json`、`/tmp/mf_missing.json`、`/tmp/explore_p1*.py`）测后已删/未入仓，不影响交付物。

---

## §六 `data/slde241/` 缺口登记（只登记，不重跑）

| 项 | 实测 | 说明 |
|---|---|---|
| 目录 | **不存在**（`ls -d data/slde241` → No such file） | SL-245 §四 记载一致，缺口维持 |
| 曾被依赖的实物 | `slde241_backfill.py` / `slde241_verify.py` / 5 份备份 / before·after 指纹 / plan / audit / commit.log | 见 `复核报告-SL-QA-064`、`复核报告-SL-QA-066`、`返工单-SL-DE-126-R` 的路径引用 |
| 可恢复性 | **脚本与取证不可恢复**（未入 git）；**库内效果已落库且在位**：universe 11-13/11-20 各 2731（included=1）、adj A 类已回填 | 数据侧不构成 OOS 阻断 |
| 连带影响 | `tests/test_slde241_adj_baseline.py` L24-26 硬依赖 `data/slde241/slde241_backfill.py` → 该用例当前 **ImportError**，不可复跑 | 仅登记，不修（超出本单 §一 范围） |
| 处置 | **不重跑、不造数、不写库**；建议另立维护单「slde241 取证补件 or 用例解耦」，归 PM 排期 | 本单只出登记结论 |

---

## §七 边界与红线自查

| 项 | 判定 |
|---|---|
| 是否重开 OOS 判定 | ❌ 未重开。`run_nature=TRIAL`、`gate_eval_scope=TRIAL_ONLY_NOT_A_JUDGMENT`；无 admission 建议、无 gate 结论 |
| R3 一次性判定权 | **未消耗**（无判定出具有为；未熟期零计算） |
| R1 不造数 | ✅ 未熟期 skipped、剔除票不补、缺 adj 不填；剔除明细逐期写入 `breakdown` |
| 锁死判据未改 | ✅ 期集/六门/BH-FDR 分母/复权口径/剔除规则与 AR-067 §三 一致；`config_sha256` 运行时自校验 |
| 写生产库 | ❌ 零写库（size/mtime 前后一致，见 §二） |
| 改 `src/factors/` | ❌ 未改（仅 import `FACTOR_FUNCS['gtja191_171']` 只读调用） |
| 改 scorecard 原值 | 原件不存在；新建件标 TRIAL + `reconstructed=true`，AR-067 数字作为锚点保留比对 |
| `data/` 入 git | ❌ 未 `git add`/`commit`/`push` |
| 改索引主表 / 他人台账回合 | ❌ 未改主表；仅在索引文末与台账末尾追加本回合 |
| 创建 `复核报告-*` | ❌ 未创建（R11 归测试/质量） |

---

## §八 遗留与风险

1. **数字稳定性边界**：P1/P2 的 IC 依赖 10-30～11-20 区间行情与 adj，若后续回补/重刷该区间数据，重跑值会变。本次 manifest 已锚定库 size/mtime/前沿，可作为日后「同口径同数据」判据。
2. **11-26/11-27 adj 全空**（SL-245 已登记）：不属本单范围；该缺口一天不补，h5 P3 与 h20 P1 到期也无法按 HFQ 口径计算，12-18 行使前必须由数据管道推进（已有 `SL-DE-129` 派单在办）。
3. **D-1 清单文字矛盾**：AR-067 §2.4 的剔除清单描述与其数值不一致，本单已登记；建议正式行使件引用时以 scorecard 实测清单为准，并在行使件内附 R7 注记说明。
4. **原产物永久缺失**：重建件与原件的 schema 不可能逐键一致（原件 schema 无留存）；若日后从 Windows 侧取回原件，应保留两者并做 R7 对照，不得覆盖。
5. **slde241 用例 ImportError**（§六）属测试资产破损，建议单独立项。

---

## §九 结论

- 派单 §一 三项任务**全部完成**：三件实物落位、证据映射表 10 行齐全、slde241 缺口如实登记。
- 派单 §三 五项验收**全部满足**：实物在位且 sha 一致；关键数字 11/11 对齐；脚本可复跑（25.9s，命令+输出齐备）；映射表抽样可核；只读自证 size/mtime 不变。
- 派单 §四 四项反例**全部实测拒绝**（R1-R4 见 §五）。
- **本单不含、也不应含任何 OOS 判定结论**；正式行使仍在 2026-12-18 窗口，按 AR-067 §三 锁死判据由架构（新会话）执行。

*架构（真独立会话）· 2026-11-28 · SL-AR-025 · 台账 AR-069 · 补件不重开判定 · R3 未消耗 · 零写库 · 重建件 TRIAL 与 AR-067 11/11 对齐*
