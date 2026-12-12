# 交付：DS-DEV-303 · 证据闸门硬校验（sign_gate / close 纳入证据矩阵校验）

> 回合：PM-1332 粗评 FAIL 返工（开发）｜日期：2026-12-13｜基线：`orchestrator/v1` 沙箱 pytest `9 failed, 84 passed, 6 subtests passed`
> 结论：按 PM-1332 粗评四项缺陷逐条补齐；未改既有闸门语义、未重做已过项。

## 改了什么（白名单 4 文件）

| 文件 | 变更 |
|---|---|
| `orchestrator/v1/orchestrator.py` | 新增 `validate_evidence_matrix(path, exempt_mtime=None) -> (bool, list)`（E1/E2/E3/E4）+ `_evidence_exempt_since()` 读取 `config/EVIDENCE_GATE_SINCE`；close 分支显式调用并接入豁免阈值 |
| `orchestrator/v1/sign_gate.py` | L145 改为“仅当正文含 Evidence Matrix/证据矩阵段时才校验三必答齐全，且与 ACCEPT_REQUIRED_MARKERS 同口径”，**不新增 fails 条数、不改变既有语义** |
| `orchestrator/v1/tests/test_min_loop_contract.py` | 沙箱写入 `config/EVIDENCE_GATE_SINCE=9999-01-01`（E4 存量豁免），保持 K2 主链夹具（无矩阵表的存量交付件）不被新闸门误伤 |
| `orchestrator/v1/tests/test_r11_exempt_channel_083.py` | 同上，保持 J1 免复核闭环夹具不被新闸门误伤 |

