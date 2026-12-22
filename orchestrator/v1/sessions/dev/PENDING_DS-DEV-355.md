---
task_id: DS-DEV-355
stage: dev
role: dev
created_at: 2026-12-22T08:38:19Z
---

# 待执行：DS-DEV-355（dev，角色 dev）

完成后由**执行方会话自己**落盘 `sessions/dev/DONE_DS-DEV-355.md`，front-matter 必含 `task_id` / `role: dev`。
骨架只校验收取、**绝不代写**（safeio 对 DONE_* 一律拒写）；缺失/不合格 → 停单不伪造。

## PM-1522 返工指令（受理检查不过 → 打回 dev，2026-12-22T08:37Z）

- **打回原因（仅格式）**：`sign_gate.validate_deliverable(text, role="DEV")` 实测 fails =
  `缺三必答字段「数据口径声明」` + `缺三必答字段「指标来源声明」`（`未成交` 已命中）。
  交付件 §九 现写「**数据口径**」「**指标来源**」「**未成交**」，而权威源 `纲领/06-协议格式.md`
  §76/§95–97/§106 写死的是「**数据口径声明**」「**指标来源声明**」「**未成交/未执行记录**」——
  机检（`sign_gate.ACCEPT_REQUIRED_MARKERS`）按字面匹配，缺「声明」二字即判不合格。**gate 无误，交付件用简称。**
- **需做（不涉代码返工）**：把 `虚拟团队/流转/交付-DS-DEV-355-自流转收尾卫生bridge出库与派单SOP补建卡-开发.md`
  §九 三行字段名补全为「**数据口径声明**」「**指标来源声明**」「**未成交/未执行记录**」（正文「不适用 — 本单属工程/仓库卫生…」原样保留），
  同步更新 §十一 MD5 表中**交付件自身**的 MD5（patch / 回执不受影响），重新落盘 `sessions/dev/DONE_DS-DEV-355.md`
  （front-matter 含 `task_id: DS-DEV-355` / `stage: dev` / `role: dev`）。
- **勿动**：patch 内 17 个 bridge 出库、`.gitignore`、`versioning_policy.md`、`dispatch_template.md` §十一 ①②③④ 一字不改
  （patch MD5 若未变则保持 `4cba5143c2da239fbef4bfbde8f99fc0`）；不改任何代码与测试。
- **重交后**：PM 重新受理检查 → 粗评 → 派 R11 **DS-QA-336**（索引 #687 预取未消耗）。
