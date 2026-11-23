# 派单 · SL-DE-087 · DA-CMN-17 回购 admission 复签写库（数据工程）

> **派发角色**：守门人（策略线）  
> **承接角色**：数据工程（独立执行会话）  
> **编号**：SL-DE-087（数据工程段，前最大 SL-DE-086）  
> **优先级**：P1（解锁 DA-CMN-17 admission，解锁回购因子候选）  
> **触发**：架构 SL-AR-008 裁定（DA-CMN-17 回购＝事实型·单源四项校验满足·复签 admitted）+ 守门人 SL-152 复签确认  
> **性质**：注册表元数据同步，**不判 gate、不触样本外、不改核心代码**（按 SL-DE-008 六步落库）  
> **依据链**：`SL-AR-008` 架构裁定（DA-CMN-17 事实型·单源可采信·admitted）；`PM-015` §6（归类权归架构·事实型免双源）；`SL-126`（守门人不写库，写库归数据工程 SL-DE-008 六步）；`01-红线与约束.md` R1/R4/R11。

---

## 一、写库目标

| 行 | 当前 | 目标 | 说明 |
|---|---|---|---|
| `DA-CMN-17-validation` | `admission: pending` | `admission: admitted` | 事实型·单源四项校验满足（PM-015 §二.5） |
| `DA-CMN-17-exhibit` | `admission: system_only` | 维持不变 | 系统线展示层已就位 |

---

## 二、执行标准（SL-DE-008 六步，硬约束）

| 步 | 动作 | 要求 |
|---|---|---|
| 1 | **写前备份** | `data/backup_dssl-de087_YYYYMMDD_HHMMSS.db` |
| 2 | **副本验证** | 以 `mode=ro` 连接备份库，确认目标行当前状态为 `admission: pending` |
| 3 | **主库写入** | `UPDATE data_source_registry SET quality_status='admission: admitted', notes=notes||' | 守门人 SL-152 复签 admitted(事实型·单源四项校验满足 SL-AR-008)。SL-DE-087 于 2026-11-19 执行。' WHERE name='DA-CMN-17-validation'` |
| 4 | **前后指纹** | 生产库写入后采集指纹，生成 `data/fingerprint_after_sl-de087_YYYYMMDD_HHMMSS.json` |
| 5 | **差异核对** | 仅 `data_source_registry` 1 表变化，其余表行数/MD5 全等；`n_changed=1` |
| 6 | **状态回写** | 24h 内将 `data_source_registry` 变更回写本单/台账/SL-009 总表 |

---

## 三、硬约束（红线）

| 约束 | 细节 |
|---|---|
| **零越权** | 生产库 `mode=ro` 读、仅执行单条 `UPDATE`；不改 `src/`、不跑正式 gate、不判 gate、不触样本外（OOS ≤2026-11-06 封存） |
| **六步不跳** | 必须完整执行 SL-DE-008 六步（备份→副本验证→主库写入→前后指纹→差异核对→状态回写），跳步即返工 |
| **仅改目标行** | 仅 `DA-CMN-17-validation` 1 行的 `quality_status` + `notes` 两字段；`DA-CMN-17-exhibit` 等其他行完全不动 |
| **R7 追加不删** | `notes` 仅追加，原前缀完整保留；不删原注记 |
| **R6 计数** | 元数据同步单，R6 +0/+0（非检验单） |

---

## 四、验收清单（R11 + PM-174 结案三问）

- [ ] **① mtime 正序**：派单 < 交付 < 复核单 < 复核报告
- [ ] **② 首屏署名**：「产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）」
- [ ] **③ 可复跑证据** ≥5 类命令（见下方命令清单）
- [ ] V1 目标行落库：`DA-CMN-17-validation` 直查 `admission: admitted`，notes 含复签注记
- [ ] V2 变更范围：备份库 vs 生产库逐行逐字段 diff，**变更恰为 1 行（DA-CMN-17-validation）、恰 2 字段（quality_status+notes）、notes 纯追加**
- [ ] V3 六步留痕齐全：备份/副本/指纹 before+after+diff/新锚点全在位；diff 报告 `n_changed=1`
- [ ] V4 零越权：生产库 mtime 基线一致、34 表行数零偏离、registry md5 对齐 DE-077 锚点、OOS 封存完好
- [ ] V5 未判 gate/准入、未触样本外、R6 +0/+0

