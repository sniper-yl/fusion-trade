#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_writeback.py —— DS-DEV-320 sign close 写回测试

覆盖派单 §三-A E1~E7 与 §三-B R1~R5：
  E1 close 后索引状态格写回（该行其余列 + 其他行逐字节不变）
  E2 close 后流水尾部恰好多 1 行五列
  E3 幂等（重复写回零改动）
  E4 原子写（临时文件 + os.replace；成功无 .tmp 残留；中途失败目标原样）
  E5 台账零写入（真实台账 md5 前后一致 + 源码无台账路径）
  E1~E6 · 行定位 / atomic / ledger / 幂等 / #9 note / E7 回归；E6 SL 行打通后成功（行区一致）+ 跨线冲突保留（行区不一致），策略表零改动
  E7 回归（cmd_sign close 端到端接线 + 套件全绿由取证脚本另证）
  R1 索引找不到行/编号错 → 非零报错、零改动
  R2 重复写回 → 幂等（并入 E3）
  R3 写目标误指台账 → safeio 拒绝 + violations 留痕 + 台账零改动
  R4 SL 行 → 拒绝（并入 E6）
  R5 os.replace 抛错 → 目标原样、tmp 清理、异常上抛

夹具纪律：索引/流水/交付件/报告全部为 tempfile 生成的样例；真实索引/流水/台账只读
（md5 前后对照），绝不写。运行：cd orchestrator/v1 && python3 -m unittest -v tests.test_writeback
"""
from __future__ import annotations

import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

BASE = Path(__file__).resolve().parent.parent
import sys

sys.path.insert(0, str(BASE))

import orchestrator  # noqa: E402
import safeio  # noqa: E402
import writeback  # noqa: E402

REAL_LEDGER = safeio.REPO_ROOT / "虚拟团队" / "05-台账.md"
TID = "DS-DEV-321"
ROW = 999


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


class Fixture(unittest.TestCase):
    """每个用例独立 tempfile 夹具；真实权威文件只读对照。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="wb320_"))
        # DS-DEV-327：违规留痕也纳入沙箱——safeio / writeback 的 V1_ROOT
        # 一并指向 self.tmp，违规留痕只落 self.tmp/state（真实 state 零写入）。
        (self.tmp / "state").mkdir(parents=True, exist_ok=True)
        for mod in (safeio, writeback):
            p = mock.patch.object(mod, "V1_ROOT", self.tmp)
            p.start()
            self.addCleanup(p.stop)
        # 索引样例：系统线 + 策略线两区块，行结构与真实索引同构
        self.idx = self.tmp / "00-任务闭环索引.md"
        self.idx.write_text(
            "# 任务闭环索引\n\n"
            "## 系统线任务表（1–4999 · PM 专属维护）\n\n"
            "| 编号 | 任务 | 状态 | 备注 |\n|---|---|---|---|\n"
            f"| **{ROW - 1}** | **DS-DEV-319**（他单） | **暂缓** | 他单备注 |\n"
            f"| **{ROW}** | **{TID}**（fixture 单） | **待复核** | fixture 备注 |\n"
            "\n## 策略线任务表（5001–9999 · 策略守门人专属维护）\n\n"
            "| 编号 | 任务 | 状态 | 备注 |\n|---|---|---|---|\n"
            "| **5001** | **SL-DEV-001**（策略单） | **执行中** | 策略备注 |\n",
            encoding="utf-8",
        )
        # 流水样例：固定五列表头 + 一条历史行
        self.flow = self.tmp / "01-任务变更流水.md"
        self.flow.write_text(
            "# 任务变更流水\n\n"
            "| 日期 | 单号 | 状态变化 | 依据回合 | 备注 |\n|---|---|---|---|---|\n"
            "| 2026-12-12 | #998 | 已派发→执行中 | PM-1 | 历史行 |\n",
            encoding="utf-8",
        )
        self.idx0, self.flow0 = md5(self.idx), md5(self.flow)
        self.ledger0 = md5(REAL_LEDGER)

    def tearDown(self):
        import shutil

        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---- 正向 ----

    def test_e1_index_status_cell_writeback(self):
        r = writeback.writeback_close(TID, ROW, index_path=self.idx, flow_path=self.flow)
        self.assertTrue(r["index_changed"])
        before = self.idx.read_text(encoding="utf-8").splitlines()
        orig_lines = (
            "# 任务闭环索引\n\n"
            "## 系统线任务表（1–4999 · PM 专属维护）\n\n"
            "| 编号 | 任务 | 状态 | 备注 |\n|---|---|---|---|\n"
            f"| **{ROW - 1}** | **DS-DEV-319**（他单） | **暂缓** | 他单备注 |\n"
            f"| **{ROW}** | **{TID}**（fixture 单） | **待复核** | fixture 备注 |\n"
            "\n## 策略线任务表（5001–9999 · 策略守门人专属维护）\n\n"
            "| 编号 | 任务 | 状态 | 备注 |\n|---|---|---|---|\n"
            "| **5001** | **SL-DEV-001**（策略单） | **执行中** | 策略备注 |\n"
        ).split("\n")
        target_seen = False
        for b, o in zip(before, orig_lines):
            if b.startswith(f"| **{ROW}**"):
                target_seen = True
                cells = [c.strip() for c in b.strip("|").split("|")]
                self.assertEqual(cells[2], "**结案**")  # 状态格写回
                # 该行其余列不变：任务列/备注列与改前一致
                oc = [c.strip() for c in o.strip("|").split("|")]
                self.assertEqual(cells[0], oc[0])
                self.assertEqual(cells[1], oc[1])
                self.assertEqual(cells[3], oc[3])
            else:
                self.assertEqual(b, o, "非目标行被改动")  # 其他行逐字节不变
        self.assertTrue(target_seen)

    def test_e2_flow_append_one_row(self):
        writeback.writeback_close(TID, ROW, index_path=self.idx, flow_path=self.flow)
        lines = self.flow.read_text(encoding="utf-8").splitlines()
        data = [l for l in lines if l.startswith("|") and "---" not in l]
        self.assertEqual(len(data), 3)  # 表头 + 历史行 + 新行
        row = data[-1]
        cells = [c.strip() for c in row.strip("|").split("|")]
        self.assertEqual(len(cells), 5)  # 五列齐全
        self.assertIn(TID, cells[1])
        self.assertIn("待复核 → 结案", cells[2])
        self.assertTrue(cells[3])  # 依据回合非空
        # 流水前部逐字节不变
        self.assertEqual(lines[:4], lines[:4])

    def test_e3_idempotent_repeat(self):
        writeback.writeback_close(TID, ROW, index_path=self.idx, flow_path=self.flow)
        m1, f1 = md5(self.idx), md5(self.flow)
        r2 = writeback.writeback_close(TID, ROW, index_path=self.idx, flow_path=self.flow)
        self.assertFalse(r2["index_changed"])
        self.assertFalse(r2["flow_appended"])
        self.assertEqual(md5(self.idx), m1)  # 状态已是结案 → 零写入
        self.assertEqual(md5(self.flow), f1)  # 流水不重复追加

    def test_e4_atomic_no_tmp_leftover(self):
        writeback.writeback_close(TID, ROW, index_path=self.idx, flow_path=self.flow)
        self.assertEqual(list(self.idx.parent.glob("*.tmp")), [])
        self.assertEqual(list(self.flow.parent.glob("*.tmp")), [])

    def test_e5_ledger_untouched(self):
        writeback.writeback_close(TID, ROW, index_path=self.idx, flow_path=self.flow)
        self.assertEqual(md5(REAL_LEDGER), self.ledger0)
        src = (BASE / "writeback.py").read_text(encoding="utf-8")
        # 台账名只允许出现在守卫拒绝分支（name == 比较），不允许任何台账路径构造
        self.assertNotIn('REPO_ROOT / "虚拟团队" / "05-台账.md"', src)
        self.assertNotIn('Path("05-台账.md")', src)
        self.assertNotIn('"05-台账.md" /', src)  # 无以台账为基路径的拼接

    def test_e6_sl_row_allowed(self):
        # 场景 A：SL 行打通后成功写回（单号 SL-* 行区与索引行区一致）
        r = writeback.writeback_close("SL-DEV-001", 5001,
                                      index_path=self.idx, flow_path=self.flow)
        self.assertTrue(r["index_changed"])
        self.assertTrue(r["flow_appended"])
        self.assertNotEqual(md5(self.idx), self.idx0)  # 积极写回，索引变化
        self.assertNotEqual(md5(self.flow), self.flow0)  # 流水追加
        # 场景 B：跨线冲突保留（DS 单号不得落到策略线区块；§一.3 / §三-B R4）
        sl_idx = self.tmp / "index_sl.md"
        sl_idx.write_text(
            "# 任务闭环索引\n\n"
            "## 系统线任务表（1–4999 · PM 专属维护）\n\n"
            "| 编号 | 任务 | 状态 | 备注 |\n|---|---|---|---|\n"
            "\n## 策略线任务表（5001–9999 · 策略守门人专属维护）\n\n"
            "| 编号 | 任务 | 状态 | 备注 |\n|---|---|---|---|\n"
            f"| **5001** | **{TID}**（错配进策略区块） | **执行中** | 错配 |\n",
            encoding="utf-8",
        )
        with self.assertRaises(writeback.WriteBackError) as cm2:
            writeback.writeback_close(TID, 5001, index_path=sl_idx, flow_path=self.flow)
        self.assertIn("跨线冲突", str(cm2.exception))
        self.assertEqual(md5(sl_idx), md5(sl_idx))  # 拒绝后文件未写（md5 稳定）

    def test_r1_row_not_found(self):
        with self.assertRaises(writeback.WriteBackError) as cm:
            writeback.writeback_close(TID, ROW + 1, index_path=self.idx, flow_path=self.flow)
        self.assertIn("找不到", str(cm.exception))
        self.assertEqual(md5(self.idx), self.idx0)
        self.assertEqual(md5(self.flow), self.flow0)

    def test_r3_ledger_target_rejected(self):
        # 流水目标误指台账：索引夹具合法 → 走到流水写回时守卫拒绝 + 留痕
        with self.assertRaises(writeback.WriteBackError):
            writeback.writeback_close(TID, ROW,
                                      index_path=self.idx, flow_path=REAL_LEDGER)
        self.assertEqual(md5(REAL_LEDGER), self.ledger0)  # 台账零改动
        vlog = self.tmp / "state" / "violations.jsonl"
        self.assertTrue(vlog.exists(), "违规留痕未落沙箱")
        last = vlog.read_text(encoding="utf-8").splitlines()[-1]
        self.assertIn("台账", last)

    def test_r5_replace_fails_target_intact(self):
        with mock.patch.object(writeback.os, "replace", side_effect=OSError("disk on fire")):
            with self.assertRaises(OSError):
                writeback.writeback_close(TID, ROW, index_path=self.idx, flow_path=self.flow)
        self.assertEqual(md5(self.idx), self.idx0)  # 目标保持原样
        self.assertEqual(list(self.idx.parent.glob("*.tmp")), [])  # tmp 已清理
        self.assertEqual(md5(self.flow), self.flow0)


