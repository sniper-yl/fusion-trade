# 复核报告 · SL-QA-053 · 独立复核 SL-DE-124（iFinD 抽查脚本 counts 汇总 bug 修复）· 测试/质量

> **总评（三档）：PASS**
> 复核放行 ≠ SL-DE-121 整体闭环 ≠ R5 闭环 ≠ DS-DE-108 结案 ≠ 升 admission ≠ gate 放行（gate 判定归守门人）。

- **单号**：SL-QA-053（测试/质量独立复核）
- **派发角色**：守门人（策略线，粗评 SL-223 通过）
- **承接角色**：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非子代理、非代笔）
- **复核对象**：`交付-SL-DE-124-iFinD抽查脚本counts汇总bug修复-数据工程.md`（台账 DE-157，mtime 2026-11-22 10:03）
- **复核时点**：2026-11-22 11:0x
- **取证方式**：全程 mode=ro 只读核验脚本源码 / run JSON / 交付件 R7 注记 / 底座台账
- **台账回合**：SL-226（前最大 SL-225，落盘前 `grep -c '^## 回合 SL-226'`=0 自证）

---

## 一、功能与测试

### 1.1 L297 bug 修复验证 → ✅ 独立读源码确认

`scripts/dsde122_monthly_spotcheck.py` L297 当前源码：

```python
counts = {"COMPARED": sum(1 for x in results if x["status"] == "COMPARED"), "AUDIT": len(audits), "NOT_RUN": sum(1 for x in results if x["status"] == "NOT_RUN")}
```

- ✅ `counts.COMPARED` 已从硬编码 `0` 改为按 `results` 实际状态累加（`sum(1 for x in results if x["status"] == "COMPARED")`）。
- ✅ 脚本 md5 实测 `82118262d6e1cbd901768b920c8e6877`，与交付声称一致。

### 1.2 修后 run JSON → ✅ 独立读核

`data/dsde122/run_20261122_100106.json`：

- 12 个 iFinD 批次全部 `ok=false`，报 `URLError: WinError 10061`（目标计算机积极拒绝）。
- `counts={COMPARED: 0, AUDIT: 0, NOT_RUN: 12}`——与逐条实际状态一致（12 条全部 `ifind_source_unavailable`）。
- **iFinD 源不可达如实 NOT_RUN=12，不伪造 COMPARED=11**——与 R1 禁造数红线一致。

### 1.3 iFinD 源状态 → ✅ 如实确认

- 12 批次 100% 报 `WinError 10061`，iFinD 网关当前不可达。
- 派单 §四.2 示例 `COMPARED=11` 针对 iFinD 可用场景；本次源不可用，如实 NOT_RUN=12 优于伪造数据（R1 优先）。

---

## 二、R7 勘误注记抽查 → ✅ 已追加

`交付-DS-DE-122-iFinD抽查机制制度化落地-数据工程.md` 末尾已追加 R7 勘误注记（承接 SL-QA-051 C-2①/C-2②）：

- **C-2① LastTaskResult**：原 §四 自述"=0（闸门静默退出）"→ 勘误：实测=1（`sys.exit(1)`），原文不改、以注记为准。
- **C-2② as-of 打点覆盖率**：原 §二 自述"本轮 20261121"→ 勘误：仅 3/12 带日期值、9/12 null，as-of 覆盖率表述偏乐观。
- 两处均为 R7 只增不改、原文保留、以注记为准。

---

## 三、红线与约束（独立复核）

| 项目 | 结果 | 说明 |
|---|---|---|
| R1 | 通过 | iFinD 不可达如实 NOT_RUN=12，不伪造 COMPARED=11；脚本无 random/simulate/兜底源 |
| R5 | 通过 | 仅改脚本一行 + 交付件追加注记；未写生产库业务表 |
| R7 | 通过 | run JSON 追加不覆盖原 run；R7 勘误注记追加不改原文；历史 run JSON 保留 |
| R11 | 通过 | 本报告由测试/质量真独立会话产出，交付件不含复核结论 |
| C1~C8 | 通过 | 修复范围/依据/留痕/边界均合规 |
| PM-088 | 通过 | 交付件写"禁写双源交叉验证通过（PM-088）"，为禁语声明、非违规；全文无违规表述 |
| admission | 通过 | DA-CMN-06 status=ok / admission=admitted / health=ok，未变 |
| 零越权 | 通过 | 未判 gate、未触 OOS、未写生产库业务表、未改 src/ 其他文件、未起子代理 |
| py_compile | 通过 | 脚本语法合法（md5 c9e65b81→82118262） |

**结论：放行。**

---

## 四、总评与效力边界

- **三档总评：PASS**。L297 bug 修复正确、md5 一致；修后 run JSON 如实 NOT_RUN=12 不造数（R1 优先）；R7 勘误注记两处已追加不改原文；DA-CMN-06 admission 未变；零越权全守。
- **人话结论**：bug 修得对、不可用时不造假、勘误补得全——该订正单合格。
- 复核放行 ≠ SL-DE-121 整体闭环 ≠ R5 闭环 ≠ DS-DE-108 结案 ≠ 升 admission ≠ gate 放行。
- 本复核全程 mode=ro、零写库、未改任何角色产出与索引主表、未起子代理、未造数（R1）。

**依据**：`复核单-SL-QA-053`；`交付-SL-DE-124`（DE-157）；`scripts/dsde122_monthly_spotcheck.py`（md5 82118262d6e1cbd901768b920c8e6877 实测、L297 源码直读）；`data/dsde122/run_20261122_100106.json`（12 批全 false、counts NOT_RUN=12）；`data/dsde122/run_20261121_230504.json`（对照）；`交付-DS-DE-122-iFinD抽查机制制度化落地-数据工程.md`（R7 勘误注记追加在案）；`data/底座-数据资产台账.json`（DA-CMN-06 admission/health/status 实查）；`data/slde124/slde124_summary.json`；台账 SL-223；`01-红线与约束.md` R1/R5/R7/R11；PM-088。

*测试/质量独立复核 · 2026-11-22 · SL-QA-053 · 台账回合 SL-226 · PASS*