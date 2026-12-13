# 交付：DS-DEV-311 · 回边白名单与打回通道（四方案之方案二）

> **本文件性质：补导出重建件**（开发会话 · 2026-12-13 · 台账回合 DEV-082），非原交付件原件。
> **依据**：台账 PM-1345 §五（三单交付件在 PM 主仓与 hydroid worktree 全盘检索=0，按 05 §一「非 PM worktree 交付交接硬规则」构成「未导出＝未交付」，三单保留 drift hold）与 PM-1346（用户点名处置动作 (a)「开发会话补导出交付件」）。
> **如实声明**：原开发会话的交付件、`DS-DEV-311.patch`、取证目录 `data/dsdev311/` 均未导出、现已不可恢复（本会话实测 `ls data/dsdev311` 不存在）——原验证记录**当时未留档**处，本文件逐项标注，不补造证据、不倒填时间。本文件全部内容为：主仓已落地 commit 的反导事实 + 本会话（2026-12-13 补导出回合）实际重跑的只读探针。

---

## 影响面声明回执（05 §十.1）

本单实际入库改动仅 1 个文件、1 个 commit；派单 §二 列出的 `orchestrator.py`、`test_sign_gate.py`/`test_back_edges_311.py`、`tests/` 夹具**均未改动**（实测：`git diff --stat 0f3b6bf 7cb374e -- orchestrator/v1/orchestrator.py orchestrator/v1/tests/` 为空）：

| 文件 | commit | 性质 | 改动量 |
|---|---|---|---|
| `orchestrator/v1/sign_gate.py` | `79decf8`（PM-1344，2026-12-13 15:18:23 +0800） | 修改 | +3 行（`gate_three_rejects` 内 `--back-to` 值合法性校验） |

禁止触碰清单（safeio.py / three_read.py / state_map.py / v1bridge.py / 纲领索引台账流水真实文件 / proto / scripts / 平台专有接口）：本单零触碰（其中 safeio.py 的改动属 DS-DEV-312，见该单交付件）。

> **入库性质（PM 取证补充确认，2026-12-13）**：`79decf8` 是返工 commit，**返工件即最终入库件**——79decf8 之前本单原始实现未单独入库主仓（`0f3b6bf` 属 DS-DEV-303 证据闸门，不是本批）。本单在库代码的唯一事实即 79decf8 的 sign_gate.py +3。

## 【交付】

```
任务对应：DS-DEV-311（索引 #637，派单 PM-1341）
线别：系统线
改了什么：orchestrator/v1/sign_gate.py（+3，见上表；commit 79decf8）
怎么验收：见下方「验收方式（可复跑命令）」四条；全部只读，可在主仓直接复跑
自查结果：本会话重跑 4 项探针（见 Evidence Matrix E1~E4），结果与在库代码一致；
          派单 §三-A E2~E9 的原始演练/取证当时未留档，本回合未重跑全量单测与骨架自检
          （理由：test_done_guard 已知会把留痕写进真实 state/violations.jsonl，
          补导出回合不碰 orchestrator/v1/state/；全量单测属 PM 受理亲跑项）
数据口径声明：本单为骨架闸门代码改动，不读写生产库、不动任何数据清洗/填充逻辑，未打标记——不适用即声明。
指标来源声明：未动任何指标计算；不涉 indicators/；盘后/实时同步不适用。
未成交/未执行记录：不涉及回测/信号。未执行：git add / commit / push（归 PM）；未写索引/台账/流水/
          任务卡/hold（本回合只新增 流转/ 交付件与 patch）；未跑生产 advance。
工作区/分支/commit（基线）：补导出回合基线 = PM 主仓 master @ 7cb374e。
          原开发 worktree 的分支/commit 已不可考——本仓 git branch -a 无 dev/dsdev311 残留；
           hydroid worktree 所在分支 kevin/hydroid@ef82999 实测不含本单实现
          （git show kevin/hydroid:orchestrator/v1/sign_gate.py | grep -c "非法值" = 0）。
          在盘唯一事实 = master commit 79decf8。
PM 主仓落点：虚拟团队/流转/（本文件；文件名 交付-DS-DEV-311-回边白名单与打回通道-开发.md）
patch 路径 + MD5：虚拟团队/流转/patch-DS-DEV-311-回边白名单与打回通道.patch
          · 1052 B · MD5 58a86452808decc2095a0b6c760b9982 · mtime 2026-12-13 19:56:04 +0800
          · 自 master commit 79decf8 反导（git show 79decf8 -- orchestrator/v1/sign_gate.py），
            patch 头部自带 commit/作者/日期溯源。
          命名注记：派单 §六 原要求文件名 DS-DEV-311.patch；本回合按用户点名口径改用
          patch-DS-DEV-311-<主题>.patch（与既有先例 patch-DS-DEV-303-证据闸门硬校验.patch 对齐）。
```

