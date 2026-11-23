import pathlib

# 1. 追加索引 PM-438 段
idx_path = pathlib.Path("虚拟团队/流转/00-任务闭环索引.md")
lines = idx_path.read_text(encoding="utf-8").split("\n")
last_nonempty = max(i for i, l in enumerate(lines) if l.strip())
new_seg = """### 变更记录 · 2026-11-22 10:2x（PM，派单 DS-AR-058 裁定映射口径，R7 追加写）

1. **用户指令**：派单架构/PM 裁定映射口径（四个待裁定项：取值域、来源、映射规则、NULL 语义）。
2. **三读一核**：索引 #344 DS-AR-058 与派单文件三源一致；白名单无此项。
3. **PM 实质把关**：四个待裁定项明确列出（取值域、来源、映射规则、NULL 语义），B 侧 signal_type 值域 `{'hold'}`、A 侧全 NULL（NOT_SAME_SEMANTIC）。待架构裁定后，数据工程按裁定落地 L217 代码。
4. **派单 DS-AR-058（#344，架构）**：四个待裁定项逐项裁定（取值域、来源、映射规则、NULL 语义），禁造数、不擅自映射。`pre_dispatch_check.sh` EXIT=0。
5. **边界**：未写库、未改脚本/交付/裁定/复核报告原文、未判 gate（0/23）、未触 OOS、未升 admission、未起子代理。备份 `data/00-任务闭环索引.bak-20261122-PM438.md` + `data/05-台账.bak-20261122-PM438.md` 可回滚。与台账 PM-438 对应。**裁定 ≠ 可改表 ≠ 放行 ≠ R5 闭环 ≠ de038 出实测 ≠ DS-DE-108 结案 ≠ 升 admission**。
"""
tail_blank = "\n".join(lines[last_nonempty + 1:])
lines = lines[: last_nonempty + 1] + [new_seg, "", tail_blank]
p.write_text("\n".join(lines), encoding="utf-8")
print("索引 PM-438 段追加完成，总行数", len(lines))

# 2. 追加台账 PM-438 回合
tai_path = pathlib.Path("虚拟团队/05-台账.md")
lines = tai_path.read_text(encoding="utf-8").split("\n")
last_nonempty = max(i for i, l in enumerate(lines) if l.strip())
new_tai = """## 回合 PM-438 · 派单 DS-AR-058 裁定映射口径（PM·系统线，2026-11-22 10:3x）

**用户指令**：派单架构/PM 裁定映射口径（四个待裁定项：取值域、来源、映射规则、NULL 语义）。

**三读一核**：索引 #344 DS-AR-058 与派单文件三源一致；白名单无此项。

**PM 实质把关**：四个待裁定项明确列出（取值域、来源、映射规则、NULL 语义），B 侧 signal_type 值域 `{'hold'}`、A 侧全 NULL（NOT_SAME_SEMANTIC）。待架构裁定后，数据工程按裁定落地 L217 代码。

**派 DS-AR-058（#344，架构）**：四个待裁定项逐项裁定（取值域、来源、映射规则、NULL 语义），禁造数、不擅自映射。`pre_dispatch_check.sh` EXIT=0。

**边界**：未写库、未改脚本/交付/裁定/复核报告原文、未判 gate（0/23）、未触 OOS、未升 admission、未起子代理。备份 `data/00-任务闭环索引.bak-20261122-PM438.md` + `data/05-台账.bak-20261122-PM438.md` 可回滚。与索引 PM-438 段对应。**裁定 ≠ 可改表 ≠ 放行 ≠ R5 闭环 ≠ de038 出实测 ≠ DS-DE-108 结案 ≠ 升 admission**。
"""
tail_blank = "\n".join(lines[last_nonempty + 1:])
lines = lines[: last_nonempty + 1] + [new_tai, "", tail_blank]
tai_path.write_text("\n".join(lines), encoding="utf-8")
print("台账 PM-438 段追加完成，总行数", len(lines))

# 3. 更新工作记忆
mem_path = pathlib.Path(r"D:\文档\WorkBuddy\FusionTrader\.workbuddy\memory\2026-11-22.md")
text = mem_path.read_text(encoding="utf-8")
if "PM-438" not in text:
    seg = """

---

## PM-438 回合（10:3x · 派单 DS-AR-058 裁定映射口径）

- **用户指令**：派单架构/PM 裁定映射口径（四个待裁定项：取值域、来源、映射规则、NULL 语义）。
- **新派单 DS-AR-058（#344，架构）**：🆕 裁定四个待裁定项（取值域、来源、映射规则、NULL 语义），禁造数、不擅自映射。`pre_dispatch_check.sh` EXIT=0。
- **边界**：未写库、未改脚本/交付/裁定/复核报告原文、未判 gate（0/23）、未触 OOS、未升 admission、未起子代理。备份 PM438 两件可回滚。**裁定 ≠ 可改表 ≠ 放行 ≠ R5 闭环 ≠ de038 出实测 ≠ DS-DE-108 结案**。
"""
    mem_path.write_text(text + seg, encoding="utf-8")
    print("记忆追加完成")
else:
    print("已存在 PM-438")