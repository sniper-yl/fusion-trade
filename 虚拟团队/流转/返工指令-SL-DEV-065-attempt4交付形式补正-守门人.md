# 返工指令 · SL-DEV-065 attempt 4 · 交付件形式补正重交（守门人）

> 派单守门人：策略线守门人｜2026-12-30｜票 `SL-DEV-065.4`（`role=dev`、`stage=dev`、`P0`）
> 原派单：`虚拟团队/流转/派单-SL-DEV-065-SL3主链评分止血-开发.md`
> 实质验收依据：`虚拟团队/流转/粗评-SL-DEV-065-SL3主链评分止血-守门人-R2.md`（实质判据一字不变）

## 一、本轮性质（务必先读，防止做错范围）

1. **attempt 3 的代码与证据已完成**：我（守门人）于 12:47 用 `queue_ticket.check_delivery` 实测 `outbox/SL-DEV-065.3` 全 8 项，**6 项已通过**（交付文件存在与大小、首行前缀 `# 交付：`、`patch 可应用（clean HEAD 归档 git apply --check rc=0）`、`回执 stage/status`、`禁改路径判域 K-1`），**仅 2 项纯形式失败**：
   - `Evidence Matrix 七列(E1–E5)`：表头写成 `编号/实跑命令/…/mtime 秒/字节`，而机检常量 `MATRIX_HEADER` 要求七列列名精确为 **`E 项 / 命令 / 输出摘要 / 产物路径 / mtime / size / MD5`**；另有行标签 `E3b` 使 `E3` 行缺失、`mtime/size/MD5` 填 `—` 占位；
   - `三必答声明三字段`：正文完全未出现三个声明字段名。
2. **12:42:05 被退不是实质不合格**：值班员路由（`queue_monitor.py`）对你手写放入 outbox 的 DONE 直接体检，两项形式不符即把票移入 `bad/`，未经我受理、未经粗评，**不计实质补交不通过**。你上一轮会话已于约 12:44 终止，票不在任何人手里，所以我重发 `.4` 续作，实质仍是粗评 R2 要求的第二次补交。
3. **本轮硬约束（红线）**：
   - **代码零改动**：`patch-SL-DEV-065-4.patch` 由 `patch-SL-DEV-065-3.patch` **原样复制**，不得重新生成出不同内容、不得改源码、不得碰 `.worktrees/SL-DEV-065` 里的实现。
   - **证据文件零改动**：`虚拟团队/流转/_evidence/SL-DEV-065/attempt3/` 下 6 个证据文件**只读引用，不重跑覆盖、不改动内容**。mtime/size/MD5 由下面脚本对这些现存文件**实算**，不是手填、不得填 `—` 或占位。
   - **三必答声明内容由你（开发）按真实事实写**，我不代拟结论；写后我会逐条对照 patch 与证据核查，虚假声明按实质问题打回。
   - **预期用时 < 30 分钟**（上轮会话约 1 小时被外层 `timeout 3600` 杀掉；本轮无代码工作，请直接按步骤做完即 seal）。

## 二、执行步骤

### 1. 认领并准备 outbox 目录

确认票面在 `虚拟团队/流转/_queue/claimed/dev/SL-DEV-065.4.md`（若由值班员唤醒未自动 claim，按你角色启动流程 claim `SL-DEV-065`）。然后：

```bash
mkdir -p 虚拟团队/流转/_queue/outbox/SL-DEV-065.4
cp 虚拟团队/流转/_queue/outbox/SL-DEV-065.3/patch-SL-DEV-065-3.patch \
   虚拟团队/流转/_queue/outbox/SL-DEV-065.4/patch-SL-DEV-065-4.patch
# 确保 outbox/SL-DEV-065.4/ 下只有这一个 patch-*.patch 文件，且与 .3 逐字节一致
md5sum 虚拟团队/流转/_queue/outbox/SL-DEV-065.3/patch-SL-DEV-065-3.patch \
       虚拟团队/流转/_queue/outbox/SL-DEV-065.4/patch-SL-DEV-065-4.patch
```

### 2. 写交付件

路径：`虚拟团队/流转/_queue/outbox/SL-DEV-065.4/交付-SL-DEV-065-SL3主链评分止血-开发.md`

- **首行必须是**：`# 交付：SL-DEV-065 · SL3主链评分止血`
- 正文「修改点 / 交付件清单 / 结论」可复制 attempt 3 交付件对应段落，把 attempt 改为 `4`、交付件路径里的 `.3` 改为 `.4`、patch 文件名改为 `patch-SL-DEV-065-4.patch`；实质结论不得夸大（仍未放行、非准入）。
- **三必答声明**：在 `## 三必答声明` 段逐行列出，**三个字段名一字不差**（机检按子串匹配）：
  - `数据口径声明`：（按你实际口径写：例如评分/信号测试使用合成最小库与固定截面 `as_of=2026-12-28`、方向/可用时点核对只读 `factor_validation_results`、0 行写生产库——请按你真实实现写，写你核实过的事实）
  - `指标来源声明`：（按你实际写：IC/RankIC 及方向阈值的数据来源表、窗口过滤条件、`is_latest` 与 `window_end<=as_of` 口径、是否等权 1/N 与权重来源——与 patch 实际代码一致）
  - `未成交·未执行记录声明`：（按你实际写：本单代码止血与离线测试/回测口径验证是否产生任何真实委托、真实成交或生产交易执行；未执行的部分如实写未执行）
