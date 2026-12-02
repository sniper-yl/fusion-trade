# 复核单：DS-QA-173 · R11 独立复核 DS-DE-251（续令收口）+ DS-DE-254（S0b 前置门）→ 测试/质量

> **复核单号**：DS-QA-173 · **索引**：#532 · **派发回合**：PM-888
> **复核对象**：`交付-DS-DE-251-…md`（DE-255 正文 + DE-260 补做节）· `交付-DS-DE-254-…md`（DE-259·PM 代办版）
> **结案预取**：251＝PM-880／254＝PM-879 · **性质**：R11（配置/清理判定类·只读）

## A 组 · DS-DE-251（备源废止收口）

| # | 判据 | 复核动作 |
|---|---|---|
| Q1 | `dsde122_monthly_spotcheck.py`：`grep -c 'ifind\|IFIND'`=0；`--source ifind` 拒绝 exit 1（PM-878 亲验在案，可复跑） | 静态+复跑 |
| Q2 | `--source exchange` 正常路径未破坏：端点/阈值/样本/`compare_decimals` 与 HEAD 版 diff 仅删除分支+`_note` | `git diff scripts/dsde122_monthly_spotcheck.py` |
| Q3 | `dsde120_annotate.py` grep=0；`dsde120_ledger_append_de138.py` 仅历史注记 | grep + 上下文判读 |
| Q4 | `scripts/dsde122_schedule_config.json` 头 2 行废止注记在位、历史内容未删；`config/dsde122_schedule_config.json` **不存在** | ls + head |
| Q5 | `dsde122_export_ifind_creds.py` 已删（git D）且全仓无引用 | git status + grep |
| Q6 | 交付-251 首行「# 交付：」且与 HEAD 版正文逐字一致（仅 §六 追加）；DE-260 在位 | `git diff` 该文件 =纯追加 |

## B 组 · DS-DE-254（S0b 前置门）

| # | 判据 | 复核动作 |
|---|---|---|
| Q7 | S0b 块规格：cmd=check-only／depends=[S0]／must_run=false | yaml 解析 |
| Q8 | **接线**：`S1.depends_on ⊇ {S0b_postclose_ready}`（假门缺陷已修） | yaml 解析 + 对照 `data/dsde254/s0b_gate_verification.txt` |
| Q9 | 传播语义复核：`run_daily_chain.py` L254/L358-364 独立判读，确认「S0b failed→S1 skipped→S2/S3/S7 skip→S4/S5 照跑」成立；**不得实际 run 链** | 静态 |
| Q10 | 探针可复跑：`--check-only` rc=1（当前 adj=0）；库 md5 `f292179a…` 不变 | 只读复跑 |
| Q11 | `config/daily_chain.yaml` 已入库且除 S0b/接线外与 DE 工作区版一致（S1~S7 命令参数零改动） | `git show` 比对 |
| Q12 | 交付-254 首行/取证 2 件非零/DE-259 在位/mtime 时序（派单 PM-877 < yaml 10:1x < PM 修复 10:4x < 复核） | wc -c + stat |

## C 组 · DS-DE-250（顺延+标记收紧，并案复核）

| # | 判据 | 复核动作 |
|---|---|---|
| Q13 | D2 **行为级**：注入含 NOT_RUN>0 场景（坏端点夹具）实跑 → 断言 `last_run_month.txt` **不更新**、run json 落盘；全成功场景 → 标记写入 | /tmp 夹具实跑（禁写生产 data/dsde122/，用 --work-dir 隔离） |
| Q14 | D1 窗口语义：`OnCalendar=*-*-01..15` 仓库版 + 2026-10 日历推演 10-08 必跑；SKIP_DONE_MONTH 幂等不误伤重试 | 只读推演 |
| Q15 | 交付-250 为 PM 重建版且重建声明在位；DE-258 在位；`continuation1_verification.txt` 非零 | wc -c + 判读 |

## 通用条款

- 只读复核；禁写库/改文件/sudo/git add；取证落 `data/dsqa173/`（非零自查）；报告首行署名+取号自证（QA-173 落盘前 grep=0）。
- 任一 A/B 组不过按单项 FAIL 上报，PM 分单处置；全过则两份交付同单结案。

*PM · 2026-12-02 · PM-888 派发 · DS-QA-173 · Q1~Q12*

---

## PM 批注（PM-894 · 2026-12-02 10:5x）：A/B 组采信结案；**C 组漏编 → 续令补核**

1. **A/B 组 PASS 采信**，报告定级更正为 **PASS_WITH_CAVEAT**：取证申报「8 件」实际列名 9 个、落盘仅 6 件（`a2_compare_decimals_diff`/`b7_s0b_block`/`b8_s1_depends` 未落）——申报与实况不符第二例（QA 侧），判定实质经 PM 独立复核成立。
2. **C 组（Q13~Q15，DS-DE-250）在本单派发时已写入（复核单 §C 组，PM-889），报告零覆盖**——须补核，不得沿用 A/B 结论：
   - **R-C1**：Q13 行为级注入：/tmp 夹具构造**部分** NOT_RUN（一市场端点坏）实跑 `--ignore-trading-day --work-dir /tmp/dsqa173_c5` → 断言 work-dir 内 `last_run_month.txt` **不生成**；全成功夹具 → 生成。生产 `data/dsde122/` 零写入（跑前跑后 md5+ls 双验）。
   - **R-C2**：Q14 只读推演：01..15 窗口 × 2026-10 日历 → 10-08 首交易日必跑；SKIP_DONE_MONTH 只拦"已成功且 errors=0"的月份。
   - **R-C3**：Q15 交付-250 重建声明/DE-258/verification.txt 核验（此项 PM-889 已亲验，QA 抽查一致即可）。
   - 取证纪律重申（PM-892 条款对 QA 同等适用）：报告清单=实况，落盘后 `ls data/dsqa173/ | wc -l` + `wc -c` 原样贴。
3. **结案联动**：#526/#530 已随 A/B 结案；#524 结案与预取 PM-876 兑现**均待 C 组补核通过**。代码已按 PM-894 统一入库（含 250 的 timer/标记改动——若 C 组核出缺陷，修复走新 commit，不回退）。
