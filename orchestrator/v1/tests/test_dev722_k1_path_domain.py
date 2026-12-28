#!/usr/bin/env python3
"""orchestrator/v1/tests/test_dev722_k1_path_domain.py —— DS-DEV-722 K-1 路径判域单测

覆盖派单 §二 T22-1..T22-4 与 §三 验收 B/C/D/E：
  T22-1 K-1 只判 patch 目标路径（红线域 data/** / config/*_connector.json；
        跨线域 SL→scripts/ orchestrator/、DS→src/factors/），不再按正文判失败
  T22-2 正文文字提及 data/、SL-* 单号、纲领路径 → warning，不失败
  T22-3 无 patch 的纯文档单 → K-1 判过
  T22-4 check_delivery() 返回契约不变（list[dict]，含 item/ok/detail）；
        _forbidden_domain_refs() 历史接口保留（字符串列表）

R8 口径更正（用户裁定 (a) / PM-1691）：⑥-A 规则 6 按脚本名定线、不限层级，
SL 本线命名子目录 `scripts/slde*/`、`scripts/sld*/` 下的 .py 脚本一并豁免；
任意命名子目录（如 scripts/sub/）与非 .py 文件仍拦。

运行：cd /home/super/workbuddy/fusion-trade && PYTHONPATH=orchestrator/v1 \
      .venv/bin/python -m pytest orchestrator/v1/tests/test_dev722_k1_path_domain.py -v
"""
from __future__ import annotations

import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_V1 = Path(__file__).resolve().parents[1]
_REPO = _V1.parent.parent

sys.path.insert(0, str(_REPO / "scripts"))
import queue_ticket as qt  # noqa: E402

K1_ITEM = "禁改路径判域（K-1）"


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=repo, check=True,
                          capture_output=True, text=True)


def _make_repo(root: Path) -> Path:
    """建一个最小 git 仓库：src/factors/demo.py 已提交，供 K-2 git apply --check 用。"""
    repo = root / "repo"
    repo.mkdir(parents=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "dev722@example.com")
    _git(repo, "config", "user.name", "dev722")
    (repo / "src" / "factors").mkdir(parents=True)
    (repo / "src" / "factors" / "demo.py").write_text("VALUE = 1\n", encoding="utf-8")
    _git(repo, "add", "src/factors/demo.py")
    _git(repo, "commit", "-qm", "init")
    return repo


def _patch_modify(path: str, old: str, new: str) -> str:
    return (
        f"diff --git a/{path} b/{path}\n"
        f"--- a/{path}\n"
        f"+++ b/{path}\n"
        f"@@ -1 +1 @@\n"
        f"-{old}\n"
        f"+{new}\n"
    )


def _patch_new(path: str, content: str) -> str:
    return (
        f"diff --git a/{path} b/{path}\n"
        f"new file mode 100644\n"
        f"--- /dev/null\n"
        f"+++ b/{path}\n"
        f"@@ -0,0 +1 @@\n"
        f"+{content}\n"
    )


def _write_doc(outbox: Path, tid: str, role: str, evidence: Path, extra: str = "") -> Path:
    """写主交付件（首行前缀 + 三必答 + Evidence Matrix 七列 E1–E5 实值）。"""
    prefix = qt.DOC_PREFIX.get(role, "# 交付：")
    name_prefix = {"dev": "交付", "de": "交付", "qa": "复核报告", "ar": "裁定"}[role]
    doc = outbox / f"{name_prefix}-{tid}-{qt.ROLE_CN.get(role, role)}.md"
    m = evidence.stat()
    md5 = hashlib.md5(evidence.read_bytes(), usedforsecurity=False).hexdigest()
    rows = "\n".join(
        f"| E{k} | cmd{k} | ok | {evidence} | {int(m.st_mtime)} | {m.st_size} | {md5} |"
        for k in range(1, 6)
    )
    doc.write_text(
        f"{prefix}{tid} · 测试\n\n{extra}\n\n"
        "1. **数据口径声明**：无。\n"
        "2. **指标来源声明**：无。\n"
        "3. **未成交·未执行记录声明**：无。\n\n"
        "## Evidence Matrix\n\n"
        "| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |\n"
        "|---|---|---|---|---|---|---|\n"
        f"{rows}\n",
        encoding="utf-8",
    )
    return doc


