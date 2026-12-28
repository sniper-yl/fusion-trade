# 粗评：DS-DEV-722 K-1 改「patch 目标路径判域 + 本线豁免」attempt 3 · PM

> **单号** DS-DEV-722｜**索引** #733｜**粗评回合** PM-1692（2026-12-28，接 PM-1691 用户裁定 (a) 与 R7 PM-1684 打回重交）
> **结论**：**PASS（放行 R11 DS-QA-359 / #734，按 PM-1691 R8 基线漂移口径补核 delta）**

## 一、取件核对（attempt 3，queue accepted 21:24:37）

| 件 | size | mtime | MD5 |
|---|---:|---:|---|
| `_queue/outbox/DS-DEV-722.3/交付-DS-DEV-722-K1改路径判域-开发.md` | 4962 | 1798464183 | `9b441c77aa9590ae15dcac011d8960ec` |
| `patch-DS-DEV-722-K1改路径判域-开发.patch` | 15471 | 1798462140 | `f5adecfb55857d695cb36d14c400df8a` |
| `DONE_DS-DEV-722.md` | 251 | 1798464225 | `14ee8992300901ffac6a5979bfca3b29` |

`pm_inbox/_accepted/DS-DEV-722.md` 已更新为 `stage=dev（attempt=3）`、`机械检查：六项全过`、`改动行数：+212/-33`；7 件 E1–E5/E1b/E1c 证据均实算指纹非零。

## 二、粗评逐项

1. **patch 独立可应用**：`git apply --check --whitespace=nowarn` 对 clean HEAD（`36680a0`，722 两文件自 `bdd9ad3` 未再改动）rc=0；仅 `scripts/queue_ticket.py` + 新测 `orchestrator/v1/tests/test_dev722_k1_path_domain.py`。
2. **R7/R8 补齐**：R7 PM-1684 打回因遗漏 ⑥-A 第 6 条 SL 命名子目录豁免；attempt 3 按用户裁定 PM-1691 把 `SL_OWN_SCRIPT_RE` 改为 `^scripts/(?:slde|sld)[^/]*(?:/[^/]+)*\.py$`，4 例 R8 回归（slde/sld 命名子目录过、多层过、非 .py 拦）+ `test_sl_own_script_subdir_blocked` 保留（任意子目录仍拦），E2 30/30 passed。
3. **PM-1691 矩阵加固**：`_check_matrix` 前 3 列禁 TBD/待填/占位、size/mtime>0、MD5 禁全零；`test_dev715_matrix_gate.py` +3 例，聚焦 45/45 passed。
4. **双树全仓回归（E1）**：从双树根目录跑，baseline 42F/1230P/34E vs dev 42F/1260P/34E；76 项 FAILED/ERROR 节点集合逐字相同，dev 净增 +30 passed（全部来自本单新测），零新增失败。
5. **真样本与契约（E3/E4/E5）**：SL-DE-147.1 真 patch 旧判 3 命中→新判 0 命中；纯文档单 K-1 判过（T22-3）；`check_delivery` 签名与 `list[dict]` 返回契约兼容。
6. **越权边界**：未碰 `queue_monitor.py`、`data/`、台账本体、`虚拟团队/纲领/`，未接生产库、未联网。

## 三、放行与基线漂移登记

- **#733 执行中 → 待复核**；**#734 DS-QA-359 暂缓 → 已派发**，以 R8 新口径补核 delta（首轮已过项不重跑）。
- **PM-1691「先上车后补票」**：现网 `scripts/queue_ticket.py` 与外层未跟踪新测文件已按 attempt 3 判 seal，尚未入库；HEAD 入库基线不含该改动。R11 与后续提交须显式登记该漂移，不得误判为越权改动。R11 PASS 后立即按 §十提交范围入库。
- **提交人/编号**：PM，R11 结案后按 PM 号段取号提交；禁 `git add .` / `git add -A`。

*PM · PM-1692 · 2026-12-28*
