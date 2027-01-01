# -*- coding: utf-8 -*-
"""证据生成器 + 源码引用内容机检回归（DS-DE-300.2 A7 事故防复发）。

阳性：300.2 A7 行 2/3 原样（行号/返回类型/行为/数据源多处与源码不符，
当时 evidence_precheck 只验指纹层 rc=0 放行、R11 DS-QA-386 才 FAIL）
必须被引用机检硬拦抓出。
阴性：300.4 更正版行 2/3 零硬拦；QA-386 报告反驳语境引述不硬拦。
另含 evidence_gen 实跑（echo/true/false/timeout、指纹、矩阵过机检）、
引用机检各硬拦类与 warn 档、delivery_selfcheck 一条命令。
"""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

from _repo import REPO_ROOT

ROOT = REPO_ROOT


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pre = _load("evidence_precheck")
gen = _load("evidence_gen")

# --- DS-DE-300.2 A7 行 2/3 原样（阳性 fixture，勿改字） ---
A7_3002_ROW2 = '| 2 | `scripts/run_daily_chain.py` | L64-70 `load_trade_calendar`→`set(查询结果)`；L602 `if today not in ts: sleep`；L13 读 `data/de030/trade_calendar_hist.json` | 不在集合→sleep 轮询，不进入交易分支 | 正确（日期集合判定，与「存在=交易日」一致） |'
A7_3002_ROW3 = '| 3 | `scripts/freshness_update.py` | L46-59 周一兜底用 `d-3`（跳周末）；L116 `if not _in_session(now): return`；L151 前置 30 分钟检查；无交易日集合判定 | 不参与休市日判定；窗口外直接 return | 正确（不受覆盖内缺失影响） |'
# --- DS-DE-300.4 A7 行 2/3 更正版原样（阴性 fixture） ---
A7_3004_ROW2 = '| 2 | `scripts/run_daily_chain.py` | L64-73 `load_trade_calendar`（L65 `resolve(cfg["runtime"]["trade_calendar_db"])` 主库只读，L70 `SELECT trade_date FROM trade_calendar ORDER BY trade_date`，L73 返回 `list[str]`：`return [r[0] for r in rows]`，无 `set(`）；L600 `cal = load_trade_calendar(cfg)`；L602 注释「交易日判定：日期是否存在于 trade_calendar（非交易日静默退出）」；L603 `if today not in cal:` → L604 打印「不在 trade_calendar（非交易日），静默退出：不写体检单、不发告警」→ L605 `return 0`；全文件无 `trade_calendar_hist`/`de030` 引用（L12-13 为 docstring） | 不在交易日集合 → 打印「不在 trade_calendar（非交易日），静默退出」并 `return 0`（无 sleep 轮询、不写体检单、不发告警） | 正确（日期集合判定，与「存在=交易日」一致） |'
A7_3004_ROW3 = '| 3 | `scripts/freshness_update.py` | L33-39 从 `run_daily_chain` 导入 `expected_trading_day`/`load_trade_calendar`/`read_table_freshness` 等；L46-59 为 `BACKUP_DIR`/`JUSTIFIED_EXCEPTIONS_FILE`/`PHASE1_TABLES`/`SUPPORTED_UPDATE_TABLES`/`TABLE_THRESHOLDS` 等常量（无周一兜底/d-3）；全文件无 `_in_session`（在 `monitor_tasks.py:180`）/`weekday`/`monday`/`d-3`；L112-120 为 `min_value` 函数（L116 为函数体内 `try:`）；无 30 分钟前置检查（`30` 仅 L74 sqlite `timeout=30`、L658/750 `retry_backoff_seconds=300`）；L150-153 `read_table_freshness(cfg, table, expected, cal, table_th, ...)`；L182 `cal = load_trade_calendar(cfg)`、L186 `expected = expected_trading_day(local_now()[:10], cal) or local_now()[:10]`、L189 `checks = detect_phase1(cfg, expected, cal, th, prod_db, sim_db)` | 休市日不单独判定、不提前 return；`expected` 经 `expected_trading_day` 取最近 ≤ today 的交易日，`lag_trading_days`（`run_daily_chain.py:97-101`）按 `cal` 交易日集合计滞后 → 休市日不计入滞后 | 正确（有交易日集合判定，不误判） |'
# --- DS-QA-386 复核报告行 2/3 反驳语境原样（引述错误说法判 FAIL） ---
QA386_ROW2 = '| **行 2 `run_daily_chain.py`** | 「L64-70 `load_trade_calendar`→`set(查询结果)`；L602 `if today not in ts: sleep`；L13 读 `data/de030/trade_calendar_hist.json`」；休市日「sleep 轮询」 | 实际：`load_trade_calendar` 定义在 **L64-73**，返回 **`list[str]`**（`return [r[0] for r in rows]`，无 `set(`）；`if today not in cal:` 在 **L603**，命中则打印并 **`return 0` 静默退出**（非 L602、非 sleep 轮询）；`scripts/run_daily_chain.py` **全文件无** `trade_calendar_hist`/`de030` 引用（数据源为 `cfg["runtime"]["trade_calendar_db"]`）；**L13 是 docstring**（「非交易日 → 静默退出」），不读 JSON | **FAIL** |'
QA386_ROW3 = '| **行 3 `freshness_update.py`** | 「L46-59 周一兜底用 `d-3`（跳周末）；L116 `if not _in_session(now): return`；L151 前置 30 分钟检查；无交易日集合判定」；「不参与休市日判定；窗口外直接 return」 | 实际：**L46-59 是 `JUSTIFIED_EXCEPTIONS_FILE`/`PHASE1_TABLES`/`TABLE_THRESHOLDS` 等常量**，无周一兜底/d-3；全文件**无** `_in_session`/`weekday`/`monday`/`d-3`（`_in_session` 在 `monitor_tasks.py:180`）；**L116 是 `min_value` 函数体**；全文件**无** 30 分钟前置检查（`30` 仅为 sqlite timeout=30/retry_backoff=300）；**确有交易日集合判定**：**L182** `cal = load_trade_calendar(cfg)`，**L186** `expected_trading_day(local_now()[:10], cal)`，并把 `cal` 传入 `read_table_freshness`（L150-153, L189） | **FAIL** |'


