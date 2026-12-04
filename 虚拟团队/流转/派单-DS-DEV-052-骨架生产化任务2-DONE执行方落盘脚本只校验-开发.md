# 派单：DS-DEV-052 · 骨架生产化任务2（DONE 执行方落盘 + 脚本只校验不代写）

- 线别：系统线 · 角色：开发 · 索引 #539 · 派发回合 PM-941
- 依据：`立项单-任务流转骨架生产化-PM.md` §三 项2（核心证据链项）+ §一 制度前提
- 前置：任务1（DS-DEV-051）已结案（PM-938），真单号+三读一核+映射层已落地 `orchestrator/v1/`

## §一 任务目标

**核心**：DONE 回执必须由执行方（角色会话）自己落盘，骨架脚本**只校验、绝不代写**——否则 R11 证据链不成立（骨架代写 DONE = 伪造执行方回执）。

1. **DONE 落盘权属执行方**：`sessions/<role>/DONE_<id>.md` 只能由该角色会话写入；骨架（bridge/orchestrator）**无任何写 DONE 的代码路径**。
2. **脚本只校验**：bridge collect_done 收到 DONE 时，仅做——存在性校验 + 署名/角色段校验 + mtime 时序校验 + front-matter 解析；校验失败 → 拒收（`receipt_rejected`）+ hold，**不补写、不生成占位 DONE**。
3. **代写路径清零**：全量扫描 `orchestrator/v1/`，凡有脚本生成/写入 DONE_*.md 的代码 → 删除或改为拒绝；原型 `orchestrator/proto/` 的代写行为**不得继承**（原型仅作只读参考）。
4. **证据链闭环**：DONE 缺失/校验不过 → 任务停在当前态 + `state/hold/` 记录原因；**绝不因 DONE 缺失而自动推进或伪造完成**。

## §二 执行约束

- 制度前提不变（立项单 §一）：骨架不持状态权、不写权威三件
- 生产代码改 `orchestrator/v1/`；原型 `orchestrator/proto/` 只读零污染
- 不碰生产库、不碰在办单（#440/#529/#505）、不挂定时器（项5才允许）
- 不 git commit/push

## §三 验收门槛

| # | 判据 | 实证方式 |
|---|---|---|
| E1 | 骨架无 DONE 写入代码路径 | 全量 grep `orchestrator/v1/` 写 DONE 的代码 = 0（排除只读校验） |
| E2 | DONE 由执行方落盘：真会话写 DONE → bridge 收→校验通过→推进 | 活体：手动以角色身份落 DONE，bridge 收取 |
| E3 | DONE 缺失不伪造：任务无 DONE → hold 不推进、不生成占位 | 活体：无 DONE 单 advance → hold |
| E4 | 校验不过拒收：DONE 署名/角色段/mtime 不符 → receipt_rejected | 活体：造错 DONE（错角色/早 mtime）→ 拒收 |
| E5 | 原型代写行为不继承：proto 若有写 DONE 代码，v1 对照确认已移除 | grep 对照 proto vs v1 |
| 反例 | C1 脚本试图代写 DONE → 拒；C2 DONE 缺失仍推进 → 拒；C3 校验不过仍收 → 拒 | 自造反例复跑 |

## §四 取证与交付

- 交付件首行「# 交付：DS-DEV-052」；取证 `data/dsdev052/`（E1~E5+C1~C3 命令原样输出）
- 台账回合 DEV-0xx（落盘前 grep 自证=0，只增不复用）
- 三必答

## §五 边界

- 本单=任务2（DONE 只校验化）；approve 闸门实测+PM 态扩展（项3）、真单全链（项4）、定时器（项5）不在本单范围
- 交付后 PM 粗评 → 必派 R11（代码改动）→ 通过后派任务3

*PM · 2026-12-03 · PM-941 · DS-DEV-052 · DONE 执行方落盘+脚本只校验 · 核心证据链项 · 待执行*
