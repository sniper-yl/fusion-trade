# 派单 · SL-QA-065 · 独立复核 SL-DE-127 双口径落库基建 · 测试/质量

**派发**：项目经理（PM 粗评通过后，按 R11）
**粗评时间**：2026-11-24 17:0x
**性质**：R11 独立复核（真独立测试/质量会话执行，非 PM/数据工程自兼、非子代理）

---

## 一、复核对象

- **交付件**：`虚拟团队/流转/交付-SL-DE-127-双口径落库基建holding_period标注与C2补录-数据工程.md`（SL-DE-127，16:31，台账 DE-187）
- **取证目录**：`data/slde127/`（backup / fp_before / fp_after / fp_diff）
- **脚本**：`scripts/slde127_schema_backfill.py`、`scripts/slde127_verify_weight_engine.py`
- **执行会话**：数据工程真独立会话，未起子代理 ✅

## 二、PM 粗评结论（复核前已独立复跑核实）

PM 独立复跑确认核心达标：

| 项 | 交付声称 | PM 独立复跑 | 判定 |
|---|---|---|---|
| 两表加 holding_period | registry 4 列 / fv 27 列 | **registry 4、fv 27** | ✅ |
| C2 三行落库带标注 | 1335 gtja191_171@h5、1336 alpha101_040@h20、1337 gtja191_144@h20 | **三行在位、标注正确** | ✅ |
| ICIR 值对齐 | 0.6463/0.5281/0.5280 | **逐位对齐 QA-063 产物** | ✅ |
| ts 未回填 | 均晚于调仓日 10-30 | **11-21/11-49 > 10-30** | ✅ |
| 按口径计数互斥 | h5=1 / h20=2 | **h5=1、h20=2、历史 1334 行 NULL** | ✅ |
| 权重引擎过滤 | 9/9 过、h5∩h20=∅ | 待复核独立验 | ⏳ |
| AR-063 指纹 | unexpected=[] | 待复核独立验 | ⏳ |

**粗评通过**。诚实披露历史 1334 行 holding_period=NULL 未批量回填（上报交架构另立单）——处理正确，不擅自改历史。

## 三、R11 复核重点

| # | 复核项 | 方法 |
|---|---|---|
| R1 | schema 变更合规 | 复跑 `slde127_schema_backfill.py --verify`，核 registry/fv 列、C2 三行、按口径计数 |
| R2 | C2 值真实性 | 独立比对 1335/1336/1337 的 icir/t/passed 与 `data/sldev034/gate1_results_v3.json`/`validation_h20.json` 逐位一致 |
| R3 | ts 禁回填 | 核三行 ts > 调仓日 2026-10-30；核脚本 assert 是否强制 |
| R4 | 权重引擎口径过滤 | 复跑 `slde127_verify_weight_engine.py`，独立验 h5/h20 取数互斥、禁混合加权 |
| R5 | AR-063 指纹 | 独立复算 fp_diff：changed 仅目标表、unexpected=[] |
| R6 | 零越权 | 未判 gate/admission、未升 active（registry 未写因子行）、未触 OOS、未改 src/factors |
| R7 | 历史 NULL 处置 | 核历史 1334 行 holding_period=NULL 如实登记、未擅自批量回填 |

## 四、红线（复核会话）

- 只读复核，不改生产库、不改 src、不触 OOS、不判 gate/admission、不升 active
- 独立判断，发现不达标如实降级

## 五、交付物

- `虚拟团队/流转/复核报告-SL-QA-065-SL-DE-127-双口径落库基建.md`
- 复核定级：达标 / 数据工程自审 / 不通过
- 权威台账回合（`虚拟团队/05-台账.md`）

## 六、闭环路径

```
R11 复核通过 → 解锁 SL-DEV-035 双通道转正执行（171@h5 + 040/144@h20 升 active）
```

---

*派单 · PM 派发 · 2026-11-24 · SL-QA-065 · R11 独立复核 SL-DE-127*
