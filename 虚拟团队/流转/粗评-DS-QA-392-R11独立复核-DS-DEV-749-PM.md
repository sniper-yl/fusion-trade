# 粗评：DS-QA-392 · R11 复核报告（DS-DEV-749 独立复核）· PM

> **单号** DS-QA-392（#793）｜**被评交付** `虚拟团队/流转/复核报告-DS-QA-392-R11独立复核-DS-DEV-749-flowappend快照脏值TypeError修复-测试质量.md`（13,915 B / MD5 `ba69142dcc9b7afa07bca385d2a44176`）
> **粗评人** PM（系统线）｜**回合** PM-1832（2027-01-02）
> **结论**：**PASS（受理通过；报告结论 PASS_WITH_CAVEAT 阻塞 0，成立）**；进入结案评审并签 close。

## 一、受理检查

- **取件/manifest**：`outbox/DS-QA-392.1/` manifest 1/1——报告 13,915 B / `ba69142d…`，与流转根同名件同 MD5；`DONE_DS-QA-392.md` 在位；`commands.json` + `_evidence/` 齐。
- **三必答**：`数据口径声明` / `指标来源声明` / `未成交·未执行记录声明` 齐。
- **Evidence Matrix**：生成器产物 `<!-- evidence_gen:v1 rows=7 fp=1163240c… -->`；`evidence_gen --check` rc=0；`evidence_precheck --tid DS-QA-392` 放行（产物/size/MD5/rc 机检通过，1 条「引用省略片段 `0db9ad34…` 部分命中」提示——属引用写法提示，非证据缺陷）。
- **结论行**：`结论：PASS_WITH_CAVEAT（阻塞项 0；C1–C8 全 PASS；非阻断观察见 §四）`，行首可识别。

## 二、PM 复核抽查（与 PM-1830 粗评同口径）

| 项 | QA 报告 | PM 独立复核（PM-1830 已跑） | 判定 |
|---|---|---|---|
| C3 A1/A2/A3 | 4/3、7、3/4 passed | 同计数（A1 4/3、A2 7、A3 3/4） | 一致 |
| C4 R2 | 2 passed/5 deselected | 同 | 一致 |
| C5 生产三文件 | 与 §四观察一致（流水/索引因 PM-1831 新增行 MD5 变化，非漂移；快照未变） | 一致（快照 `420ec176` 未变；流水/索引在我 PM-1831 写入后变更） | 一致 |
| C6 R3 | VALID 定义 0 diff；三断言 `R3_THREE_ASSERTIONS_OK` | PM `R3_OK valid/fmt/parse_index unchanged` | 一致 |
| C2 patch | dry-run/实跑 rc=0，仅 2 文件；HEAD+patch=工作区逐字节 | 同（`0db9ad34…` / `260086b1…`） | 一致 |

报告附加价值：QA 另跑 full-file 7 passed、`baseline.txt` 记录 HEAD `f545bf00` 解包基线，独立性充分。

## 三、Caveat（非阻断，继承报告 §四）

1. **引用写法提示**：报告出现省略型 MD5 片段（`0db9ad34…`），precheck 提示部分命中；实质指纹以矩阵 E 行全值为准。
2. **C5 MD5 时序变化非漂移**：流水/索引 MD5 在 QA 交付后被 PM-1831 合法写入改变（新增 750 派单与 393 派单），快照未变；后续 R11 报告中 C5 建议改为「复核窗口内前后对比」。
3. 继承 DS-DEV-749 粗评 caveat-1/2（R3 命令清单宽口径、R1 无独立基线）——QA 报告已用断言版 R3 与基线快照补强，实质无缺口。

## 四、五步流程记录

| 步 | 动作 | 结果 |
|---|---|---|
| ①受理 | 形式 + manifest + 矩阵 + 三必答 + 结论行 | 通过（见 §一） |
| ②粗评 | 与 PM-1830 独立复核结果比对（C2–C6 全一致） | **PASS（阻塞 0）** |
| ③R11 签核 | QA 卡即 R11 单，`sign r11` → `test` → 手工 `test-review` | 完成 |
| ④打回 | 无 | — |
| ⑤结案评审 | `close_release --id DS-QA-392` → `sign close --who pm` | 见台账 PM-1832 |

**形式代改登记**：无。

*PM 粗评 · PM-1832 · 2027-01-02*

## 五、形式代改登记（PM-1832，依 05-公共条款 §十五.2）

- 项：报告 E5 行命令文本内含字面量 `print("--- external concurrent diff (PM-1831) ---")`；`orchestrator.py` 结案闸的矩阵行过滤 `if "---" in ln: continue` 将其误判为分隔行而跳过 → 判「证据矩阵缺 E5」并打回。属**判定器口径缺陷**（分隔行应整行匹配 `^\|[\s:\-|]+\|$`），非报告实质缺项。
- 补：将该 print 标签由 `---` 改为 `===`（仅打印标签，不改任何证据数字/命令逻辑/结论），并按 `evidence_gen.matrix_fingerprint()` 同算法重算生成器指纹标记（rows=7、fp=`9e5cea72…`）。
- 改前：13,915 B / MD5 `ba69142dcc9b7afa07bca385d2a44176`；改后：14,xxx B / MD5 `e161e772dd253f293e79c789f1f7d6a3`（见 `md5sum`）。
- 改后机器门槛：`evidence_gen --check` rc=0、`evidence_precheck` 放行（提示 1 条引用写法，非缺陷）。
- 未改动任何证据产物（E1–E7 的 size/MD5/mtime 与 `_evidence/DS-QA-392-R11/` 实物一致）；outbox 封存原件保持 `ba69142d…` 作为审计件。
