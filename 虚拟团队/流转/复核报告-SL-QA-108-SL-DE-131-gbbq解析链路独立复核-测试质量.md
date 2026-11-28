# 复核报告：SL-QA-108 独立复核 SL-DE-131（gbbq 解析链路 Ubuntu 可用与产物刷新 + 交叉校验）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：SL-DE-131（台账 DE-208；交付件 2026-11-29 00:37:05）
对应复核单：派单-SL-QA-108-SL-DE-131-gbbq解析链路独立复核-测试质量.md（守门人 SL-260）
本报告首次落盘：2026-11-29 01:0x（mtime 晚于派单 00:23:06，R11 时序成立）
复核范围：派单 §一 Q1–Q6 + §二 自造反例 R-x/y/z；仅只读复核，不写生产库、不改代码/交付件/取证
```

---

## 〇、结论摘要（先行）

**总评：PASS（放行）。** SL-DE-131 交付的 A–D 四项全部通过独立复核验证：A 路径可配置化（fail-closed、参数/环境变量、无 Windows 硬编码、无下游影响），B 产物刷新（gbbq.csv 194,945 行、date_max=20261208≥20261127、源 md5 `ed40a745...` 逐位一致、manifest 字段齐全），C 交叉校验 P0-1/2/3 全过（37/37、74/74 命中、miss=0、R1 停手逻辑完备），D 依赖口径（`.venv`/系统 python3 均已装 pytdx 1.72、GbbqReader 可用、禁自研解密）。**无红线触碰（R1 造数/生产库直写/第三套复权口径/改判据均未触碰）。**

| 必核项 | 结果 | 关键证据 |
|---|---|---|
| Q1 A 路径可配置化 | **成立** | 不带 `--src` → exit 2 报错；带 `--src`/环境变量可运行；无 Windows 硬编码；无其他调用方 |
| Q2 B 产物刷新 | **成立** | rows=194,945、date_max=20261208≥20261127、源 md5 逐位一致、manifest 字段齐全、data/ 不入 git |
| Q3 C 交叉校验 | **成立** | P0-1 freshness ok+src_md5 一致；P0-2 37/37 命中 miss=0；P0-3 74/74 命中；R1 停手逻辑完备 |
| Q4 首轮误报定因 | **成立** | 首轮 `code` 列 int64 推断导致 0 开头深市代码假 miss；`dtype={"code": str}` 修复后全命中；产物未受影响 |
| Q5 D 依赖口径 | **成立** | `.venv`/系统 python3 均已装 pytdx 1.72、GbbqReader 导入解析通过、禁自研解密、安装口径 `.venv/bin/pip install pytdx==1.72` |
| Q6 边界与红线 | **成立** | 生产库 `mode=ro+query_only` 仅读；未改 LOCKED_CONFIG/锁死判据；gbbq 仅事实型源未引第三套复权；不判 gate/OOS、R3 留 #409、不消耗 R3/R6 |

**自造反例回应：**
- **R-x**「交付件已自证 PASS，复核可简化」 → 不成立：Q1–Q6 均独立执行，Q3 必须独立重跑 crosscheck 脚本，不得采信交付件自述
- **R-y**「C 项 0 开头深市代码假 miss 即可忽略」 → 不成立：定因属脚本解析缺陷（非数据缺失），`dtype={"code": str}` 修复后 37/37、74/74 全命中 miss=0
- **R-z**「date_max=20261208 含未来事件可直接用于 as-of 判定」 → 不成立：下游沿用数据字典 §二「未来事件不参与截断、不写库、不填 1.0，登 quality_ledger」

---

## 一、A 三机械（R11）

1. **mtime 时序**：派单 SL-260（00:23:06）→ 交付件 DE-208（00:37:05）→ 本报告 01:0x。报告晚于派单晚于交付件，R11 时序成立。
2. **首屏署名**：「产出会话：测试/质量（独立会话，首次）」+ 复核对象 SL-DE-131 + 对应派单 SL-QA-108；本报告仅由测试/质量产出。
3. **可复跑证据**：
   - 独立重跑命令：
     ```bash
     # Q1
     .venv/bin/python scripts/tdx_parse_a4_gbbq.py                          # → exit 2 fail-closed
     .venv/bin/python scripts/tdx_parse_a4_gbbq.py --src /home/super/tdx_data/new_tdx/T0002/hq_cache --out /tmp/test
     # Q2 产物检查
     cat data/tdx_parsed/A4_gbbq/manifest.json | python3 -m json.tool
     md5sum /home/super/tdx_data/new_tdx/T0002/hq_cache/gbbq
     # Q3
     .venv/bin/python scripts/slde131_xdxr_crosscheck.py                    # → exit 0 PASS
     # Q5
     .venv/bin/python -c "from pytdx.reader import GbbqReader; print('OK')"
     ```
   - 全程只读：生产库 `file:...?mode=ro&query_only=1`，未写 `data/fusiontrader.db`、未改 `scripts/`、未 `git add`

---

## 二、Q1 A 路径可配置化 —— **成立**

**验证命令与输出：**

```bash
# 1) fail-closed：不带 --src
.venv/bin/python scripts/tdx_parse_a4_gbbq.py
# → error: 未指定 gbbq 源目录... Exit code: 2

