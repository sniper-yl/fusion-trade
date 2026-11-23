#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-121 · 任务块 A/B：向 交付-DS-DE-119 追加两处勘误（R7 只增不改，保留原文并标注被更正）

A：§四 V8 段后追加「【勘误 A】」——V8 差异 15 处分类（ext_query_time×12+as_of+ts+trigger_mode），业务数据值零差异。
B：§三 R3 行后追加「【勘误 B-1】」R3 留痕更正（error_*.json 仅全局异常；per_code ERROR 只进 run_*.json.per_code）
   + §四 V8 矩阵后追加「【勘误 B-2】执行过程记录」段（首跑 errors=12 → 改项目解释器 → errors=0）。
"""
from pathlib import Path
import hashlib

P = Path(r"D:\文档\WorkBuddy\FusionTrader\虚拟团队\流转\交付-DS-DE-119-抽查机制制度化月度自动告警作业落地-数据工程.md")

ERR_A = """
> **【勘误 A · DS-DE-121】V8 差异字段描述更正**（原「唯一差异 `ext_query_time`」表述已被本勘误更正，原文保留于上、不删改，R7）
> 实测（递归全字段 diff，手动基线 / 独立进程 / 真计划任务三组两两交叉验证）：V8 递归全字段比对共 **15 处差异，全部为运行时刻（`ts`×1、`as_of`×1）、NeoData 查询时刻（`ext_query_time`×12）、触发模式（`trigger_mode`×1）三类元数据；业务数据值（股本、市值、复权因子、rel_diff、AUDIT 判定）零差异**。三组两两比对，非元数据差异均为 0。
> **结论不变**：V8 一致性（自动跑 = 手动跑）在数据值层面仍成立，本次仅更正差异字段描述的措辞完整性，不改任何数据/脚本。
"""

ERR_B1 = """
  > **【勘误 B-1 · DS-DE-121】R3 留痕说明更正**（原 R3 表述已被本勘误更正，原文保留于上、不删改，R7）
  > `error_*.json`（含 `stack_trace`，不写库）**仅在全局异常时生成**（脚本 try/except 顶层兜底，L357~362）；**per_code 级 ERROR 不单独生成 `error_*.json`，只记在 `run_*.json` 的 `per_code` 字段**（该标的 entry 的 `status=ERROR` + `reason`）。原 R3 表述「`error_*.json`（stack_trace，不写库）」容易让人以为任何 ERROR 都有独立留痕文件，特此更正、不留歧义。
"""

ERR_B2 = """
### 【勘误 B-2 · DS-DE-121】执行过程记录（补过程可追溯性，R7 只增不改）

如实补记首跑失败轮次（此前交付件未披露，属披露不足、非造假；最终基线干净、V1~V8 结论不变，本段补过程可追溯性）：

- **首跑 `run_20261121_193614`**：`summary.errors=12`，12/12 标的 `adjust.status=ERROR`，原因仅一条 `No module named 'akshare'`——触发方式用 PATH 裸 python 3.13（缺 akshare）。
- **改用项目解释器 `pythoncore-3.14-64`**（含 akshare）重跑 → `run_20261121_193726` 起 `errors=0`、12/12 COMPARED；后续 `run_194033`（独立进程）、`run_194206`、`run_194333`（scheduled）**全部 errors=0**。sina 缓存 mtime 19:37:47~19:38:08 佐证 `run_193726` 该轮真实调用了 akshare 并落缓存。
- **结论**：最终基线干净（`errors=0`），V1~V8 一致性结论不变；本段仅补「跑错 12 个 ERROR 才改对解释器」的过程事实，提升可追溯性。
- 附带更正见 §三 R3 的【勘误 B-1】：首跑 12 个 per_code ERROR 未生成任何 `error_*.json`（符合代码设计——仅全局异常才写 error 文件），特此一并说明。
"""

def main():
    before = P.read_bytes()
    md5_before = hashlib.md5(before).hexdigest()
    text = before.decode("utf-8")
    if "【勘误 A · DS-DE-121】" in text:
        print("勘误已存在，跳过重复追加")
        return
    lines = text.split("\n")
    out = []
    for ln in lines:
        out.append(ln)
        # A：V8 段（含「唯一差异 ext_query_time」）后插勘误 A
        if ln.startswith("**V8 一致性证据**") and "唯一差异" in ln:
            out.append(ERR_A.strip())
        # B-1：R3 留痕行后插勘误 B-1
        if ln.startswith("- **R3 留痕**"):
            out.append(ERR_B1.strip())
        # B-2：V8 一致性证据块（勘误 A 已插）之后再找调度链路实测行后插 B-2
        if ln.startswith("**调度链路实测**"):
            out.append(ERR_B2.strip())
    new = "\n".join(out)
    P.write_bytes(new.replace("\n", "\r\n").encode("utf-8") if "\r" not in new else new.encode("utf-8"))
    print(f"追加完成 勘误 A/B-1/B-2")
    print(f"  md5: {md5_before} -> {hashlib.md5(P.read_bytes()).hexdigest()}")
    for k in ["【勘误 A · DS-DE-121】", "【勘误 B-1 · DS-DE-121】", "【勘误 B-2 · DS-DE-121】",
              "errors=12", "193614", "pythoncore-3.14-64", "15 处差异", "业务数据值", "per_code"]:
        print(f"  含「{k}」: {k in P.read_text(encoding='utf-8')}")

if __name__ == "__main__":
    main()
