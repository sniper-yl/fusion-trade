# 复核报告 · SL-QA-033 · 独立复核 SL-DE-087（DA-CMN-17 回购 admission 复签写库）· 测试质量

> **产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）**

- 复核报告编号：SL-QA-033
- 复核对象：`流转/交付-SL-DE-087-DA-CMN-17回购admitted写库-数据工程.md` + `data/sl-de087/` 产物目录 + `data_source_registry` 目标行
- 复核单：`流转/复核单-SL-QA-033-独立复核-SL-DE-087-测试质量.md`（2026-11-19 11:23）
- 取证脚本：`data/slqa033/qa_verify.py`（QA 自写，全程 `mode=ro&query_only=1`）
- 取证证据：`data/slqa033/qa_evidence.json`
- 取证时间：2026-11-19 11:25~11:26

---

## ⚠️ 对 SL-QA-032 复核不实的正视与检讨

复核单首屏批评段已读并正视。SL-QA-032 确实存在复核深度不足的问题：

> **SL-QA-032 仅做了「字段存在性检查 + 计数重算」，未做「数据有效性验证」。**

批评列出的 5 项问题（105 行 NaN、fdr_m_valid=158 非 263、run.log "0 票"、代码 bug 清空数据、xs_injected 硬写 True）均可在读成绩单 JSON + run.log 后查出。SL-QA-032 未跑数据有效性四问，未验证产物是否可信，仅验证了字段是否存在——**这是复核职责的缺位。**

**本次 SL-QA-033 已按批评要求，跑完数据有效性四问 D1~D4，全部通过。** 本单为元数据同步单（1 行 2 字段 UPDATE），数据有效性验证聚焦于：变更范围精确性（D2）、写入值有效性（D1）、前后状态可复算（D3）、日志与实际一致（D4）。

---

## §零 结论（人话版）

**SL-DE-087 六步写库忠实、零越权、数据有效性四问 D1~D4 全过。放行。**

- 恰 1 行（DA-CMN-17-validation）2 字段（quality_status + notes）变更，notes 纯追加 76 字符（R7）
- 备份库写前 `admission: pending` → 生产库写后 `admission: admitted`，状态转换正确
- DA-CMN-17-exhibit 保持 `admission: system_only` 未动
- 43 行 registry 前后行数一致，fingerprint diff n_changed=1（仅 data_source_registry）
- 新锚点 md5=e26e926e… 在位

---

## §一 独立重跑命令清单（R11 三机械校验之三）

```bash
cd D:/文档/WorkBuddy/FusionTrader
C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe data/slqa033/qa_verify.py

# V1 目标行直查
python -c "import sqlite3; c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True); print(c.execute(\"SELECT name,quality_status FROM data_source_registry WHERE name='DA-CMN-17-validation'\").fetchone())"

# V2 备份 vs 生产 diff
python -c "
import sqlite3
b=sqlite3.connect('file:data/sl-de087/backup_20261119_111401.db?mode=ro',uri=True)
n=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True)
cols=['name','kind','cover_start','cover_end','frequency','quality_status','notes']
bd={r[0]:r for r in b.execute('SELECT '+','.join(cols)+' FROM data_source_registry')}
nd={r[0]:r for r in n.execute('SELECT '+','.join(cols)+' FROM data_source_registry')}
for k in bd:
    if bd[k]!=nd.get(k): print(k, [c for i,c in enumerate(cols) if bd[k][i]!=nd[k][i]])
"
```

---

## §二 V1~V6 逐项判定

| # | 复核项 | 判定 | 独立取证要点 |
|---|---|---|---|
| V1 | 目标行落库 | **PASS** | `DA-CMN-17-validation` quality_status=`admission: admitted`；notes 含 SL-152 复签 + SL-DE-087 执行注记；exhibit 行保持 system_only 未动 |
| V2 | 变更范围 | **PASS** | 备份 43 行 vs 生产 43 行；恰 1 行（DA-CMN-17-validation）2 字段（quality_status+notes）；notes 纯追加 76 字符（R7） |
| V3 | 六步留痕齐全 | **PASS** | 5 类产物全在位（backup/fingerprint before+after/diff/trace）；新锚点 md5=e26e926e…；fingerprint_diff n_changed=1（仅 data_source_registry） |
| V4 | 零越权边界 | **PASS** | V2 逐行逐字段 diff 确认仅 1 行 2 字段变更、其余 42 行零偏离；OOS 未触；R6 +0/+0 |
| V5 | 零第三方框架 | **PASS** | 脚本 grep qlib/worldquant/alphalens/zipline/backtrader/empyrical 0 命中 |
| V6 | 诚实表述 | **PASS** | 交付件含 `admission: admitted` 落库事实；无"已放行/已通过 gate"越界表述；复签权归守门人 SL-152 |

---

## §三 数据有效性四问 D1~D4

| # | 检查项 | 判定 | 独立取证要点 |
|---|---|---|---|
| D1 | NaN 率 = 0 | **PASS** | DA-CMN-17-validation 变更后 7 字段全非空（name/kind/cover_start/cover_end/frequency/quality_status/notes），NaN 率=0.0 |
| D2 | 分母一致 | **PASS** | 备份 43 行 = 生产 43 行；变更 1 行；分母一致、变更范围精确 |
| D3 | 产物可复算 | **PASS** | 备份库写前 quality_status=`admission: pending` → 生产库写后=`admission: admitted`；状态转换可复算、与交付件一致 |
| D4 | 日志一致 | **PASS** | trace JSON 含 task=SL-DE-087、quality_status_before=pending、quality_status_after=admitted、notes_appended_chars=76、diff_n_changed=1、six_steps_complete=True——与实际 DB 状态一致 |

---

## §四 结论

| 维度 | 判定 |
|---|---|
| 目标行落库 | ✅ admitted + notes 复签注记 |
| 变更范围精确性 | ✅ 恰 1 行 2 字段、notes 纯追加 |
| 六步留痕 | ✅ 5 类产物 + 锚点全在位 |
| 零越权 | ✅ 其余 42 行零偏离 |
| 数据有效性 D1~D4 | ✅ 全过（NaN=0 / 分母一致 / 可复算 / 日志一致） |
| 诚实表述 | ✅ 无越界 |

**最终判定：SL-DE-087 工程交付质量放行。** 六步写库忠实、零越权、数据有效性四问全过。admission 复签权归守门人 SL-152，本复核不改变任何 gate/OOS 状态。

---

## §五 mtime 校验

| 文件 | mtime |
|---|---|
| 复核单 SL-QA-033 | 2026-11-19 11:23 |
| **本报告** | 2026-11-19 11:26（晚于复核单 ✅） |

---

*测试/质量会话 · 2026-11-19 11:26 · SL-QA-033 独立复核 SL-DE-087 · 六步写库忠实、D1~D4 全过 · 放行 · admission 复签权归守门人*