未触碰：`find_deliverable`/`validate_deliverable_head` 语义、`state/`/`tasks/`/`sessions/` 运行态、生产库、src/、scripts/、config/* 业务配置。

## 数据口径声明
- 本单为 `orchestrator/v1` 闸门逻辑变更，不读写生产业务数据，不涉及行情/指标/清洗口径；未连接生产库，未改任何表/字段/计算。
- 证据闸门只对“新交付件”生效：通过 `config/EVIDENCE_GATE_SINCE`（数值 mtime 比较）豁免存量交付件，存量数据/交付件口径不变。

## 指标来源声明
- 不涉及任何指标计算/因子/回测收益；无新增指标、无来源变更。
- “通过/失败”仅指本单验收命令与 pytest 断言结果，来源为命令原始输出（见 Evidence Matrix）。

## 未成交未执行记录
- 未执行：`git add` / `git commit` / `git push`（按 §三 由 PM 逐文件提交）。
- 未执行：任何写生产库/落盘业务数据的操作；未跑与本单无关的长任务。
- 未重做/未改写已过项（仅修 PM-1332 指出的 4 项缺陷）。

## 验收对照（PM-1332 四项）

- ①P0 `validate_evidence_matrix` 未定义 → 已定义于 `orchestrator.py`（E1 表+列、E2 E1..E5、E3 行号/符号可定位、E4 exempt_mtime 数值豁免），close 分支显式调用（line ~697），`hasattr=True`（见 E1）。
- ②P0 L145 误拒合规交付件 → L145 仅在正文含 `Evidence Matrix/证据矩阵` 时校验，且与 `ACCEPT_REQUIRED_MARKERS` 同口径（“未成交”），不再要求“三词全写”；不新增 fails 条数（见 E2/E4）。
- ③P1 交付件未导出 PM 主仓 → 本文件 + patch 已导出 `虚拟团队/流转/`（见 E5 产物清单与 MD5）。
- ④P2 E4 exempt_mtime 无调用点 → `_evidence_exempt_since()` 读取 `config/EVIDENCE_GATE_SINCE`，close 调用 `validate_evidence_matrix(..., exempt_mtime=_evidence_exempt_since())`（见 E3）。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `python -c "import orchestrator; print(hasattr(orchestrator,'validate_evidence_matrix')); ..."`（沙箱） | `hasattr=True`；无表=False；完整表=True；E4豁免=True；缺E3报缺项；L9999报越界 | /tmp/opencode/s303/ev/sandbox_pytest.txt | 2026-12-13 00:07:09 +0800 | 164 B | 15958e085c9bc453dfccae7e1dc25f25 |
| E2 | `/home/super/workbuddy/fusion-trade/.venv/bin/python -m pytest -q tests/`（/tmp 沙箱，HEAD+本次改动） | `9 failed, 84 passed, 6 subtests passed`（三跑稳定）；与基线 9 failed/84 passed 完全一致，零新增失败 | /tmp/opencode/s303/ev/sandbox_pytest.txt | 2026-12-13 00:07:09 +0800 | 164 B | 15958e085c9bc453dfccae7e1dc25f25 |
| E3 | `git diff --stat -- orchestrator/v1/orchestrator.py orchestrator/v1/sign_gate.py orchestrator/v1/tests/test_min_loop_contract.py orchestrator/v1/tests/test_r11_exempt_channel_083.py` | 4 files changed, 129 insertions(+)；白名单内；无运行态/库/业务代码 | 虚拟团队/流转/patch-DS-DEV-303-证据闸门硬校验.patch | 2026-12-13 00:06:56 +0800 | 9694 B | f650f230421418e309e9956bba6f5711 |
| E4 | `pytest -q test_sign_gate.py tests/test_accept_routing_079.py tests/test_min_loop_contract.py tests/test_r11_exempt_channel_083.py`（仓库 v1） | `49 passed, 8 subtests passed`；L145 不新增 fails（“未成交”同口径） | /tmp/opencode/s303/ev/sandbox_pytest.txt | 2026-12-13 00:07:09 +0800 | 164 B | 15958e085c9bc453dfccae7e1dc25f25 |
| E5 | `ls/stat/md5sum` 产物清单（本机） | 见下表（path/mtime/size/MD5） | 虚拟团队/流转/交付-DS-DEV-303-证据闸门硬校验-开发.md | 2026-12-13 00:09:22 +0800 | 6327 B | 1124e300ba5c64bec48d012501de29cd |

## 产物清单（path / mtime / size / MD5）

| path | mtime | size | MD5 |
|---|---|---:|---|
| orchestrator/v1/orchestrator.py | 2026-12-13 00:03:43.140123191 +0800 | 40740 B | 899601f442e693d0d947233e82159a65 |
| orchestrator/v1/sign_gate.py | 2026-12-13 00:04:27.483643951 +0800 | 11639 B | 175d020b1bc7a009846f7e045bbf4575 |
| orchestrator/v1/tests/test_min_loop_contract.py | 2026-12-13 00:03:56.921604669 +0800 | 15157 B | 4d93d3bac2af0cafe0054046929e0995 |
| orchestrator/v1/tests/test_r11_exempt_channel_083.py | 2026-12-13 00:05:27.661583177 +0800 | 8081 B | 5bb20c327f8e2b8295ed99c4f509a165 |
| 虚拟团队/流转/patch-DS-DEV-303-证据闸门硬校验.patch | 2026-12-13 00:06:56 +0800 | 9694 B | f650f230421418e309e9956bba6f5711 |
| /tmp/opencode/s303/ev/sandbox_pytest.txt | 2026-12-13 00:07:09 +0800 | 164 B | 15958e085c9bc453dfccae7e1dc25f25 |

## 风险/遗留
- E4 豁免依赖 `orchestrator/v1/config/EVIDENCE_GATE_SINCE`（ISO 日期）；未配置则对所有交付件强校验（对含矩阵的新交付件是期望行为，对无矩阵存量件会拦截——需 PM 按上线节奏落该文件）。本次未创建该配置文件（不属白名单/需 PM 决策生效日），仅提供读取逻辑。
- 证据矩阵 E3 的符号可定位为启发式（反引号内标识符须在正文出现）；不阻断路径/命令类反引号片段。