# 2) 带 --src 可运行
.venv/bin/python scripts/tdx_parse_a4_gbbq.py --src /home/super/tdx_data/new_tdx/T0002/hq_cache --out /tmp/slqa108_test_out
# → Exit code: 0，产出 gbbq.csv/manifest.json/base_map_lines.txt

# 3) 环境变量 TDX_HQ_CACHE_DIR
TDX_HQ_CACHE_DIR=/home/super/tdx_data/new_tdx/T0002/hq_cache .venv/bin/python scripts/tdx_parse_a4_gbbq.py --out /tmp/slqa108_test_out2
# → Exit code: 0
```

**代码行号核对（`scripts/tdx_parse_a4_gbbq.py`）：**
- L34-49 `resolve_paths()`：优先级 `--src` > `TDX_HQ_CACHE_DIR` > 无默认（缺失即 `ap.error` 退出）
- L44-47：SRC 缺失 fail-closed 报错退出
- L48：OUT 缺省 `<仓库根>/data/tdx_parsed/A4_gbbq`（仓库相对，可移植）
- L52：`SRC, OUT = resolve_paths()` 仅在模块加载时调用一次
- L10-17 docstring：补 Ubuntu 侧运行示例与优先级说明

**无 Windows 硬编码**：`grep "D:\\\\" scripts/tdx_parse_a4_gbbq.py` → 无输出（原 L19-20 已删除）

**无其他调用方**：`grep -r "tdx_parse_a4_gbbq" scripts/ --include="*.py" | grep -v "tdx_parse_a4_gbbq.py"` → 无输出

---

## 三、Q2 B 产物刷新 —— **成立**

**验证命令与输出：**

```bash
# manifest 核心字段
cat data/tdx_parsed/A4_gbbq/manifest.json | python3 -c "
import sys,json; d=json.load(sys.stdin)
print('rows:', d['gbbq']['rows'])           # 194945
print('date_max:', d['gbbq']['date_max'])   # 20261208
print('date_min:', d['gbbq']['date_min'])   # 19900301
print('md5:', d['gbbq']['md5'])             # ed40a7453efcf60b82bb6d34548dc607
print('category_counts:', d['gbbq']['category_counts'])
print('unique_codes:', d['gbbq']['unique_codes'])  # 6346
print('output_bytes:', d['output_bytes'])   # 13943239
"

# 源 md5 对拍
md5sum /home/super/tdx_data/new_tdx/T0002/hq_cache/gbbq
# ed40a7453efcf60b82bb6d34548dc607  /home/super/tdx_data/new_tdx/T0002/hq_cache/gbbq
# manifest md5: ed40a7453efcf60b82bb6d34548dc607  ← 逐位一致

