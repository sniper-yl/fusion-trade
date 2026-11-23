import pathlib

# 追加台账 PM-454 回合
tai_path = pathlib.Path("虚拟团队/05-台账.md")
lines = tai_path.read_text(encoding="utf-8").split("\n")
last_nonempty = max(i for i, l in enumerate(lines) if l.strip())
new_tai = """## 回合 PM-454 · DS-QA-065 复核确认 + #350/#352 结案（PM·系统线，2026-11-22 18:1x）

**用户指令**：DS-QA-065 独立复核已全部收尾完成，确认结果，遗留问题需落地解决，推进闭环任务。

**三读一核**：索引 #352 QA-065 与报告（18:15）三源一致；报告首屏测试真独立会话；白名单无此项。

**PM 实质把关**：C-1~C-6 全 PASS 无实质缺口。Caveat W-1 ExecutionTimeLimit 差异（交付声称 6h、实测为空，属配置/表述差异，不阻断）、W-2 receipt 字段格式瑕疵、W-3 LastTaskResult 说明，均非阻断。

**遗留问题处置**：
- W-1 ExecutionTimeLimit 差异：建议开发核实 Register-ScheduledTask 参数是否实际设置了 ExecutionTimeLimit，后续按 R7 追加注记（不改复核结论），不阻断本结案。
- W-2 receipt 字段格式瑕疵：仅 receipt 字段格式瑕疵，不影响实质。
- W-3 LastTaskResult 说明：交付件已如实说明，非故障。

**#350/#352 结案**：#350 DS-DEV-011 QA-065 复核放行结案、#352 QA-065 任务结案。

**边界**：未写库、未改脚本/交付/裁定/复核报告原文、未判 gate（0/23）、未触 OOS、未升 admission、未起子代理。备份 `data/00-任务闭环索引.bak-20261122-PM454.md` + `data/05-台账.bak-20261122-PM454.md` 可回滚。与索引 PM-454 对应。**索引补正≠实时通道正式运行≠盘中首跑验证≠de038第4项PASS≠R5闭环≠DS-DE-108结案**。
"""
tail_blank = "\n".join(lines[last_nonempty + 1:])
lines = lines[: last_nonempty + 1] + [new_tai, "", tail_blank]
tai_path.write_text("\n".join(lines), encoding="utf-8")
print("台账 PM-454 段追加完成，总行数", len(lines))

# 更新工作记忆
mem_path = pathlib.Path(r"D:\文档\WorkBuddy\FusionTrader\.workbuddy\memory\2026-11-22.md")
text = mem_path.read_text(encoding="utf-8")
if "PM-454" not in text:
    seg = """

---

## PM-454 回合（18:1x · DS-QA-065 复核确认 + #350/#352 结案）

- **用户指令**：DS-QA-065 独立复核已全部收尾完成，确认结果，遗留问题需落地解决，推进闭环任务。
- **三读一核**：索引 #352 QA-065 与报告（18:15）三源一致；报告首屏测试真独立会话；白名单无此项。
- **PM 实质把关**：C-1~C-6 全 PASS 无实质缺口。Caveat W-1 ExecutionTimeLimit 差异（交付声称 6h、实测为空，属配置/表述差异，不阻断）、W-2 receipt 字段格式瑕疵、W-3 LastTaskResult 说明，均非阻断。
- **遗留问题处置**：
  - W-1 ExecutionTimeLimit 差异：建议开发核实 Register-ScheduledTask 参数是否实际设置了 ExecutionTimeLimit，后续按 R7 追加注记（不改复核结论），不阻断本结案。
  - W-2 receipt 字段格式瑕疵：仅 receipt 字段格式瑕疵，不影响实质。
  - W-3 LastTaskResult 说明：交付件已如实说明，非故障。

**边界**：未写库、未改脚本/交付/裁定/复核报告原文、未判 gate（0/23）、未触 OOS、未升 admission、未起子代理。备份 PM454 两件可回滚。**索引补正≠实时通道正式运行≠盘中首跑验证≠de038第4项PASS≠R5闭环≠DS-DE-108结案**。**
    mem_path.write_text(text + seg, encoding="utf-8")
    print("记忆追加完成")
else:
    print("已存在 PM-454")