# HOLD：SL-DE-900（索引 #9001）

- 时间：2026-12-06T04:03:29Z｜类型：receipt_rejected
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 角色自证不符：投于 sessions/de/，本阶段期望 qa/
- 署名角色段不符：fm.role='de' ≠ 期望 'qa'
- 无 PENDING 投递登记，mtime 时序不可证 → 拒收（不默认放行）