def _cite(text):
    return pre.check_source_citations([("fixture.md", text)], ROOT)


def test_a7_3002_row2_caught():
    hard, _warns = _cite(A7_3002_ROW2)
    joined = "\n".join(hard)
    assert hard, "300.2 A7 行2 应被硬拦"
    assert "set(查询结果)" in joined          # 返回类型 set 声称与源码不符
    assert "if today not in ts: sleep" in joined  # 行为声称不符（实际 return 0）
    assert "trade_calendar_hist.json" in joined   # 数据源声称不符


def test_a7_3002_row3_caught():
    hard, _warns = _cite(A7_3002_ROW3)
    joined = "\n".join(hard)
    assert hard, "300.2 A7 行3 应被硬拦"
    assert "_in_session" in joined            # 标识符缺席
    assert "d-3" in joined                    # 周一兜底片段不存在
    assert "无交易日集合判定" in joined        # 否定声称与源码相反


def test_a7_3004_corrected_rows_pass():
    hard, _warns = _cite(A7_3004_ROW2 + "\n" + A7_3004_ROW3)
    assert hard == [], f"更正版行2/3 不应硬拦：{hard}"


def test_qa386_rebuttal_not_blocked():
    hard, _warns = _cite(QA386_ROW2 + "\n" + QA386_ROW3)
    assert hard == [], f"反驳语境引述不应硬拦：{hard}"


@pytest.mark.parametrize("line,needle", [
    ("| `scripts/no_such_file_xyz.py` | L1 `foo` |", "不存在"),
    ("| `scripts/run_daily_chain.py` | L99999 `load_trade_calendar` |", "越界"),
    ("| `scripts/run_daily_chain.py` | L64 `no_such_ident_xyz` |", "缺席"),
    ("| `scripts/run_daily_chain.py` | L64 `load_trade_calendar = set(rows)` |", "非源码子串"),
    ("| `scripts/run_daily_chain.py` | 读 `data/no_such_data_xyz.json` |", "数据文件"),
    ("| `scripts/run_daily_chain.py` | 全文件无 `load_trade_calendar` |", "否定声称"),
    ("| `scripts/run_daily_chain.py` | `load_trade_calendar`（0 引用） |", "否定声称"),
])
def test_citation_hard_classes(line, needle):
    hard, _warns = _cite(line)
    assert any(needle in h for h in hard), f"{line} 应硬拦含「{needle}」，实得 {hard}"


def test_citation_correct_claim_passes():
    line = ("| `scripts/run_daily_chain.py` | L64-73 `load_trade_calendar` "
            "返回 `list[str]`；L603 `if today not in cal:` → `return 0`；"
            "全文件无 `trade_calendar_hist` |")
    hard, _warns = _cite(line)
    assert hard == [], hard