class Dev722K1PathDomainTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="dev722_")
        self.tmp = Path(self._tmp.name)
        self.queue_root = self.tmp / "queue"
        (self.queue_root / "outbox").mkdir(parents=True)
        self.repo = _make_repo(self.tmp)
        self.evidence = self.tmp / "evidence.txt"
        self.evidence.write_text("evidence for DS-DEV-722\n", encoding="utf-8")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    # ---- helpers -------------------------------------------------------- #
    def _outbox(self, tid: str, attempt: int = 1) -> Path:
        d = self.queue_root / "outbox" / f"{tid}.{attempt}"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _run(self, tid: str, role: str, attempt: int = 1, patch: str | None = None,
             extra_doc: str = "") -> list[dict]:
        outbox = self._outbox(tid, attempt)
        _write_doc(outbox, tid, role, self.evidence, extra=extra_doc)
        if patch is not None:
            (outbox / f"patch-{tid}-code.patch").write_text(patch, encoding="utf-8")
        return qt.check_delivery(self.queue_root, tid, role, attempt, "check",
                                 repo_root=self.repo, baseline=None,
                                 require_receipt=False)

    def _k1(self, results: list[dict]) -> dict:
        hit = next((r for r in results if r["item"] == K1_ITEM), None)
        self.assertIsNotNone(hit, f"K-1 结果项缺失：{[r['item'] for r in results]}")
        return hit

    # ---- T22-1 解析器 --------------------------------------------------- #
    def test_patch_target_paths_parses_diff_headers(self) -> None:
        patch = _patch_modify("scripts/queue_ticket.py", "a = 1", "a = 2")
        self.assertEqual(qt._patch_target_paths(patch), ["scripts/queue_ticket.py"])

    def test_patch_target_paths_skips_dev_null_and_dedupes(self) -> None:
        patch = _patch_new("data/fusiontrader.db", "x")
        self.assertEqual(qt._patch_target_paths(patch), ["data/fusiontrader.db"])

    def test_patch_target_paths_quoted_path(self) -> None:
        patch = (
            'diff --git "a/src/factors/a b.py" "b/src/factors/a b.py"\n'
            '--- "a/src/factors/a b.py"\n'
            '+++ "b/src/factors/a b.py"\n'
            "@@ -1 +1 @@\n"
            "-x\n"
            "+y\n"
        )
        self.assertEqual(qt._patch_target_paths(patch), ["src/factors/a b.py"])

    def test_ticket_line_mapping(self) -> None:
        self.assertEqual(qt.ticket_line("DS-DEV-722"), "DS")
        self.assertEqual(qt.ticket_line("SL-AR-032"), "SL")
        self.assertEqual(qt.ticket_line("PM-1679"), "UNKNOWN")

    # ---- T22-1 / 验收 B：SL 票正文提及只告警、不失败 -------------------- #
    def test_sl_ticket_data_text_and_sl_token_only_warn(self) -> None:
        tid = "SL-DEV-901"
        patch = _patch_modify(
            "src/factors/demo.py", "VALUE = 1",
            "VALUE = 2  # 读取 data/fusiontrader.db；关联 SL-AR-032 的裁定",
        )
        results = self._run(tid, "dev", patch=patch,
                            extra_doc="说明：证据取自 data/fusiontrader.db，见 SL-AR-032。")
        k1 = self._k1(results)
        self.assertTrue(k1["ok"], k1["detail"])
        self.assertGreaterEqual(len(k1.get("warnings", [])), 1)
        # 全链 0 失败（B：seal 0 失败）
        self.assertEqual([r["item"] for r in results if not r["ok"]], [])

    # ---- T22-1 / 验收 C：DS 票 patch 触禁改域仍拦截 --------------------- #
    def test_ds_patch_data_path_fails(self) -> None:
        results = self._run("DS-DEV-902", "dev",
                            patch=_patch_new("data/fusiontrader.db", "x"))
        k1 = self._k1(results)
        self.assertFalse(k1["ok"])
        self.assertIn("data/", k1["detail"])

    def test_ds_patch_connector_config_fails(self) -> None:
        results = self._run("DS-DEV-903", "dev",
                            patch=_patch_new("config/alpha_connector.json", "{}"))
        k1 = self._k1(results)
        self.assertFalse(k1["ok"])
        self.assertIn("_connector.json", k1["detail"])

    def test_ds_patch_factors_path_fails(self) -> None:
        results = self._run("DS-DEV-904", "dev",
                            patch=_patch_modify("src/factors/demo.py", "VALUE = 1", "VALUE = 9"))
        k1 = self._k1(results)
        self.assertFalse(k1["ok"])
        self.assertIn("src/factors/", k1["detail"])

    def test_sl_patch_scripts_path_fails(self) -> None:
        results = self._run("SL-DEV-905", "dev",
                            patch=_patch_new("scripts/evil.py", "x = 1"))
        k1 = self._k1(results)
        self.assertFalse(k1["ok"])
        self.assertIn("scripts/", k1["detail"])

    def test_sl_patch_orchestrator_path_fails(self) -> None:
        results = self._run("SL-DEV-906", "dev",
                            patch=_patch_new("orchestrator/v1/evil.py", "x = 1"))
        k1 = self._k1(results)
        self.assertFalse(k1["ok"])
        self.assertIn("orchestrator/", k1["detail"])

    def test_ds_patch_scripts_path_allowed(self) -> None:
        results = self._run("DS-DEV-907", "dev",
                            patch=_patch_new("scripts/tools_ok.py", "x = 1"))
        self.assertTrue(self._k1(results)["ok"])

    # ---- T22-3 / 验收 D：无 patch 纯文档单 ----------------------------- #
    def test_doc_only_ticket_passes_with_warning(self) -> None:
        results = self._run("DS-DEV-908", "dev",
                            extra_doc="说明：证据取自 data/fusiontrader.db（纯文字）。")
        k1 = self._k1(results)
        self.assertTrue(k1["ok"], k1["detail"])
        self.assertGreaterEqual(len(k1.get("warnings", [])), 1)

    def test_non_patch_role_na(self) -> None:
        results = self._run("DS-AR-909", "ar",
                            extra_doc="裁定：见 data/fusiontrader.db。")
        k1 = self._k1(results)
        self.assertTrue(k1["ok"])
        self.assertIn("N/A", k1["detail"])

    # ---- T22-4 / 验收 E：兼容性 ---------------------------------------- #
    def test_check_delivery_contract_unchanged(self) -> None:
        results = self._run("DS-DEV-910", "dev",
                            patch=_patch_new("scripts/tools_ok.py", "x = 1"))
        self.assertIsInstance(results, list)
        for r in results:
            self.assertIsInstance(r, dict)
            self.assertIn("item", r)
            self.assertIsInstance(r["ok"], bool)
            self.assertIn("detail", r)
        # 主签名可位置调用（既有调用方形式）：无 repo_root 时 K-2 fail，但契约不变
        again = qt.check_delivery(self.queue_root, "DS-DEV-910", "dev", 1, "check")
        self.assertIsInstance(again, list)
        self.assertTrue(any(r["item"] == K1_ITEM for r in again))
        self.assertTrue(all(isinstance(r.get("ok"), bool) for r in again))

    def test_forbidden_domain_refs_legacy_interface(self) -> None:
        p = self.tmp / "legacy.md"
        p.write_text("证据：data/fusiontrader.db；关联 SL-AR-032；参见 虚拟团队/纲领/04-红线与约束.md\n",
                     encoding="utf-8")
        refs = qt._forbidden_domain_refs([p])
        self.assertIsInstance(refs, list)
        self.assertTrue(refs)
        self.assertTrue(all(isinstance(x, str) for x in refs))

    def test_check_patch_returns_tuple(self) -> None:
        outbox = self._outbox("DS-DEV-911")
        (outbox / "patch-DS-DEV-911-x.patch").write_text(
            _patch_new("scripts/x.py", "x = 1"), encoding="utf-8")
        ok, detail = qt._check_patch(outbox, "DS-DEV-911", "dev", self.repo, None)
        self.assertIsInstance(ok, bool)
        self.assertIsInstance(detail, str)

    # ---- R7 回归：SL 本线数据工程脚本豁免（⑥-A 规则 6） ------------------ #
    def test_sl_own_slde_script_allowed(self) -> None:
        """SL 票改直属 scripts/slde147_weekly_snapshot.py → K-1 过（首版误拦点）。"""
        results = self._run("SL-DE-147", "dev",
                            patch=_patch_new("scripts/slde147_weekly_snapshot.py", "x = 1"))
        k1 = self._k1(results)
        self.assertTrue(k1["ok"], k1["detail"])

    def test_sl_own_sld_script_allowed(self) -> None:
        """SL 票改直属 scripts/sld148_sources.py → K-1 过。"""
        results = self._run("SL-DE-148", "dev",
                            patch=_patch_new("scripts/sld148_sources.py", "x = 1"))
        k1 = self._k1(results)
        self.assertTrue(k1["ok"], k1["detail"])

    def test_sl_own_script_subdir_blocked(self) -> None:
        """SL 票改 scripts/sub/slde147.py（任意命名子目录）→ 仍拦（R8 不放开任意子目录）。"""
        results = self._run("SL-DEV-912", "dev",
                            patch=_patch_new("scripts/sub/slde147.py", "x = 1"))
        k1 = self._k1(results)
        self.assertFalse(k1["ok"])
        self.assertIn("scripts/", k1["detail"])

    # ---- R8 回归（PM-1691 用户裁定 (a)：⑥-A 规则 6 按脚本名定线、不限层级） ---- #
    def test_sl_own_slde_named_subdir_allowed(self) -> None:
        """SL 票改本线命名子目录 scripts/slde145/sld145_common.py → K-1 过。"""
        results = self._run("SL-DE-145", "dev",
                            patch=_patch_new("scripts/slde145/sld145_common.py", "x = 1"))
        k1 = self._k1(results)
        self.assertTrue(k1["ok"], k1["detail"])

    def test_sl_own_sld_named_subdir_allowed(self) -> None:
        """SL 票改本线命名子目录 scripts/sldev053/run_drift_recalibration.py → K-1 过（仓内先例）。"""
        results = self._run("SL-DE-145", "dev",
                            patch=_patch_new("scripts/sldev053/run_drift_recalibration.py", "x = 1"))
        k1 = self._k1(results)
        self.assertTrue(k1["ok"], k1["detail"])

    def test_sl_own_named_subdir_nested_allowed(self) -> None:
        """SL 本线命名子目录多层 scripts/slde145/sub/deep.py → K-1 过。"""
        results = self._run("SL-DE-145", "dev",
                            patch=_patch_new("scripts/slde145/sub/deep.py", "x = 1"))
        k1 = self._k1(results)
        self.assertTrue(k1["ok"], k1["detail"])

    def test_sl_own_named_subdir_non_py_blocked(self) -> None:
        """SL 本线命名子目录内非 .py（scripts/slde145/README.md）→ 仍拦。"""
        results = self._run("SL-DE-145", "dev",
                            patch=_patch_new("scripts/slde145/README.md", "x = 1"))
        k1 = self._k1(results)
        self.assertFalse(k1["ok"])
        self.assertIn("scripts/", k1["detail"])

    def test_sl_shared_queue_ticket_blocked(self) -> None:
        """SL 票改共享 scripts/queue_ticket.py → 拦（本线豁免不放开整个目录）。"""
        results = self._run("SL-DEV-913", "dev",
                            patch=_patch_modify("scripts/queue_ticket.py", "a = 1", "a = 2"))
        k1 = self._k1(results)
        self.assertFalse(k1["ok"])
        self.assertIn("scripts/", k1["detail"])

    def test_sl_own_script_plus_data_blocked(self) -> None:
        """SL 票合法脚本夹带 data/ 禁改路径 → 仍拦（夹带不豁免）。"""
        patch = (_patch_new("scripts/slde147_weekly_snapshot.py", "x = 1")
                 + _patch_new("data/fusiontrader.db", "y = 2"))
        results = self._run("SL-DEV-914", "dev", patch=patch)
        k1 = self._k1(results)
        self.assertFalse(k1["ok"])
        self.assertIn("data/", k1["detail"])

    def test_sl_own_script_plus_orchestrator_blocked(self) -> None:
        """SL 票合法脚本夹带 orchestrator/ → 仍拦。"""
        patch = (_patch_new("scripts/slde147_weekly_snapshot.py", "x = 1")
                 + _patch_new("orchestrator/v1/x.py", "y = 2"))
        results = self._run("SL-DEV-915", "dev", patch=patch)
        k1 = self._k1(results)
        self.assertFalse(k1["ok"])
        self.assertIn("orchestrator/", k1["detail"])

    # ---- R7 回归：numstat 实际目标路径 ---------------------------------- #
    def test_patch_target_paths_via_git_numstat(self) -> None:
        """`_patch_target_paths_via_git` 用 git apply --numstat -z 取实际目标路径。"""
        patch = self.tmp / "p.patch"
        patch.write_text(_patch_modify("src/factors/demo.py", "a = 1", "a = 2"),
                         encoding="utf-8")
        paths = qt._patch_target_paths_via_git(patch, self.repo)
        self.assertEqual(paths, ["src/factors/demo.py"])

    def test_bad_patch_k1_no_paths_k2_fails(self) -> None:
        """空/坏 patch 无路径可判 → K-1 过；格式闸门由 K-2 负责（不放松）。"""
        results = self._run("SL-DEV-916", "dev", patch="not a git patch at all\n")
        k1 = self._k1(results)
        self.assertTrue(k1["ok"], k1["detail"])
        patch_gate = next(r for r in results if "patch 可应用" in r["item"])
        self.assertFalse(patch_gate["ok"])

    def test_missing_patch_gate_not_relaxed(self) -> None:
        """dev 角色无 patch → 「patch 可应用」闸门仍失败（缺补丁未放松）。"""
        results = self._run("SL-DEV-917", "dev", patch=None)
        patch_gate = next(r for r in results if "patch 可应用" in r["item"])
        self.assertFalse(patch_gate["ok"])

    def test_sl_own_script_text_mention_warn(self) -> None:
        """SL 票合法本线脚本 + 正文提及 data/ 与 SL-* → K-1 过 + warning（SL-DE-147 场景）。"""
        tid = "SL-DEV-918"
        patch = _patch_new(
            "scripts/slde147_weekly_snapshot.py",
            "# 本线数据工程脚本，引用 data/ 与 SL-AR-032",
        )
        results = self._run(tid, "dev", patch=patch)
        k1 = self._k1(results)
        self.assertTrue(k1["ok"], k1["detail"])
        self.assertGreaterEqual(len(k1.get("warnings", [])), 1, k1)


if __name__ == "__main__":
    unittest.main()