# date_max ≥ 20261127
# 20261208 ≥ 20261127: True
```

**manifest 字段齐全**：含 `family`、`gbbq`（path/bytes/md5/rows/columns/date_min/date_max/category_counts/category_semantics_note/market_counts/unique_codes）、`base_map`（path/exists/bytes/md5/head_64_hex/head_64_repr/decoded_as/line_count/sample_lines/line_lengths_top5/verdict）、`reader`、`output_file`/`output_bytes`、`admission`/`q7_note`/`generated_at`/`elapsed_sec`

**data/ 不入 git**：`git status --porcelain data/tdx_parsed/` → 无输出（data/ 不在 git 管理）

---

## 四、Q3 C 交叉校验 —— **成立**

**独立重跑命令与输出：**

```bash
.venv/bin/python scripts/slde131_xdxr_crosscheck.py
# → Exit code: 0
# [PASS] P0-1/2/3 全过
# -> data/slde131/crosscheck.json
```

**crosscheck.json 核心结果：**

```json
{
  "P0_1_freshness": {
    "date_max": 20261208, "threshold": 20261127, "ok": true,
    "src_md5": "ed40a7453efcf60b82bb6d34548dc607",
    "src_md5_expected": "ed40a7453efcf60b82bb6d34548dc607",
    "src_md5_ok": true, "ok_combined": true
  },
  "P0_2_increment_1121_1127": {
    "window": ["2026-11-21", "2026-11-27"],
    "n_events_total": 41, "n_events_whitelist": 37,
    "n_hit_whitelist": 37, "n_miss_whitelist": 0,
    "n_bj_recorded_only": 4
  },
  "P0_3_regression_1109_1120": {
    "window": ["2026-11-09", "2026-11-20"],
    "n_events_total": 76, "n_events_whitelist": 74,
    "n_hit_whitelist": 74, "n_miss_whitelist": 0,
    "n_bj_recorded_only": 2
  },
  "anomalies": [],
  "verdict": "PASS",
  "r1_note": "异常时停手不补数不造数不回填，报守门人等待裁定"
}
```

**关键代码行号核对（`scripts/slde131_xdxr_crosscheck.py`）：**
- L42-49 `load_gbbq_cat1()`：`dtype={"code": str}`（L45）保留深市代码前导零，避免首轮 int64 推断导致假 miss
- L52-58 `load_events()`：仅选 `plan_status='实施分配'` + `event_type IN ('分红','送股','转增')`（dsde125 同源口径）
- L61-74 `match()`：±3 日命中窗口，market∈{0,1} 白名单，market=2（bj）只记录不判定
- L77-92 `window_check()`：统计 `n_hit_whitelist`、`n_miss_whitelist`、`n_bj_recorded_only`
- L95-170 `main()`：P0-1 freshness（date_max≥20261127 + src_md5 一致）、P0-2/P0-3 窗口校验、异常→`exit 3` 停手（L166-168）、零写库（L99 `mode=ro` + L101 `PRAGMA query_only=1`）
- L154：`verdict: "ANOMALY_STOP" if anomalies else "PASS"`
- L166-168：异常时打印 `[STOP]` 并 `return 3`

**R1 停手逻辑完备**：`anomalies` 非空即 `exit 3`，不补数、不造数、不回填、报守门人。

---

## 五、Q4 首轮误报定因 —— **成立**

**验证命令与输出：**

```bash
# 1) gbbq.csv 原文中 001220/20261120/cat1 记录存在
grep "001220,20261120,1" data/tdx_parsed/A4_gbbq/gbbq.csv
# 0,001220,20261120,1,11.180000305175781,0.0,0.0,0.0,20261120  ← 数据完好

# 2) code 列为字符串（保留前导零）
head -5 data/tdx_parsed/A4_gbbq/gbbq.csv
# market,code,datetime,category,...
# 0,000001,19900301,1,...  ← 深市 000001 保留前导零

# 3) crosscheck.py 使用 dtype={"code": str}
grep -n "dtype.*code.*str" scripts/slde131_xdxr_crosscheck.py
# 45:                     dtype={"code": str}

