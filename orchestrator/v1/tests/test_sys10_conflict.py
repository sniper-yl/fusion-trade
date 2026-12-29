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
    # C5 收紧：无块且无 git 历史依据（tmp_path 非 git 仓库）→ 不豁免
    assert not cc.is_exempt(p)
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
    sb = _sandbox(tmp_path)
    fdir = sb / "虚拟团队" / "流转"
    _dispatch(fdir / "派单-旧-开发.md", None)
    _git_init(sb)   # 旧单已提交 = 有历史依据 → 豁免
    _dispatch(fdir / "派单-新-开发.md", _ann(writes_tables=["t"]))
    r = _run("scan", str(fdir))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "合法 1" in r.stdout and "存量豁免 1" in r.stdout


def test_cli_scan_flags_uncommitted_missing_block(tmp_path):
    sb = _sandbox(tmp_path)
    fdir = sb / "虚拟团队" / "流转"
    _git_init(sb)
    _dispatch(fdir / "派单-新-开发.md", None)   # 未提交 → 身份不明，不得豁免
    r = _run("scan", str(fdir))
    assert r.returncode == 2, r.stdout + r.stderr


def test_cli_exempt_legacy_committed(tmp_path):
    sb = _sandbox(tmp_path)
    p = _dispatch(sb / "虚拟团队" / "流转" / "派单-旧-开发.md", None)
    _git_init(sb)
    r = _run("exempt", str(p))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "EXEMPT" in r.stdout


def test_cli_exempt_uncommitted_missing_block_rc2(tmp_path):
    sb = _sandbox(tmp_path)
    _git_init(sb)
    p = _dispatch(sb / "虚拟团队" / "流转" / "派单-新-开发.md", None)
    r = _run("exempt", str(p))
    assert r.returncode == 2, r.stdout + r.stderr
    assert "身份不明" in r.stdout


# ------------------------------------------------------------ 5. R7 §二·2 / PM-1712：精确锁定 + C2/C5 回归
# 1) pre_dispatch_check.sh 以「派单-<单号>-*.md」精确锁定本单派单，不再 head -1 误取
#    文件名仅「引用」本单号的其它角色派单（如 QA 复核单）。
# 2) 新单缺 conflict 块 → 真实 pre_dispatch_check.sh rc=1（fail-closed）。
# 3) 合法新单 → rc=0；有 git 历史依据的存量单 → 豁免 rc=0。
# 4) 身份不明（未提交/非 git）→ 不得当作存量放过。

import shutil


def _sandbox(tmp_path: Path) -> Path:
    """搭最小沙箱：真实 pre_dispatch_check.sh + 真实 conflict_check.py + G-4 stub。"""
    sb = tmp_path / "sandbox"
    (sb / "scripts").mkdir(parents=True)
    (sb / "虚拟团队" / "流转").mkdir(parents=True)
    for name in ("pre_dispatch_check.sh", "conflict_check.py"):
        shutil.copy2(SCRIPTS / name, sb / "scripts" / name)
    (sb / "scripts" / "pre_dispatch_check.sh").chmod(0o755)
    # G-4 桩：仅隔离 SYS-10 段；生产 G-4 段文本不变（见 test_pre_dispatch_check_g4_and_manual_sections_intact）
    (sb / "scripts" / "fingerprint_check.py").write_text(
        "#!/usr/bin/env python3\nimport sys\nprint('[stub] G-4 verify-dispatch ok')\nsys.exit(0)\n",
        encoding="utf-8",
    )
    (sb / "虚拟团队" / "白名单.md").write_text("# 白名单\n", encoding="utf-8")
    (sb / "虚拟团队" / "05-台账.md").write_text(
        "# 台账\n- hm_map registry 历史回合\n", encoding="utf-8")
    (sb / "虚拟团队" / "流转" / "00-任务闭环索引.md").write_text("# 索引\n", encoding="utf-8")
    return sb


def _git_init(sb: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=sb, check=True)
    subprocess.run(["git", "add", "scripts", "虚拟团队"], cwd=sb, check=True)
    subprocess.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "base"],
        cwd=sb, check=True, capture_output=True,
    )


def _run_pre(sb: Path, tid: str):
    return subprocess.run(
        ["bash", str(sb / "scripts" / "pre_dispatch_check.sh"), tid],
        cwd=sb, input="y\n", capture_output=True, text=True, timeout=60,
    )


