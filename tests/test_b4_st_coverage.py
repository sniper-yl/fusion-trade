"""B-4 任务3：N-6 逐期 ST as-of 覆盖度断言单测（mock，不依赖生产库）。"""
import os
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 测试环境隔离：universe_etl 顶层硬导入 baostock / akshare（本机未安装，且本单
# 只测纯函数，不触发任何数据源调用）。注入空模块避免收集期 ImportError。
# 不修改生产 ETL 代码，避免引入与本单无关的变更。
for _name in ("baostock", "akshare"):
    if _name not in sys.modules:
        try:
            __import__(_name)
        except ImportError:
            sys.modules[_name] = types.ModuleType(_name)

from src.data import universe_etl as etl


def _row(reb, code, included, reason):
    return (reb, code, included, reason, None, "cs_mv_30e_200e_hs_v1", 0)


def test_n6_no_st_history_marked_st_unknown_and_warns():
    """无 ST 历史的票 -> st_unknown 剔除，逐期告警触发。"""
    rows = [_row("2025-01-27", "sh.600000", 1, None),
            _row("2025-01-27", "sz.000001", 1, None),
            _row("2025-01-27", "sz.300001", 0, "st_unknown")]
    cov = etl.evaluate_st_coverage(rows, included_n=2)
    assert cov["st_unknown"] == 1
    assert cov["included"] == 2
    assert cov["level"] in ("WARN", "FAIL")
    assert "st_unknown" in rows[2][3]


def test_n6_threshold_exceeded_upgrades_to_fail():
    """单期缺口 > 该期有效样本 5% -> 告警升级 FAIL。"""
    rows = [_row("2025-01-27", f"sh.{600000 + i}", 1, None) for i in range(10)]
    rows.append(_row("2025-01-27", "sz.300001", 0, "st_unknown"))  # 1/11 = 9.09% > 5%
    cov = etl.evaluate_st_coverage(rows, included_n=10)
    assert cov["level"] == "FAIL"
    assert "超阈值" in cov["message"]
    assert cov["ratio"] > etl.ST_UNKNOWN_WARN_RATIO


def test_n6_full_coverage_ok():
    rows = [_row("2025-01-27", f"sh.{600000 + i}", 1, None) for i in range(40)]
    cov = etl.evaluate_st_coverage(rows, included_n=40)
    assert cov["level"] == "OK"
    assert cov["st_unknown"] == 0


def test_n6_small_gap_stays_warn():
    """缺口极小（1/100 = 1%）只告警不升级。"""
    rows = [_row("2025-01-27", f"sh.{600000 + i}", 1, None) for i in range(99)]
    rows.append(_row("2025-01-27", "sz.300001", 0, "st_unknown"))
    cov = etl.evaluate_st_coverage(rows, included_n=99)
    assert cov["level"] == "WARN"


def test_n6_report_is_per_period():
    """逐期报告：每个 rebalance_date 独立统计，不得只给全局总数。"""
    snap = [_row("2025-01-27", "sh.600000", 1, None),
            _row("2025-01-27", "sz.300001", 0, "st_unknown"),
            _row("2025-02-28", "sh.600000", 1, None),
            _row("2025-02-28", "sz.000001", 1, None)]
    rep = etl.st_coverage_report(snap)
    assert [r["rebalance_date"] for r in rep] == ["2025-01-27", "2025-02-28"]
    assert rep[0]["st_unknown"] == 1
    assert rep[1]["st_unknown"] == 0
    assert rep[1]["level"] == "OK"


def test_n6_no_current_snapshot_fallback_in_source():
    """源码层面锁定：st_unknown 分支存在，且无任何当前快照回退。"""
    import inspect
    src = inspect.getsource(etl.stage_snapshot)
    assert 'reason = "st_unknown"' in src
    assert 'm["is_st"]' not in src
    assert "回退当前快照" not in src
    assert "_st_asof(code, reb)" in src
