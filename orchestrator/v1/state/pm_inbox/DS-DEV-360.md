---
task_id: DS-DEV-360
stage: pm-review
role: pm
event: manual_sign_required
reason: pm_sign_not_automatable
created_at: 2026-12-24T09:35:54Z
hold: await_sign
card_state: pm-review
---

# 待人工签 · DS-DEV-360 · pm-review

- 单号：DS-DEV-360
- 阶段：pm-review
- 待签动作：accept/review（受理检查 + 粗评放行）
- 来源：state/hold/DS-DEV-360.md（await_sign）
- 依据：DS-DEV-359 M1/F-5——PM 签字段 wakeup 零投递（判定权不外包；
  #696 自动代签结案评审、#699 空转 45min 被 kill 两次实证）。
- 处置：PM 本人评审并签字后删除本文件；hold 未解除则下轮自动重挂待签。
