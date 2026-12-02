# 交付：DS-DE-254 · daily-chain 前置门：postclose 未就绪不进入 S1

> **单号**：DS-DE-254（索引 #530 / 派发回合 PM-877）　**线别**：系统线
> **执行**：DE 会话落 S0b 块（10:2x）＋ **PM 修接线缺陷并收尾文档**（10:4x，续 PM-886 代办模式，用户既定裁定）
> **性质**：编排链配置（零代码）　**状态**：✅ 交付完毕，待 R11（DS-QA-173）

## §一 改动（仅 `config/daily_chain.yaml`）

| # | 项 | 内容 | 落地方 |
|---|---|---|---|
| 1 | S0b 块 | `- id: "S0b_postclose_ready"`／cmd=`.venv/bin/python scripts/dsde231_postclose_refresh.py --check-only`／depends_on=[S0_upstream_arrival]／must_run=false | DE |
| 2 | **接线修复（关键）** | `S1_daily_increment.depends_on` 由 `[S0_upstream_arrival]` → `[S0_upstream_arrival, S0b_postclose_ready]` | **PM** |

### 接线缺陷实录（为何必须有第 2 项）

DE 版仅按派单字面加了 S0b 块，但 `run_daily_chain.py` L358-364 的阻断**只经 depends_on 传播**：S1 原依赖不含 S0b → S0b 失败（check-only rc=1）时 **S1 照跑**——假门。PM 复核实测 depends 表坐实（`data/dsde254/s0b_gate_verification.txt`）。
**PM 责任认领**：派单-254 §范围给了 S0b 块规格，未明示「S1.depends_on 增挂 S0b」，规格不完备为根因之一；已在 PM-888 台账登记。

## §二 阻断语义验证（静态+探针，未跑链）

- rc≠0 → `status:"failed"`（L254）；下游含该依赖且非 must_run → `skipped`（L360-364）→ S2/S3/S7 连锁 skip → S4 体检单/S5 告警 must_run=true 照常执行（失败可见不回退）。
- 探针：当前库 `--check-only` 实测 **rc=1**（`[NOT_READY] 0/0<5000`）——若今晚 20:40 前 adj 仍不就绪，链将 S1 起全 skip 并进告警，不再带病入库。
- 取证：`data/dsde254/s0b_gate_verification.txt`（depends 全表+探针日志+代码引文+库 md5）、`daily_chain_yaml_final.txt`。

## §三 三必答

- **数据口径**：未动任何表/清洗/阈值；S1~S7 命令与参数零改动，仅加 S0b 前置门与其接线。
- **指标来源**：就绪判定复用 DS-DE-249 就绪门（`ADJ_READY_MIN=5000`，QA-171 复核在案），无新口径。
- **未执行处理**：未跑 `run`（避免今晚前误触发写库）；未改 run_daily_chain.py/timer/unit；未 sudo。今晚 20:40 为首次实战，结果归 DS-DE-253 值守 E5 验收。

## §四 边界与隔离

✅ 改动仅 `config/daily_chain.yaml`。❌ 未碰链脚本/其他配置/库（md5 `f292179a…` 未变）。`config/daily_chain.yaml` 此前**从未入 git**（P0 入库缺口）→ 随本回合首次入库。

## §五 事故注记（如实）

DE 原"交付件"＝派单件拷贝（第五例失真模式）；`data/dsde254/` 未落；DE-259 未写——本交付件为 PM 代办重写。

**台账**：本回合 **DE-259**（PM 代执行署名，落盘前 grep=0 自证）。

*PM 代办 · 2026-12-02 · DE-259/PM-888 · DS-DE-254 · S0b 门+接线完整 · 探针 rc=1 实证阻断路径可达 · 零跑链零写库 · daily_chain.yaml 首入库 · 待 R11 DS-QA-173（预取结案 PM-879）*
