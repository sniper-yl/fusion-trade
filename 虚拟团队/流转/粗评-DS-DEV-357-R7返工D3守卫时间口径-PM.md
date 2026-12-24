# 粗评：DS-DEV-357 返工（R7 · D3 守卫时间口径）· PM

> **单**：DS-DEV-357（#696，执行中→待复核）｜**回合**：PM-1585
> **返工依据**：DS-QA-340 R11 **FAIL（C4 阻断）**——`done` 与 `no_receipt_but_artifact` 两条守卫因 `pending_at` 为 epoch float、读端 `parse_iso(str(epoch))` 恒 None 而空转
> **返工交付**：交付件 28,989B（10:56，新增 §九 R7 返工记录）+ `patch-DS-DEV-357-R7返工-D3守卫时间口径-开发.patch`（8,350B / 2 文件）+ 回执 2,330B（11:02）
> **结论**：**PASS**（只修 D3、零扩围、双口径命中；无新增 CAVEAT）

---

## A. 流程 / 交付面（PM 独立重跑）

| # | 核项 | 实测 |
|---|---|---|
| A1 | 受理闸门 | `sign --step accept` → ✅ 通过（交付件齐全 + 首行/必答校验） |
| A2 | patch 可应用（干净基线） | 独立 worktree `/tmp/chk357` @ `126e9bc`：`apply --check` rc=0 → `apply` rc=0 |
| A3 | **扩围检查** | patch 只动 **2 文件**：`orchestrator/v1/wakeup.py`（+31/−2）+ `orchestrator/v1/tests/test_dev357_fixes.py`；**未夹带 DS-DEV-359 的 F-5 代码**（`manual_sign_required`/`pm_inbox` 在该 patch 中 0 命中） |
| A4 | 回归 | `orchestrator/v1` unittest **91 OK**；`tests/test_dev357_fixes.py` **16 OK**（原 10 + 新增 6，覆盖 epoch/ISO 双口径） |
| A5 | 修法合规（R11 要求二选一） | 采用 **①读端兼容**：新增 `_epoch_or_iso_threshold()`（float/int → `fromtimestamp`；str → 先 `parse_iso`、失败回落 `float()`；datetime 直通），两条守卫阈值行改调用；`parse_iso` 本体与写入端 `time.time()` **均未改** → **未引入第三套时间口径** ✅ |
| A6 | 反例未破 | `parse_iso` 其余 8 处调用未动；跨阶段伪造回执逻辑未放宽（由 16 用例覆盖） |

## B. 产品面

- **功能完整性**：D3 两条守卫在真实格式（epoch float）下恢复生效，C-4"已交付仍被重投"的病根被堵住。
- **可用性**：函数注释写明接受 int/float/str/datetime/None 五类输入，后续再有人写 ISO 也不会破。
- **价值**：这是 R11 FAIL 的直接闭环，也是"自动 PM 会话代签/F-5"之外唯一阻断项。

## C. CAVEAT

无新增。前一轮 C-1（pytest 5 红 vs unittest 全绿）沿用既有口径登记（运行器差异，非缺陷）。

## D. 结论与动作

- **粗评 PASS** → 放行返工后的 R11（新卡 **DS-QA-342（#702）**，复用 DS-QA-340 的 C1–C10 判据并**加严 C4**：必须用真实卡 `pending_at`（epoch float）驱动两守卫命中 + ISO 对照命中）。
- 索引 #696 → **暂缓**（停投，R11 由 #702 承载，同 #694 先例）；R11 通过后本卡直接结案。
- patch 2 文件入主仓（基线 `126e9bc`）。

*PM · 2026-12-24 · PM-1585 · 粗评 DS-DEV-357 返工 PASS*