## 派单 §一 条目 vs 实际落地对照（如实）

| 派单条目 | 落地状态（master 实测） |
|---|---|
| §一.1 回边白名单四行（pm-review→dev / test→dev / test-review→dev×2，含签者归属与备注必写词） | **未按四行表落地**。v2 返工把范围收敛为 `--back-to` 取值合法性校验（仅允许 dev/test/check）；四种迁出态×迁入态×签者的组合约束未实现——例如 pm-review 态仍可 `--back-to test/check`（argparse 与 gate 都放行），与纲领 01 §三 回边表不符 |
| §一.2 校验规则：表外迁移拒 `E001`/退出码 1/历史留被拒记录 | **未落地**。错误码 `E001` 在 `orchestrator/v1/*.py` 检索=0 命中；非法值实际由 `gate_three_rejects` 返回 (2, 文案)，走既有「闸门三拒」通道 |
| §一.2 校验规则：打回无原因维持既有 C2 拒绝 | ✅ 已维持（探针 E2） |
| §一.2 校验规则：签者不符拒绝 | 部分——派单方归属拒（test-review/pm-review 须 pm）在位；**test 态的测试/质量打回通道未开**（探针 E4：test 态一律按「单不在闸门态」拒绝，QA 无法打回） |
| §一.3 测试/质量打回通道 | **未落地**（同上） |
| §一.4 结案评审不过去向（阻断→dev、缺件→留 test-review） | **未落地**。`orchestrator.py` 本单零改动，结案评审不过路径维持改前行为；台账 PM-1345 §三.2 已把「回边落点与纲领 01 不符」登记为机制偏差，待立案处置 |
| §一.5 四种回边统一入口函数（DS-DEV-312 接入点） | **未落地**（无统一入口函数；orchestrator.py 无本单改动） |
| §三-A E8「单测直接读纲领 01 §三 逐行核对白名单」 | **未落地**（无本单新增单测；test 目录零改动） |

> 落地范围收窄出自 PM-1344 返工裁决（commit 79decf8 标题「DS-DEV-311/312 返工重做（safeio.py 索引白名单 + sign_gate.py --back-to 合法性校验）」），经 DS-QA-288 独立复核 PASS（报告在盘 `流转/复核报告-DS-QA-288-…-测试质量.md`，2026-12-13T16:20）、532a456 结案评审通过。**注**：QA-288 报告「复核依据」引用的交付件 v2 与「台账 DEV-098」经本回合全盘检索均不在盘（`grep -c "DEV-098" 05-台账.md` = 0）——报告原文不改（R11 归测试/质量），此引用失溯一并留痕供 PM 清障时知悉。

## 验收方式（可复跑命令，只读）

