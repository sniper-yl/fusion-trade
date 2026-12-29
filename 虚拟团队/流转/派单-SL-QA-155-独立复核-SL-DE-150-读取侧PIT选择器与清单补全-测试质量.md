# 派单 · SL-QA-155 · 独立复核 SL-DE-150 读取侧 PIT 选择器与清单补全 · 测试质量

> **单号** SL-QA-155｜**索引** #5080｜**派单** 策略线守门人
> **角色**：测试/质量（QA）｜**优先级** P1｜**性质**：R11 独立复核（纯只读：不写生产库、不改现役源码、不重抓源、不跑回测/OOS、不消耗 R3）
> **被复核单**：SL-DE-150（#5077，数据工程）｜**台账** SL-416

---

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`SL-QA-155`（票 `_queue/inbox/SL-QA-155.1.md`，领票后核对 attempt）；
2. **被复核件**：`虚拟团队/流转/_queue/outbox/SL-DE-150.1/交付-SL-DE-150-读取侧PIT选择器与清单补全-数据工程.md`（6,978 B / MD5 `455de22d0015bb57224878cd52edf7e2`）——**先复算 MD5，不符即停手回报**；
3. **守门人粗评**：`虚拟团队/流转/_queue/outbox/SL-DE-150.1/粗评-SL-DE-150-读取侧PIT选择器与清单补全-数据工程.md`（5,462 B / MD5 `eee35be61df56ecd9657d2a200a0767b`；**本粗评为「自查，非独立复核」，R11 须独立重跑，不采信其结论**）；
4. **派单原文**：`虚拟团队/流转/派单-SL-DE-150-读取侧PIT选择器与清单补全-数据工程.md`（12,290 B / MD5 `11ecfa28f7803e5f0c917dfe0c78e92d`）——判据 8 条 + §三-B 反例门槛 4 条为唯一验收口径；
5. **配套 patch 与附件**：`虚拟团队/流转/_queue/outbox/SL-DE-150.1/patch-SL-DE-150-pit-selector.patch`（17,485 B / MD5 `566713e400ef559be3278b9ef0c4a0ed`；4 文件：`src/data/pit_snapshot.py`、`tests/test_slde150_pit_snapshot.py`、`web/server.py`、`requirements.txt`）；`attach-前视落点清单-终稿.md`（7,962 B / MD5 `03954059a744c150abb550e2ed9b93f7`）。

## §二 复核对象与范围

- 新增只读 PIT 选择器 `src/data/pit_snapshot.py`（5,984 B）与单测 `tests/test_slde150_pit_snapshot.py`（6,480 B，6 例）；
- `web/server.py` 两处查询改造（修 `.fetchone()` 取旧快照行、跨快照重复计数；带 `as_of` 参数路径）；
- `requirements.txt` 新增 `PyYAML`、`croniter` 两行；
- `attach-前视落点清单-终稿.md` 三要素（单号/文件路径/行号·符号）；
- 证据：`虚拟团队/流转/_evidence/SL-DE-150/E1–E5`（E1 `72732ee2…`、E2 `07473c33…`、E3 `83f607fb…`、E4 `985fc57e…`、E5 `38509ee5…`）。

## §三 R11 必核项（逐条给结论与证据，≥8 条）

1. selector `snapshot_date <= t` 取最近快照、`snapshot_date > t` 零命中、无快照 `available=false` 且 0 行、同日 (code, block_code) 去重、日期格式归一——独立构造临时 sqlite 夹具（不依赖生产库）复跑 6 例并自判 PASS/FAIL。
2. 只读抽验生产库 ≥3 code（含 `bj.920000`）× ≥2 as_of，取 `max(snapshot_date <= t)` 与手写 SQL 对拍（`mode=ro`）。
3. `web/server.py` 修复前后对拍：旧 `.fetchone()` 取旧行/跨快照重复计数 vs 新 as_of 正确值（bj.920000、sh.600000 等）；语法/import smoke；缺省 as_of 不引入未来数据。
4. 落点清单三要素复算：`grep -c "SL-"`>0、`源码符号` 泛称 0 残留、文件路径全存在且可回查、行号/符号具体、三分类统计一致。
5. `requirements.txt` diff 仅新增 `PyYAML`、`croniter` 两行且无重复。
6. patch 空树/反向 `git apply --check` 可应用、重建 4 文件 MD5 与工作区一致；现役文件零越界改动（仅授权 4 文件）。
7. 生产库零写证据、`data/` 无新增入 git；R7（de 未执行 git add）核验。
8. Evidence Matrix 七列与实物逐项复算一致、mtime 纯整数、三必答三字段齐；复核报告落 `虚拟团队/流转/_queue/outbox/SL-QA-155.1/` 并同步 `流转/`，结论仅 `PASS` / `PASS_WITH_CAVEAT` / `FAIL` 并附逐条证据（开头独立性声明 R11 必填）。

## §四 输出与流程

- 报告机检：`check_delivery` 通过；交付 `复核报告-SL-QA-155-独立复核-SL-DE-150-读取侧PIT选择器与清单补全-测试质量.md`，首行 `# 复核报告：SL-QA-155`。
- 复核只读；不得改主体交付件、不得代写守门人/DE 产出、不得 `git add .`/`-A`；不写台账（守门人记）。
- 结论 FAIL 须列明缺陷项与证据指针，供守门人触发 #5077 打回（`R11 FAIL 打回`）与 DE 返工。

---

*守门人（策略线）· 2026-12-29*
