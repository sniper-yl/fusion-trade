# 粗评：DS-DEV-754 · 自流转自愈 2/2：advance 读台账 UnicodeDecodeError 容错（PM 亲跑）

- 单号：DS-DEV-754｜索引 #805｜派单回合 PM-1846｜粗评回合 PM-1847（2027-01-02）｜承接角色：开发｜粗评人：PM
- 交付：outbox `DS-DEV-754.1`（attempt 1，manifest 2/2）
- 结论：**PASS（阻塞 0）**；交付结论 `结论：A1–A3 全 PASS、R1–R3 无违反；修复已落地且回归全绿` 经 PM 独立复跑成立。

## 一、机器门槛（PM 实测）

| 项 | 实测 | 结果 |
|---|---|---|
| manifest 对齐 | 交付 12,505 B / `b38e8e7a5a153b2be338954354e4028b`；patch 19,601 B / `b6cd0f1eb1735b9e830396e0d324a803`，与 `.accepted_manifest.json` 一致 | ✅ |
| evidence_precheck | 放行：矩阵逐项产物/size/MD5/rc 机检通过（E1–E7 + 解释器行） | ✅ |
| 交付件首行/结论行 | `# 交付：DS-DEV-754 · …`；行首 `结论：A1–A3 全 PASS…` | ✅ |
| 三答 | 数据口径声明 / 指标来源声明 / 未成交·未执行记录声明 均在场 | ✅ |
| patch 基线 | 对干净 HEAD 导出（/tmp/pm754-clean）`git apply --check` rc=0；声明改动恰 2 文件（`orchestrator/v1/three_read.py` + 新测试） | ✅ |

## 二、PM 亲跑（独立复跑）

| # | 亲跑项 | 实测 | 结果 |
|---|---|---|---|
| 1 | 新增回归测试 | `pytest orchestrator/v1/tests/test_dev754_ledger_read_tolerant.py -q` → **6 passed**（rc=0；四类样例：正文半字符降级+WARN、重试恢复零 WARN、回合头/签署行关键区 hold、索引目标行 hold、正常不变） | ✅ |
| 2 | 既有测试回归 | `pytest orchestrator/v1/tests/test_three_read*.py -q` → **61 passed, 4 subtests passed**（rc=0，与交付 E4 同数） | ✅ |
| 3 | 生产台账零改动 | `md5sum 虚拟团队/05-台账.md` = `df3773eb53633eb0a52edc4f3d906cf2`（与交付 E5 前后值一致） | ✅ |
| 4 | 修复在位核对 | 工作区 `three_read.py` L118 `_read_tolerant`、L140 `_is_critical_corruption`、L471 read_ledger 接入、L503 `decode_critical`、L743 索引 `row_corrupted` fail-safe hold 在位；调用层 `orchestrator.py` 零改动 | ✅ |
| 5 | 崩溃取证复核 | E1 三处堆栈（01:31:01/02:01:33/06:01:26）与交办口径一致；根因 confirmed/inferred 分节诚实（写者进程名标 inferred） | ✅ |

## 三、形式代改登记（受理人补齐）

- 流转根缺交付/patch 副本 → PM 从 outbox 复制（交付 12,505 B/`b38e8e7a…`；patch 19,601 B/`b6cd0f1e…` 同 MD5），并在流转交付副本单号行后插入 `> **patch**：` 指针行 → 12,805 B / `a25c57d26d3a6eb2e66d6131d27599b7`。outbox 原件未动。

## 四、Caveats（不阻断）

1. **关键区损坏的保守语义**（交付发现 2）：回合头/签署行坏字节 → 该回合排除判级 + 整单 fail-safe hold + 显式 WARN——代价是受影响卡该轮停单待人工核对，属安全侧取舍，符合派单「不静默、不误判」要求。
2. **全量测试未跑**（交付发现 4）：`pytest orchestrator/v1/tests` 全量 120s 超时 + `test_080_isolation_guard.py` 无 PYTHONPATH 导入失败，均为环境性既有问题；按派单 E4 口径以 `test_three_read*`（61 passed）+ 新增（6 passed）为回归基线。
3. 重试窗口 0.30s 上限：并发写入通常几十毫秒完成，严格路径零额外开销；不拖慢整点扫描。
4. 工作区脏树隔离同第 1 单：patch 以干净 HEAD 基线生成（E7），结案 `git apply --cached` 只入本单 hunk。
5. 证据留档：`虚拟团队/流转/_queue/outbox/DS-DEV-754.1/_evidence/DS-DEV-754/`。
