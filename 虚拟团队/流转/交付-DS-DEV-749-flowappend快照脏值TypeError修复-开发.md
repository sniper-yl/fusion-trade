# 交付：DS-DEV-749 · flowappend 快照脏值 TypeError 修复（开发）

> **单号**：DS-DEV-749（#791）｜**承接角色**：dev｜**attempt**：2
> **patch**：`虚拟团队/流转/patch-DS-DEV-749-flowappend快照脏值TypeError修复.patch`（11,446 B / MD5 9a2e08536f01b8c973a749d060b3c4b6）
> **任务性质**：运行时脚本缺陷修复 + 新增沙箱单测
> **完成状态**：修复完成，6 条阻塞判据（A1–A3 + R1–R3）自检通过，生产三文件字节未变。

## 一、根因与修复

- 根因：`load_snapshot()` 直接把 `.flow_snapshot.json` 整体读入，生产快照存在脏条目 `744: {"status": "已派发", "updated": ...}`；diff 循环 `old_s in VALID` 对 dict 取成员触发 `TypeError: unhashable type: 'dict'`，脚本每次正常路径必崩。
- 修复（仅 `scripts/flow_append.py`）：
  1. `load_snapshot()` 逐条归一：str 原样校验；dict 取 `value.get("status")` 且须在 `VALID`；非法/缺失/非 str/dict 值丢弃并打印 `WARN 快照条目归一`；顶层非对象/不可读按空基线 fail-soft。
  2. `save_snapshot()` 只写受控状态字符串，返回归一后快照；脚本运行后快照全部 value 为 str。
  3. diff/append 行格式、`VALID` 词表与 `parse_index()` 解析逻辑均未改；路径改由 `FT_FLOW_INDEX` / `FT_FLOW_FLOW` / `FT_FLOW_SNAP` 环境变量注入，生产默认路径不变。

## 二、验收结果

- A1（阻塞，≥2）：`dirty or dict` → 4 passed；脏 dict 归一为状态参与 diff，WARN 落盘，非法/非 str 值丢弃。
- A2（阻塞，≥2）：`append or idempotent or diff` → 7 passed；首次运行按五列格式追加流水并含 `→`，二次运行输出「无状态变化，流水未追加。」且流水字节不变。
- A3（阻塞，≥1）：`snapshot or save or baseline` → 3 passed；任何运行后快照 value 全为 str，`--snapshot` 基线模式仍只写快照不追加流水。
- R2（阻塞）：`invalid` → 2 passed；非法脏值不复活，不写入流水/快照。
- R1（阻塞）：生产 `虚拟团队/流转/.flow_snapshot.json`、`01-任务变更流水.md`、`00-任务闭环索引.md` 开跑前/交付前 MD5 三对全等（见下）。
- R3（阻塞）：`VALID` 定义行、五列追加行格式、`parse_index()` 解析段与 HEAD 逐字一致（`R3_OK`）。

### 生产三文件 MD5 前后对照（均未触碰）

| 文件 | 开跑前 MD5 | 交付前 MD5 |
|---|---|---|
| `虚拟团队/流转/.flow_snapshot.json` | `420ec176f2d3b2351e4e38d4d6ee7766` | `420ec176f2d3b2351e4e38d4d6ee7766` |
| `虚拟团队/流转/01-任务变更流水.md` | `89525e2ee13d96fa5c815dc4b855083a` | `89525e2ee13d96fa5c815dc4b855083a` |
| `虚拟团队/流转/00-任务闭环索引.md` | `5c4803d39cf57c9f454e352cc84bfd56` | `5c4803d39cf57c9f454e352cc84bfd56` |

## 三、必答声明

- **数据口径声明**：改动仅涉及 `scripts/flow_append.py` 与新增测试；测试全程 tempfile 沙箱并通过环境变量注入路径，未读写生产主表/流水/快照；未写生产库 / `data/`；生产三文件保持原字节（含已知脏条目 `744`，按要求不手改，由修复后的脚本加载时自然归一）。
- **指标来源声明**：A1–A3、R2 结果取自 `orchestrator/v1/tests/test_dev749_flow_append.py` 的 pytest 输出；R1 取自三文件 MD5 对照；R3 取自当前文件与 `git show HEAD:scripts/flow_append.py` 的逐行对照。
- **未成交·未执行记录声明**：本单为本地脚本修复，不涉及实盘委托/成交，无未执行交易记录需补记。

## 四、交付物与边界

