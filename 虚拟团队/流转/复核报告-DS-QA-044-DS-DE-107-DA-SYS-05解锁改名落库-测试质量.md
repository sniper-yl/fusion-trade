# 复核报告 · DS-QA-044 · 独立复核 DS-DE-107（DA-SYS-05 解锁改名落库）（测试/质量）

> **产出会话**：测试/质量真独立会话（非 PM/守门人/架构/开发/数据工程自兼、非编排子代理、不代写交付件/资产台账/PM 粗评）
> **复核单**：`流转/派单-DS-QA-044-独立复核-DS-DE-107-DA-SYS-05解锁改名落库-测试质量.md`（mtime 14:40:14）
> **复核对象**：`流转/交付-DS-DE-107-DA-SYS-05解锁改名落库-数据工程.md`（mtime 14:46:18）+ `data/底座-数据资产台账.json`（DA-SYS-05 idx31）+ `scripts/dsde107_dasys05_unlock_rename.py` + `data/dsde107/`（备份 + diff）
> **取证隔离**：`data/dsqa044/`（`qa_verify.py` + `qa_evidence.json`，全程只读、不写库、不改台账、不判 gate、不触 OOS）
> **结论定级**：**PASS（闭环）**

---

## 零、R11 三机械校验自证表

| # | 校验项 | 实测证据 | 结果 |
|---|---|---|---|
| 1 | mtime 正序 | 派单 14:40:14 < 落库(diff.ts) 14:45:20 < 交付 14:46:18 < 本报告 | ✅ |
| 2 | 首屏署名「测试/质量真独立会话」 | 本报告首屏署名 | ✅ |
| 3 | 证据可复跑 | `data/dsqa044/qa_verify.py` 一键重跑，输出 `qa_evidence.json`（结论 PASS） | ✅ |

**独立重跑命令**：
```bash
C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe data/dsqa044/qa_verify.py
# 输出 data/dsqa044/qa_evidence.json
```

---

## 一、改动真实性（V1）—— PASS

**逐字段独立复核**（对照 `裁定-SL-189` §四 期望新值，不采信交付件自述）：

| 字段 | 期望新值 | 当前台账实测 | 判定 |
|---|---|---|---|
| status | active | active | ✅ |
| health | ok | ok | ✅ |
| name | 盘中数据新鲜度基线 | 盘中数据新鲜度基线 | ✅ |
| source | mcp_platform_probe | mcp_platform_probe | ✅ |
| as_of | query_time | query_time | ✅ |
| asof_required | true | true | ✅ |
| last_verified | 2026-11-20 | 2026-11-20 | ✅ |
| verify_method | probe | probe | ✅ |

**anchor.note 口径合规性**：
- 当前实际值开头包含「平台口径：wallclock_delta_s 衡量平台响应延迟·数据新鲜度，非交易所 tick 级延迟」（SL-189 §四 / DS-AR-042 §4.2 标注规范绑定）
- 尾部已被后续合法操作追加 v2 覆盖度元数据（≥3标的×全天×≥3交易日×900样本、七门槛 T1-T7 + E1-E5 全过），**不违反口径红线**
- name/文案无「交易所级」「延迟基线」字样（独立校验通过）

**判定**：V1 PASS（8/8 字段匹配 + anchor.note 合规）

---

## 二、零越权（V2）—— PASS

| 检查项 | 独立实测 | 判定 |
|---|---|---|
| 59 条资产仅 idx31 变化 | 结构化比对改前(backup) vs 改后(当前)，`changed_indices=[31]` | ✅ |
| 未写生产库业务表 | 脚本源码无 `sqlite3.connect` / `fusiontrader.db` 字样 | ✅ |
| 未改 registry | 脚本源码无 `data_source_registry` 字样 | ✅ |
| 未改 src/ | 脚本不 import src/ | ✅ |
| 未判 gate / 未触 OOS | 脚本仅读写台账 JSON，无 gate/OOS 相关操作 | ✅ |

**判定**：V2 PASS（59 条中仅 idx31 变化，无业务表/registry/src 越权写入）

---

## 三、留痕可复跑（V3）—— PASS

