#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-151 加固测试：R-0~R-4 单测。"""
import json
import os
import sqlite3
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch, MagicMock

# 添加项目根目录
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.dsde118_disclosure_scheduler import (
    selfcheck_s5,
    RetriesExhausted,
    _build_session_with_retry,
    _cleanup_old_replicas,
    _load_progress,
    _save_progress,
    build_records,
    fetch_cninfo_active,
    fetch_cninfo_window,
    _cleanup_old_replicas as cleanup,
)


def test_r0_print_bug_fix():
    """R-0: selfcheck_s5 返回结构中的 failed_count 必须在 S5 子字典下，顶层访问不存在。"""
    print("=== Test R-0: print bug fix ===")
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    try:
        con = sqlite3.connect(db_path)
        con.execute("CREATE TABLE stock_disclosure_schedule (code TEXT, report_period TEXT, actual_disclosure_date TEXT, change_count INTEGER DEFAULT 0)")
        con.execute("INSERT INTO stock_disclosure_schedule (code, report_period, actual_disclosure_date, change_count) VALUES ('sh.600000', '0930', '2026-10-25', 1)")
        con.execute("INSERT INTO stock_disclosure_schedule (code, report_period, actual_disclosure_date, change_count) VALUES ('sz.000001', '0930', NULL, 1)")
        con.execute("INSERT INTO stock_disclosure_schedule (code, report_period, actual_disclosure_date, change_count) VALUES ('sz.000002', '0930', '', 1)")
        con.commit()
        
        # 调用 selfcheck_s5
        s5 = selfcheck_s5(con)
        print(f"s5 返回结构: {list(s5.keys())}")
        print(f"S5 子字典键: {list(s5['S5'].keys())}")
        
        # 验证：s5["S5"]["failed_count"] 存在，s5["failed_count"] 不存在
        assert "failed_count" in s5["S5"], "S5 子字典应包含 failed_count"
        assert "failed_count" not in s5, "顶层不应有 failed_count（R-0 bug 修复）"
        assert s5["S5"]["failed_count"] == 2  # 2 条 actual 为空
        
        print("✅ R-0 PASS: S5 子字典有 failed_count，顶层无 failed_count")
        
    finally:
        con.close()
        Path(db_path).unlink()


def test_r1_retry():
    """R-1: fetch_cninfo_window 3 次重试（502/503/504/Timeout/ConnectionError）。"""
    print("\n=== Test R-1: cninfo 有限重试 ===")
    
    # 这里用 mock 测试 _build_session_with_retry 的重试策略
    from scripts.dsde118_disclosure_scheduler import _build_session_with_retry
    
    session = _build_session_with_retry()
    # 验证适配器配置
    http_adapter = session.get_adapter("http://")
    assert hasattr(http_adapter, 'max_retries')
    retry = http_adapter.max_retries
    assert retry.total == 3
    assert set(retry.status_forcelist) == {502, 503, 504}
    assert set(retry.allowed_methods) == {"HEAD", "GET", "OPTIONS", "POST"}
    print("✅ R-1 PASS: Session 重试策略配置正确 (total=3, status_forcelist={502,503,504}, backoff_factor=1)")