- patch：`patch-DS-DEV-749-flowappend快照脏值TypeError修复.patch`，仅含 `scripts/flow_append.py`（改）与 `orchestrator/v1/tests/test_dev749_flow_append.py`（新增），已对 HEAD 基线临时树 `git apply --check` 通过；未执行 `git add/commit/stash`。
- 验收命令清单：`虚拟团队/流转/_queue/outbox/DS-DEV-749.2/验收命令清单.json`（同稿副本 `虚拟团队/流转/_evidence/DS-DEV-749/commands.json`）。
- 证据目录：`虚拟团队/流转/_evidence/DS-DEV-749/`（各判据 stdout 留痕、`matrix.md`、命令清单）。
- 生产快照脏值保持原样未手改；索引/流水文件未改；其他脚本与策略线文件未动。

## Evidence Matrix

<!-- evidence_gen:v1 rows=6 fp=86dcb1a43b0f9f9db7b2a9bd91f74a8c -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | .venv/bin/python -m pytest orchestrator/v1/tests/test_dev749_flow_append.py -q -k "dirty or dict" | [A1] rc=0，1.5s，首行：.... [100%] | 虚拟团队/流转/_evidence/DS-DEV-749/A1.txt | 1798820167 | 247 | be12392066010ffbf91c7e4bb0f08272 |
| E2 | .venv/bin/python -m pytest orchestrator/v1/tests/test_dev749_flow_append.py -q -k "append or idempotent or diff" | [A2] rc=0，1.9s，首行：....... [100%] | 虚拟团队/流转/_evidence/DS-DEV-749/A2.txt | 1798820169 | 248 | cec2febca1d48bad6daf17730b2f0474 |
| E3 | .venv/bin/python -m pytest orchestrator/v1/tests/test_dev749_flow_append.py -q -k "snapshot or save or baseline" | [A3] rc=0，1.4s，首行：... [100%] | 虚拟团队/流转/_evidence/DS-DEV-749/A3.txt | 1798820171 | 262 | bdb6692de003c88fee5992bf4033f93e |
| E4 | .venv/bin/python -c "import hashlib,pathlib; fs={'虚拟团队/流转/.flow_snapshot.json':'420ec176f2d3b2351e4e38d4d6ee7766','虚拟团队/流转/01-任务变更流水.md':'89525e2ee13d96fa5c815dc4b855083a','虚拟团队/流转/00-任务闭环索引.md':'5c4803d39cf57c9f454e352cc84bfd56'}; got={f:hashlib.md5(pathlib.Path(f).read_bytes()).hexdigest() for f in fs}; assert got==fs,(got,fs); print('R1_PROD_MD5_BEFORE_AFTER_EQ'); [print(f,got[f]) for f in sorted(fs)]" | [R1] rc=0，0.1s，首行：R1_PROD_MD5_BEFORE_AFTER_EQ | 虚拟团队/流转/_evidence/DS-DEV-749/R1.txt | 1798820171 | 763 | ffd489279c77cdef4c9c9114180e27b4 |
| E5 | .venv/bin/python -m pytest orchestrator/v1/tests/test_dev749_flow_append.py -q -k invalid | [R2] rc=0，1.1s，首行：.. [100%] | 虚拟团队/流转/_evidence/DS-DEV-749/R2.txt | 1798820172 | 239 | d4a165f62872a8bd8646ec396dbec511 |
| E6 | .venv/bin/python -c "import subprocess,pathlib; old=subprocess.check_output(['git','show','HEAD:scripts/flow_append.py'],text=True); new=pathlib.Path('scripts/flow_append.py').read_text(encoding='utf-8'); ol=next(l for l in old.splitlines() if l.startswith('VALID = ')); nl=next(l for l in new.splitlines() if l.startswith('VALID = ')); assert ol==nl; of=[l for l in old.splitlines() if '状态变化：' in l]; nf=[l for l in new.splitlines() if '状态变化：' in l]; assert of==nf,(of,nf); oseg=old[old.index('def parse_index'):old.index('def load_snapshot')]; nseg=new[new.index('def parse_index'):new.index('def _norm_snapshot_value')]; assert oseg==nseg; print('R3_OK valid/fmt/parse_index unchanged')" | [R3] rc=0，0.1s，首行：R3_OK valid/fmt/parse_index unchanged | 虚拟团队/流转/_evidence/DS-DEV-749/R3.txt | 1798820172 | 786 | f76eb6fbcf45ce199e13cb58887a0285 |
| 解释器 | .venv/bin/python -V | Python 3.14.10（rc=0） | 虚拟团队/流转/_evidence/DS-DEV-749/env.txt | 1798820179 | 15 | b701ed1bd823fffa52594f323a9e488e |

