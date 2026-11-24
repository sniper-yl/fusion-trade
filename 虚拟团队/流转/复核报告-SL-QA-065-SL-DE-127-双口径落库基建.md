# 复核报告 · SL-QA-065 · 独立复核 SL-DE-127 双口径落库基建 · 测试/质量

**产出会话**：测试/质量（R11 真独立会话，非 PM/架构/数据工程/开发代跑、非子代理）
**复核时间**：2026-11-24 17:1x
**被复核交付件**：`虚拟团队/流转/交付-SL-DE-127-双口径落库基建holding_period标注与C2补录-数据工程.md`（16:31，台账 DE-187）
**复核单**：`虚拟团队/流转/派单-SL-QA-065-独立复核SL-DE-127双口径落库基建-测试质量.md`（PM 粗评 17:0x）
**红线执行**：只读复核（mode=ro + query_only）、未改库、未改 src、未触 OOS、未判 gate/admission、未升 active ✅

---

## 总评：**达标（PASS）**

**人话版结论**：双口径（h5/h20）落库基建做得对——两表加持有期标注列、C2 三个已过 gate1 的因子（1 个 h5、2 个 h20）如实落库、标注与 gate1 产物逐位一致、时间戳未回填、权重引擎能按口径分开取数且互不混用、指纹零意外写入、未越权判级或升格、历史 1334 行未擅改（如实上报）。PM 粗评结论全部经独立复跑证实，无降级项。

---

## 一、复核范围与独立证据

| 项 | 复核结果 | 独立证据（本会话复跑/复算） |
|---|---|---|
| R1 schema 变更合规 | ✅ | 复跑 `slde127_schema_backfill.py --verify`：registry 列 `[name,expr,ts,holding_period]`（4 列）、fv 27 列、registry 0 行、fv 1337 行、C2 三行（id 1335 gtja191_171@h5 icir 0.6462949203789338、1336 alpha101_040@h20 0.5281070502831613、1337 gtja191_144@h20 0.5279961379007797，均 passed=1 / is_latest=1 / CALIBRATED_CROSS_SECTIONAL / source=post_close / code=CROSS_SECTION）、按口径计数 `[('h20',2),('h5',1)]` |
| R2 C2 值真实性 | ✅ | 三行 ic/rankic/icir/t_value/ic_win_rate/n_samples/cross_section_periods/min_period_n 逐字段独立对齐 gate1 产物：171@`gate1_results_v3.json`、040/144@`validation_h20.json`，逐位一致（非插值/非填充/非回填） |
| R3 ts 禁回填 | ✅ | 三行 ts：171=2026-11-24T11:21:38（h5）、040/144=2026-11-24T11:49:28（h20），均 > 调仓日 2026-10-30；脚本 L125 `assert r["ts"] > AS_OF_REBALANCE` 强制 |
| R4 权重引擎口径过滤 | ✅ | 测试层：复跑 `slde127_verify_weight_engine.py`——V1 默认 26 因子、V2 h5={gtja191_171:0.646295}、V3 h20={alpha101_040:0.528107,gtja191_144:0.527996}、V4 h5∩h20=∅、9/9 检查全过、exit=0。源码层：`weight_adaptive.py` L142-143 签名 `load_icir_from_validation(db_path, as_of=None, holding_period=None)`（None 默认向后兼容）、L168 过滤子句 `" AND holding_period = ?" if holding_period else ""`、L171-179 两路径均拼接、L164-165 只读（mode=ro+query_only）、L153-155 docstring 明示 h5/h20 禁混合加权、分口径取数归调用方 |
| R5 AR-063 指纹 | ✅ | 独立复算（自写脚本不经数据工程）：registry d41d8cd9…/0 行、fv d98d7b49…/1337 行，与 `fp_after.json` 完全一致；**当前库 = fp_after**（16:30 后无污染写库，零写库后验成立）；fp_diff=`{"changed_tables":["factor_validation_results"],"unexpected":[],"target_changed":["factor_validation_results"]}`；registry 空表加列内容 md5 恒 d41d8cd9…（空串，合理，交付件 §八.2 已披露）；同进程自取（`--fp-before`/`--apply`/`--fp-after`/`--diff` 串行、同一 fingerprint() 方法） |
| R6 零越权 | ✅ | 未判 gate/admission：`apply_changes()` 仅 ALTER+INSERT，无任何 gate 判定逻辑，passed=1 为 gate1 既成结论；未升 active：registry 0 行（未写因子行，交付件 §八.3 归 SL-DEV-035 步骤④）；未触 OOS：三行全部 IS 窗口（gate1 产物 `is_start=2010-02-26 / is_end=2026-09-30 / oos_sealed_max=2026-11-06`，无 OOS 数据写入）；未改 src/factors：11-24 16:00 后 src 仅 `weight_adaptive.py` 改动（16:16，本单授权点），`factor_weight_engine.py` mtime 09:51（早间其他单、不含 holding_period）、pyc 为 import 缓存 |
| R7 历史 1334 行 NULL 处置 | ✅ | `apply_changes()` L107-153 仅 ALTER+INSERT、**无任何 UPDATE 语句** → 历史 1334 行加列后天然 NULL、未批量回填；R1 verify 按口径计数非空仅 3 行（1337=3+1334 NULL）；交付件 §八.1 如实登记「未批量回填、上报架构另立单」 |
| R11 三机械 | ✅ | mtime 正序（DE 派单 16:0x→备份 16:15:54→weight_adaptive 16:16:27→fp_before 16:22→写库 16:23→fp_after 16:30→交付 16:31→复核派单 17:0x）；首屏真独立署名（本报告）；证据可复跑（verify/verify_weight_engine/fp_indep 均在位可复现） |

