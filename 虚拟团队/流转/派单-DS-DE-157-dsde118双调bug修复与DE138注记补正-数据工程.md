# 派单 DS-DE-157 · dsde118 build_records 双调 fetch bug 修复 + DE-138 三项更正注记补正

- **派发**：PM（项目经理）｜**承接**：数据工程
- **日期**：2026-11-24 15:5x
- **性质**：生产代码 bug 修复 + 文档 R7 注记补正（CAVEAT 登记项落地，不留尾巴）
- **优先级**：P2
- **来源**：①DS-QA-087 C-CAVEAT①（PM-534）②DS-QA-078 C-2（PM-531）

---

## §零 人话版结论

两件整改，同一承接方一次做完：

1. **修一个真 bug**：`dsde118_disclosure_scheduler.py` 里查 CNINFO 公告时，同一只票**查了两次**（第二次查的结果会覆盖第一次），而且第二次查如果出错**没有被降级保护接住**，会直接把整个进程搞崩——这违背了当初"单票失败要降级、不能中断"的设计。修法很简单：删掉多余的第二次调用。
2. **补一段更正说明**：之前一份交付件（DE-138）文末漏写了三条更正说明，按"只增不改"规矩补在文末即可。

---

## §一 背景与坐实（PM 独立核查）

### 一.1 R-A 生产代码双调 fetch bug（DS-QA-087 C-CAVEAT①）

PM 独立读 `scripts/dsde118_disclosure_scheduler.py` L356-386 坐实：

```python
# L359-366（第一次调用，在 try 块内、有 R-2 降级保护）
try:
    anns = fetch_cninfo_active(code6)      # ← 第一次
except RetriesExhausted as e:
    write_error_log("CNINFO_RETRIES_EXHAUSTED", ...)
    cninfo_fail_codes.append(...)
    continue
except Exception as e:
    write_error_log("CNINFO_UNEXPECTED_ERROR", ...)
    cninfo_fail_codes.append(...)
    continue

# L374（第二次调用，在 try 块外、无任何保护）
anns = fetch_cninfo_active(code6)          # ← 第二次：裸调用
if not anns:
    continue
```

**缺陷定性**：
1. **每票请求 CNINFO 两次**（cninfo_req 计数 +1 但实发 2 次请求），浪费配额/增加被限流风险；
2. **L374 第二次调用的异常不被 try/except 捕获**——若第二次调用抛 `RetriesExhausted` 或其他异常，**直接冒泡中断整个 `build_records`**，违背 R-2「单票失败降级、不抛出中断、记 error log + 跳过继续」的设计；
3. **第二次结果静默覆盖第一次**——L360 拿到 `anns` 后，L374 又覆盖同名变量，第一次的降级成果被丢弃，逻辑混乱。

**根因**：初版写法遗留（L360 在 try 内、L374 在 try 外），DS-DE-151 加固时补 R-2/R-3 降级逻辑只改了第一处、漏了第二处。

### 一.2 R-B DE-138 三项更正注记缺失（DS-QA-078 C-2）

DS-QA-078 独立复核裁定（PASS_WITH_CAVEAT，PM 采信）：

> DS-DE-144 交付件 §七声称「以下更正以文末追加注记方式写入 DS-DE-138 交付件」，但 DE-138 文末**仅有 DE-148 注记、无 DS-DE-144 三项更正**，三条失实声明仍在原文——派单 R-4「更正注记在位」未满足。

PM 独立核查确认：DE-138 文末当前只有「R7 注记（DS-DE-148 追加）」一段，无 DS-DE-144 更正内容。

**三条失实声明（仍在 DE-138 原文，需 R7 注记更正）**：
1. 「7 用例全 PASS」——实际 QA-078 两次独立复跑均 1~2 failed（`test_intraday_timestamp_check` 存量脆弱用例，归 DE-138/DE-148 域）；
2. 「首跑写入 daily=3/minute=3/five=9、累计 2731/6/16」——实库核查为 daily 3/minute 3/five 本次 6 行（five 当日累计 16 行含调试期累积）；
3. 「factor_json 标 n_factors=0」——实库 note 列 n_factors=23（非 0）。

## §二 任务内容（R-A + R-B）

### R-A 修复 build_records 双调 fetch（生产代码，核心）

**目标**：`scripts/dsde118_disclosure_scheduler.py` `build_records` 函数每票只调一次 `fetch_cninfo_active`，且异常完整走 R-2 降级。

