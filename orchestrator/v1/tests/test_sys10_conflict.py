#!/usr/bin/env python3
"""test_sys10_conflict.py —— SYS-10 派单冲突标注：解析/校验/判定单测。

覆盖：
  1. 六类冲突判定：写-写、写-读、读-读、同源外部源、工作区前缀重叠、空标注
  2. 格式校验：缺块 fail-closed、缺键、类型错、YAML 坏块
  3. 存量单豁免：无块 → exempt
  4. 真实场景回放：150（写代码+只读库）/151（只读）/152（写库）
  5. parallel_ok: false 显式串行
  6. CLI：check/pair/scan 的 rc 与输出
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "scripts"


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cc = _load("conflict_check_sys10", "conflict_check.py")


def _dispatch(path: Path, ann: dict | None, *, bare: bool = False) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if ann is None:
        path.write_text("# 派单：X\n\n## §一 背景\n无冲突块\n", encoding="utf-8")
        return path
    lines = ["# 派单：X · 测试", "", "```yaml" if not bare else "", "conflict:"]
    for k, v in ann.items():
        if isinstance(v, list):
            lines.append(f"  {k}: [{', '.join(repr(x) for x in v)}]")
        elif isinstance(v, bool):
            lines.append(f"  {k}: {'true' if v else 'false'}")
        else:
            lines.append(f'  {k}: "{v}"')
    if not bare:
        lines.append("```")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _ann(**kw) -> dict:
    base = {"writes_tables": [], "reads_tables": [], "external_source": "",
            "workspace_paths": [], "parallel_ok": True}
    base.update(kw)
    return base


# ------------------------------------------------------------ 1. 六类判定

def test_read_read_no_conflict(tmp_path):
    a = _dispatch(tmp_path / "a.md", _ann(reads_tables=["t1"]))
    b = _dispatch(tmp_path / "b.md", _ann(reads_tables=["t1"]))
    assert cc.pair_conflict(cc.load_dispatch(a), cc.load_dispatch(b)) == []


def test_write_write_conflict(tmp_path):
    a = _dispatch(tmp_path / "a.md", _ann(writes_tables=["hm_map"]))
    b = _dispatch(tmp_path / "b.md", _ann(writes_tables=["hm_map"]))
    reasons = cc.pair_conflict(cc.load_dispatch(a), cc.load_dispatch(b))
    assert reasons and any("hm_map" in r for r in reasons)


def test_write_read_conflict(tmp_path):
    a = _dispatch(tmp_path / "a.md", _ann(writes_tables=["hm_map"]))
    b = _dispatch(tmp_path / "b.md", _ann(reads_tables=["hm_map"]))
    assert cc.pair_conflict(cc.load_dispatch(a), cc.load_dispatch(b))


def test_read_write_conflict_symmetric(tmp_path):
    a = _dispatch(tmp_path / "a.md", _ann(reads_tables=["hm_map"]))
    b = _dispatch(tmp_path / "b.md", _ann(writes_tables=["hm_map"]))
    assert cc.pair_conflict(cc.load_dispatch(a), cc.load_dispatch(b))


def test_same_external_source_conflict(tmp_path):
    a = _dispatch(tmp_path / "a.md", _ann(external_source="tdx"))
    b = _dispatch(tmp_path / "b.md", _ann(external_source="tdx"))
    reasons = cc.pair_conflict(cc.load_dispatch(a), cc.load_dispatch(b))
    assert reasons and any("外部源" in r for r in reasons)


def test_different_external_source_ok(tmp_path):
    a = _dispatch(tmp_path / "a.md", _ann(external_source="tdx"))
    b = _dispatch(tmp_path / "b.md", _ann(external_source="akshare"))
    assert cc.pair_conflict(cc.load_dispatch(a), cc.load_dispatch(b)) == []


def test_workspace_prefix_overlap(tmp_path):
    a = _dispatch(tmp_path / "a.md", _ann(workspace_paths=["scripts/"]))
    b = _dispatch(tmp_path / "b.md", _ann(workspace_paths=["scripts/foo.py"]))
    reasons = cc.pair_conflict(cc.load_dispatch(a), cc.load_dispatch(b))
    assert reasons and any("工作区重叠" in r for r in reasons)


def test_workspace_sibling_no_overlap(tmp_path):
    a = _dispatch(tmp_path / "a.md", _ann(workspace_paths=["scripts/a"]))
    b = _dispatch(tmp_path / "b.md", _ann(workspace_paths=["scripts/ab"]))
    assert cc.pair_conflict(cc.load_dispatch(a), cc.load_dispatch(b)) == []


def test_empty_annotation_no_conflict(tmp_path):
    a = _dispatch(tmp_path / "a.md", _ann())
    b = _dispatch(tmp_path / "b.md", _ann())
    assert cc.pair_conflict(cc.load_dispatch(a), cc.load_dispatch(b)) == []


def test_parallel_ok_false_serial(tmp_path):
    a = _dispatch(tmp_path / "a.md", _ann(parallel_ok=False))
    b = _dispatch(tmp_path / "b.md", _ann())
    reasons = cc.pair_conflict(cc.load_dispatch(a), cc.load_dispatch(b))
    assert any("不可并行" in r for r in reasons)


def test_table_case_insensitive(tmp_path):
    a = _dispatch(tmp_path / "a.md", _ann(writes_tables=["HM_MAP"]))
    b = _dispatch(tmp_path / "b.md", _ann(writes_tables=["hm_map"]))
    assert cc.pair_conflict(cc.load_dispatch(a), cc.load_dispatch(b))


# ------------------------------------------------------------ 2. 格式校验

def test_missing_block_fail_closed(tmp_path):
    p = _dispatch(tmp_path / "a.md", None)
    assert cc.is_exempt(p.read_text(encoding="utf-8"))
    try:
        cc.load_dispatch(p)
    except cc.ConflictError as exc:
        assert "缺少机读 conflict 块" in str(exc)
    else:
        raise AssertionError("缺块必须 fail-closed")


def test_missing_key_invalid(tmp_path):
    p = _dispatch(tmp_path / "a.md", {"writes_tables": []})
    try:
        cc.load_dispatch(p)
    except cc.ConflictError as exc:
        msg = str(exc)
        assert "缺键" in msg and "reads_tables" in msg
    else:
        raise AssertionError("缺键必须判非法")


def test_wrong_type_invalid(tmp_path):
    assert cc.validate({"writes_tables": "hm_map", "reads_tables": [],
                        "workspace_paths": [], "parallel_ok": True}) \
        == ["`writes_tables` 必须是列表"]


def test_parallel_ok_type_invalid():
    assert "`parallel_ok` 必须是 true/false" in cc.validate(
        {"writes_tables": [], "reads_tables": [], "workspace_paths": [],
         "parallel_ok": "yes"})


def test_bad_yaml(tmp_path):
    p = tmp_path / "bad.md"
    p.write_text("# 派单\n```yaml\nconflict: [unclosed\n```\n", encoding="utf-8")
    try:
        cc.load_dispatch(p)
    except cc.ConflictError as exc:
        assert "YAML" in str(exc) or "映射" in str(exc)
    else:
        raise AssertionError("坏 YAML 必须报错")


def test_bare_block_supported(tmp_path):
    p = _dispatch(tmp_path / "a.md", _ann(writes_tables=["t"]), bare=True)
    ann = cc.load_dispatch(p)
    assert ann["writes_tables"] == ["t"]


# ------------------------------------------------------------ 3. CLI

def _run(*args):
    return subprocess.run([sys.executable, str(SCRIPTS / "conflict_check.py"), *args],
                          capture_output=True, text=True)


def test_cli_check_pass(tmp_path):
    p = _dispatch(tmp_path / "a.md", _ann(writes_tables=["hm_map"]))
    r = _run("check", str(p))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "PASS" in r.stdout


def test_cli_check_missing_block_rc2(tmp_path):
    p = _dispatch(tmp_path / "a.md", None)
    r = _run("check", str(p))
    assert r.returncode == 2
    assert "FAIL" in r.stdout


def test_cli_pair_conflict_rc1(tmp_path):
    a = _dispatch(tmp_path / "a.md", _ann(writes_tables=["hm_map"]))
    b = _dispatch(tmp_path / "b.md", _ann(writes_tables=["hm_map"]))
    r = _run("pair", str(a), str(b))
    assert r.returncode == 1
    assert "CONFLICT" in r.stdout


def test_cli_pair_ok_rc0(tmp_path):
    a = _dispatch(tmp_path / "a.md", _ann(reads_tables=["hm_map"]))
    b = _dispatch(tmp_path / "b.md", _ann(reads_tables=["hm_map"]))
    r = _run("pair", str(a), str(b))
    assert r.returncode == 0


def test_cli_scan_skips_legacy(tmp_path):
    _dispatch(tmp_path / "派单-新-开发.md", _ann(writes_tables=["t"]))
    _dispatch(tmp_path / "派单-旧-开发.md", None)
    r = _run("scan", str(tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "合法 1" in r.stdout


def test_cli_exempt(tmp_path):
    p = _dispatch(tmp_path / "a.md", None)
    assert _run("exempt", str(p)).returncode == 0


# ------------------------------------------------------------ 4. 真实场景回放

def test_replay_sl_150_151_152(tmp_path):
    """150 写代码+只读库 / 151 只读核查 / 152 写库：150+151 可并行，152 与二者均冲突。"""
    d150 = _dispatch(tmp_path / "150.md", _ann(writes_tables=[], reads_tables=["factor_daily"],
                                               workspace_paths=["scripts/"]))
    d151 = _dispatch(tmp_path / "151.md", _ann(reads_tables=["factor_daily"]))
    d152 = _dispatch(tmp_path / "152.md", _ann(writes_tables=["factor_daily"]))
    a150, a151, a152 = (cc.load_dispatch(x) for x in (d150, d151, d152))
    assert cc.pair_conflict(a150, a151) == []          # 150 与 151 可并行
    assert cc.pair_conflict(a150, a152)                # 152 写库与 150 读库冲突
    assert cc.pair_conflict(a151, a152)                # 152 与 151 冲突