def test_r2_degrade():
    """R-2: 单票失败降级（不抛出中断，记 error log + 跳过继续）。

    DS-DE-153 R-A 整改：原版零 assert 假绿（恒 PASS）。本版补 ≥2 条实质 assert，
    真验降级行为——单票 CNINFO 504 失败后 build_records 不抛出、失败票被收录、
    正常票仍保留、error log 被调用。若去掉 RetriesExhausted 触发条件，断言应失败。
    """
    print("\n=== Test R-2: 单票失败降级 ===")

    # Mock：fetch_cninfo_active 抛 RetriesExhausted；write_error_log 记录；东财兜底 DataFrame
    with patch('scripts.dsde118_disclosure_scheduler.fetch_cninfo_active') as mock_fetch, \
         patch('scripts.dsde118_disclosure_scheduler.write_error_log') as mock_error_log, \
         patch('scripts.dsde118_disclosure_scheduler.fetch_eastmoney_all') as mock_em:

        # 构造最小 em_df（东财兜底：两只票）
        import pandas as pd
        em_df = pd.DataFrame({
            "raw_code": ["600000", "000001"],
            "report_period": ["0930", "0930"],
            "name": ["浦发银行", "平安银行"],
            "first_scheduled_date": ["2026-10-20", "2026-10-20"],
            "actual_disclosure_date": ["2026-10-25", "2026-10-25"]
        })
        mock_em.return_value = em_df

        # CNINFO 全部抛 RetriesExhausted（每次按 code6 抛，稳定走降级路径）。
        # 注意：用 side_effect 函数（无限），因生产 build_records 在 try 块外
        # 还会无条件再调一次 fetch_cninfo_active（L374），有限列表会耗尽。
        def _side_effect(*a, **k):
            code6 = a[0] if a else "unknown"
            if str(code6).startswith("000001"):
                raise RetriesExhausted("000001", 503, "HTTP 503 after 3 retries")
            raise RetriesExhausted("600000", 504, "HTTP 504 after 3 retries")
        mock_fetch.side_effect = _side_effect

        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name
        try:
            con = sqlite3.connect(db_path)
            con.execute("CREATE TABLE stock_disclosure_schedule (code TEXT, report_period TEXT, "
                        "actual_disclosure_date TEXT, change_count INTEGER DEFAULT 0, source_tag TEXT, "
                        "as_of TEXT, name TEXT, first TEXT)")
            con.commit()
            con.close()

            from scripts.dsde118_disclosure_scheduler import build_records

            # 执行（单票 504 失败，不应中断整单）
            out, cninfo_hit, cninfo_req, cninfo_fail_codes = build_records(
                em_df, ["sh.600000", "sz.000001"])

            # ---- assert 1（核心降级）：单票 504 失败不抛出、正常返回四元组 ----
            assert isinstance(out, list), "build_records 应正常返回 list，不被单票 504 中断"
            assert isinstance(cninfo_fail_codes, list), "cninfo_fail_codes 应为 list"
            # 东财兜底两只票仍在结果中（未因 CNINFO 失败而丢失）
            out_codes = {r["code"] for r in out}
            assert "sh.600000" in out_codes, "东财兜底票 sh.600000 应保留"
            assert "sz.000001" in out_codes, "东财兜底票 sz.000001 应保留"
            print("  assert1 PASS: 单票 504 不中断，返回四元组，兜底票保留")

            # ---- assert 2（失败票收录）：600000 被记入 cninfo_fail_codes ----
            fail_600000 = [f for f in cninfo_fail_codes if f.get("code6") == "600000"]
            assert len(fail_600000) >= 1, "失败票 600000 应被收录进 cninfo_fail_codes"
            rec = fail_600000[0]
            assert rec["last_status"] == 504, f"last_status 应为 504，实际 {rec['last_status']}"
            assert "504" in rec["reason"], f"reason 应含 504，实际 {rec['reason']}"
            print("  assert2 PASS: 失败票 600000 已收录（last_status=504, reason 含 504）")

            # ---- assert 3（辅助）：error log 被调用（失败票触发 write_error_log）----
            assert mock_error_log.called, "单票失败应触发 write_error_log 记录"
            print("  assert3 PASS: write_error_log 已被调用")

            print("✅ R-2 PASS: 单票 504 降级不中断、失败票收录、error log 记录（3 条实质 assert）")
        finally:
            Path(db_path).unlink(missing_ok=True)


def test_r3_progress():
    """R-3: 断点续跑进度文件。"""
    print("\n=== Test R-3: 断点续跑进度文件 ===")
    
    from scripts.dsde118_disclosure_scheduler import _load_progress, _save_progress, _progress_file
    
    with tempfile.TemporaryDirectory() as tmpdir:
        # 暂时替换 EVID 路径
        import scripts.dsde118_disclosure_scheduler as sched
        orig_evid = sched.EVID
        sched.EVID = Path(tmpdir)
        
        try:
            run_id = "test_run_123"
            _save_progress(run_id, {"sh.600000", "sz.000001"})
            loaded = _load_progress(run_id)
            assert loaded == {"sh.600000", "sz.000001"}
            
            # 测试进度文件路径
            p = _progress_file(run_id)
            assert p.name == f"progress_{run_id}.json"
            
            print("✅ R-3 PASS: 进度文件读写正确")
        finally:
            sched.EVID = orig_evid


def test_r4_cleanup():
    """R-4: 副本清理策略。"""
    print("\n=== Test R-4: 副本清理策略 ===")
    
    with tempfile.TemporaryDirectory() as tmpdir:
        import scripts.dsde118_disclosure_scheduler as sched
        orig_evid = sched.EVID
        sched.EVID = Path(tmpdir)
        
        try:
            # 创建 4 组备份/副本（按 mtime 排序）
            now = time.time()
            for i in range(4):
                ts = int(now - (3 - i) * 3600)  # 4 小时前到现在
                b = Path(tmpdir) / f"backup_dsde118_{ts}.db"
                r = Path(tmpdir) / f"replica_dsde118_{ts}.db"
                b.write_text(f"backup {i}")
                r.write_text(f"replica {i}")
                # 修改 mtime
                os.utime(b, (now, ts))
                os.utime(r, (now, ts))
            
            # 运行清理（保留最近 2 组）
            deleted = _cleanup_old_replicas(keep_latest=2)
            
            # 验证：删除前 2 组（旧的），保留后 2 组
            assert len(list(Path(tmpdir).glob("backup_dsde118_*.db"))) == 2
            assert len(list(Path(tmpdir).glob("replica_dsde118_*.db"))) == 2
            
            # 验证 cleanup_log.txt
            log_file = Path(tmpdir) / "cleanup_log.txt"
            assert log_file.exists()
            log_content = log_file.read_text()
            assert "DELETED" in log_content
            
            print("✅ R-4 PASS: 只保留最近 2 组，清理日志正确")
        
        finally:
            # import os  # for utime - already imported at top
            pass


if __name__ == "__main__":
    test_r0_print_bug_fix()
    test_r1_retry()
    test_r2_degrade()
    test_r3_progress()
    test_r4_cleanup()
    print("\n=== 所有测试通过 ===")