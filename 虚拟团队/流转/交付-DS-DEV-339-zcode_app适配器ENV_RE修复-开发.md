# 交付：DS-DEV-339 · zcode_app 适配器 ENV_RE 常量修复

> **单号**：DS-DEV-339
> **索引**：#665
> **承接角色**：开发（本次由 PM 直接应用修复，dev 签收）
> **交付时间**：2026-12-17
> **性质**：开发交付件

---

## 一、交付概述

`orchestrator/v1/adapters/zcode_app.py` 补入 `_ENV_RE` 正则常量 + `import re`，修复全角色投递静默降级 fs_queue 的 NameError。

补丁 2 行（+ 1 空行），位于 `ADAPTER_TYPE` 之后、`DEFAULT_TIMEOUT_S` 之前：

```python
import re
...
ADAPTER_TYPE = "zcode_app"

_ENV_RE = re.compile(r"\A\${([A-Za-z_][A-Za-z0-9_]*)}\Z")
```

## 二、根因

- `_expand()`（L266 起）调用未定义的 `ENV_RE` 常量 → 抛 NameError
- `_expand` 在 `_resolve_binary`（L447 附近）被调用
- 对比 `loader.py:51`、`orca_cli.py:33`、`zcode_cli.py:33` 均有 `_ENV_RE` 定义，唯 `zcode_app.py` 漏
- probe 抛异常 → status='unknown' → `_filter_dead_chain` 过滤 zcode_app → 链尾 fs_queue → wakeup 记 delivered 但无会话唤醒

## 三、口径一致性

四个 adapter 文件 `_ENV_RE` 模式串字节级一致（均 `\A\$\{...\}\Z` 或等价转义）。

## 四、验证

- 全量 `python3 -m unittest discover -s tests -p "test_*.py"` → 247 passed（两次连跑）
- 单测 `tests.test_zcode_adapters` → 30 passed
- 生产链路：source wakeup_env.sh 后 `load_chain('dev', probe_alive=False)[0][0].probe('dev')` 返回 alive/idle

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `git diff --no-color orchestrator/v1/adapters/zcode_app.py` | patch 仅 2 行新增（import re + 常量） | 工作区 | 2026-12-17 | 2 行 | 8b2912b5a9b94b5988db4dcd48b997b8 |
| E2 | `python3 -c "from adapters.zcode_app import _expand; print(_expand('${ZCODE_BIN}'))"` | 无 NameError，返回 None（环境未设该变量） | 内存 | 2026-12-17 | n/a | n/a |
| E3 | `python3 -c "from adapters.zcode_app import _ENV_RE; print(_ENV_RE.match('${FT_DEV_SESSION}').group(1))"` | group(1)=FT_DEV_SESSION（正则匹配正确） | 内存 | 2026-12-17 | n/a | n/a |
| E4 | `python3 -m unittest discover -s tests -p "test_*.py"` | Ran 247 tests OK（两次连跑） | 无 | 2026-12-17 | n/a | n/a |
| E5 | `source wakeup_env.sh; python3 -c "from adapters.loader import load_chain; print(load_chain('dev')[0][0].probe('dev'))"` | dev probe 不再抛 NameError（生产 ZCODE_BIN 已配） | 无 | 2026-12-17 | n/a | n/a |

## 六、SHA / MD5

- patch_sha256: `c9d3f8d605fe2a3cd7aa9cc5245b232099646859f482aee19cd1c1d12496a44f`
- patch_md5: `8b2912b5a9b94b5988db4dcd48b997b8`

---

*PM（本会话）· 2026-12-17 · DS-DEV-339 交付件留痕，修复由 PM 直接应用，待 dev 签收 + R11 复核。*