```bash
cd /home/super/workbuddy/fusion-trade
# V1 改动范围（应仅 sign_gate.py +3）
git show --stat 79decf8 -- orchestrator/v1/sign_gate.py
git diff --stat 0f3b6bf 7cb374e -- orchestrator/v1/orchestrator.py orchestrator/v1/tests/   # 空=本单未动
# V2 非法值拒绝 + C2 维持 + 合法放行 + test 态通道缺失（四条纯函数探针）
python3 - <<'EOF'
import sys; sys.path.insert(0, "orchestrator/v1")
import sign_gate as sg
print(sg.gate_three_rejects(state="pm-review", line="DS", who="pm", reason="x", back_to="test2"))
print(sg.gate_three_rejects(state="pm-review", line="DS", who="pm", reason=None, back_to="dev"))
print(sg.gate_three_rejects(state="pm-review", line="DS", who="pm", reason="x", back_to="dev"))
print(sg.gate_three_rejects(state="test", line="DS", who="qa", reason="x", back_to="dev"))
EOF
# V3 patch 完整性
md5sum 虚拟团队/流转/patch-DS-DEV-311-回边白名单与打回通道.patch
```

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 影响面（仅 sign_gate +3；orchestrator/tests 零改动） | `git show --stat 79decf8 -- orchestrator/v1/sign_gate.py`；`git diff --stat 0f3b6bf 7cb374e -- orchestrator/v1/orchestrator.py orchestrator/v1/tests/` | 前者 `1 file changed, 3 insertions(+)`；后者输出为空 | 虚拟团队/流转/patch-DS-DEV-311-回边白名单与打回通道.patch | 2026-12-13 19:56:04 +0800 | 1052 B | 58a86452808decc2095a0b6c760b9982 |
| E2 非法值拒 + C2 维持 + 合法 dev 放行 | 上文 V2 探针（本会话实跑） | ①`(2, '⛔ 闸门三拒：--back-to 非法值 test2（仅允许 dev|test|check）——拒绝打回')` ②`(2, '…打回无 reason…')` ③`None`（放行） | 本文件正文（探针为内存函数调用，无落盘产物；**原演练当时未留档**） | — | — | — |
| E3 校验位置与文案在库 | `git show 79decf8` 对照 `sign_gate.py` L84-L86；`ls -la --time-style=full-iso && md5sum orchestrator/v1/sign_gate.py`（本会话实测） | 白名单校验位于 C2 之后、C3 之前；argparse L814 choices 同口径（双重防线） | orchestrator/v1/sign_gate.py | 2026-12-13 15:10:26 +0800 | 11862 B | cda55185812af11521cabd7f78bd20cf |
| E4 QA 打回通道缺口的实测反证 | 上文 V2 探针第④条 | `(2, '⛔ 闸门三拒：单不在闸门态（当前 test；闸门态=pm-review/test-review）')`——test 态打回被拒，派单 §一.3 通道未在库 | 本文件正文 | — | — | — |
| E5 原取证目录不可恢复 | `ls data/dsdev311` | `No such file or directory`——派单 §六 取证要求当时未留档 | — | — | — | — |

## 遗留/风险

1. **回边表未全量落地**：现库实现只拦「非法值」，不拦「合法值但违反纲领 01 回边表」的迁移（pm-review→test/check 仍放行、QA 无 test 态通道、结案评审不过仍走旧去向、E001 未实现）。与派单 §一.1/§一.4 的差距已由 PM-1344 返工裁决 + QA-288 PASS + 532a456 结案背书；剩余机制偏差见台账 PM-1345 §三.1/§三.2，待用户立案处置，本回合不自行扩改。
2. **三单 drift hold 的清障归 PM**：本交付件+patch 落盘后，advance 读③（流转区交付件）应具备满足条件；hold 清理与提交由 PM 执行（本会话不 add/commit）。
3. 本文件为重建件：若原开发会话在外部平台仍有未导出原件，出现时以原件为准做差异比对，本会话不再补第三份。

*开发会话（补导出回合） · 2026-12-13 · 台账 DEV-082 · 依据 PM-1345 §五 / PM-1346 用户点名动作 (a)*
