import pathlib

# 追加台账 PM-449 回合
tai_path = pathlib.Path("虚拟团队/05-台账.md")
lines = tai_path.read_text(encoding="utf-8").split("\n")
last_nonempty = max(i for i, l in enumerate(lines) if l.strip())
new_tai = """## 回合 PM-449 · 派 DS-QA-064 闭环 #302（PM·系统线，2026-11-22 14:1x）

**用户指令**：在途任务 #302 可闭环，派 R11 独立复核单闭环。

**三读一核**：索引 #302 DS-DE-113 与交付件（11-20 15:58/DE-128）三源一致；白名单无此项。

**PM 实质把关**：返工交付 15:58/DE-128，粗评 PASS_WITH_CAVEAT（四步核实全过：台账 md5 恢复、无造数、T4 真实壁钟、stats 如实）。**#302 可闭环** → 派 DS-QA-064（#351）测试/质量真独立会话 R11 独立复核。

**派 DS-QA-064（#351，测试/质量）**：C-1 四步核实（台账 md5 恢复、无造数、T4 真实壁钟、stats 如实）、C-2 证据自述矛盾修正、C-3 台账/索引追溯恢复、C-4 硬边界+R11三机械。`pre_dispatch_check.sh` EXIT=0。

**边界**：未写库、未改脚本/交付/裁定/复核报告原文、未判 gate（0/23）、未触 OOS、未升 admission、未起子代理。备份 `data/00-任务闭环索引.bak-20261122-PM449.md` + `data/05-台账.bak-20261122-PM449.md` 可回滚。与索引 PM-449 对应。**派单≠复核放行≠R5闭环≠DS-DE-108结案**。
"""
tail_blank = "\n".join(lines[last_nonempty + 1:])
lines = lines[: last_nonempty + 1] + [new_tai, "", tail_blank]
tai_path.write_text("\n".join(lines), encoding="utf-8")
print("台账 PM-449 段追加完成，总行数", len(lines))

# 更新工作记忆
mem_path = pathlib.Path(r"D:\文档\WorkBuddy\FusionTrader\.workbuddy\memory\2026-11-22.md")
text = mem_path.read_text(encoding="utf-8")
if "PM-449" not in text:
    seg = """

---

## PM-449 回合（14:1x · 派 DS-QA-064 闭环 #302）

- **用户指令**：在途任务 #302 可闭环，派 R11 独立复核单闭环。
- **三读一核**：索引 #302 DS-DE-113 与交付件（11-20 15:58/DE-128）三源一致；白名单无此项。
- **PM 实质把关**：返工交付 15:58/DE-128，粗评 PASS_WITH_CAVEAT（四步核实全过：台账 md5 恢复、无造数、T4 真实壁钟、stats 如实）。**#302 可闭环** → 派 DS-QA-064（#351）测试/质量真独立会话 R11 独立复核。
- **新派 DS-QA-064（#351，测试/质量）**：C-1 四步核实、C-2 证据自述矛盾修正、C-3 台账/索引追溯恢复、C-4 硬边界+R11三机械。`pre_dispatch_check.sh` EXIT=0。

**边界**：未写库、未改脚本/交付/裁定/复核报告原文、未判 gate（0/23）、未触 OOS、未升 admission、未起子代理。备份 PM449 两件可回滚。**派单≠复核放行≠R5闭环≠DS-DE-108结案**。**
    mem_path.write_text(text + seg, encoding="utf-8")
    print("记忆追加完成")
else:
    print("已存在 PM-449")