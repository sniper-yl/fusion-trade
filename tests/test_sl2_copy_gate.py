"""SL-DEV-069 A8 文案门禁：旧文案 0 残留 + DashboardView 引用 UNVERIFIED 常量。"""
import os
import re
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD_STRINGS = ["未验证 · 仅供研究参考", "未校准，仅供研究参考"]
TARGETS = ["web/src/components/DashboardView.tsx", "web/server.py"]


def _read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


def test_old_copy_strings_gone():
    for rel in TARGETS:
        text = _read(rel)
        for old in OLD_STRINGS:
            assert old not in text, f"{rel} 仍含旧文案：{old}"


def test_dashboard_uses_unverified_constant():
    text = _read("web/src/components/DashboardView.tsx")
    assert re.search(r"import\s*\{\s*UNVERIFIED\s*\}\s*from\s*'\.\./copy'", text)
    assert "{UNVERIFIED}" in text
    assert "Tag color=\"warning\">未" not in text


def test_server_docstring_matches_constant():
    text = _read("web/server.py")
    assert 'UNVERIFIED = "未校准，仅供研究"' in text
    assert "页面固定「未校准，仅供研究」" in text


def test_web_dist_untouched():
    """web/dist 不得被改动（git status 证明）；且禁 npm run build。"""
    out = subprocess.run(["git", "status", "--porcelain", "--", "web/dist"],
                         cwd=ROOT, capture_output=True, text=True, check=False)
    assert out.stdout.strip() == "", f"web/dist 有改动：{out.stdout}"
