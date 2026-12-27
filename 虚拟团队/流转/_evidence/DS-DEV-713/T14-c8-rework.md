# T14 PASS（R11 C8 返工：083 测试纳入 patch + 双树重跑）

> 背景：DS-QA-349 R11 复核 C8 阻断 —— 交付 patch 只含 5 文件，漏了工作区已改的
> `orchestrator/v1/tests/test_r11_exempt_channel_083.py`。干净树 HEAD+patch 上该测试仍保留
> 旧断言（「QA 卡签 r11 应自派第二张票」），与 D-2 新行为冲突 → `test_no_keyword_keeps_old_path` 1 failed。
> 本返工把该测试文件纳入 patch，重生成 patch，并在两棵干净树重跑 C8。

## 1. 重生成 patch（6 文件）

生成方式：`git worktree add --detach /tmp/ft713_patched 5cb23f1` → 拷入 6 文件 →
`git add -N scripts/queue_sandbox_t713.py` → `git diff > patch`。

```
orchestrator/v1/orchestrator.py                    |  35 +-
orchestrator/v1/tests/test_r11_exempt_channel_083.py |  16 +-
scripts/queue_monitor.py                           | 136 +++++-
scripts/queue_sandbox_t713.py                      | 476 +++++++++++++++++++++
scripts/queue_ticket.py                            |  86 +++-
scripts/test_dev361_unit.py                        | 154 ++++++-
6 files changed, 882 insertions(+), 21 deletions(-)

53,664 B   MD5 941c132f54b2088160483284833b80d5
```

- 与第 2 次交付 patch（51,671 B / `0ef5b8a7…` / 5 文件）相比：**+2, -0**（仅新增 083 测试 diff
  16 行），既有 5 文件 diff 逐字节不变。
- 新增文件仍为 `scripts/queue_sandbox_t713.py`（`new file mode 100644`）。

## 2. patch 落 clean HEAD

```
$ git worktree add --detach /tmp/ft713_apply 5cb23f1
$ cd /tmp/ft713_apply && git apply --check /tmp/patch713_v3.patch   # rc=0
$ git apply /tmp/patch713_v3.patch
$ git status --porcelain
 M orchestrator/v1/orchestrator.py
 M orchestrator/v1/tests/test_r11_exempt_channel_083.py
 M scripts/queue_monitor.py
 M scripts/queue_ticket.py
 M scripts/test_dev361_unit.py
?? scripts/queue_sandbox_t713.py
```

**APPLY_CHECK_OK**；落点恰为 6 文件（5 M + 1 新增），无夹带。

## 3. C8 双树对比（`env -u FT_ZCODE_MODE`，与 R11 同口径）

```
$ cd <tree>/orchestrator/v1 && <venv>/python -m pytest tests -q
```

| 树 | 结果 |
|---|---|
| clean HEAD `5cb23f1`（`/tmp/ft713_clean`） | **617 passed, 91 subtests passed, 0 failed** |
| clean HEAD + patch（`/tmp/ft713_apply`） | **617 passed, 91 subtests passed, 0 failed** |

- 两树 `^FAILED` 集合均为空，**新增失败 = 0**；R11 报的 1 failed 已消除。
- 083 单文件复跑（patched 树）：`4 passed in 0.22s`。

## 4. 全量回归（`scripts orchestrator/v1`）失败集对比

```
$ cd <tree> && <venv>/python -m pytest scripts orchestrator/v1 -q --tb=no
$ grep -E '^(FAILED|ERROR)' | sort > fails.txt ; diff -u fails_clean.txt fails_patched.txt
```

| 树 | 结果 |
|---|---|
| clean HEAD `5cb23f1` | 1 failed, 672 passed, 13 errors, 91 subtests passed |
| clean HEAD + patch | 1 failed, 679 passed, 13 errors, 91 subtests passed |

- `diff -u` → **FAILSET_IDENTICAL**（14 行 = 1 FAILED + 13 ERROR，全部落在
  `scripts/dsde214/test_dedup_strategy.py` 与 `scripts/dsde218/test_daily_ingest.py`，
  为旧一次性脚本的环境依赖项，干净 HEAD 同样失败）。
- 补丁只增通过数（+7），**新增失败 = 0**。

## 5. 结论

- C8 阻断项（测试漏件）已修复：patch 现含 6 文件，083 测试新断言随补丁落地。
- 双树 C8：clean 617/0 vs patched 617/0，**0 failed**。
- 全量回归：失败集与干净 HEAD 完全一致，**新增失败 = 0**。
- 本返工未改任何实现代码（仅新增 083 测试 diff），未写库、未改 `虚拟团队/**`、未 commit。
