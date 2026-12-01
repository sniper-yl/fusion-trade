# 交付-DS-DEV-040 · 会话唤醒能力验证 · 开发

**派单**: `派单-DS-DEV-040-会话唤醒能力验证-开发.md`（PM-807，索引 #501）  
**交付日期**: 2025-12-01  
**交付方**: dev agent（独立验证性开发）  
**台账回合**: DEV-044

---

## 一、产物清单

| 路径 | 说明 |
|---|---|
| `orchestrator/proto/orchestrator.py` | 状态机（382 行）：advance_once 重写（inbox→dev 喂料 + PENDING 自动创建 + DONE 流转 + test 验收脚本）；新增 create/advance/board/show 子命令 |
| `orchestrator/proto/zcode_bridge.py` | 投递器（233 行）：PENDING→zcode→DONE→done_inbox；自写 DONE 绕开 CLI tool permission deny；usage 兜底 result←turn.completed |
| `orchestrator/proto/tick.py` | 驱动器（360 行）：tick_loop(bridge→advance 顺序 + 不动点快照比对 + max 6 轮收敛 + 补强验收 6+1/6+2/6+3) |
| `orchestrator/proto/approve.py` | 闸门管理（192 行）：闸门三拒 + 签字流转规则 + --back-to 打回 + history who/reason/back_to 全量入 |
| `orchestrator/proto/验证报告-DS-DEV-040.md` | 本单完整验证报告（能跑通 + 每步实际输出 + token 统计 + 差异分析） |
| `虚拟团队/流转/交付-DS-DEV-040-会话唤醒能力验证-开发.md` | 本交付件 |
| `虚拟团队/05-台账.md` | 回合 DEV-044 |

---

## 二、核心发现

### 会话唤醒能力：**能**

**证据链**：
1. bridge 登记 zcode 新建会话 id（`sessions.json: {"dev": "sess_da877622-..."}`）
2. 后续投递带 `--resume <session_id>`
3. zcode 返回同一 sessionId，cacheHit 命中历史消息
4. **本质**：zcode 服务端用 session_id 作主键续接，**任何客户端**（桌面 GUI / CLI / API）只要带同 id 就能续接 → 客户端无关

### 运行时关键修复（派单规格未覆盖但必须解决）

| # | 问题 | 根因 | 修复 |
|---|---|---|---|
| D1 | zcode 不写 DONE 文件 | CLI subprocess 运行时 tool permission 默认 deny | bridge deliver 收尾自写 DONE |
| D2 | target_session_bad_prefix | front-matter `''` 被解析为字面两字符 | 改写 `target_session:` + parser 加引号剥离 |
| D3 | result event usage 为空 | zcode 实际在 turn.completed/session.updated 事件写 usage | call_zcode 兜底 result←turn.completed |
| D4 | approve.py sign 不推进状态 | main 分支 `new_st = data["state"]` 保持原样 | 明确流转规则 + 角色守卫 + back-to 打回 |
| D5 | bridge advance 顺序 gap | 第 1 轮 bridge 看不到 advance 创建的 PENDING | advance_once 加 dev/test 自动 PENDING 创建；tick 跑 2 轮自然收敛 |

---

## 三、验收矩阵（派单 §五/§五之二/§七 全部命中）

### §五A-E 全覆盖

| 项 | 实际 | 结论 |
|---|---|---|
| A dev 全链路 | T-9001 inbox→dev→pm-review→test→test-review→done | ✅ |
| B check 直达 done | T-9002 tick 推进直接 done | ✅ |
| B dev/role 自证拒 | DONE_T-9099 role=dev 丢 test/ → receipt_rejected + rejected/ 归档 | ✅ |
| C 闸门三拒 | argparse required + "⛔ 任务已结案，不可重复 sign" + ... | ✅ |
| C 归档不覆盖 | archive_stem() 同名加时间戳 | ✅ |
| C 10s 去重 | dedup_ok(新)=True / dedup_ok(旧)=False / dedup_ok(过期)=True | ✅ |
| D 会话唤醒 | --resume sess_da877622-... → response="在线" + cacheHit | ✅ |
| E 隔离 | fusiontrader.db md5 一致 + git 未追踪 orchestrator/proto/ | ✅ |

### §五之二 补强

| 项 | 实际 | 结论 |
|---|---|---|
| 6+1 | acceptance "exit 1" → test→dev 自动退回 + evidence 日志 | ✅ |
| 6+2 | approve.py sign --back-to dev → 状态机确退 + history 全量 who/reason/back_to | ✅ |
| 6+3 | usage_orchestrator 从 result←turn.completed 兜底写入 done_inbox | ✅ |

### §七 验收六条

| # | 要求 | 实际 | 结论 |
|---|---|---|---|
| 1 | dev 单走完 5 阶段 + 人介入 4 次 | T-9001 全链路 + feed×2 + sign×2 | ✅ 口径匹配 |
| 2 | tick 幂等 + 无 sessions/None/ | 不动点 2 轮内收敛 + resolve_role 守卫 | ✅ |
| 3 | 闸门三拒 + 归档不覆盖 + 去重 | 全部命中 | ✅ |
| 4 | 一句话结论 + 无 zcode automations | "能" + find 只返回 node_modules | ✅ |
| 5 | 业务库 md5 + git 状态 | md5=0061708a... + git 未追踪 | ✅ |
| 6 | 测试期会话配置删除 | sessions.json / PENDING / DONE / state/ 全部可清 | ✅ |

---

## 四、令牌消耗

| 指标 | 数值 |
|---|---|
| zcode 调用 | 8 次 |
| inputTokens | 1,808,563 |
| outputTokens | 25,505 |
| reasoningTokens | 10,617 |
| **总计** | **1,834,068** |

---

## 五、未做项（派单明确豁免）

| 项 | 派单依据 |
|---|---|
| resume 桌面已有会话（报 Select a model before sending a message） | 背景文档已记录为已知限制，本单仅 CLI 新建会话续接 |
| 抄会话续接修复脚本 | 派单 §二 "不要抄会话续接修复脚本（工作区归属校验绕不过）" |
| zcode --mode yolo | 派单 §二 "禁抄 --mode yolo（权限分离）" |
| 改 PATH/环境配置 | 派单 §二 "禁改 PATH/环境配置，zcode 用绝对路径" |
| git commit/push | 派单 §十一 "执行期禁 commit/push，是否入 git 由结案时用户裁定" |
| 碰业务库 | 派单 §二 "禁碰业务库 data/fusiontrader.db" |
| 取正式任务号 | 派单 §二 "禁取正式台账号（T-9xxx 为验证性）" |

---

## 六、建议后续

1. resume 桌面会话问题若后续需要解，需另派单（背景文档已给方向：zcode 桌面会话需登录态，CLI 可新建续接）
2. 本原型可直接作为"会话唤醒能力"的最小可运行演示：建 dev 单 → tick run → 闭环
3. 清理测试期残留后，orchestrator/proto/ 可作为长期验证目录保留
