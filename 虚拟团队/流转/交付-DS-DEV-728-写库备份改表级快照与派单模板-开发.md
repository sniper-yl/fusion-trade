# 交付：DS-DEV-728 · 写库备份改表级快照 + 派单模板与粗评核查同步 · 开发（attempt 5 返工）

> **单号**：DS-DEV-728（#745，系统线）｜**派单回合**：PM-1715｜**承接角色**：开发｜**attempt**：5
> **派单**：`虚拟团队/流转/派单-DS-DEV-728-写库备份改表级快照与派单模板-开发.md`
> **返工依据**：R11 复核报告 `虚拟团队/流转/复核报告-DS-QA-368-R11独立复核-DS-DEV-728-写库备份改表级快照-测试质量.md`（DS-QA-368，结论「打回」，2 项阻断）
> **基线**：`fd74ae60`（第 1 次交付已随 `e91ac97d` 入库；本次在其之上返工，patch 基于该 HEAD 生成并已 `git apply --check` 通过）
> **性质**：工具/模板改造单，**不写任何生产库**、不改 `data/`、不放松红线库保护；**R11 适用**，待 PM 派独立复核

## 一、本次返工做了什么（逐项对应 DS-QA-368 两项阻断）

### 阻断 1（P0）· `snapshot()` API 层强制 `full_db_reason` 打断存量调用点

- **原状**：`snapshot()` 第 211–214 行无条件 `raise ValueError`，导致 57 处 `db_snapshot.snapshot()` 调用点（20:00 dsde155 自动导入、21:45 model_freshness_guardian、周一 slde147 等）全部抛异常；回归 `tests/test_dsde289a_freshness_update.py` 由 9 passed 掉到 1 failed / 8 passed。
- **改法（QA 建议方案 A）**：**强制点从 API 层移到 CLI 层**。
  - API：`full_db_reason` 改为可选语义，为空时照常生成整库快照、不抛异常，manifest 记 `"full_db_reason": null`；
  - CLI：`_main()` 原有强制保留——`--tables` 为空且 `--full-db-reason` 缺省 → rc=2 且不产快照；
  - 写库单禁止整库改由核查侧闸门把关（见阻断 2），不在 API 层拦存量调用。
- **同时修正**：`--selftest` 的 R3 断言由「API 拒绝」改为「R3a API 兼容 + R3b CLI 拒绝」两段，与返工后语义一致。

### 阻断 2（R1 闸门）· `backup_scope_check.py` 未实现「写库单 + `mode=full` → FAIL」

- **原状**：`check()` 只判 `full` 有无 `full_db_reason`，写库单传了理由就能放行，规格第 3 条「写库单禁止整库复制」在机械层面无闸门。
- **改法**：新增 `--write-op` 开关（派单为写库单时必传），`check()` 增 `write_op` 形参与结果字段；`full` 分支**先判写库单**——`write_op=True` 且 `mode=full` → **FAIL rc=2**，已填 `full_db_reason` 也不豁免；其后才走「无理由 → FAIL」「超阈值 → WARN」。
- **同步**：`scripts/dispatch_template.md` §二-B 核查命令补 `[--write-op]` 与语义说明，§三-B R4 反例改为「写库单 + full → FAIL rc=2，填了理由也不豁免」。

### 未改动的部分（边界声明）

- `snapshot_tables()` 表级模式实现、`keep=N` 轮转、`quick_check` 抽验、manifest 字段结构均未改；
- `scripts/data_copy_sweep.py` 未改（不在本次返工范围）；
- 未新增/修改任何生产库写入路径；未触碰红线三库（`store_str_minute_history.db` 等）。

## 二、改动文件与指纹

| 文件 | 改前 MD5（HEAD `fd74ae60`） | 改后 MD5 | 改后 size |
|---|---|---|---|
| `scripts/db_snapshot.py` | f6602442fbce88a6baee20386e8d4cf5 | `b531fd0c10409a0a8cf7d94653796a9b` | 26,527 B |
| `scripts/backup_scope_check.py` | 1c61b76b45305317431ec3313240cb28 | `6c0a1f78ad6a6e860d6944e6144bec9f` | 8,234 B |
| `scripts/dispatch_template.md` | 89ef3a67cd15a5c8d2004cd65a15c463 | `530f5e40543a1c309027768124919fd2` | 18,157 B |

patch：`patch-DS-DEV-728-api-compat-scope-gate.patch`（195 行 / 12,220 B / `57f42bfa5c54a2a50aae1e182b1f1ae5`），已在 `git archive HEAD` 的干净树上一遍 `git apply --check` 通过。

## 三必答声明

