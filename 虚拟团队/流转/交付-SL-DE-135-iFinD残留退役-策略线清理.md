# 交付 SL-DE-135 · iFinD 残留退役（策略线清理）

- 执行：守门人（策略线）自执 · 2026-12-02 · 依据用户 12-02 裁定「iFinD 即日起废止」（系统线对应 DS-DE-251）
- 性质：策略线清理，零运行时影响 · 不判 gate · 不消耗 R3/R6 · 不写库 · 不装 timer

## 一、处置结果（二选一 → 选 A）

| 文件 | 处置 |
|---|---|
| `scripts/slde118_independent_verify.py`（76 行） | **A · git rm 删除** |
| `scripts/slde118_ledger_append_de140.py`（45 行） | **A · git rm 删除** |

**选 A 不选 B（保留+OBSOLETE）的理由**：
1. **运行价值归零**：两脚本依赖的 iFinD MCP（会话内 connector）已随 12-02 裁定废止——即使保留也**无法重跑**；文件 1 还写死 Windows 路径 `D:\文档\WorkBuddy\FusionTrader`，本机不可执行。
2. **零引用**：`grep -rn 'slde118_independent_verify\|slde118_ledger_append_de140' scripts/ src/ tests/ config/ systemd/` = 0（无 import、无调用、无 timer/config/测试引用）——删除零影响。
3. **证据链不受损**（删除不断证据）：
   - 流转文档不删：`交付-SL-DE-118`、`复核单/报告-SL-QA-047/050`、台账相关回合全在；
   - **git 历史永久可查**源码（`git show <删除前commit>:scripts/<文件>`）；
   - `data/slde118/*.json`——**更正（2026-12-02 实测）**：该目录**不在本工作区**（`ls data/slde118/` 不存在；data/ 下仅有系统线 `dsde118`）。**非本单删除**（本单两 commit 零 data 改动，git 亦从未跟踪 data/），疑 11-28 工作区迁移丢失（同 `sldev022` 类，data 不入 git 仅留本地）。原稿"JSON 原样保留（在位未动）"系 `ls 2>/dev/null` 吞错导致的未实证误判，以本更正为准。JSON 是否在 Windows 源机器待核，若需作 SL-DE-118 完整证据链可按 SL-250 方式补回——**不在本单范围，转 PM 定**。
4. **防误执行**：保留一个含 iFinD 内嵌快照、半死不活的脚本会诱惑后人误跑；iFinD 已全面退役，不留中间态——与系统线 DS-DE-251（放弃 iFinD 兜底）口径一致。
5. 自查条款闭合：删除后 `grep -rn 'iFinD\|ifind'` 对两文件 = 0（无对象），无需列 OBSOLETE 例外。

## 二、硬边界自查（逐条）

| 边界 | 结果 |
|---|---|
| 不改 `data/slde118/` 历史 JSON | ✅ 未动——**更正**：实测该目录不在本工作区（非本单删除，两 commit 零 data 改动；疑迁移丢失，转 PM），详见 §一 第 3 点 |
| 不改系统线 dsde122/dsde119/dsde120 | ✅ 未动（其 iFinD 文件为 DS-DE-251 范围，本单未触碰） |
| 不写库 / 不装 timer / 不重跑验证 | ✅ 全未做 |
| 不重写历史台账/复核报告 | ✅ 仅新增本交付件与新台账回合 |
| 范围仅两文件 | ✅ 同族 `slde118_full_verify.py`/`slde118_prior3.py`/`slde118_ledger_append_de136.py` **未动**（grep 确认其不含 ifind） |

## 三、自查 grep 结果

```
$ ls scripts/slde118_independent_verify.py scripts/slde118_ledger_append_de140.py
ls: 无法访问（两文件已删）✅

$ grep -rn -i 'ifind' scripts/   # 范围外发现，如实列明：
scripts/slde116_ledger_append_de141.py     ← 范围外·策略线·含 ifind（见 §四）
scripts/dsde122_schedule_config.json       ← 系统线·DS-DE-251 在办范围
scripts/dsde120_ledger_append_de138.py     ← 系统线·同上
scripts/dsde120_annotate.py                ← 系统线·同上
scripts/__pycache__/slde118_independent_verify.cpython-314.pyc   ← 已删脚本的编译缓存（见 §四）
scripts/__pycache__/slde118_ledger_append_de140.cpython-314.pyc  ← 同上
scripts/__pycache__/dsde120_*.pyc / slde116_*.pyc                ← 他线缓存
```

**本单范围两文件 grep = 0**（文件已删）；其余命中逐条判归线列明，不越范围处理。

## 四、范围外发现（上报 PM，本单不处理）

1. **`scripts/slde116_ledger_append_de141.py` 含 ifind**——策略线历史脚本，不在本单「仅两个文件」范围。是否退役待 PM/用户裁定（可并入后续清理单，或明确保留）。
2. **已删两脚本的 `__pycache__/*.pyc` 仍在**——编译缓存非源码、通常不入 git，留着无害；是否清理由 PM 定（不在本单明示边界内）。
3. `__pycache__/dsde122_export_ifind_creds.cpython-314.pyc`——系统线已废脚本缓存，归 DS-DE-251 顺手项。

## 五、回执要素

- 处置方式：**A · git rm**（两文件）
- grep 结果：两文件 = 0；范围外命中 3 类已列明
- 提交哈希：见台账 SL-279（commit 于本交付件落盘后执行）

---

## 六、PM 三项裁定（2026-12-02 · 本单终态）

| 转办项 | PM 裁定 | 守门人实证 |
|---|---|---|
| `slde116_ledger_append_de141.py` 含 ifind | **保留不动**——唯一命中是历史台账记录文字（L15 描述 SL-DE-118 三方验证一致结论），非运行调用；改写历史文本反违 R7 | ✅ 复核属实：`grep -n -i ifind` 仅 L15 一段结论文字 |
| 已删脚本 `__pycache__` 缓存 | **已清理**（gitignored、零 git 影响） | ✅ 两退役脚本 pyc `ls` 均不存在；`git status scripts/__pycache__/` 空 |
| `data/slde118/*.json` 是否补回 | **不强制补回**——iFinD 无法重跑，证据链以交付件/复核报告文档层为准；日后 Windows 源机器寻回可补档，**不阻塞结案** | ✅ 裁定即终态（缺失事实见 §一 更正） |

**SL-DE-135 终态：结案**（处置 A 落地 + 范围外三项全部裁定闭环，无遗留待办）。
