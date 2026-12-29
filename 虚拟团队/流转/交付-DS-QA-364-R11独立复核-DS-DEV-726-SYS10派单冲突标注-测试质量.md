# 交付：DS-QA-364 · R11 独立复核 DS-DEV-726 SYS-10 派单冲突标注（第 4 次）

> 结论：**PASS_WITH_CAVEAT**（C1–C9 全部 PASS；4 条 caveat 均为派单元数据/入库顺序问题，非交付件缺陷）
> 被复核单：DS-DEV-726（#741）· 交付件 `DS-DEV-726.3`
> 复核报告：`复核报告-DS-QA-364-DS-DEV-726-SYS10派单冲突标注-测试质量.md`
> 复核基线：`master@971ce98e` + `patch-DS-DEV-726-sys10.patch`（20,026 B / c82c43a1…）

| 判据 | 结论 |
|---|---|
| C1 四件齐 + 指纹 | PASS（patch apply rc=0；四件 size+MD5 与 §十三 4/4 一致） |
| C2 新单缺块 fail-closed | PASS（缺块 rc=1 禁止派单；合法块 rc=0） |
| C3 格式非法可读报错 | PASS（5 类非法样本 rc=2；合法 rc=0） |
| C4 六类判定 | PASS（8 组全符合） |
| C5 存量豁免 + scan 不误报 | PASS（EXEMPT rc=0；未提交缺块 rc=2；scan 877 件 0 非法） |
| C6 真实回放 150/151/152 | PASS（150∥151 rc=0；152 与两者 rc=1） |
| C7 G-4 段未回退 | PASS（G-4 计数 3=基线；主仓 verify-dispatch 9/9 PASS） |
| C8 全量回归 + bash -n | PASS（inline：基线 3F/700P、打补丁 3F/709P，失败集相同，+9 passed；CAVEAT 1 复算一致） |
| C9 零越权 | PASS（patch 仅 4 件，无 data/、src/） |

## 交付物

| 类别 | 文件 |
|---|---|
| 复核报告 | `复核报告-DS-QA-364-DS-DEV-726-SYS10派单冲突标注-测试质量.md` |
| 证据日志 | `logs/E1-C1-fingerprint.log`、`logs/E2-C2-fail-closed.log`、`logs/E3-C3-bad-samples.log`、`logs/E4-C4-six-categories.log`、`logs/E5-C5-exempt-scan.log`、`logs/E6-C6-replay.log`、`logs/E7-C7-g4.log`、`logs/E8-C8-regression-baseline.log`、`logs/E8-C8-regression-patched.log`、`logs/E8b-C8-regression-patched-inline.log`、`logs/E8c-C8-regression-baseline-inline.log`、`logs/E9-C9-overreach.log` |

## 关键观察（供 PM 处置，不要求开发返工）

- **O-1**：DS-DEV-728 已在主仓工作区修改 `scripts/dispatch_template.md`（16059 B / 477907fa…，§二-B、§五），§十三 记「未改」与现状不符；本单 patch 的 §十三 hunk 在 `@@ -254`，区域不重叠，但入库顺序需 PM 协调。
- **O-2**：`e0e3594` 为 13 件混合提交，非「4 件施工 + 文档」；本单权威施工件为 patch 4 件。
- **O-3**：SYS-10 fail-closed 仅在派单文件已存在时生效；建议把「写完派单件后复跑 pre_dispatch_check」写成流程硬步骤。
- **O-4**：§一 指纹行混用 HEAD 基线与工作区脏值，建议后续派单分列「基线 / 交付」。

## 复现方式

```bash
git worktree add --detach /tmp/qa3644-wt 971ce98e
cd /tmp/qa3644-wt && git apply <repo>/虚拟团队/流转/patch-DS-DEV-726-sys10.patch
md5sum scripts/conflict_check.py scripts/pre_dispatch_check.sh scripts/dispatch_template.md orchestrator/v1/tests/test_sys10_conflict.py
FT_ZCODE_MODE=inline PYTHONPATH=$PWD/orchestrator/v1 <repo>/.venv/bin/python -m pytest orchestrator/v1/tests -q
```

## 三必答

- **数据口径声明**：仅复核 SYS-10 脚本行为，不涉及行情/复权/因子/交易数据口径，未读写生产库。
- **指标来源声明**：全部指标来自本轮独立实跑（git/md5sum/stat/rc/pytest），基线 971ce98e，补丁 c82c43a1…。
- **未成交·未执行记录声明**：只读复核，未下委托、未写库、未触碰 `data/`。