- **数据口径声明**：本轮全部验证在 `/tmp/dsdev728_ev` 沙箱自建库（`live.db`，三表 `t1`/`t2`/`other`）进行，所有快照、manifest、核查输出均在沙箱内生成；**未对任何生产库执行读以外的操作，未生成生产库快照，未写任何生产库**。不涉及复权口径（`adj_factor` / `level_tag`）改动。
- **指标来源声明**：本报告所有数字均由本次实际命令输出取得，逐条落盘于 `evidence/`（E1–E5）并在下方 Evidence Matrix 给出实算 size/MD5/mtime；无估算、无占位、无引用他人结论代替实测。基线数字（57 处调用点、9 passed、1 failed/8 passed）分别由静态 AST 扫描与 pytest 实跑复现。
- **未成交·未执行记录声明**：本轮**未执行**任何交易、下单、撮合或资金动作，未产生成交与持仓变更；**未执行**任何生产库写操作、未执行 `data/` 下文件改动、未执行红线三库的 `integrity_check`/`count(*)`/全表扫；未执行 `git add .` / `git add -A`；未在 PM 主仓构建前端。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `.venv/bin/python scripts/db_snapshot.py --selftest` | selftest 全部通过 R3a API 无理由照常产快照且 manifest 记 null R3b CLI 缺理由 rc 等于 2 且快照数不增 轮转 keep2 生效 | `evidence/E1-selftest.txt` | 1798563925 | 2851 | 5a98565112e312e50b241ddffcd89a5b |
| E2 | `.venv/bin/python /tmp/dsdev728_ev/callsite_scan.py` | db_snapshot.snapshot 调用点 57 处 位置参数最大 3 个 显式传 full_db_reason 为 0 处 修复前这 57 处全部抛 ValueError | `evidence/E2-callsites.txt` | 1798563930 | 4107 | 2be4a27e97165ce19f50584bcf7485e4 |
| E3 | `PYTHONPATH=scripts .venv/bin/python -m pytest tests/test_dsde289a_freshness_update.py -q` | 9 passed 修复前同一命令为 1 failed 8 passed 阻断 1 回归已消除 | `evidence/E3-regression.txt` | 1798563926 | 98 | ba016a1be12ec4d7db9c84e0a684767f |
| E4 | `.venv/bin/python scripts/backup_scope_check.py --snapshot full_20261230_010415.db --write-op` | 六组矩阵 写库单加 full 判 FAIL rc 等于 2 且已填理由不豁免 表级合规 PASS rc 等于 0 表级缺声明表 FAIL 非写库单 full 有理由 PASS | `evidence/E4-scope-check.txt` | 1798563930 | 1994 | 2d7b0cec6209486c66f39a5ba77614c5 |
| E5 | `.venv/bin/python /tmp/dsdev728_ev/e5.py` | CLI 缺理由 rc 等于 2 且不产快照 表级快照内容仅含 t1 t2 不含 other json 输出 verdict FAIL 且 write_op 为 true | `evidence/E5-cli-and-table-content.txt` | 1798563938 | 1318 | f8ed3485471ccbc8e8727c25fff49a93 |
| 解释器 | `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` | 3.14.10 | — | — | — | — |

## 五、反例门槛（派单 §三-B）逐条自证

| # | 反例输入（怎么造） | 期望行为 | 实测 |
|---|---|---|---|
| R1 | 写库单执行整库快照（`--write-op` + `mode=full`，且已填理由） | FAIL rc=2，理由不豁免 | ✅ E4 第 3 组 rc=2，reason 明示「已填 full_db_reason 但不豁免」 |
| R2 | 写库单表级快照但声明表清单缺一张 | FAIL rc=2，列出 missing | ✅ E4 第 2 组 rc=2，`missing=['t2']` |
| R3 | CLI 整库模式缺 `--full-db-reason` | rc=2 且不产快照 | ✅ E1 R3b、E5-a：rc=2，快照数 0→0 |
| R4 | API 层缺理由（存量调用点形态） | 不得抛异常，正常产快照 | ✅ E1 R3a、E2：快照数 0→1，manifest `full_db_reason=null` |
| R5 | 非写库单整库快照且有理由 | PASS（体积 < 1 GiB） | ✅ E4 第 4 组、E5-d：verdict PASS rc=0 |

## 六、残余风险与交接

1. **`--write-op` 是新增人工开关**：机械闸门依赖粗评方在写库单上确实传该开关。已把「写库单必带 `--write-op`」写进派单模板 §二-B 核查命令行，但该开关本身不能自证派单性质；建议 PM 在 §五 受理清单里加一条「写库单核查命令含 `--write-op`」。
2. **存量调用点仍会产出 `full_db_reason=null` 的整库快照**：这是向后兼容的必要代价（不阻断 20:00/21:45 定时链路）。若后续要把这 57 处也改为表级模式，属独立改造单，不在本单范围。
3. **本单未改 `data_copy_sweep.py`**：派单 §一 第 4 条若要求同步该文件，请 PM 在复核派单里明确，本轮按「返工只修两项阻断」执行。

## 七、交付物清单

- 交付件（本文件）：`虚拟团队/流转/交付-DS-DEV-728-写库备份改表级快照与派单模板-开发.md`（同批落 `虚拟团队/流转/` 根）
- patch：`patch-DS-DEV-728-api-compat-scope-gate.patch`
- 证据：`evidence/E1-selftest.txt`、`E2-callsites.txt`、`E3-regression.txt`、`E4-scope-check.txt`、`E5-cli-and-table-content.txt`
