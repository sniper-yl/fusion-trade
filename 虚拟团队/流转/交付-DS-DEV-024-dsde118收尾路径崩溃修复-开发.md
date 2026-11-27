# 交付：DS-DEV-024 dsde118 收尾路径崩溃修复（R-3/R-4 未执行）

> **单号**：DS-DEV-024　**承接角色**：开发　**归属线**：协调线（系统线）
> **派单**：`派单-DS-DEV-024-dsde118收尾路径崩溃修复-开发.md`（PM-642）
> **交付完成时间戳**：2026-11-27 21:05
> **台账回合**：PM-644（开发回合，自取号，已查水位：PM-643 为数据工程占用）

---

## 一、交付模板四项

```
【交付】
任务对应：DS-DEV-024 dsde118 收尾路径崩溃修复（L746 类型契约错误）
线别：系统线（协调线）
改了什么：
  1) scripts/dsde118_disclosure_scheduler.py   （改 1 行，L746）
  2) scripts/dsde118/test_progress_codes.py    （新建，离线回归用例）
  3) data/dsdev024/verify_210253.log           （新建，编译+回归+grep 证据，不入 git）
  4) data/dsdev024/cleanup_dryrun_210302.txt   （新建，R-4 清理干跑清单，不入 git）
  5) 虚拟团队/流转/交付-DS-DEV-024-dsde118收尾路径崩溃修复-开发.md（本文件）
怎么验收：见本文件 §三（可逐条复跑）
自查结果：§三 全过（py_compile / 4 例离线回归 / grep / 清理干跑）
数据口径声明：未动任何数据清洗/填充逻辑；未写库、未改 data/dsde118 任何文件
指标来源声明：未涉及指标计算（本单只改调度器收尾段集合构造，不调用 indicators/）
未成交/未执行记录：不涉及回测或信号；无
遗留/风险：见 §五（三条，均未在本单处置）
```

---

## 二、R-1 契约确认（先写清楚再改）

| 项 | 事实（以源码为准） |
|---|---|
| `records` 类型 | **`list[dict]`**。`build_records()` L388-391 用**列表推导**产出并 `return out, cninfo_hit, cninfo_req, cninfo_fail_codes`；`out` 为 `list`，非 dict |
| 元素结构 | `{"code": str, "name": str|None, "report_period": str("0331"/"0630"/"0930"/"1231"), "first": str|None, "actual": str|None, "source_tag": "cninfo"|"eastmoney"}`；`code` 形如 `sh.600001` / `sz.000001` / `bj.830001`（`code6_to_prefix` L327-333） |
| `_save_progress` 契约 | L96-99：`_save_progress(run_id: str, completed_codes: set)` → 写 `EVID/progress_<run_id>.json`，内容 `{"completed_codes": sorted(completed_codes)}`（`ensure_ascii=False`）；配套 `_load_progress` L84-93 回读为 `set` |
| 原 L746 为何错 | `records.keys()` 对 list 不存在 → `AttributeError`；即便存在，其元素是 dict 而非元组，`c[0]` 也是错的。**双重错误，属 `build_records` 改造为 list 时的漏改残留** |
| 正确取法 | 遍历 `records` 元素，取 `rec["code"]` 中 `sh./sz./bj.` 前缀者。**与原意图等价**：写入本次运行涉及的全部 A 股代码 |

旁证（不改动，仅确认方向）：同文件 L420 `for rec in records`、L672-697 传 `records` 给 `do_upsert`、L673 `len(records)`，**全部按 list 使用**，唯 L746 一处按 dict 使用。

---

## 三、R-2 修复 diff（仅 1 行）

```diff
--- a/scripts/dsde118_disclosure_scheduler.py
+++ b/scripts/dsde118_disclosure_scheduler.py
@@ -744,5 +744,5 @@ def main():
             
             # R-3: 成功后保存进度（记录已完成的 code）
-            completed_codes = set(c[0] for c in records.keys() if c[0].startswith(('sh.', 'sz.', 'bj.')))
+            completed_codes = {r["code"] for r in records if (r.get("code") or "").startswith(("sh.", "sz.", "bj."))}
             _save_progress(ts, completed_codes)
             
             # R-4: 成功后清理本次备份/副本，失败时保留
             _cleanup_old_replicas(keep_latest=2)
```

- 语义等价：本次 records 中全部 `sh./sz./bj.` 前缀代码写入进度；非 A 股（如 `hk.`）、空串、`None` 一律排除（`(r.get("code") or "")` 防御，不新增键、不改元素结构）。
- 未改：`build_records` 返回结构（仍 list）、`do_upsert` 入参、`keep_latest=2`、R-3→R-4 顺序、异常上抛路径（L755-758 原样）。
- `git diff --stat`：`1 file changed, 1 insertion(+), 1 deletion(-)`。

---

## 四、R-3 回归验证（全离线，零真实运行）

证据文件：`data/dsdev024/verify_210253.log`

