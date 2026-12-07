# Orca × FusionTrader · 任务单流转编排落地方案

> **状态**：方案（待用户拍板）｜**日期**：2026-12-07
> **一句话**：Orca 当「触发器 + 通信总线」，项目 `orchestrator/v1/` 当「业务状态机」——两者分工，不重复造轮子。

---

## 一、分工结论（为什么这样接）

| | 项目 `orchestrator/v1/` | Orca |
|---|---|---|
| 业务规则（状态机/三读一核/签字闸门/DONE校验） | ✅ **完备**（已结案 DS-DEV-051/052/054，有单测） | ❌ 无 |
| 自动触发（定时/事件唤醒） | ❌ 缺触发方 | ✅ automation（`automationRun`/`runAutomationForEvent`） |
| 角色间派单通信 | ❌ 无 | ✅ bot 间消息（`bot_requests`/`bot_replies`/`bot_mail`） |
| 业务规则可维护性 | ✅ 绑定纲领（受控六词/索引唯一）、有单测 | ❌ 硬编码=偏离纲领 |
| 审计可追溯 | ✅ `state/history.jsonl`/`violations.jsonl`/`receipts/` | ❌ 无这套审计 |

**核心判断**：Orca 能「触发流转」（automation 唤醒 bot 跑命令），但不懂业务规则；项目状态机懂规则但没人触发。**接法 = Orca 触发 orchestrator 的 CLI，orchestrator 判状态决定下一步。**

---

## 二、Orca 触发 orchestrator 的接法

### 触发链路
```
Orca automation（定时/事件）
    → 唤醒对应角色 bot
    → bot 执行: python3 orchestrator/v1/orchestrator.py advance [--only <单号>]
    → orchestrator 内部:
        三读一核 → 索引对齐 → DONE校验 → 签字闸门 → 推进/hold/报警
    → 结果经 Orca 通知下个角色 bot（bot 间消息）
```

### 关键特性（为什么高频触发安全）
- `advance` **幂等**、**安全空转**：无任务时「骨架无任务，advance 空转」，不报错；
- **签字闸门**：未 sign 的单，advance 拒绝推进并 hold（`await_sign`），不代签；
- **DONE 只校验**：执行方自落盘，骨架不代写；
- **三源不一致**：自动 hold（`drift`）+ 报警，不硬推。
- 因此触发频率可以设高（如每 5–15 分钟），`advance` 不会做错事。

---

## 三、CLI 完整参数（实测可跑）

```
# 自检（状态机 vs 受控六词漂移检查）
python3 orchestrator/v1/orchestrator.py selfcheck

# 看板（全部任务牌）
python3 orchestrator/v1/orchestrator.py board

# 推进（全部，或 --only 单号）
python3 orchestrator/v1/orchestrator.py advance [--only DS-DEV-075]

# 创建任务
python3 orchestrator/v1/orchestrator.py create \
    --index-row <索引行号> --task-id <单号> --role <de/dev/qa/ar/pm/gk> \
    --title "<任务名>"

# 改派
python3 orchestrator/v1/orchestrator.py repoint --id <单号>

# 签字（DS-DEV-054：五步闸门）
python3 orchestrator/v1/orchestrator.py sign --id <单号> --who <pm/gk> \
    [--step accept|review|r11|close] [--verdict pass|fail] [--back-to dev|test|check] \
    [--reason "<判定说明，打回必填>"]

# 查看单详情
python3 orchestrator/v1/orchestrator.py show --id <单号>
```

---

## 四、Orca 侧配置（界面操作）

### 4.1 建 7 个 bot（对应 7 角色）
每个 bot 的启动提示词 = AGENTS.md 第〇节「会话启动模板」，替换 `<角色>`：
- ① PM(兼产品) → `agents/pm.md`
- ② 架构 → `agents/architect.md`
- ③ 策略线守门人 → `agents/gatekeeper.md`
- ④ 数据工程 → `agents/data-engineer.md`
- ⑤ 开发 → `agents/developer.md`
- ⑥ 测试/质量 → `agents/tester.md`
- ⑦ 外部监督者(按需) → `agents/supervisor.md`

### 4.2 配 automation 触发 `advance`
- 一个 **advance 触发器**：定时（每 5–15 分钟）唤醒 → 跑 `advance`（可 `--only` 指定线，或全量）；
- **不配**任何业务规则到 automation（规则在 orchestrator，Orca 只触发）。

### 4.3 bot 间消息派单
- PM bot 派单 → 执行角色 bot（`bot_requests`）；
- 执行角色 DONE 落盘 → 通知 advance 触发。

---

## 五、落地步骤（建议顺序）

1. **Orca 界面建 7 个 bot**，各贴会话启动模板（填角色）；
2. **配 1 个 advance automation**（定时触发，跑 `advance`）；
3. **验证**：跑一次 `advance` 看 board 变化；造一个 hold 单看闸门是否拒推；
4. **打通 bot 间派单**：PM bot 发单 → 执行 bot 收单 → DONE → advance 推进；
5. 按需给监督者 bot 加只读复核触发器。

---

## 六、风险与边界（如实说明）

1. **Orca automation 配置是界面操作**，我不在命令行直接改——具体「定时触发执行命令」在 Orca 的 automation 管理界面配；
2. **Orca 不知道业务规则**——规则全在 orchestrator，Orca 只触发。若试图在 Orca 里硬编码流转，会偏离纲领（状态词漂移，C3 明令禁止）；
3. **orchestrator 是「每轮全扫」**——高频触发是安全的，但若单量大、每轮全表扫，注意性能；目前 `--only` 可定向；
4. **bot 权限**：执行角色 bot 需有 `terminal`/`command` 能力才能跑 `advance`（Orca 工具能力里已具备）。
