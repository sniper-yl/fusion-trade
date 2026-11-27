# 派单：DS-DEV-024 dsde118 收尾路径崩溃修复（R-3/R-4 未执行）

> **单号**：DS-DEV-024　**派发角色**：PM　**承接角色**：开发
> **任务性质**：缺陷修复（P0，已在生产触发）　**立单时间**：2026-11-27 20:4x
> **台账回合**：PM-642　**归属线**：协调线（系统线）
> 📌 提示词见会话正文（本文件只留占位注记）

---

## §零 缺陷事实（PM 已核实）

### 1. 现象

今日 16:00 定时任务实际执行，**数据写入完全成功**，但在收尾阶段崩溃：

```
16:00:11  六步 + S1~S5 全过
          inserted=150  updated=75  skipped=8639  conflicts=75
          row_count: 241615 → 241765
17:07:00  ❌ AttributeError: 'list' object has no attribute 'keys'
          File "scripts/dsde118_disclosure_scheduler.py", line 746, in main
```

证据：`data/dsde118/run_20261127_170700.json`（status=success、all_selfcheck_pass=true）、`data/dsde118/error_20261127_170700.json`、`data/systemd/dsde118-disclosure.log`。

### 2. 根因

`build_records()`（L337 起）在 L390 返回的是 **list of dict**：

```python
out = [{"code": k[0], "name": ..., "report_period": k[1], "first": ..., "actual": ..., "source_tag": ...}
       for k, v in records.items()]
return out, cninfo_hit, cninfo_req, cninfo_fail_codes
```

元素键为 `code / name / report_period / first / actual / source_tag`。

而 L746 仍按「dict of key→value」使用：

```python
completed_codes = set(c[0] for c in records.keys() if c[0].startswith(('sh.', 'sz.', 'bj.')))
```

`records` 是 list，`.keys()` 不存在；即便存在，`c[0]` 也是错的（元素是 dict，不是元组）。

**旁证**：同文件其他位置（L420 `for rec in records`、L672-697 传参 `do_upsert`）**均按 list 使用**，仅 L746 一处不一致 —— 说明这是改造时漏改的残留，不是设计意图。

### 3. 影响（比"报个错"严重）

L746 位于 **成功路径的收尾段**，其后还有两个关键动作：

| 行 | 动作 | 现状 |
|---|---|---|
| L746-747 | `_save_progress(ts, completed_codes)` —— 断点续跑进度 | **从未执行**，进度文件缺失 |
| L749 | `_cleanup_old_replicas(keep_latest=2)` —— 成功场自动清理备份/副本 | **从未执行** |

因为 `cleanup` 永远跑不到，`data/dsde118/` 已累积 **7.6G**（`backup_dsde118_*.db` 3.8G + `replica_dsde118_*.db` 3.8G），且会持续增长。**这不是历史遗留，是本缺陷的直接后果。**

另：异常向上抛出（L755-757 `write_error_log` + `raise`）→ 进程非零退出 → 定时任务被判失败 → 监控心跳可能误报。

---

## §一 任务目标

最小修复 L746 的类型契约错误，使成功路径能走完 R-3（进度保存）与 R-4（备份清理）；补一条回归断言防止复发；验证清理逻辑恢复后能正确回收历史副本。

**不做重构、不改其他逻辑、不调清理保留数。**

---

## §二 执行步骤

### R-1 确认契约（先写清楚再改）

在交付件中列明：

- `records` 的类型与元素结构（以 L390 实际代码为准）；
- `_save_progress(run_id, completed_codes: set)` 期望的入参（L96-99）；
- 因此 L746 的正确取法（按 `code` 字段筛选 `sh./sz./bj.` 前缀）。

### R-2 最小修复

- 只改 L746 一行（如需，可拆成两行提升可读性）；
- 修复后语义必须与原意图等价：**从本次 records 中取出所有 A 股代码（sh./sz./bj. 前缀）写入进度**；
- 不得顺手改 `build_records` 的返回类型（会波及 `do_upsert` 等 5 处调用）；
- 不得改 `_cleanup_old_replicas(keep_latest=2)` 的保留数；
- 不得调换 R-3 / R-4 的执行顺序。

### R-3 回归验证（**禁止触发真实全量运行**）

本脚本无 CLI 参数、会发起 5222 次 CNINFO 请求并写库，**本单严禁真实运行**。用离线方式验证：