def test_new_dispatch_missing_block_rejected_rc1(tmp_path):
    """C2：真实 pre_dispatch_check.sh 对新单缺块必须 rc=1（旧实现 exempt 后 rc=0）。"""
    sb = _sandbox(tmp_path)
    _git_init(sb)
    _dispatch(sb / "虚拟团队" / "流转" / "派单-DS-TEST-999-新单-开发.md", None)
    r = _run_pre(sb, "DS-TEST-999")
    assert r.returncode == 1, r.stdout + r.stderr
    assert "SYS-10" in r.stdout
    # 失败结论落 stderr（与 G-4 段一致），rc=1 才是判据
    assert "禁止派单" in r.stderr


def test_valid_new_dispatch_passes(tmp_path):
    """合法新单（带合法 conflict 块）→ rc=0。"""
    sb = _sandbox(tmp_path)
    _git_init(sb)
    _dispatch(sb / "虚拟团队" / "流转" / "派单-DS-TEST-999-新单-开发.md",
              _ann(writes_tables=["hm_map"]))
    r = _run_pre(sb, "DS-TEST-999")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "PASS" in r.stdout


def test_legacy_committed_dispatch_exempt(tmp_path):
    """C5：有可核实历史依据（git HEAD 已提交）的存量单无块 → 豁免 rc=0。"""
    sb = _sandbox(tmp_path)
    _dispatch(sb / "虚拟团队" / "流转" / "派单-DS-TEST-999-旧单-开发.md", None)
    _git_init(sb)   # 提交 = 可核实历史依据
    r = _run_pre(sb, "DS-TEST-999")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "SYS-10 豁免" in r.stdout or "SKIP" in r.stdout


def test_uncommitted_missing_block_not_exempt(tmp_path):
    """C5：无块但未提交（身份不明）→ exempt rc=2，不得当作存量放过。"""
    sb = _sandbox(tmp_path)
    _git_init(sb)
    p = _dispatch(sb / "虚拟团队" / "流转" / "派单-DS-TEST-999-新单-开发.md", None)
    r = _run("exempt", str(p))
    assert r.returncode == 2, r.stdout + r.stderr
    assert "身份不明" in r.stdout


def test_qa_dispatch_does_not_mask_dev_missing_block(tmp_path):
    """PM-1712 反例：同目录 QA 派单（文件名引用本单号）带合法块，不得遮蔽开发新单缺块。"""
    sb = _sandbox(tmp_path)
    _git_init(sb)
    _dispatch(sb / "虚拟团队" / "流转" /
              "派单-DS-QA-364-独立复核-DS-DEV-726-SYS10派单冲突标注-测试质量.md",
              _ann(writes_tables=[]))          # 合法块
    _dispatch(sb / "虚拟团队" / "流转" /
              "派单-DS-DEV-726-SYS10派单冲突标注-开发.md", None)  # 缺块（未提交）
    r = _run_pre(sb, "DS-DEV-726")
    # 若被 QA 合法块遮蔽 → rc=0；实际必须 rc=1
    assert r.returncode == 1, r.stdout + r.stderr
    assert "SYS-10" in r.stdout and "禁止派单" in r.stderr


def test_selection_locks_own_ticket_dispatch(tmp_path):
    """精确锁定：新 glob 只取「派单-<单号>-*.md」，不取引用本单号的 QA 派单。"""
    d = tmp_path / "流转"
    d.mkdir()
    dev = _dispatch(d / "派单-DS-DEV-726-SYS10派单冲突标注-开发.md", None)
    qa = _dispatch(d / "派单-DS-QA-364-独立复核-DS-DEV-726-SYS10派单冲突标注-测试质量.md",
                   _ann(writes_tables=[]))
    hits = sorted(d.glob("派单-DS-DEV-726-*.md"))
    assert [h.name for h in hits] == [dev.name]
    all_hits = sorted(d.glob("派单-*DS-DEV-726*.md"))
    assert len(all_hits) == 2 and qa in all_hits


def test_pre_dispatch_check_g4_and_manual_sections_intact():
    """G-4 与人工判定段不得改弱/删除（PM-1712）。"""
    text = (SCRIPTS / "pre_dispatch_check.sh").read_text(encoding="utf-8")
    assert "【G-4】" in text and "fingerprint_check.py" in text
    assert "verify-dispatch" in text
    assert "人工判定" in text and "CONFIRM" in text
    assert "SYS-10" in text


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
