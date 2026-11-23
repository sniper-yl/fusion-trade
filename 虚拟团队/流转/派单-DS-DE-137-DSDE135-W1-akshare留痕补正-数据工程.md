# 派单 · DS-DE-137 · DS-DE-135 W-1 akshare 锚点留痕补正（R7）· 数据工程

> **单号**：DS-DE-137（系统线·数据工程段，前最大 136）
> **任务性质**：清尾单——补正 QA-066 W-1 证据留痕瑕疵（akshare 锚点无取证留痕）
> **承接角色**：数据工程（真独立会话，非 PM/架构/开发/测试自兼、非子代理）
> **派发回合**：PM-462（台账）
> **前置自证**：DE 段前最大 DS-DE-136 → 137，全库 grep 无真占用，`pre_dispatch_check.sh` EXIT=0
> **依据**：QA-066 复核报告 §四 W-1 + §八.4（留痕瑕疵建议补正，非阻断）+ R7（只增不改）

---

## 一、任务背景（W-1 遗留）

DS-QA-066 独立复核 DS-DE-135 结论 PASS_WITH_CAVEAT，唯一 Caveat **W-1（证据留痕瑕疵，非造假、不阻断）**：

- DS-DE-135 交付件 §四「三方吻合锚点」声称 sh.600000 **akshare 主力净流入 = 130,613,536.69**；
- 但 `data/dsde135/dsde135_evidence.json` 的 akshare 段为**空**（`{}`、success=0、fields_observed=[]），**该 akshare 值无取证留痕**，仅凭「会话早段单票成功」自述；
- `data/dsde135/cross_source_anchors.json` 中 600000 记了 akshare 值、其余标的 akshare 为 null——留痕不一致；
- 该值不是对拍主证据（对拍为 neodata vs westock，已复跑吻合），且上游 push2his.eastmoney.com 当前被封锁、无法复现。

**QA-066 §八.4 建议**：补留痕或注明该值来源时点，避免锚点分量不可复跑。

---

## 二、任务块

### 块 A：akshare 锚点留痕补正（必做，R7）

**文件**：`data/dsde135/cross_source_anchors.json`、交付件 `交付-DS-DE-135-免费源L4资金流探源-数据工程.md`

**动作**：
1. **R7 追加注记**（**不删原文、不篡改既有数值**）：
   - 在 `cross_source_anchors.json` 对 600000 的 akshare 分量追加来源说明字段（如 `akshare_provenance`：标注该值系「会话早段单票成功返回、当轮 50 票连调 0 成功、上游 push2his 当前封锁不可复现、非对拍主证据」），**不删除原 akshare 数值、不补造新值**；
   - 在交付件 §四 akshare 锚点旁 R7 追加注记：说明该分量来源时点、当前不可复现、属非主证据、且 DS-QA-066 W-1 已定性为留痕瑕疵非造假。
2. **不篡改**：不得为"补齐留痕"而编造 akshare 取证（若无法真实补留痕，只能以注记说明来源时点 + 不可复现事实，**R1 不造数**）。
3. 若上游封锁解除、能真实复现 akshare 值 → 可补真实留痕并注明复现时点；否则**只作注记说明**，不得编造。

### 块 B：零写库 + 验证（必做）

**动作**：
1. **零写库**：生产业务库 `data/fusiontrader.db`、实时库、`data_source_registry` 全程只读未碰，**md5 前后一致**。
2. **留痕自洽**：补正后 `cross_source_anchors.json` 的 akshare 分量带 `akshare_provenance` 说明、交付件 §四 带注记，二者一致。
3. **不触碰 QA-066 复核报告、QA-066 取证 `data/dsqa066/`、DS-DE-135 探源证据原文**（R7，测试会话产出不动）。

---

## 三、硬边界

- **零写生产业务库/实时库/registry**（仅改 `data/dsde135/` 留痕文件 + 交付件 R7 注记）。
- **不造数（R1）**：无法真实复现 akshare 值时只作来源时点注记，不得编造取证。
- **R7 只增不改**：不删原数值、不篡改 DS-DE-135/QA-066 既有内容。
- **不动 QA-066 复核报告与取证**（测试会话产出）。
- **不判 gate（0/23）**、不触 OOS、不升 admission、不起子代理、不改索引主表（状态归 PM 回写）。
- **本单 ≠ L4 实装 ≠ 资金流源选型（DS-AR-060 裁）**。

---

## 四、交付物与落点

1. `data/dsde135/cross_source_anchors.json`：akshare 分量追加 `akshare_provenance` 说明（R7）。
2. `交付-DS-DE-135-免费源L4资金流探源-数据工程.md`：§四 akshare 锚点 R7 追加注记。
3. `虚拟团队/流转/交付-DS-DE-137-DSDE135-W1-akshare留痕补正-数据工程.md`（简短清尾交付）。
4. 台账 DE 段自取回合号（前最大 DE-136 → 137）。

---

## 五、验收口径（PM 粗评）

- **akshare 锚点带来源说明**：`cross_source_anchors.json` akshare_provenance + 交付件 §四 注记，二者一致。
- **零写库**：生产业务库 md5 前后一致。
- **R7 合规**：不删原值、不编造、不篡改 QA-066 内容。
- **硬边界合规**：零写库、不造数、不判 gate。

---

**依据**：
- `复核报告-DS-QA-066-...md` §四 W-1 + §八.4
- DS-DE-135 交付件 §四（akshare 锚点）
- `data/dsde135/cross_source_anchors.json` / `dsde135_evidence.json`
- `01-红线与约束.md` R1/R7

---

> 📌 提示词见 PM 会话正文，本文件只留占位注记；承接角色按会话正文提示词执行。