1. 构造 `records` 样例（≥5 条，含 sh./sz./bj./非股票代码各一），断言修复后 `completed_codes` 集合**恰好**包含预期代码、不含非 A 股代码；
2. 断言 `_save_progress` 能被正确调用且落盘的 JSON 结构合法（可临时改 `EVID` 指向临时目录，或用 monkeypatch，**不得写入 `data/dsde118/`**）；
3. 静态检查：`grep -n "records\.keys()" scripts/dsde118_disclosure_scheduler.py` 应为空；
4. 语法/导入检查：`python -m py_compile` 通过。

### R-4 清理逻辑恢复验证（只读）

- 用 `_cleanup_old_replicas` 的**干跑形态**（或将其 glob 结果打印）列出：当前 `data/dsde118/` 下 backup/replica 各几个、按 `keep_latest=2` 会保留哪些、会删哪些；
- **本单不执行真实删除**，把结果写进交付件，由 PM 决定何时执行；
- 在交付件中说明：修复上线后，下一次成功运行将自动回收，预计回收体积（按当前 3.8G×2 估算）。

---

## §三 验收门槛

- [ ] 交付件写明 `records` 真实类型与 `_save_progress` 契约（R-1）
- [ ] L746 已修复，语义与原意图等价；`grep "records\.keys()"` 为空
- [ ] `python -m py_compile scripts/dsde118_disclosure_scheduler.py` 通过
- [ ] 离线回归：样例 records → `completed_codes` 精确匹配预期（含边界：非 A 股代码被排除）
- [ ] 进度落盘验证在临时目录完成，**未写入 `data/dsde118/`**
- [ ] 未触发真实全量运行、未写库、未发网络请求
- [ ] 清理干跑结果已列明，**未执行真实删除**
- [ ] 未改 `build_records` 返回类型、未改 `keep_latest`、未改执行顺序

---

## §四 禁止事项

- ❌ **不得运行 `scripts/dsde118_disclosure_scheduler.py` 真实全量**（会发 5222 次请求 + 写库）
- ❌ 不得为"验证"而手工删除 `data/dsde118/` 下的 backup/replica（那是今日写库的回滚备份与 bug 证据）
- ❌ 不得改 `build_records` 返回结构、`do_upsert` 入参、`keep_latest` 值
- ❌ 不得把 R-3/R-4 顺序调换或以 try/except 吞掉异常"绕过"崩溃
- ❌ 不得顺手重构该脚本其他部分（本单只修一行缺陷）
- ❌ 不装包、不常驻、不起子代理、不 `git add`（PM 收到交付通知当日提交）

---

## §五 交付物

| # | 落点 | 内容 |
|---|---|---|
| 1 | `scripts/dsde118_disclosure_scheduler.py` | L746 修复（仅此一处逻辑变更） |
| 2 | `scripts/dsde118/test_progress_codes.py`（或等价路径） | 离线回归用例：records 样例 → 代码集合断言 |
| 3 | `data/dsdev024/` | 编译检查输出、grep 证据、清理干跑清单 |
| 4 | `虚拟团队/流转/交付-DS-DEV-024-dsde118收尾路径崩溃修复-开发.md` | 交付报告（契约说明、修复 diff、验证结果、清理影响预估） |

---

## §六 后续流程

1. 交付 → 会话正文通知 PM → **PM 当日 commit**
2. 代码缺陷修复 → **必派 R11**：**DS-QA-124**（120-123 已占用或预留）
3. R11 通过 → PM 安排一次真实运行（择非关键时段），确认：进度文件生成、`data/dsde118/` 按 `keep_latest=2` 回收、进程 exit 0
4. 真实运行验证通过 → 结案；此时再议是否清理历史 7.6G

---

## §七 Git 结案提交锁定（四字段）

| 字段 | 值 |
|---|---|
| 归属线 | 协调线（系统线），PM 结案并提交 |
| 任务编号 | DS-DEV-024 |
| 结案判据 | §三全过 + DS-QA-124 R11 PASS + 一次真实运行验证（由 PM 安排，单独回合） |
| 交付物边界 | `scripts/dsde118_disclosure_scheduler.py` 单点修复 + 回归用例 + `data/dsdev024/` + 交付件；不得改其他逻辑，不得动 `data/dsde118/` 既有文件 |

---

*PM · 2026-11-27 PM-642 · DS-DEV-024*
