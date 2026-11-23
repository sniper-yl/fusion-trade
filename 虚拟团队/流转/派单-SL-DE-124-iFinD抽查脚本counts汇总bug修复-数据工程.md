# 派单 · SL-DE-124 · iFinD 抽查脚本 counts 汇总 bug 修复 + 勘误注记（数据工程）

> **单号**：SL-DE-124（策略线数据工程段，前最大 SL-DE-123 已占用；124 空闲已核实）
> **派发角色**：守门人（策略线）
> **承接角色**：数据工程（独立执行会话）
> **线别**：策略线
> **触发**：SL-QA-051 独立复核报告 C-1/C-2（脚本缺陷 + 自述失实）+ 守门人 gate单-SL-DE-121 C-1/C-2 处置裁定（任务不留尾巴）
> **性质**：一行代码 bug 修复 + 修后复跑取证 + 勘误注记（R7 只增不改）
> **优先级**：P1（任务不留尾巴，须落地）

---

## 一、任务目标

修复 SL-DE-121（iFinD 抽查机制制度化）落地作业的脚本汇总字段硬编码 bug（counts.COMPARED 恒为 0），修后重跑取证，并对交付件两处自述失实追加 R7 勘误注记。

---

## 二、背景（SL-QA-051 三条 Caveat 坐实）

| Caveat | 问题 | 影响 |
|---|---|---|
| **C-1（中等·须修）** | 脚本 L297 `counts = {"COMPARED": 0, ...}` 把 COMPARED 硬编码为 0（应为 `sum(1 for x in results if x["status"]=="COMPARED")`），致留痕 `counts={COMPARED:0, AUDIT:1}` 与逐条 11 COMPARED 自相矛盾 | 逐条明细/rel/audit 留痕真实无误，但月度自动告警若只读 counts 汇总会把 11/12 正常误读为 0——**汇总字段实质失效** |
| **C-2①（轻微）** | 交付件 L81 自述 LastTaskResult=0，实测=1（闸门 fail() 路径 sys.exit(1)） | 闸门功能真实有效，仅退出码自述不准 |
| **C-2②（轻微）** | 交付件 L44 自述 as-of 打点"本轮 20261121"，实测 run 仅 3/12 只带日期值、9 只为 null | as-of 覆盖率表述偏乐观 |

---

## 三、要做的事

### 1. 修 C-1（一行 bug 修复）

`scripts/dsde122_monthly_spotcheck.py` L297：
```python
# 修前（bug）
counts = {"COMPARED": 0, "AUDIT": len(audits), "NOT_RUN": ...}
# 修后（正确）
counts = {"COMPARED": sum(1 for x in results if x["status"] == "COMPARED"),
          "AUDIT": len(audits), "NOT_RUN": ...}
```

### 2. 修后复跑取证

- 修后重跑一次（交易日闸门如拦周末，用 `--force` 或注明）
- 核对 counts.COMPARED 是否为 11（与逐条实际一致）
- 新 run JSON 落 `data/dsde122/`（R7 追加，不覆盖原 run）

### 3. R7 勘误注记（交付件 C-2 两处）

交付件末尾追加 R7 勘误注记：
- LastTaskResult：原述=0，实测=1（闸门 fail 路径 exit(1)，功能真实有效）
- as-of 打点覆盖率：原述"本轮 20261121"，实仅 3/12 只带日期值

---

## 四、验收口径

- [ ] L297 bug 修复，`counts.COMPARED` 按实际统计
- [ ] 修后重跑 `counts={COMPARED: 11, AUDIT: 1, NOT_RUN: 0}`（与逐条一致）
- [ ] 交付件 R7 勘误注记两处已追加（原文不改）
- [ ] 仅改脚本一行 + 交付件追加注记、不改其他
- [ ] 零越权（未写业务库、未判 gate、未触 OOS、未改 src/、未起子代理、未创建复核报告）
- [ ] 禁写"双源交叉验证通过"（PM-088）

---

## 五、边界

- 未写生产库业务表、未改 src/、未判 gate、未触 OOS、未起子代理、未创建复核报告（R11）
- 禁造数（R1）
- 计划任务沿用旧名 `FusionTrader-DSDE122-MonthlySpotcheck`（不物理改名，SL-220 §六·一 已裁定）

---

**依据**：`复核报告-SL-QA-051` C-1/C-2；`gate单-SL-DE-121` C-1/C-2 处置；SL-QA-048 L-1（硬编码不可复跑历史教训）；R1/R5/R7/R11；PM-088

---

> 📌 **提示词见会话正文**，本文件只留占位注记；承接角色按会话正文提示词执行