def test_evidence_gen_echo_true_false_timeout(tmp_path):
    items = [
        {"tag": "A1", "command": "echo hello-evidence"},
        {"tag": "A2", "command": "true"},
        {"tag": "A3", "command": "echo out; echo err >&2; false"},
        {"tag": "A4", "command": "echo x | wc -l"},
        {"tag": "A5", "command": "sleep 2", "timeout": 0.3},
    ]
    matrix, rows = gen.generate(items, tmp_path, Path("evidence"), 10)
    assert [r["rc"] for r in rows] == [0, 0, 1, 0, 124]
    for r in rows:  # 指纹与实物一致
        data = r["artifact"].read_bytes()
        assert r["size"] == len(data)
        assert r["md5"] == hashlib.md5(data).hexdigest()
        assert f"rc={r['rc']}" in data.decode()
    assert "│" in matrix  # 管道符转义，矩阵保持七列
    # 生成矩阵能过 evidence_precheck（E1-E5、指纹、rc）
    delivery = tmp_path / "交付-test.md"
    delivery.write_text("# 交付\n\n" + matrix, encoding="utf-8")
    hard, _hints = pre.check_evidence(delivery, tmp_path)
    assert hard == [], hard


def test_evidence_gen_yaml_and_splice(tmp_path):
    pytest.importorskip("yaml")
    cmds = tmp_path / "cmds.yaml"
    cmds.write_text("- tag: A1\n  command: echo yaml-ok\n", encoding="utf-8")
    items = gen.load_commands(cmds)
    assert items[0]["command"] == "echo yaml-ok"
    matrix, _rows = gen.generate(items, tmp_path, Path("evidence"), 10)
    old = "# 交付\n\n## Evidence Matrix\n\n旧矩阵\n\n## 结论\n\n通过\n"
    spliced = gen.splice_matrix(old, matrix)
    assert "旧矩阵" not in spliced and "## 结论" in spliced and "E1" in spliced


def test_check_evidence_citation_warn_vs_block(tmp_path):
    # 交付矩阵合规，但产物文本件含错误源码引用：block 硬拦、warn 只提示
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "demo.py").write_text("def real_func():\n    return 1\n",
                                                  encoding="utf-8")
    items = [{"tag": f"A{i}", "command": "echo ok"} for i in range(1, 6)]
    items[0]["artifact"] = "evidence/A1.md"
    matrix, rows = gen.generate(items, tmp_path, Path("evidence"), 10)
    art = rows[0]["artifact"]
    art.write_text(art.read_text(encoding="utf-8")
                   + "\n| `scripts/demo.py` | L1 `ghost_func_xyz` |\n", encoding="utf-8")
    # 产物改后指纹变化：重生成矩阵行指纹（模拟执行角色改产物后重跑生成器）
    rows[0]["size"] = art.stat().st_size
    rows[0]["md5"] = hashlib.md5(art.read_bytes()).hexdigest()
    rows[0]["mtime"] = int(art.stat().st_mtime)
    lines = ["## Evidence Matrix", "", gen.MATRIX_HEADER, gen.MATRIX_SEP]
    for r in rows:
        lines.append(f"| {r['e_tag']} | {r['command']} | {gen._cell(r['summary'])} "
                     f"| {r['artifact_disp']} | {r['mtime']} | {r['size']} | {r['md5']} |")
    delivery = tmp_path / "交付-test.md"
    delivery.write_text("# 交付\n\n" + "\n".join(lines) + "\n", encoding="utf-8")

    hard, _hints = pre.check_evidence(delivery, tmp_path, citation_mode="block")
    assert any("ghost_func_xyz" in h for h in hard), hard
    hard_w, hints_w = pre.check_evidence(delivery, tmp_path, citation_mode="warn")
    assert hard_w == [], hard_w
    assert any("ghost_func_xyz" in h for h in hints_w), hints_w


def test_delivery_selfcheck_cli(tmp_path, monkeypatch):
    selfcheck = _load("delivery_selfcheck")
    cmds = tmp_path / "cmds.json"
    cmds.write_text(json.dumps(
        [{"tag": f"A{i}", "command": "echo ok"} for i in range(1, 6)]), encoding="utf-8")
    rc = selfcheck.main(["--commands", str(cmds), "--repo-root", str(tmp_path),
                         "--artifact-dir", "evidence"])
    assert rc == 0
    # 命令失败 → 自检退 1
    cmds.write_text(json.dumps(
        [{"tag": f"A{i}", "command": "false"} for i in range(1, 6)]), encoding="utf-8")
    rc = selfcheck.main(["--commands", str(cmds), "--repo-root", str(tmp_path),
                         "--artifact-dir", "evidence"])
    assert rc == 1