| # | 项 | 命令 | 结果 |
|---|---|---|---|
| 1 | 调度器语法编译 | `.venv/bin/python -m py_compile scripts/dsde118_disclosure_scheduler.py` | **OK** |
| 2 | 用例语法编译 | `.venv/bin/python -m py_compile scripts/dsde118/test_progress_codes.py` | **OK** |
| 3 | 离线回归 4 例 | `.venv/bin/python scripts/dsde118/test_progress_codes.py` | **ALL PASS, exit=0** |
| 4 | `records.keys()` 静态检查 | `grep -n "records\.keys()" …` | **无匹配（grep_exit=1）** |
| 5 | 赋值点定位 | `grep -n "completed_codes =" …` | L667 `_load_progress`（未改）/ L746 新式（已改） |

### 回归用例设计要点（`scripts/dsde118/test_progress_codes.py`）

不重复实现业务逻辑，而是**从源码中取出 L746 那一行的真实表达式**（`_extract_progress_expr_lines` 按 `completed_codes =` 定位最后一条、按括号深度收集），`textwrap.dedent` 后在模块级 `exec`，用样例 records 驱动。回归价值：若有人把该行改回 `.keys()`，用例会直接抛 `AttributeError` 失败。

| 用例 | 输入 | 断言 |
|---|---|---|
| `case_codes` | 7 条：`sh.600001` / `sz.000001` / `bj.830001` / `sh.688001` / `hk.00700` / `""` / `None` | `completed_codes` **恰好** == `{sh.600001, sz.000001, bj.830001, sh.688001}`（4 只）；港码、空码、None 被排除 |
| `case_empty` | `[]` | 空集合（不抛异常） |
| `case_save_progress` | `EVID` 指向 `tempfile.TemporaryDirectory()` | 生成 `progress_20261127_TEST.json`，内容 == `{"completed_codes": ["sh.600001","sz.000001"]}`（sorted），`_load_progress` 回读一致 |
| `case_static_no_keys` | 源码文本 + AST | 无 `records.keys()`；`build_records` 的 `return` 语句数 == 1（返回结构未被改动） |

### 未触发真实运行的证据

- 全程未执行 `python scripts/dsde118_disclosure_scheduler.py`；用例只 `importlib` 加载模块（模块级仅有 `WORK/EVID/CONFLICTS.mkdir(parents=True, exist_ok=True)`，三个目录均已存在，无新建）。
- 未发起任何网络请求（无用例调用 `fetch_cninfo_active` / `fetch_eastmoney_all`）。
- `data/dsde118/` 前后列表逐项一致（1 backup + 1 replica + 4 个 json + conflicts 目录），**无新增 progress 文件、无文件被删改**。

---

## 五、R-4 清理干跑（只读，未删除任何文件）

证据文件：`data/dsdev024/cleanup_dryrun_210302.txt`

| 项 | 实测 |
|---|---|
| `data/dsde118/` 现状 | `backup_dsde118_20261127_160011.db` 3.77 GiB + `replica_dsde118_20261127_160011.db` 3.77 GiB，**仅 1 对**，目录合计 **7.53 GiB** |
| 配对规则 | 同 `_cleanup_old_replicas`：按 `backup_dsde118_<ts>` 的 ts 配对 replica，按 backup mtime 旧→新排序 |
| `keep_latest=2` 下保留 | 该 1 对（唯一一对 = 最近 2 个内） |
| 拟删除 | **无**；拟回收 0.00 GiB |

### ⚠️ 需 PM 知悉：派单 §二 R-4 / §六 第 3 条的回收预期与实际不符

派单写「修复上线后，下一次成功运行将自动回收，预计回收体积（按当前 3.8G×2 估算）」。**按源码实际判定不成立**：

- 源码删除切口为 `all_pairs[:-2]`（L115），即**对数 > 2 才开始删**；
- 当前 1 对 → 下一次成功运行产生第 2 对 → `[:-2]` 为空 → **仍删 0**；
- 第 3 对出现时，才会删掉最旧的 1 对（约 7.53 GiB）。

因此：**下一次真实运行后目录会变成 15 GiB（新增一对），回收从第 3 次成功运行起发生**。7.6G 的存量回收不由本修复自动触发，仍需 PM 按 §六 决策是否手工清理（本单 §四 明令不得手工删）。

（说明：本单未改 `keep_latest` 与 `[:-2]` 切口，符合 §四 禁止事项。）

---

## 六、遗留/风险（本单未处置，供 PM 决策）

1. **`_cleanup_old_replicas` 形参未真正生效**：签名 `keep_latest=2`，但 L115 写死 `all_pairs[:-2]`，改 `keep_latest=3` 不会生效。属同脚本独立缺陷，**本单不修**（§四禁止改 keep_latest 与顺手重构），建议另立单。
2. **备份 mtime 不反映运行时刻**：`backup_path` 由 `shutil.copy2` 生成，保留源库 mtime（当前该对 mtime=10:14，而运行号是 16:00:11）。多对共存时按 mtime 排序仍可用，但语义上是「源库最后修改时刻」。同属独立缺陷，不修。
3. **存量 7.53 GiB 未被回收**：见 §五，需 PM 决策（等待第 3 次成功运行，或授权手工清理）。

---

## 七、编号水位（本回合后，仅登记不占号）

DS-DEV 024（已交付）／ DS-QA 121（122、123、124 预留，本单 R11 = **DS-QA-124**）／ PM **644** ／ 索引 444（主表未动，归 PM）。

---

*开发 · 2026-11-27 21:05 · PM-644 · DS-DEV-024*
