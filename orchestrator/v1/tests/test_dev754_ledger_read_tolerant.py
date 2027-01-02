#!/usr/bin/env python3
"""orchestrator/v1 · test_dev754_ledger_read_tolerant.py —— DS-DEV-754 回归测试

覆盖（派单 §三-A / §三-B）：
  A1/A2 截断/半字符台账 → 短间隔有限重试 → 仍失败降级 errors='replace' 读取 + WARN；
        关键区（回合头/签署行）坏字节 → 「该回合证据不可判」WARN + fail-safe hold，不误放行；
        正常台账行为不变。
  A3    四类样例（截断/半字符/关键区损坏/正常）全过；既有 three_read 测试全绿。
  R1    全部样例走 ledger_override / index_override / 临时文件，生产台账零改动。

运行：cd orchestrator/v1 && .venv/bin/python -m pytest tests/test_dev754_ledger_read_tolerant.py -q
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

import three_read  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures" / "dsdev078"
IDX = FIX / "索引样例-078.md"
LED = FIX / "台账样例-078.md"
FLOW = FIX / "flow"

# 半个字符（UTF-8 三字节中文首字节），模拟并发追加写到多字节字符中途
HALF_CHAR = b"\xe7"


def _write_tmp(tmp: Path, name: str, data: bytes) -> Path:
    p = tmp / name
    p.write_bytes(data)
    return p


def _simple_case(tmp: Path, *, corrupt: str = "") -> tuple[Path, Path, dict]:
    """构造最小三源夹具：DS-DEV-901 在索引标「结案」，台账回合 PM-9001 为结案主语。"""
    header = b"## \xe5\x9b\x9e\xe5\x90\x88 PM-9001 \xc2\xb7 2027-01-02 \xc2\xb7 DS-DEV-901 \xe7\xbb\x93\xe6\xa1\x88\n"
    body = b"> \xe7\xbb\x93\xe6\xa1\x88\n"
    sign = ("*项目经理（PM） · 2027-01-02 · PM-9001 · DS-DEV-901 结案*\n").encode("utf-8")
    if corrupt == "header":
        header = header.replace(b"PM-9001", b"PM-900" + HALF_CHAR)
    elif corrupt == "signature":
        sign = sign.replace(b"PM-9001", b"PM-900" + HALF_CHAR)
    ledger = _write_tmp(tmp, "ledger.md", header + body + sign)
    idx = _write_tmp(tmp, "index.md", (
        "# 测试索引\n\n## 系统线任务表（1–4999 · PM 专属维护）\n\n"
        "| # | 任务 | 状态 | 备注 |\n|---|---|---|---|\n"
        "| **1** | **DS-DEV-901**（测试） | **结案** | 测试夹具 |\n"
    ).encode("utf-8"))
    flow = tmp / "flow"
    flow.mkdir(exist_ok=True)
    (flow / "交付-夹具-DS-DEV-901-开发.md").write_text("# 交付夹具\n", encoding="utf-8")
    (flow / "复核报告-DS-QA-901-DS-DEV-901.md").write_text("# 复核夹具\n", encoding="utf-8")
    task = {"task_id": "DS-DEV-901", "index_row": 1, "role": "dev",
            "index_override": str(idx), "ledger_override": str(ledger),
            "flow_override": str(flow)}
    return ledger, idx, task


class TestTruncatedLedgerTolerance(unittest.TestCase):
    """A2 / A3：截断重试与降级读取。"""

    def test_body_half_char_truncated_no_crash_and_warn(self):
        data = LED.read_bytes() + (b"> \xe5\x8d\x8a\xe6\x88\xaa\xe4\xb8\xad\xe6\x96\x87" + HALF_CHAR + b"\n")
        with tempfile.TemporaryDirectory() as d:
            ledger = _write_tmp(Path(d), "ledger_truncated.md", data)
            led = three_read.read_ledger("DS-DE-801", ledger)
            self.assertEqual(led["evidence_level"], 4)
            self.assertIn("QA-7003", led["last_judged_round"])
            self.assertTrue(led["decode_warnings"])
            self.assertIn("降级", led["decode_warnings"][0])
            self.assertFalse(led["decode_critical"])
            res = three_read.check({"task_id": "DS-DE-801", "index_row": 9801,
                                    "index_override": str(IDX),
                                    "ledger_override": str(ledger),
                                    "flow_override": str(FLOW.relative_to(BASE)) if FLOW.is_relative_to(BASE) else str(FLOW)})
            self.assertTrue(res["ok"], res["reasons"])
            self.assertTrue(any("降级" in w for w in res["warnings"]), res["warnings"])

    def test_retry_recovers_when_writer_finishes(self):
        data = LED.read_bytes() + (b"> \xe5\x8d\x8a\xe6\x88\xaa" + HALF_CHAR + b"\n")
        with tempfile.TemporaryDirectory() as d:
            ledger = _write_tmp(Path(d), "ledger_transient.md", data)
            original_sleep = three_read.time.sleep

            def finish_on_sleep(_seconds):
                ledger.write_bytes(LED.read_bytes())

            three_read.time.sleep = finish_on_sleep
            try:
                led = three_read.read_ledger("DS-DE-801", ledger)
            finally:
                three_read.time.sleep = original_sleep
            self.assertEqual(led["evidence_level"], 4)
            self.assertEqual(led["decode_warnings"], [])
            self.assertFalse(led["decode_critical"])


class TestCriticalRegionFailSafe(unittest.TestCase):
    """A2 边界语义：坏字节落在回合头/签署行 → WARN 明示不可判 + fail-safe hold。"""

    def test_corrupted_round_header_is_unjudgeable_and_holds(self):
        with tempfile.TemporaryDirectory() as d:
            _, _, task = _simple_case(Path(d), corrupt="header")
            led = three_read.read_ledger("DS-DEV-901", task["ledger_override"])
            self.assertTrue(led["decode_critical"])
            self.assertEqual(len(led["unjudgeable_rounds"]), 1)
            self.assertIn("PM-900", led["unjudgeable_rounds"][0])
            self.assertIsNone(led["evidence_level"])
            self.assertTrue(any("该回合证据不可判" in w for w in led["decode_warnings"]))
            res = three_read.check(task)
            self.assertFalse(res["ok"])
            self.assertTrue(any("fail-safe hold" in r for r in res["reasons"]), res["reasons"])
            self.assertTrue(any("该回合证据不可判" in w for w in res["warnings"]), res["warnings"])

    def test_corrupted_signature_line_is_unjudgeable_and_holds(self):
        with tempfile.TemporaryDirectory() as d:
            _, _, task = _simple_case(Path(d), corrupt="signature")
            led = three_read.read_ledger("DS-DEV-901", task["ledger_override"])
            self.assertTrue(led["decode_critical"])
            self.assertEqual(len(led["unjudgeable_rounds"]), 1)
            self.assertIn("PM-9001 · 2027-01-02 · DS-DEV-901 结案", led["unjudgeable_rounds"][0])
            self.assertIsNone(led["evidence_level"])
            self.assertTrue(any("该回合证据不可判" in w for w in led["decode_warnings"]))
            res = three_read.check(task)
            self.assertFalse(res["ok"])
            self.assertTrue(any("fail-safe hold" in r for r in res["reasons"]), res["reasons"])

    def test_corrupted_index_target_row_holds(self):
        with tempfile.TemporaryDirectory() as d:
            _, _, task = _simple_case(Path(d))
            idx_path = Path(task["index_override"])
            idx_path.write_bytes(idx_path.read_bytes().replace(b"DS-DEV-901", b"DS-DEV-90" + HALF_CHAR))
            idx = three_read.read_index(1, "DS-DEV-901", idx_path)
            self.assertTrue(idx["row_corrupted"])
            self.assertTrue(idx["decode_warnings"])
            res = three_read.check(task)
            self.assertFalse(res["ok"])
            self.assertTrue(any("fail-safe hold" in r for r in res["reasons"]), res["reasons"])


class TestNormalLedgerUnchanged(unittest.TestCase):
    """A2 / A3：正常台账行为不变；同型读路径索引容错不影响正常判级。"""

    def test_normal_ledger_strict_read_and_check(self):
        led = three_read.read_ledger("DS-DE-801", LED)
        self.assertEqual(led["evidence_level"], 4)
        self.assertIn("QA-7003", led["last_judged_round"])
        self.assertEqual(led["decode_warnings"], [])
        self.assertFalse(led["decode_critical"])
        res = three_read.check({"task_id": "DS-DE-801", "index_row": 9801,
                                "index_override": str(IDX),
                                "ledger_override": str(LED),
                                "flow_override": str(FLOW.relative_to(BASE)) if FLOW.is_relative_to(BASE) else str(FLOW)})
        self.assertTrue(res["ok"], res["reasons"])
        self.assertFalse(any("解码失败" in w for w in res["warnings"]))


if __name__ == "__main__":
    unittest.main()
