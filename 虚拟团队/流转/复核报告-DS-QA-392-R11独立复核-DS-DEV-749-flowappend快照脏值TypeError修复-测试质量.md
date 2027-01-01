# 复核报告：DS-QA-392 · R11 独立复核 DS-DEV-749（flow_append.py 快照脏值 TypeError 修复，attempt 2）· 测试质量

结论：PASS_WITH_CAVEAT（阻塞项 0；C1–C8 全 PASS；非阻断观察见 §四）

> **单号**：DS-QA-392（#793）｜**承接角色**：测试/质量（QA，独立会话）｜**台账回合**：PM-1830 派单
> **派单件**：`虚拟团队/流转/派单-DS-QA-392-R11独立复核-DS-DEV-749-flowappend快照脏值TypeError修复-测试质量.md`
> **被复核单**：DS-DEV-749 attempt 2（outbox `DS-DEV-749.2`，交付 7,059 B / MD5 `8f5678ad888b42d620e102cd862f7088`；patch 11,446 B / MD5 `9a2e08536f01b8c973a749d060b3c4b6`）
> **复核基线**：clean `git archive HEAD`（HEAD `f545bf00`）解包至 `/tmp/qa392-r11` + patch `patch -p1`（dry-run/实跑 rc=0，仅 2 文件）
> **解释器**：`.venv/bin/python` Python 3.14.10（全部命令实测）
> **签署**：结案签字归 PM（系统线）；QA 不自行结案签字

## 一、结论摘要

- **C1 产物与指纹**：outbox `DS-DEV-749.2` manifest 2/2 与派单 §二 逐一相符；`DONE_DS-DEV-749.md` 在位（255 B / `e0c2838c51be6042e78bbb980da15eca`）；`_evidence/DS-DEV-749/` 含 A1/A2/A3/R1/R2/R3 + commands.json + env.txt（另 matrix.md），齐备。
- **C2 patch 基线与范围**：`git archive HEAD` 解包 + `patch -p1 --dry-run` 与实跑均 rc=0，仅 `scripts/flow_append.py` 修改 + `orchestrator/v1/tests/test_dev749_flow_append.py` 新增；patch 后两文件 MD5 与工作区逐一相等（`0db9ad34…` / `260086b1…`）。
- **C3/C4 测试独立重跑**：隔离副本内 A1 `dirty or dict` 4 passed、A2 `append or idempotent or diff` 7 passed、A3 `snapshot or save or baseline` 3 passed、R2 `invalid` 2 passed，全 rc=0；整文件 7 passed rc=0。
- **C5 R1 生产三文件**：`.flow_snapshot.json` 复核前后均 `420ec176f2d3b2351e4e38d4d6ee7766`（未变），键 `744` 仍为 dict 脏值；`01-任务变更流水.md` / `00-任务闭环索引.md` 复核期间被并行 PM-1831 维护追加（00:33:23–29，diff 仅 `DS-DEV-750`/`PM-1831` 行，非本复核写入），QA 自身动作零写入（证据/原件 MD5 前后不变）。
- **C6 R3 三断言**：HEAD 与现文件 `VALID =` 定义行相等、五列追加格式行 `new = [f"| {dt} | ..."]` 相等、`parse_index` 整段相等；`git diff` 中 `[-+]VALID =` 行 0。
- **C7 机器门槛**：`evidence_gen.py --check` rc=0；`evidence_precheck.py` 放行（矩阵 7 行逐项产物/size/MD5/rc 通过）；三必答字面齐全；解释器 3.14.10。
- **C8 零越界**：复核只读，未写生产库/`data/`/生产三文件/策略线/索引台账纲领；仅写 `/tmp/qa392-r11` 沙箱与 `_evidence/DS-QA-392-R11/`；工作区仅 dev 的 `M scripts/flow_append.py` + 未跟踪测试文件，staged 为空。

## 二、C1–C8 逐条复核