- **Evidence Matrix**：段标题必须精确为 `## Evidence Matrix`，**紧接着下一行就是下表表头**（表头列名一字不差，7 列），中间不要夹说明文字：

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
（数据行由下面的脚本生成骨架，再填「命令」「输出摘要」两格）

用以下脚本生成 E1–E5 与解释器行的**后五列真实属性值**（只读，不碰文件）：

```bash
.venv/bin/python - <<'EOF'
import hashlib
from pathlib import Path
rows = [
    ("E1", "虚拟团队/流转/_evidence/SL-DEV-065/attempt3/E1_factor_direction_availability.md"),
    ("E2", "虚拟团队/流转/_evidence/SL-DEV-065/attempt3/E2_level_dup_per_value.md"),
    ("E3", "虚拟团队/流转/_evidence/SL-DEV-065/attempt3/E3b_state_gate_and_outlets.md"),
    ("E4", "虚拟团队/流转/_evidence/SL-DEV-065/attempt3/E4_web_ui_rendering.md"),
    ("E5", "虚拟团队/流转/_evidence/SL-DEV-065/attempt3/E5_cross_section_10_to_0.md"),
    ("解释器", "虚拟团队/流转/_queue/outbox/SL-DEV-065.4/patch-SL-DEV-065-4.patch"),
]
for tag, p in rows:
    b = Path(p).read_bytes()
    st = Path(p).stat()
    print(f"| {tag} |  |  | {p} | {int(st.st_mtime)} | {st.st_size} | {hashlib.md5(b).hexdigest()} |")
EOF
```

填表规则（违反任意一条都会被机检打回）：

- **E1–E5 行标签严格为 `E1`、`E2`、`E3`、`E4`、`E5`**（没有 `E3` 行会直接判缺行；`E3b` 证据文件就挂在标签 `E3` 那一行，路径照脚本指向 `E3b_state_gate_and_outlets.md`）。`E6` 可另起正文行文字说明（不放进 E 表也行；若放表内标签写 `E6` 即可，机检只值检 E1–E5）。
- **每个单元格内严禁出现 `|` 竖线字符**（会把七列撑成八列）。
- 「命令」与「输出摘要」必须写**该证据真实对应的命令与关键结果摘要**（例如 `pytest tests/test_sldev065_scoring.py ...` 实跑命令与 `28 passed` 等；按 E 文件里的真实记录填，不要写 `.venv/bin/python -c "..."` 省略号敷衍）。三格（命令/输出摘要/产物路径）内**禁止出现**：`TBD`、`待填`、`占位`、`见下`、`见 log`/`见log`、`xx:xx`。
- `mtime` 为整数秒、`size` 为正整数、`MD5` 为 32 位小写十六进制（上面脚本已实算填好，直接保留）。
- 首列为 `解释器` 那一行：「命令」格原样填 `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'`；「输出摘要」格**只写 `3.14.10`**（不要夹带别的 x.y.z 版本号）。其余后四列用上面脚本给出的 patch 文件实测值。

### 3. seal 前只读自检（必须三项全过）

写完交付件先跑这段（**纯只读，不写 manifest、不盖章**）：

```bash
.venv/bin/python - <<'EOF'
import sys
from pathlib import Path
sys.path.insert(0, "scripts")
import queue_ticket as qt, interpreter_version_check as ivc
p = Path("虚拟团队/流转/_queue/outbox/SL-DEV-065.4/交付-SL-DEV-065-SL3主链评分止血-开发.md")
t = p.read_text(encoding="utf-8")
m = qt._check_matrix(t)
s = [k for k in qt.THREE_ANSWERS if k not in t]
v = ivc.check_deliverable_text(t)
print("matrix:", m, "| three 缺:", s, "| interp:", v)
assert m[0] and not s and v[0], "自检未过，禁止 seal，先按上面规则改交付件"
EOF
```

### 4. 用 `seal` 正式交付（严禁手写 DONE）

自检全过后执行：

```bash
.venv/bin/python scripts/queue_ticket.py seal --tid SL-DEV-065 --stage dev --repo-root .
```

- **严禁手写或复制 `DONE_SL-DEV-065.md` 放进 outbox**：`seal` 全部通过时会自动生成正式 DONE 与封章清单。
- 若 `seal` 输出仍有 `❌` 项：**票仍在 `claimed/dev/` 里没有被删**，你直接原地修改 `.4` 交付件后重跑 `seal` 直到全过为止（`seal` 失败不进 `bad/`，不要因此停手，也不要手写 DONE 绕过它——手写 DONE 会让值班员直接体检，首次不过就把票退进死信 `bad/`）。

## 三、交付之后（由我守门人执行，不需要你代做）

1. 我核 seal 封章清单与交付件、patch 一致性后正式受理（如仍有 05 §十二 范围内纯形式小项，由我补齐原件并台账登记，不退回）。
2. 我按 `粗评-SL-DEV-065-SL3主链评分止血-守门人-R2.md` 全部反例**亲自用 `.venv/bin/python` 复跑粗评**，给出 R3 粗评结论。
3. 粗评通过后再派发预取的 `SL-QA-162`（#5090）独立复核。
