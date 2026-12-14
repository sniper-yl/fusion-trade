# 派单：DS-QA-303 · 独立复核 DS-DEV-328（safeio 白名单内容校验加固）

**派单方**：项目经理（PM）　**执行方**：测试质量（QA）
**单号**：DS-QA-303（系统线测试/质量；R11 独立复核）
**R11 类型**：R11 独立复核（写路径守卫加固 + §0 前置补丁补应用；核心豁免限 `safeio.py` 一份）
**上游**：DS-DEV-328（#653，PM-1370 派单；交付 PASS_WITH_CAVEAT 2026-12-14 14:24）
**PM 粗评结论**：PASS_WITH_CAVEAT（`流转/粗评-DS-DEV-328-safeio白名单内容校验加固-PM.md`；PM 亲跑内容守卫 14 OK、test_state_map 16 OK、全量 50 OK）
**派单时点**：2026-12-14

---

## 一、任务说明

- **复核对象**：`流转/交付-DS-DEV-328-safeio白名单内容校验加固-开发.md` + `流转/DS-DEV-328.patch`（20,369 B / MD5 `0f9d57fe91dba8e3a05dabf5cab553b3`）+ patch 内 `orchestrator/v1/safeio.py`（唯一核心改动）与 `orchestrator/v1/test_state_map.py`（§0 前置补丁 + 新测试）。
- **本单任务**：R11 独立复核，**不得采信开发/PM 自述**；独立 worktree（基线 `8b63280`）apply patch，独立复跑 E1–E8 + R1–R6。
- **R11.1 独立性**：报告首屏三要素齐全；报告 mtime 晚于复核单与交付件；不复用 PM 粗评输出。
- **不改写代码/派单/台账/索引/流水**；真实权威文件只读；不 commit / push。

## 二、独立实证要求（≥7 项，附真实命令 + 输出）

1. patch apply --check / apply、文件清单 + MD5、基线 commit；§0 前置补丁段与新增内容校验段可分列核查；
2. 内容守卫测试独立复跑：`python3 -m unittest -v tests.test_safeio_content_guard`（14 例），逐条指认 E1–E4 与 R1–R6 覆盖；
3. **边界实证**：`git diff 8b63280 -- writeback.py fs_queue.py wakeup.py state_map.py v1bridge.py three_read.py heartbeat.py sign_gate.py orchestrator.py proto adapters` 全空；唯一核心改动为 `safeio.py`；
4. `test_state_map` 16 OK + 全量 `unittest discover -s . -p 'test*.py'` 50 OK 独立复跑；基线既有失败（DS-DEV-325 补丁未应用）确认消除；
5. 真实索引/流水/台账/state violations sha256 前后一致、零写入实证；
6. **O4 CAVEAT 独立核查**：读 `writeback.py:64-77` 确认 `_atomic_write` 只调 `_guard`、不经过 `guard_write`；报告中必须登记且不得宣称"所有写回路径已受保护"；
7. stale docstring（`test_state_map.py:117-120`「实现待加固」）作为轻微观察项登记，判定是否阻断（PM 粗评判不阻断）。

## 三、产出路径

- `虚拟团队/流转/复核报告-DS-QA-303-独立复核-DS-DEV-328-测试质量.md`
- 回执：`orchestrator/v1/sessions/qa/DONE_DS-DEV-303.md`
- 非 PM worktree 产出同批导出到 PM 主仓 `虚拟团队/流转/`（未导出=未交付）。

## 四、结论分档

`PASS / PASS_WITH_CAVEAT / FAIL`；**O4 必须作为 CAVEAT 显式登记**（若报告未提 O4，判 FAIL 退回补充）。

## 五、依据

DS-DEV-328 派单文件 §一/§三-A/§三-B/§九 O4、粗评报告、`纲领/05-公共条款.md` §一、`纲领/01-状态与流程定义.md`、`纲领/04-红线与约束.md` R11/R11.1。

> 📌 提示词见会话正文（公共条款 §一）。

*PM（本会话） · 2026-12-14 · DS-QA-303 派单 · R11 独立复核 DS-DEV-328*