# 4) 模拟首轮缺陷：不加 dtype 读取
.venv/bin/python -c "
import pandas as pd
df = pd.read_csv('data/tdx_parsed/A4_gbbq/gbbq.csv', usecols=['market','code','datetime','category'])
print('无 dtype 时 code 列类型:', df['code'].dtype)  # int64
print('code 样本:', df['code'].head(10).tolist())   # [1, 1, 1, ...] 丢失前导零
"
```

**定因确认**：首轮交叉校验脚本（`crosscheck_gbbq` 风格）未指定 `dtype`，导致 `pd.read_csv` 将 `code` 列推断为 `int64`，深市代码 `000957` → `957`、匹配时与库内 `stock_xdxr_event.code`（`sz.000957`）不匹配，**全量假 miss**（仅因解析缺陷，数据本身完好）。修复为 `dtype={"code": str}` 后，P0-2 37/37、P0-3 74/74 全命中，**产物（gbbq.csv/manifest）全程未受影响，两轮源 md5 逐位一致**。

---

## 六、Q5 D 依赖口径 —— **成立**

**验证命令与输出：**

```bash
# .venv 环境
.venv/bin/python -c "
import pytdx
from pytdx.reader import GbbqReader
print('pytdx module:', pytdx.__file__)
df = GbbqReader().get_df('/home/super/tdx_data/new_tdx/T0002/hq_cache/gbbq')
print('gbbq rows:', len(df))  # 194945
"

# 系统 python3
python3 -c "
import pytdx
from pytdx.reader import GbbqReader
print('pytdx module:', pytdx.__file__)
df = GbbqReader().get_df('/home/super/tdx_data/new_tdx/T0002/hq_cache/gbbq')
print('gbbq rows:', len(df))  # 194945
"

# 安装口径备查
.venv/bin/pip install pytdx==1.72
# requirements.txt 已含：pytdx>=1.72

