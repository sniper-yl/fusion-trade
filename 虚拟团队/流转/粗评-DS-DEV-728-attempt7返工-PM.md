# 粗评：DS-DEV-728 · 写库备份改表级快照（attempt 7 返工受理 + 粗评）· PM

> **单号** DS-DEV-728（#745）｜**回合** PM-1755（2026-12-30）
> **被评交付**：outbox `DS-DEV-728.7`（交付 8,589 B/`ce23bde2…`、patch 12,220 B/`57f42bfa…`、证据 E1–E5）
> **受理补正项**：无

## A 段（粗评自查）

| 项 | 判定 | 依据 |
|---|---|---|
| 证据复现 | ✅ | PM 亲跑：E1 selftest rc=0（R3a API 兼容 + R3b CLI 拒绝 + keep=2 轮转）；E3 `PYTHONPATH=scripts pytest tests/test_dsde289a_freshness_update.py` 9 passed（阻断 1 回归消除）；E4/E5 三反例沙箱复现（见下） |
| 反例门槛 | ✅ | R1 写库单+full → FAIL rc=2 且 `full_db_reason` 填了不豁免（reason 明示「已填…但不豁免」）；R2 表级缺声明表 → FAIL rc=2 `missing=['t2']`；R3 CLI 无理由 → rc=2 产 0 快照；R4 API 无理由 → 正常产快照 manifest `full_db_reason=null`（E1+调用点 57 处扫描）；R5 非写库单 full 有理由 → PASS |
| 证据溯源 | ✅ | E1–E5 七列齐全（命令/输出/路径/mtime/size/MD5），解释器行 3.14.10，三必答齐全；Evidence Matrix 精确标题（形式两项已补，实质未动，符合 05 §十二 口径） |
| 边界（§二） | ✅ | patch 干净 HEAD（`fd74ae60` archive）一遍 `apply --check` rc=0，应用后三件 MD5 = 交付自述 = 主树现状（`b531fd0c…`/`6c0a1f78…`/`530f5e40…`）；未触碰 `data_copy_sweep.py`、`data/`、纲领正文 |
| 判据 C1–C5 | ✅ | C1 表级正确性（selftest 表集合/行数/恢复）；C2 体积（沙箱全过、WARN 路径在）；C3 整库强制理由（CLI 层）；C4 轮转 keep=2 + 红线 0 命中；C5 粗评工具四态全过 |

## B 段（产品视角）

- API/CLI 两层拆分符合「兼容存量 57 调用点 + 新单闸门」的治理意图：20:00 dsde155 / 21:45 freshness / 周一 slde147 链路不受 API 层打断，写库单由 `--write-op` 机械闸门拦截，R1 反例已亲测不豁免。
- 派单模板 §二-B/§三-B 已同步 `--write-op` 语义，粗评方按模板核查命令执行即可；残余风险（模板依赖人工传开关）由模板核查行兜底，另在 734 C7 三处一致中复核。
- DS-QA-368 两项阻断逐项闭环：阻断 1（API 强制打断存量）→ 强制点移 CLI 层；阻断 2（写库闸门未实现）→ `write_op=True + mode=full` 先判 FAIL。

## 结论

**粗评通过（可派 R11）**。派 DS-QA-370 R11 独立复核本返工件；`--write-op` 一项为新增人工开关，R11 须独立核实四组矩阵与 CLI/API 分层回归。

## 给下一轮指令

派 DS-QA-370 R11 独立复核 DS-DEV-728 attempt 7（#757）：独立复跑 E1–E5 + R1–R5 + 4 条反例，核 API/CLI 分层与模板 §二-B 同步；通过后本单结案入库（三件逐文件点名）。