## 二、观察项（均非缺陷，如实披露）

- **O-1（遗留项）**：历史 1334 行 `holding_period=NULL`（ts=11-12，h5 口径 IS 验证遗留产物）未批量回填。处置正确（不擅自改历史），但 h5 口径历史窗口未统一治理——`load_icir_from_validation(holding_period='h5')` 只返回新补 1 行（171），历史 h5 因子（若后续按 h5 治理）未被纳入。**归架构/守门人另立单**（交付件 §八.1 已明示，如 DS-DE-156 ICIR 历史补齐）。
- **O-2（口径特性）**：registry 空表加列不反映内容指纹（md5 恒 d41d8cd9… 空串），其 schema 变更由 `--verify`（registry 4 列）单独证明。AR-063 指纹按行内容算的固有特性，交付件 §八.2 已如实登记，非缺陷。
- **O-3（能力就绪≠消费闭环）**：权重引擎取数过滤能力已落地并验证（R4），但选股引擎按 h5/h20 分口径编排的实际消费尚未在选股链路验证——能力就绪、消费归选股引擎/开发单，交付件已明示"分口径编排归选股引擎/开发单"，本单不越权判。

## 三、结论与闭环建议

1. **定级：达标（PASS）**。R1~R7 + R11 全部通过，PM 粗评结论全部经独立复跑证实，无降级项。
2. **采信**：两表加 holding_period、C2 三行补录带标注、ts 禁回填、权重引擎按口径过滤互斥、AR-063 指纹 unexpected=[]、零越权、历史 1334 行 NULL 如实登记——全部成立。
3. **闭环事项（归口）**：
   - 升 active / registry 写因子行（含 holding_period）→ **SL-DEV-035 步骤④**（本单不越权代转正）。
   - 历史 1334 行 holding_period 统一补标治理 → **架构/守门人另立单**（O-1）。
   - 选股引擎按 h5/h20 分口径编排的实际消费验证 → **选股引擎/开发单**（O-3）。
4. **红线复核**：本复核全程只读（mode=ro+query_only），未改库、未改 src、未触 OOS、未判 gate/admission、未升 active。

---

*复核 · 测试/质量（R11 真独立会话）· 2026-11-24 · 台账 QA-103 · 待守门人/PM 复核闭环*