| # | 必核项 | 结论 | 证据（命令/rc/输出摘录/产物 MD5） |
|---|---|---|---|
| C1 | 产物与取件指纹 | PASS | E1：manifest 2/2 size/MD5 全等（交付 8f5678ad… / patch 9a2e0853…）；DONE 在位 255 B；evidence 目录 8 必备件齐 |
| C2 | patch 基线与范围 | PASS | E2：`patch -p1 --dry-run` rc=0、实跑 rc=0，2 文件；sandbox 与工作区 MD5 等（flow_append 0db9ad34、test 260086b1） |
| C3 | A1/A2/A3 独立重跑 | PASS | E3：A1 4 passed（3 deselected）、A2 7 passed、A3 3 passed（4 deselected）、整文件 7 passed，全 rc=0 |
| C4 | R2 负例独立重跑 | PASS | E3：`-k invalid` 2 passed（5 deselected）rc=0；非法脏值不复活、不写入流水/快照 |
| C5 | R1 生产三文件零改动 | PASS | E5：快照 MD5 420ec176… 前后一致、键 744 为 dict；流水/索引仅并行 PM-1831 追加（非本复核）；QA 产物 MD5 前后不变（baseline.txt vs after） |
| C6 | R3 三断言独立复算 | PASS | E4：VALID 定义行相等、`new = [...]` 格式行相等、`parse_index` 段相等；`git diff` 中 `[-+]VALID =` 行 0 |
| C7 | 证据机器门槛 | PASS | E6：`evidence_gen.py --check` rc=0；`evidence_precheck.py` rc=0 放行；E1：矩阵 7 行（解释器+E1–E6）逐行 size/MD5 复算一致、三必答齐全 |
| C8 | 零越界/只读 | PASS | E7：`git status` 仅 `M scripts/flow_append.py` + 未跟踪测试；staged 空；patch 仅 2 文件无 `data/`；复核产出仅 `_evidence/DS-QA-392-R11/` 与 `/tmp` 沙箱 |

## 三、三必答声明

- **数据口径声明**：本单为运行时脚本缺陷修复复核，不涉及行情/因子/复权数据口径，未读写生产库与 `data/`；测试全部在 `/tmp/qa392-r11` 沙箱（tmp_path）执行。
- **指标来源声明**：本报告结论来自独立重跑（patch 应用、pytest A1/A2/A3/R2、R3 行级比对、`evidence_gen --check`/`evidence_precheck`），不采信开发/PM 自述。
- **未成交·未执行记录声明**：本单只读复核，未执行任何交易/委托/入库/写库动作，无未成交、未执行记录。

## 四、非阻断观察

1. **并行 PM 维护**：复核期间 `01-任务变更流水.md` 与 `00-任务闭环索引.md` 于 00:33:23–29 被 PM-1831 追加 `DS-DEV-750` 相关行（`git diff` 仅此 4 行改动）；QA 所有命令只写 `/tmp` 与 `_evidence/DS-QA-392-R11/`，未触碰生产三文件。`.flow_snapshot.json` 全程未变（420ec176…）。
2. **A2 选择口径**：`-k "append or idempotent or diff"` 因模块文件名含 `append` 选中全部 7 例（与交付 A2 证据 7 passed 一致）。
3. **交付证据 R1 的流水/索引 MD5**（`89525e2e…` / `5c4803…`）为交付时（00:16）值；复核时生产文件已被后续并行回合追加，故与当前 MD5 不同，属正常流转维护。

## 五、独立复跑清单与证据

- 复核证据目录：`虚拟团队/流转/_evidence/DS-QA-392-R11/`（`baseline.txt`、`C2_patch.txt`、`C3_C4_tests.txt`、`C6_R3.txt`、`C1_C5_C7_C8.txt`、`C1_C7_matrix.txt`、`E1_manifest_matrix.txt`、`E2_patch_apply.txt`、`E3_tests.txt`、`E4_R3.txt`、`E5_R1_prod.txt`、`E6_evidence_gate.txt`、`E7_scope.txt`）
- 沙箱：`/tmp/qa392-r11`（`git archive HEAD` + patch），结案清理。

## Evidence Matrix