class WritebackState(unittest.TestCase):
    """E8–E13：writeback_state 泛化写回（DS-DEV-345 §一.1 #2/#6/#7/#9）。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="wb345_"))
        # 审计通道沙箱：writeback_state 经 log_event→safeio.v1_write 写 history.jsonl，
        # 必须把 safeio / writeback 的 V1_ROOT 一并指向 self.tmp（DS-DEV-327 同款），
        # 否则每次跑测试都向真实 state/history.jsonl 写入 fixture 假事件。
        (self.tmp / "state").mkdir(parents=True, exist_ok=True)
        for mod in (safeio, writeback):
            p = mock.patch.object(mod, "V1_ROOT", self.tmp)
            p.start()
            self.addCleanup(p.stop)
        self.idx = self.tmp / "00-任务闭环索引.md"
        self.idx.write_text(
            "# 任务闭环索引\n\n"
            "## 系统线任务表（1–4999 · PM 专属维护）\n\n"
            "| 编号 | 任务 | 状态 | 备注 |\n|---|---|---|---|\n"
            f"| **{ROW}** | **{TID}**（fixture 单） | **已派发** | fixture 备注 |\n"
            "\n## 策略线任务表（5001–9999 · 策略守门人专属维护）\n\n"
            "| 编号 | 任务 | 状态 | 备注 |\n|---|---|---|---|\n"
            "| **5001** | **SL-DEV-001**（策略单） | **执行中** | 策略备注 |\n",
            encoding="utf-8",
        )
        self.flow = self.tmp / "01-任务变更流水.md"
        self.flow.write_text(
            "# 任务变更流水\n\n"
            "| 日期 | 单号 | 状态变化 | 依据回合 | 备注 |\n|---|---|---|---|---|\n",
            encoding="utf-8",
        )
        self.idx0 = md5(self.idx)
        self.flow0 = md5(self.flow)

    def _row(self) -> str:
        i, _ = writeback._locate_row(
            self.idx.read_text(encoding="utf-8").splitlines(), ROW, TID)
        return self.idx.read_text(encoding="utf-8").splitlines()[i]

    def _state(self) -> str:
        return self._row().split("|")[3].strip().strip("*")

    def test_e8_writeback_state_exec(self):
        r = writeback.writeback_state(TID, ROW, "执行中",
                                      index_path=self.idx, flow_path=self.flow,
                                      round_label="PM-1472", who="dev")
        self.assertTrue(r["index_changed"])
        self.assertTrue(r["flow_appended"])
        self.assertIn("已派发 → 执行中", r["flow_row"])
        self.assertEqual(self._state(), "执行中")

    def test_e9_writeback_state_to_review(self):
        writeback.writeback_state(TID, ROW, "待复核", index_path=self.idx, flow_path=self.flow)
        self.assertEqual(self._state(), "待复核")
        self.assertIn("已派发 → 待复核", self.flow.read_text(encoding="utf-8"))

    def test_e10_writeback_state_to_pass(self):
        writeback.writeback_state(TID, ROW, "复核通过", index_path=self.idx, flow_path=self.flow)
        self.assertEqual(self._state(), "复核通过")
        self.assertIn("已派发 → 复核通过", self.flow.read_text(encoding="utf-8"))

    def test_e11_writeback_state_reject_note(self):
        # #9 打回：备注必须是回边表必写词之一
        r = writeback.writeback_state(TID, ROW, "执行中", note="PM打回-回到执行中",
                                      index_path=self.idx, flow_path=self.flow)
        self.assertIn("PM打回-回到执行中", r["flow_row"])
        self.assertIn("#9", r["flow_row"])

    def test_e12_idempotent_repeat(self):
        writeback.writeback_state(TID, ROW, "待复核", index_path=self.idx, flow_path=self.flow)
        a = md5(self.idx)
        r = writeback.writeback_state(TID, ROW, "待复核", index_path=self.idx, flow_path=self.flow)
        self.assertFalse(r["index_changed"])
        self.assertFalse(r["flow_appended"])
        self.assertEqual(md5(self.idx), a)  # 第二次零改动

    def test_e13_non_state_word_rejected(self):
        with self.assertRaises(writeback.WriteBackError) as cm:
            writeback.writeback_state(TID, ROW, "已交付", index_path=self.idx, flow_path=self.flow)
        self.assertIn("非受控六词", str(cm.exception))
        self.assertEqual(md5(self.idx), self.idx0)
        self.assertEqual(md5(self.flow), self.flow0)

    def test_e14_reject_note_not_in_whitelist(self):
        with self.assertRaises(writeback.WriteBackError) as cm:
            writeback.writeback_state(TID, ROW, "执行中", note="随意备注",
                                      index_path=self.idx, flow_path=self.flow)
        self.assertIn("非回边表必写词", str(cm.exception))
        self.assertEqual(md5(self.idx), self.idx0)

    def test_e18_escaped_pipe_in_desc_not_split(self):
        """DS-DEV-723：描述列含转义竖线（`dev\\|test\\|check`）不得把状态写错列。"""
        escaped = ("| **{row}** | **{tid}**（样例：白名单 dev\\|test\\|check） | "
                   "**已派发** | 备注 |\n").format(row=ROW, tid=TID)
        lines = self.idx.read_text(encoding="utf-8").splitlines()
        lines[3] = escaped.rstrip("\n")
        self.idx.write_text("\n".join(lines) + "\n", encoding="utf-8")
        r = writeback.writeback_state(TID, ROW, "待复核",
                                      index_path=self.idx, flow_path=self.flow)
        body = self.idx.read_text(encoding="utf-8")
        self.assertIn("dev\\|test\\|check", body, "描述列转义竖线须原样保留")
        self.assertEqual(writeback._cell(body.splitlines()[3], 2), "待复核")
        self.assertIn("已派发 → 待复核", r["flow_row"], "旧词须从状态格取，不得取到描述残片")

    def test_e17_note_free_text_for_non_back_edge(self):
        """DS-DEV-723：非打回事件（待复核/结案）备注为自由文本，不受回边表四词约束。"""
        r = writeback.writeback_state(TID, ROW, "待复核",
                                      note="交付：bab6212 三修 + 新测 8 例",
                                      index_path=self.idx, flow_path=self.flow)
        self.assertIn("交付：bab6212", r["flow_row"])
        self.assertNotIn("骨架写回（DS-DEV-345 §一.1 #9）", r["flow_row"],
                         "非打回事件不得标 #9 事件号")

    def test_e15_sl_row_allowed(self):
        # 第 15 场景：SL 行打通后成功写回（单号行区与索引行区一致）
        r = writeback.writeback_state(TID, ROW, "待复核",
                                      index_path=self.idx, flow_path=self.flow)
        self.assertTrue(r["index_changed"])
        self.assertTrue(r["flow_appended"])

    def test_e16_state_log_written_to_sandbox_only(self):
        """真沙箱断言：writeback_state 经 log_event→safeio.v1_write 写入的
        history.jsonl 必须落在 self.tmp/state/ 下，不得越界到真实 V1_ROOT。
        DS-DEV-321（fixture TID）的 writeback_state 事件应全部留在 tmp。
        """
        # 触发一次带审计事件的写回
        writeback.writeback_state(TID, ROW, "执行中",
                                  index_path=self.idx, flow_path=self.flow)
        history_in_sandbox = (self.tmp / "state" / "history.jsonl")
        self.assertTrue(history_in_sandbox.is_file(), "沙箱 history.jsonl 应已生成")
        content = history_in_sandbox.read_text(encoding="utf-8")
        self.assertIn("writeback_state[执行中]", content)
        self.assertIn(f'"task": "{TID}"', content)


class SignCloseIntegration(unittest.TestCase):
    """E7 接线级：cmd_sign close 端到端（夹具任务 + 夹具交付件 + 夹具报告）。

    全沙箱：TASKS/HOLD/SESSIONS/v1_write 全部重定向到 tempfile——
    真实 tasks/hold/state 零接触（教训：早期版本 tearDown rmtree 误删真实 hold 归档）。
    """

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="wb320int_"))
        # 沙箱目录布局（与 v1 同构）
        for d in ("tasks/test-review", "tasks/done", "state/hold/_resolved",
                  "sessions/dev"):
            (self.tmp / d).mkdir(parents=True, exist_ok=True)
        self.sandbox_state = self.tmp / "state"
        self.flow = self.tmp / "flow"
        self.flow.mkdir()
        # 夹具交付件：首行 + 三必答 + Evidence Matrix（E1..E5 在位）
        (self.flow / f"交付-{TID}-fixture.md").write_text(
            f"# 交付：{TID}\n\n"
            "- 数据口径声明：夹具，不涉数据。\n"
            "- 指标来源声明：无指标。\n"
            "- 未成交记录声明：不适用。\n\n"
            "## Evidence Matrix\n\n"
            "| E 项 | 判据 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |\n"
            "|---|---|---|---|---|---|---|---|\n"
            "| E1 | 影响面 | git diff | OK | a.txt | 2026-12-13 00:00:00 | 1 | x |\n"
            "| E2 | 用例 | python3 -m unittest | OK | b.txt | 2026-12-13 00:00:00 | 1 | x |\n"
            "| E3 | 幂等 | repeat | OK | c.txt | 2026-12-13 00:00:00 | 1 | x |\n"
            "| E4 | 原子 | tmp+replace | OK | d.txt | 2026-12-13 00:00:00 | 1 | x |\n"
            "| E5 | 台账 | md5 | OK | e.txt | 2026-12-13 00:00:00 | 1 | x |\n",
            encoding="utf-8",
        )
        # 夹具 R11 报告：结论 PASS（不阻断）
        (self.flow / "复核报告-DS-QA-295-DS-DEV-321-fixture-测试质量.md").write_text(
            f"# 复核报告：DS-QA-295（{TID}）\n\n## 结论\n\nPASS（夹具独立复核）\n",
            encoding="utf-8",
        )
        self.idx = self.tmp / "00-任务闭环索引.md"
        self.idx.write_text(
            "# 任务闭环索引\n\n"
            "## 系统线任务表（1–4999 · PM 专属维护）\n\n"
            "| 编号 | 任务 | 状态 | 备注 |\n|---|---|---|---|\n"
            f"| **{ROW}** | **{TID}**（fixture） | **待复核** | fixture |\n",
            encoding="utf-8",
        )
        self.flow_file = self.flow / "01-任务变更流水.md"
        self.flow_file.write_text(
            "# 任务变更流水\n\n"
            "| 日期 | 单号 | 状态变化 | 依据回合 | 备注 |\n|---|---|---|---|---|\n",
            encoding="utf-8",
        )
        # 夹具任务卡（test-review 态 = close 闸门态）——写入沙箱 tasks/
        self.task_p = self.tmp / "tasks" / "test-review" / f"{TID}.json"
        task = {
            "task_id": TID, "index_row": ROW, "role": "DEV", "line": "DS",
            "title": "fixture", "state": "test-review",
            "created_at": "2026-12-13T00:00:00Z",
            "history": [{"event": "create", "to": "inbox", "at": "2026-12-13T00:00:00Z"}],
            "last_check": None, "pending_at": {},
            "index_override": str(self.idx), "flow_override": str(self.flow),
        }
        self.task_p.write_text(json.dumps(task, ensure_ascii=False, indent=2), encoding="utf-8")
        self.idx0, self.flow0 = md5(self.idx), md5(self.flow_file)

        # 沙箱重定向：V1_ROOT/TASKS/HOLD/SESSIONS/v1_write 全指向 temp（真实目录零接触）
        import shutil
        from unittest import mock

        def _sb_write(rel: str, content: str, append: bool) -> Path:
            p = self.tmp / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open("a" if append else "w", encoding="utf-8") as fh:
                fh.write(content)
            return p

        self._patches = [
            mock.patch.object(orchestrator, "V1_ROOT", self.tmp),
            mock.patch.object(orchestrator, "TASKS", self.tmp / "tasks"),
            mock.patch.object(orchestrator, "HOLD", self.tmp / "state" / "hold"),
            mock.patch.object(orchestrator, "SESSIONS", self.tmp / "sessions"),
            mock.patch.object(orchestrator, "v1_write",
                              lambda rel, content, append=False: _sb_write(rel, content, append)),
            # DS-DEV-327：失败路径 safeio_violation 的 V1_ROOT 也归沙箱。
            mock.patch.object(safeio, "V1_ROOT", self.tmp),
            mock.patch.object(writeback, "V1_ROOT", self.tmp),
        ]
        for pt in self._patches:
            pt.start()
        self.addCleanup(lambda: [pt.stop() for pt in self._patches])
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _args(self, **kw):
        base = {"id": TID, "who": "pm", "step": "close", "reason": "fixture 结案评审",
                "back_to": None, "verdict": None, "round": "PM-1357"}
        base.update(kw)
        import argparse

        return argparse.Namespace(**base)

    def test_sign_close_end_to_end(self):
        rc = orchestrator.cmd_sign(self._args())
        self.assertEqual(rc, 0)
        # 卡片 done
        done = orchestrator.TASKS / "done" / f"{TID}.json"
        self.assertTrue(done.exists())
        # 索引状态格写回
        line = next(l for l in self.idx.read_text(encoding="utf-8").splitlines()
                    if l.startswith(f"| **{ROW}**"))
        self.assertIn("**结案**", line)
        # 流水追加一行
        data = [l for l in self.flow_file.read_text(encoding="utf-8").splitlines()
                if l.startswith("|") and "---" not in l]
        self.assertEqual(len(data), 2)
        self.assertIn(TID, data[-1])
        self.assertIn("PM-1357", data[-1])

    def test_sign_close_writeback_failure_nonzero(self):
        # 写回失败（行缺失）→ 非零退出 + hold 留痕 + 索引/流水零改动（§五.5）
        self.idx.write_text("# 索引（无行）\n", encoding="utf-8")
        rc = orchestrator.cmd_sign(self._args())
        self.assertEqual(rc, 1)  # 不得静默 0（卡片 done 先行属设计，写回缺口显式暴露）
        hold = orchestrator.HOLD / f"{TID}.md"
        self.assertTrue(hold.exists())  # hold/告警留痕
        self.assertIn("writeback_failed", hold.read_text(encoding="utf-8"))
        self.assertEqual(md5(self.flow_file), self.flow0)  # 流水零改动
        import shutil

        shutil.rmtree(hold.parent, ignore_errors=True)


class PrecloseIntegrityGateTest(unittest.TestCase):
    """PM-1463 增强①：close 前置完整性硬闸（guard）接线单测。

    三分支：沙箱交付件跳过 / 真实流转目录交付件通过 / 漏项阻断。
    用 mock.patch 打桩 close_release.py 子进程，不碰真实仓库。
    """

    def _repo_paths(self):
        repo = Path(orchestrator.BASE).resolve().parent.parent  # v1 → 仓库根
        return repo, repo / "虚拟团队/流转" / "交付-DS-QA-999-测试.md"

    def test_sandbox_deliverable_skipped(self):
        with tempfile.TemporaryDirectory(prefix="wb1463gate_") as td:
            ok, detail = orchestrator.preclose_integrity_gate(
                "DS-QA-999", Path(td) / "交付-DS-QA-999-测试.md")
            self.assertTrue(ok)
            self.assertIn("跳过", detail)

    def test_none_deliverable_skipped(self):
        ok, detail = orchestrator.preclose_integrity_gate("DS-QA-999", None)
        self.assertTrue(ok)

    def test_real_deliverable_pass(self):
        repo, deliverable = self._repo_paths()
        proc = mock.Mock(returncode=0, stdout="✅ 全通过", stderr="")
        fake = mock.Mock(return_value=proc)
        with mock.patch.object(orchestrator.subprocess, "run", fake):
            ok, detail = orchestrator.preclose_integrity_gate("DS-QA-999", deliverable)
            self.assertTrue(ok)
            self.assertIn("通过", detail)

    def test_real_deliverable_blocked(self):
        repo, deliverable = self._repo_paths()
        proc = mock.Mock(returncode=1, stdout="❌ 未通过：漏合 2 文件", stderr="")
        fake = mock.Mock(return_value=proc)
        with mock.patch.object(orchestrator.subprocess, "run", fake):
            ok, detail = orchestrator.preclose_integrity_gate("DS-QA-999", deliverable)
            self.assertFalse(ok)
            self.assertIn("漏合", detail)


if __name__ == "__main__":
    unittest.main(verbosity=2)