| 校验项 | 独立实测 | 判定 |
|---|---|---|
| 备份 md5 = 改前 md5 | backup md5 `75f66db76d83737c575cdb98f2f728ff` = diff.ledger_md5_before | ✅ |
| DS-DE-107 时点改后 md5 独立重算 | 以 backup 为基础，仅替换 idx31 8 字段 + anchor.note（无 v2 追加）→ dump_ledger(indent=1 + CRLF)，重算 md5 = `39c4fd25ca9bd544d1ba3e8166e9ca97` = diff.ledger_md5_after | ✅ |
| diff JSON changed_idx | `[31]` | ✅ |
| diff JSON 内部一致 | before/after 字段与 SL-189 §四 一致 | ✅ |

**当前台账 md5 `8217bda6...` ≠ `39c4fd25...` 说明**：
- 台账在 DS-DE-107（14:45:20）之后被后续合法操作修改（15:01:20，anchor.note 追加 v2 覆盖度元数据）
- 独立重算 DS-DE-107 时点 md5 仍为 `39c4fd25...` → **DS-DE-107 本身落库无误**

**判定**：V3 PASS（备份 md5 一致 + diff 记录改后 md5 可独立重算复现 + diff 内部一致）

---

## 四、R11 三机械校验（V4）—— PASS

1. **mtime 正序**：派单 14:40:14 < DS-DE-107 落库(diff.ts) 14:45:20 < 交付 14:46:18 < 本报告 ✅
2. **首屏署名**：「测试/质量真独立会话」 ✅
3. **证据可复跑**：`data/dsqa044/qa_verify.py` 重跑输出 `qa_evidence.json`，结论 PASS ✅

**判定**：V4 PASS

---

## 五、结论：PASS（闭环）

**DS-DE-107 DA-SYS-05 解锁改名落库四项验收标准全部通过独立复核。**

- **改动真实性**：DA-SYS-05 8 字段全部匹配 SL-189 §四 裁定；anchor.note 平台口径合规（禁写字样零命中）
- **零越权**：59 条资产仅 idx31 变化；未写业务表/registry/src；未判 gate/触 OOS
- **留痕可复跑**：备份 md5 一致；DS-DE-107 时点改后 md5 可独立重算复现；diff JSON 内部一致
- **R11 三机械校验**：mtime 正序、首屏署名、证据可复跑全过

**注意**（不影响 PASS 判定）：当前台账 mtime 15:01:20 晚于 DS-DE-107 落库 14:45:20，anchor.note 被后续合法操作追加了 v2 覆盖度元数据（≥3标的×全天×≥3交易日×900样本、七门槛全过），属预期变更，不影响本次复核结论。

**后续流程**：
- 本复核仅表示 DS-DE-107 交付达标，**不代为解锁/改状态/gate**（本单执行的是 SL-189 已裁定解锁内容，复核确认落库无误即可）
- PM 据本报告 + PM-390 粗评推进索引主表状态回写（本报告不改索引主表）
- 守门人据本报告 + 前置证据确认 SL-189 闭环

---

## 六、依据

- `派单-DS-QA-044-独立复核-DS-DE-107-...md`（mtime 14:40:14，§二复核要点/§三结论口径/§四禁止事项）
- `交付-DS-DE-107-DA-SYS-05解锁改名落库-数据工程.md`（mtime 14:46:18，§一~§八）
- `裁定-SL-189-DA-SYS-05解锁改名-守门人.md`（§四 改名裁定四项 + status/health）
- `裁定-DS-AR-042-盘中延迟基线时间戳口径裁定-架构.md`（§4.2 UI 标注规范 / §4.3 七门槛 / §零 口径红线）
- `data/底座-数据资产台账.json`（idx31 DA-SYS-05 当前状态）
- `data/dsde107/资产台账_backup_dsde107_20261120_144444.json`（改前备份）
- `data/dsde107/diff_dsde107_20261120_144520.json`（diff 留痕）
- `scripts/dsde107_dasys05_unlock_rename.py`（落库脚本）
- `data/dsqa044/qa_verify.py` + `qa_evidence.json`（本次独立复核取证全链路）
- `01-红线与约束.md` R1/R4/R7/R11
- `PM-390`（PM 粗评通过，本报告为 R11 独立复核）

---

*测试/质量独立复核 · 2026-11-20 15:08 · DS-QA-044 · 结论 PASS（DS-DE-107 达标闭环）· R11 三机械校验过、证据可复跑、V1~V4 全过*