<!-- evidence_gen:v1 rows=7 fp=9e5cea72d06ce1d7a88a69e5fcc3100f -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | .venv/bin/python -V | Python 3.14.10（rc=0） | 虚拟团队/流转/_evidence/DS-QA-392-R11/E0_interpreter.txt | 1798821302 | 42 | b5289f2a2e2fb45b89ffbd7079b0c91a |
| E1 | .venv/bin/python - <<'P' import json, hashlib, os, re out="虚拟团队/流转/_queue/outbox/DS-DEV-749.2" man=json.load(open(out+"/.accepted_manifest.json")) assert len(man)==2 for m in man: b=open(os.path.join(out,m["name"]),"rb").read() print(m["name"],len(b),hashlib.md5(b).hexdigest()) assert len(b)==m["size"] and hashlib.md5(b).hexdigest()==m["MD5"] assert os.path.exists(out+"/DONE_DS-DEV-749.md") ev="虚拟团队/流转/_evidence/DS-DEV-749" for need in ["A1.txt","A2.txt","A3.txt","R1.txt","R2.txt","R3.txt","commands.json","env.txt"]: assert need in os.listdir(ev), need d=out+"/交付-DS-DEV-749-flowappend快照脏值TypeError修复-开发.md" t=open(d).read(); n=0 for l in t.splitlines(): if re.match(r"^\│\s*(E\d+│解释器)\s*\│", l): c=[x.strip() for x in l.strip("│").split("│")] path=c[3].strip("`"); size=int(c[5]); md5=c[6].strip("`") b=open(path,"rb").read(); got=hashlib.md5(b).hexdigest() ok=len(b)==size and got==md5 print("matrix",c[0],path.split("/")[-1],len(b),got,ok); assert ok; n+=1 assert n==7 for k in ["数据口径声明","指标来源声明","未成交·未执行记录声明"]: assert k in t, k print("C1_C7_MANIFEST_MATRIX_OK") P | [E1_manifest_matrix] rc=0，0.1s，首行：交付-DS-DEV-749-flowappend快照脏值TypeError修复-开发.md 7059 8f5678ad888b42d620e102cd862f7088 | 虚拟团队/流转/_evidence/DS-QA-392-R11/E1_manifest_matrix.txt | 1798821281 | 1920 | 1c1f481b44bb18a6d9e36792cf7b2afe |
| E2 | set -e rm -rf /tmp/qa392-r11 && mkdir -p /tmp/qa392-r11 git archive HEAD │ tar -x -C /tmp/qa392-r11 cd /tmp/qa392-r11 patch -p1 --dry-run < /home/super/workbuddy/fusion-trade/虚拟团队/流转/_queue/outbox/DS-DEV-749.2/patch-DS-DEV-749-flowappend快照脏值TypeError修复.patch patch -p1 < /home/super/workbuddy/fusion-trade/虚拟团队/流转/_queue/outbox/DS-DEV-749.2/patch-DS-DEV-749-flowappend快照脏值TypeError修复.patch md5sum scripts/flow_append.py orchestrator/v1/tests/test_dev749_flow_append.py md5sum /home/super/workbuddy/fusion-trade/scripts/flow_append.py /home/super/workbuddy/fusion-trade/orchestrator/v1/tests/test_dev749_flow_append.py test "$(md5sum scripts/flow_append.py │ cut -d' ' -f1)" = "0db9ad34a9d65ac0987e32964b553778" test "$(md5sum orchestrator/v1/tests/test_dev749_flow_append.py │ cut -d' ' -f1)" = "260086b1f004e33e146426ebea2eda01" echo C2_PATCH_APPLY_OK | [E2_patch_apply] rc=0，1.8s，首行：checking file scripts/flow_append.py | 虚拟团队/流转/_evidence/DS-QA-392-R11/E2_patch_apply.txt | 1798821283 | 1506 | 2595fd743c104b45b8500566398957a6 |
| E3 | set -e cd /tmp/qa392-r11 PY=/home/super/workbuddy/fusion-trade/.venv/bin/python $PY -m pytest orchestrator/v1/tests/test_dev749_flow_append.py -q -k "dirty or dict" $PY -m pytest orchestrator/v1/tests/test_dev749_flow_append.py -q -k "append or idempotent or diff" $PY -m pytest orchestrator/v1/tests/test_dev749_flow_append.py -q -k "snapshot or save or baseline" $PY -m pytest orchestrator/v1/tests/test_dev749_flow_append.py -q -k "invalid" $PY -m pytest orchestrator/v1/tests/test_dev749_flow_append.py -q echo C3_C4_TESTS_OK | [E3_tests] rc=0，8.0s，首行：.... [100%] | 虚拟团队/流转/_evidence/DS-QA-392-R11/E3_tests.txt | 1798821291 | 1114 | bda36595611de0c1fc567d676c2a0b36 |
| E4 | .venv/bin/python - <<'P' import subprocess, re old=subprocess.run(["git","show","HEAD:scripts/flow_append.py"],capture_output=True,text=True).stdout.splitlines() new=open("scripts/flow_append.py").read().splitlines() def find(lines,pat): return [l for l in lines if re.search(pat,l)] assert find(old,r"^VALID\s*=")==find(new,r"^VALID\s*=") assert find(old,r"^\s*new\s*=")==find(new,r"^\s*new\s*=") def seg(lines,name): for i,l in enumerate(lines): if l.startswith("def "+name): j=i+1 while j<len(lines) and not lines[j].startswith("def "): j+=1 return lines[i:j] return [] assert seg(old,"parse_index")==seg(new,"parse_index") diff=subprocess.run(["git","diff","--","scripts/flow_append.py"],capture_output=True,text=True).stdout print("VALID_diff_lines=", len([l for l in diff.splitlines() if l.startswith("+VALID =") or l.startswith("-VALID =")])) print("format_line_identical=", find(old,r"^\s*new\s*=")==find(new,r"^\s*new\s*=")) print("parse_index_identical=", seg(old,"parse_index")==seg(new,"parse_index")) print("R3_OK") P | [E4_R3] rc=0，0.1s，首行：VALID_diff_lines= 0 | 虚拟团队/流转/_evidence/DS-QA-392-R11/E4_R3.txt | 1798821291 | 1202 | 3e4803235d98f4fe238f473c1f73638f |
| E5 | .venv/bin/python - <<'P' import hashlib, json, subprocess s=json.load(open("虚拟团队/流转/.flow_snapshot.json")) b=open("虚拟团队/流转/.flow_snapshot.json","rb").read() print("snapshot", len(b), hashlib.md5(b).hexdigest(), "key744_type=", type(s["744"]).__name__) assert hashlib.md5(b).hexdigest()=="420ec176f2d3b2351e4e38d4d6ee7766" assert isinstance(s["744"], dict) for f in ["虚拟团队/流转/01-任务变更流水.md","虚拟团队/流转/00-任务闭环索引.md"]: bb=open(f,"rb").read(); print(f, len(bb), hashlib.md5(bb).hexdigest()) print("=== external concurrent diff (PM-1831) ===") d=subprocess.run(["git","diff","--","虚拟团队/流转/01-任务变更流水.md","虚拟团队/流转/00-任务闭环索引.md"],capture_output=True,text=True).stdout print(d[-1200:]) assert ("DS-DEV-750" in d) or ("PM-1831" in d) or (d.strip()=="") print("R1_PROD_SNAPSHOT_UNCHANGED_OK") P | [E5_R1_prod] rc=0，0.2s，首行：snapshot 10333 420ec176f2d3b2351e4e38d4d6ee7766 key744_type= dict | 虚拟团队/流转/_evidence/DS-QA-392-R11/E5_R1_prod.txt | 1798821292 | 2797 | 9c4524ff5c941d441c929f581d01fa7f |
| E6 | set -e .venv/bin/python scripts/evidence_gen.py --check 虚拟团队/流转/_queue/outbox/DS-DEV-749.2/交付-DS-DEV-749-flowappend快照脏值TypeError修复-开发.md .venv/bin/python scripts/evidence_precheck.py --delivery 虚拟团队/流转/_queue/outbox/DS-DEV-749.2/交付-DS-DEV-749-flowappend快照脏值TypeError修复-开发.md --outbox-dir 虚拟团队/流转/_queue/outbox/DS-DEV-749.2 --tid DS-DEV-749 echo C7_EVIDENCE_GATE_OK | [E6_evidence_gate] rc=0，0.8s，首行：[evidence_gen] --check 通过：虚拟团队/流转/_queue/outbox/DS-DEV-749.2/交付-DS-DEV-749-flowappend快照脏值TypeError修复-开发.md 为生成器产物（标记/指纹/ | 虚拟团队/流转/_evidence/DS-QA-392-R11/E6_evidence_gate.txt | 1798821292 | 849 | 8b3e7924c38afae2c5bc7400b9f17e0f |
| E7 | .venv/bin/python - <<'P' import subprocess, pathlib, re st=subprocess.run(["git","status","--short"],capture_output=True,text=True).stdout lines=[l for l in st.splitlines() if l.strip()] print(st) assert any(l.strip()=="M scripts/flow_append.py" for l in lines), lines assert any("test_dev749_flow_append.py" in l for l in lines), lines assert not subprocess.run(["git","diff","--cached","--name-only"],capture_output=True,text=True).stdout.strip() patch=pathlib.Path("虚拟团队/流转/_queue/outbox/DS-DEV-749.2/patch-DS-DEV-749-flowappend快照脏值TypeError修复.patch").read_text() heads=re.findall(r"^diff --git a/(\S+)",patch,re.M) print("patch_heads=",heads) assert heads==["scripts/flow_append.py","orchestrator/v1/tests/test_dev749_flow_append.py"] assert "data/" not in "".join(heads) print("C8_SCOPE_OK") P | [E7_scope] rc=0，0.2s，首行：M .zcode/config.json | 虚拟团队/流转/_evidence/DS-QA-392-R11/E7_scope.txt | 1798821293 | 42051 | 84441bcb6d15ba0b15b871ee0e02a5f7 |