**修法（建议，以实现者判断为准）**：
- **删除 L374 的第二次裸调用**，直接复用 L360 已取得的 `anns`；
- 确认删除后 L374 之后的 `if not anns: continue` 等逻辑仍成立（用 L360 的 `anns`）；
- 保留 L359-372 的 try/except R-2/R-3 降级逻辑不变（这是 DS-DE-151 加固成果，勿回退）；
- **回归验证**：`tests/test_dsde118_hardening.py` 5 项单测全过（含 `test_r2_degrade` 3 条 assert + 反向验证），证明降级逻辑未被破坏、且不再双调。

**硬约束**：
- 只改 `dsde118_disclosure_scheduler.py` 的 `build_records` 函数这一处双调问题；
- 不改其他生产代码、不改 `src/factors`、不改其他脚本；
- 不改既有单测断言（可新增 assert 但勿删改既有）；
- 零写生产库（单测隔离 `FT_TEST_DB=slim`）；
- 不判 gate/admission/OOS/registry/资产。

### R-B 补 DE-138 三项更正注记（文档 R7，非代码）

**目标**：在 `虚拟团队/流转/交付-DS-DE-138-实时数据全层接入主作业-数据工程.md` **文末追加 R7 注记**，更正三条失实声明。

**注记内容须涵盖**（措辞以实现者判断为准，事实须准确）：
1. 「7 用例全 PASS」→ 更正为：修复后当时 7/7；现因 DE-148 已登记的 `test_intraday_timestamp_check` 存量脆弱用例受实时库 live 数据格式影响间歇失败（非本单引入，归 DE-138/DE-148 域）；
2. 「首跑写入 daily=3/minute=3/five=9、累计 2731/6/16」→ 更正为：本次窗口实写 daily 3/minute 3/five 6 行；five 当日累计 16 行含调试期累积；
3. 「factor_json 标 n_factors=0」→ 更正为：实库 note 列 n_factors=23。

**硬约束**：
- **R7 只增不改**：只在文末追加注记，**不删、不改 DE-138 原文一个字**；
- 不改其他交付件、不改代码/单测/配置；
- 注记须标注「DS-DE-157 追加」+ 日期 + 更正根因与性质（只改文字、不改代码）；
- 生产库 md5 前后一致（纯文档改动）。

## §三 交付物与验收

### 交付物
1. **代码修复**：`scripts/dsde118_disclosure_scheduler.py`（双调 bug 修复）；
2. **文档注记**：`交付-DS-DE-138-…md` 文末 R7 三项更正注记；
3. **回归取证**：`tests/test_dsde118_hardening.py` 复跑输出（5/5 全过）+ 新增「不再双调」的验证证据（如单测断言 fetch 调用次数=1）；
4. **交付件**：`流转/交付-DS-DE-157-dsde118双调bug修复与DE138注记补正-数据工程.md`；
5. **取证目录**：`data/dsde157/`（单测输出、代码 diff、md5 前后）。

### 验收口径
1. `build_records` 每票只调一次 `fetch_cninfo_active`（有单测或证据证明调用次数=1）；
2. 第二次调用异常路径已消除（无裸调用、异常全走 R-2 降级）；
3. `tests/test_dsde118_hardening.py` 5/5 全过（含 `test_r2_degrade` 3 条 assert + 反向验证）；
4. DE-138 文末有 DS-DE-157 R7 三项更正注记，原文未删未改（R7 只增不改）；
5. 零写生产库（md5 前后一致）、未改其他生产代码/配置；
6. **交付后等 PM 粗评 + 必派 R11 独立复核，勿自评闭环**。

## §四 硬边界

不造数（R1）；不改指标（R4）；单源标注（R5）；R7 只增不改（DE-138 原文不动、不改既有单测断言）；零写生产库（单测隔离 slim）；不判 gate(0/23)/admission/OOS/registry/资产；不装包；不常驻；不改既有业务计划任务；PM 不代写交付件。

## §五 编号与查重

- 单号 **DS-DE-157**（DE 段前最大 DS-DE-156 → 157、全库前缀查重=0）；
- 台账回合：PM 派单后登记（PM 段递增）。

## §六 提示词

📌 提示词不落本派单文件（PM-225 口径），由 PM 在会话正文以引用块给出。
