# T11 PASS（派单 §五 防回归）

命令（同一主仓、同一 `data/`，仅把四个改动文件临时还原到 HEAD 跑基线）：
```
cd orchestrator/v1 && /home/super/workbuddy/fusion-trade/.venv/bin/python -m pytest tests -q
```

| 跑 | 结果 |
|---|---|
| 基线 HEAD `5cb23f1`（四文件还原） | **5 failed, 521 passed, 89 subtests passed** |
| 补丁（DS-DEV-713 四文件 + 新增 sandbox） | **5 failed, 521 passed, 89 subtests passed** |

失败集 diff（`grep '^FAILED' | sort` 后 `diff`）：**空（IDENTICAL）**，新增失败 = 0。

基线/补丁共同 5 个失败（均为环境项，与本次改动无关）：
- `tests/test_zcode_adapters.py::TestZcodeApp::test_e5_deliver_accepted`
- `...::test_e6_approval_signal`
- `...::test_e6_session_not_found_permanent`
- `...::test_hold_after_delivery_max_is_bounded`
- `...::test_hold_after_delivery_waits_for_idle`

均因 `AssertionError: False is not true : 常驻宿主不可用（FT_ZCODE_MODE=host）`（本机未起常驻宿主），与 D-1/D-2/D-3/D-4 无关。

定向单测：`.venv/bin/python scripts/test_dev361_unit.py` → **33 tests OK**（D-1/D-2/D-3/D-4 + claimant 修复）。