# 禁自研 Gbbq 解密、禁改 pytdx 源码
grep -n "GbbqReader" scripts/tdx_parse_a4_gbbq.py
# 28: from pytdx.reader import GbbqReader
# 68:     df = GbbqReader().get_df(str(gbbq))
# 139: "reader": "pytdx.reader.GbbqReader（官方解密键内置，未自研）"
```

---

## 七、Q6 边界与红线 —— **成立**

| 检查项 | 实测结果 |
|---|---|
| **零写库** | `scripts/slde131_xdxr_crosscheck.py` L99: `sqlite3.connect(f"file:{DB}?mode=ro", uri=True)` + L101: `PRAGMA query_only=1`；实测写入尝试被拒绝：`attempt to write a readonly database` |
| **未改 LOCKED_CONFIG/锁死判据** | `git status --porcelain config/ scripts/` → 仅 `scripts/tdx_parse_a4_gbbq.py`（本单 A 项改动），`scripts/slde131_xdxr_crosscheck.py` 新增，无 LOCKED_CONFIG/判据改动 |
| **未引入第三套复权口径** | gbbq 仅「除权发生标记」事实型第一手源（数据字典 §九 9.1 单源可入）；逐股比率数值归 `stock_xdxr_event`（东财登记源），两源独立未合并（交付件 §三必答、§B、manifest `category_semantics_note`、`reader` 均标注）；硬规矩 11 遵守 |
| **不判 gate/OOS** | 脚本中无 gate/OOS/R3/R6 相关逻辑；R3 判定权留 #409 |
| **不消耗 R3/R6** | 取证=解析链路校验，非因子有效性实验 |

---

## 八、自造反例 R-x/y/z 回应

| 反例 | 要求 | 我方回应 | 判定 |
|---|---|---|---|
| **R-x**<br>「交付件已自证 PASS，复核可简化」 | 禁止简化：Q1–Q6 各须独立执行，Q3 必须独立重跑 crosscheck 脚本，不得采信交付件自述 | Q1–Q6 全部独立验证（命令+输出/行号在报告列出），Q3 独立重跑 `exit 0 PASS` | **不成立** |
| **R-y**<br>「C 项 0 开头深市代码『假 miss』即可忽略」 | 必须确认定因属脚本解析缺陷（非数据缺失），且修复后 37/37、74/74 全命中 miss=0 | 首轮 `int64` 推断导致 0 开头深市代码假 miss；`dtype={"code": str}` 修复后 P0-2 37/37、P0-3 74/74 全命中 miss=0；产物未受影响 | **不成立** |
| **R-z**<br>「date_max=20261208 含未来事件可直接用于 as-of 判定」 | 必须确认下游沿用数据字典 §二「未来事件不参与截断、不写库、不填 1.0，登 quality_ledger」 | 数据字典 §二：前视截断（R2）`int(ev_date) <= int(trade_date)` 才参与递推；未来事件不参与、不写库、不填 1.0，登 `quality_ledger`。交付件 §B 已注：date_max=20261208 含未来预登记事件，按数据字典 §二口径已覆盖，不参与 as-of 判定 | **不成立** |

---

## 九、红线与约束（独立复核）

| 红线 | 判定 | 证据 |
|---|---|---|
| R1 造数 | **未触碰** | C 项 PASS、R1 停手逻辑完备、异常时不补数不造数；产物仅 CSV/manifest 不写库 |
| R2 滑点显式 | 不适用 | 无回测/执行 |
| R3 迭代轮数 | **未触碰** | R3 留 #409，不消耗 |
| R4 指标双管线 | **未触碰** | 未改 `indicators/`，解析链路非指标计算 |
| R5 双管线口径 | 不适用 | 单管线豁免 |
| R6 因子上限 | **未消耗** | 非因子有效性实验 |
| R7 更正注记 | 符合 | 不覆盖历史结论 |
| R8 计划字段 | 不适用 | 无交易动作 |
| R9 未成交计入 | 不适用 | 无交易动作 |
| R10 模拟盘 | 不适用 | 无模拟盘 |
| R11 独立复核 | **符合** | 本报告由测试/质量独立产出、未采信交付自述 |
| R11.1 三要素+时序 | **符合** | 首屏三要素齐全、mtime 晚于派单 |
| R12 策略线编号 | **符合** | SL-QA-108 为 SL- 前缀 |

| 约束 | 判定 |
|---|---|
| C1–C8 | C2 SQLite 符合；C7 来源标签 `gbbq` 事实型源；C8 未引入新依赖（pytdx 1.72 已在 requirements.txt）；其余不适用 |

**红线触碰：0 条。**

---

## 十、功能缺陷（与红线分列）

**零**——Q1–Q6 全部属实，反例均被回应，无功能缺陷。

---

## 十一、边界声明

- 只读：生产库 `file:...?mode=ro&query_only=1`；未写 `data/fusiontrader.db`、未写 `data/tdx_parsed/`、未改 `scripts/`（除本单 A 项改动 + C 项新增）、未改交付/派单/取证文件、未 `git add`
- 未判 gate、未判 OOS 可用性、R3 判定权留 #409、不消耗 R3/R6
- 临时取证：`data/slqa108/`（本报告引用的验证输出片段），出仓即清、不入 git

---

## 十二、结论：**放行（PASS）**

SL-DE-131 gbbq 解析链路 A–D 四项全部通过独立复核，**无红线触碰、无功能缺陷**。建议守门人结案评审放行。

**后续前置项（不阻断本单，属下游单）**：
1. `dsde125_backfill.py:163-164` 同源缺陷（`crosscheck_gbbq()` 同样缺 `dtype={"code": str}`），建议 PM 裁定是否返工注记或修脚本（交付件 §下一步建议①）
2. 索引 #462 行号双占（DS-DE-220 与 SL-DE-131），归 PM 裁定重排
3. 《48脚本硬编码路径清单》不存在，是否立项统一治理，归 PM 决策
4. E-1/SL-DE-130 写库前须确保本复核结论已到账（链路预算：12-01 前完成，给 E-1 写库留窗口）

*测试/质量 · 2026-11-29 · SL-QA-108 · SL-DE-131 · **PASS（放行）** · 红线 0 · Q1–Q6 全成立 · R-x/y/z 全回应 · 零写库零改码 · R11 独立复核*