---

## 五、可复跑证据命令清单（≥5 类）

```bash
# ① 直查目标行状态
sqlite3 "file:data/fusiontrader.db?mode=ro" "SELECT name,quality_status FROM data_source_registry WHERE name='DA-CMN-17-validation'"

# ② 六步留痕在位
ls -la data/sl-de087/

# ③ 备份库直查写库前状态
sqlite3 "file:data/sl-de087/backup_*.db?mode=ro" "SELECT quality_status FROM data_source_registry WHERE name='DA-CMN-17-validation'"

# ④ 备份库 vs 生产库逐行逐字段 diff（27 行 × 7 列全对拍）
python -c "
import sqlite3
b=sqlite3.connect('file:data/sl-de087/backup_*.db?mode=ro',uri=True)
n=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True)
cols=['name','kind','cover_start','cover_end','frequency','quality_status','notes']
bdiff={r[0]:r for r in b.execute('SELECT '+','.join(cols)+' FROM data_source_registry')}
ndiff={r[0]:r for r in n.execute('SELECT '+','.join(cols)+' FROM data_source_registry')}
for k in bdiff:
    if bdiff[k]!=ndiff.get(k):
        for i,c in enumerate(cols):
            if bdiff[k][i]!=ndiff[k][i]:
                print(f'{k}.{c}: before={bdiff[k][i]} after={ndiff[k][i]}')
"

# ⑤ 指纹对齐（DE-077 原口径：ORDER BY name 七列拼接 md5）
python -c "
import sqlite3,hashlib,json
fp=json.load(open('data/fingerprint_after_de077_20261118_125725.json'))
con=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True)
rows=con.execute('SELECT name,kind,cover_start,cover_end,frequency,quality_status,notes FROM data_source_registry ORDER BY name').fetchall()
h=hashlib.md5('\n'.join('|'.join(str(x or '') for x in r) for r in rows).encode()).hexdigest()
print('registry md5:',h,'==锚点:',h==fp['data_source_registry']['md5'])
for t,v in fp.items():
    if t!='data_source_registry':
        c=con.execute(f'select count(*) from \"{t}\"').fetchone()[0]
        if c!=v['rows']: print(f'行数偏离 {t}: {v[\"rows\"]} vs {c}')
"

# ⑤ OOS 封存
sqlite3 "file:data/fusiontrader.db?mode=ro" "SELECT MAX(trade_date) FROM stock_daily"
```

---

## 六、后续流程

**写库完成 + 独立复核放行后**：守门人同步 SL-009 总表回写、台账回写、SL-AR-008 裁定落地确认。

---

## 七、边界

- **不判 gate、不触样本外、不改核心代码**（仅注册表元数据同步）
- **不创建/修改任何 `复核报告-*.md`（R11）、不起子代理**（PM-174 / PM-196）
- **数据工程仅执行写库，归类/复签由架构/守门人完成**（SL-AR-008 / 守门人 SL-152）

---

## 八、依据链

- `SL-AR-008` 架构裁定（DA-CMN-17 事实型·单源四项校验满足·admitted）
- `PM-015` §6（归类权归架构·事实型免双源）+ §二.5（四项红线）
- `SL-126`（守门人不写库，写库归数据工程 SL-DE-008 六步）
- `01-红线与约束.md` R1/R4/R11
- `04-协议格式.md` §5（复核单模板）

---

*守门人派单 · 2026-11-19 02:0x · SL-DE-087 DA-CMN-17 回购 admission 复签写库 · 数据工程独立执行、六步不跳、零越权、仅目标行落库*

---

📌 **提示词（给数据工程，SL-DE-087）**：你是 FusionTrader 的数据工程会话。请读 `D:\文档\WorkBuddy\FusionTrader\虚拟团队\流转\派单-SL-DE-087-DA-CMN-17回购admitted写库-数据工程.md`，**全程按 SL-DE-008 六步执行（备份→副本验证→主库写入→前后指纹→差异核对→状态回写），不跳步、不越权**。仅更新 `DA-CMN-17-validation` 1 行 `quality_status` + `notes`。交付落 `流转/交付-SL-DE-087-DA-CMN-17回购admitted写库-数据工程.md`，台账取数据工程段最大号+1。