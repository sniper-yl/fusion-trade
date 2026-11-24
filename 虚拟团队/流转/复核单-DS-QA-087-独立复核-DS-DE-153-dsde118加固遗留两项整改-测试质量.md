# 复核单 · DS-QA-087 · 独立复核 DS-DE-153（DSDE118 加固遗留两项整改：R-2 单测补 assert + CONFLICTS 路径文字 R7 更正）· 测试/质量

- **派单**：PM-522（项目经理，2026-11-24 10:4x）
- **承接**：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）
- **单号**：DS-QA-087（QA 段前最大 086→087、全库前缀查重=0、`pre_dispatch_check.sh DS-QA-087` 管道 EXIT=0）
- **复核对象**：交付件 `交付-DS-DE-153-dsde118加固遗留两项整改-数据工程.md`（mtime 10:3x，台账 DE-183）+ `tests/test_dsde118_hardening.py`（`test_r2_degrade` 补 3 条 assert）+ DS-DE-151 交付件 CONFLICTS 文字 R7 更正（第 26/113 行 + 文末 R7 注记）+ `data/dsde153/`（5 文件取证）
- **派单依据**：派单-DS-DE-153（PM-518）、来源＝DS-QA-086 R11 PASS_WITH_CAVEAT 遗留 CAVEAT 1+2
- **复核性质**：**范围确认型 R11**（单测整改 + 交付件文字更正，核心是验证 assert 非恒真 + 文字与实现一致）

---

## 一、必答项（逐项独立验证）

### C-1（核心）R-A `test_r2_degrade` 补 assert 且非恒真
- **现状**：交付件称从零 assert 假绿补为 3 条实质 assert（L130-148）。
- **独立验证**：
  1. 独立跑 `pytest tests/test_dsde118_hardening.py -v`，预期 5 passed；
  2. 逐条读 3 条 assert 断言内容：①`build_records` 单票 504 不中断、返回四元组、兜底票保留 ②`cninfo_fail_codes` 收录 600000（last_status=504、reason 含 504）③`write_error_log` 被调用；
  3. **反向验证（关键）**：去掉 `RetriesExhausted` 触发条件（如 `mock_fetch.return_value = []`）后，**至少一条 assert 必失败**——证明非恒真；
  4. 核 `cninfo_fail_codes` 断言非恒真：交付件称去掉触发条件后 fail_codes 为空必失败。

### C-2（核心）R-B CONFLICTS 路径文字 R7 更正到位
- **现状**：DS-DE-151 交付件第 26/113 行 CONFLICTS 自述已就地更正 + 文末追加 R7 注记。
- **独立验证**：
  1. 读 DS-DE-151 交付件第 26/113 行，确认已改为"CONFLICTS 现随 `EVID` 落 `data/dsde118/conflicts/`；`slde090r/conflicts/` 历史未迁移未扰动"；
  2. 读文末 R7 注记（DS-DE-153），确认存在且内容一致；
  3. **与实现一致性**：`ls -ld data/dsde118/conflicts/ data/slde090r/conflicts/` 确认两目录均在、slde090r 历史 2 文件未被扰；
  4. 核 R7 只增不改：原有结论/单测结果/生产库判据未被删改。

### C-3 生产代码未动
- `scripts/dsde118_disclosure_scheduler.py` mtime 应为 `2026-11-24 09:52:47`（加固时已定、本单未触）。
- 独立 `stat` 核 mtime 未变。

### C-4 零写生产库
- `md5sum data/fusiontrader.db` = `7620ac73…`（与 DE-151 基线一致）；
- 本复核全程只读。

### C-5 边界未越
- `data/slde094/` / l4 表 / registry / gateway_discover.py / service.py 未碰；
- conflicts 两目录未被迁移/删除/扰动；
- 任务触发器未动。

### C-6 取证规范性（PM-522 追加探测点）
- 交付件称 `data/dsde153/` 有 5 文件取证（pytest_before/after、md5_recalc、boundary_mtime、evidence_summary）；
- **PM 独立实查发现**：5 文件**内容雷同**（各 725B，`evidence_summary.txt` 与 `md5_recalc.txt`/`boundary_mtime.txt` 内容重复，非真正拆分独立取证）。
- **请复核裁定**：这属**取证规范瑕疵**（非功能缺陷、非红线）——请确认是否影响证据可复跑性，并给出定级建议（PM 预判为不阻断结案的登记项）。

---

## 二、CAVEAT 提示（交付件 §七 已登记，复核需覆盖）

1. **生产代码 `build_records` 在 try 块内外各调一次 `fetch_cninfo_active`（L360/L374）**：属一次冗余调用（每票多请求一次 CNINFO）。**非本单范围**（派单硬约束"不改生产代码"）；测试已用无限 side_effect 规避。请复核确认这是否应另立单收尾、或登记为已知项。
2. **DS-DE-151 遗留③（首跑证据）**：由一次性自动化跟踪（周三 11-25 16:30），**不在本单范围**——请复核确认边界声明清晰。

---

## 三、可复跑命令

```bash
# 1. 单测独立跑（预期 5 passed）
FT_TEST_DB=data/fusiontrader_slim.db "C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe" -m pytest tests/test_dsde118_hardening.py -v

# 2. test_r2_degrade 反向验证（去掉触发条件 → assert2 必失败）
#    改 mock_fetch.side_effect 为 return_value=[] → fail_codes 为空 → 断言失败

# 3. CONFLICTS 路径一致性
ls -ld data/dsde118/conflicts/ data/slde090r/conflicts/

# 4. 生产库 md5（应=7620ac73…）
md5sum data/fusiontrader.db

# 5. 生产代码未动
stat -c "%y %n" scripts/dsde118_disclosure_scheduler.py   # 应=09:52:47

# 6. 取证规范性
ls -l data/dsde153/ && md5sum data/dsde153/*.txt   # 核 5 文件是否雷同
```

---

## 四、边界声明

- 本复核全程只读（SQL `mode=ro`；不跑实跑写库；不动计划任务设置；不改任何代码/单测/交付件）。
- 未造数（R1）；未改他人回合；未起子代理；未判 gate/admission/OOS/registry/资产。
- **本复核不构成守门人 admitted 裁定**。

---

## 五、交付物

- 复核报告：`虚拟团队/流转/复核报告-DS-QA-087-独立复核-DS-DE-153-dsde118加固遗留两项整改-测试质量.md`（首屏「产出会话：测试/质量」+ 三档总评）
- 取证：`data/dsqa087/`
- 台账回合：QA 段自取号（落盘前 grep 实际最大，撞号报 PM）

---

*派单时间：2026-11-24 10:4x，PM-522*