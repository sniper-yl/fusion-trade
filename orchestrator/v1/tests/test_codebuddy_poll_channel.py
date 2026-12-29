#!/usr/bin/env python3
"""orchestrator/v1/tests/test_codebuddy_poll_channel.py —— DS-DEV-731 qa 灰度通道接线测试

覆盖派单 §二 判据 C1/C2/C4 与反例 R1–R5（单元级；R4/R5 的真实侧边栏与 usage 证据另见交付件实测）：
  C1 qa 真实消费 codebuddy_oneshot（按 agents.yaml 链首判定 + fake 二进制被真实调用）；
     非 qa 角色链路逐条不变（仍 zcode_oneshot → zcode_app）
  C2 _spawn_env 注入 CODEBUDDY_BIN：env → 已知 nvm 路径 → which；显式指名（含坏路径）不覆盖
  C4 729 PATH 前置 `<repo>/.venv/bin` 保留（不回退）
  R1 无 CODEBUDDY_BIN 且 PATH 无 codebuddy → 不崩溃，兜底命中已知二进制；仍不可用则回退 zcode
  R2 CODEBUDDY_BIN 指向不存在 → codebuddy 失败 → 回退 zcode，attempts 留痕，票不丢
  R3 非 qa 角色绝不投 codebuddy_oneshot
  R4/R5 单元级代理：通道可辨识（channel=codebuddy_oneshot）+ 日志落盘；
        真实侧边栏可见 / usage cost=0 由交付件实测取证（不在本单测断言）

全部用临时沙箱（tempfile）+ fake 二进制，真实 虚拟团队/、data/ 零写入。
运行：cd orchestrator/v1 && ../../.venv/bin/python -m pytest tests/test_codebuddy_poll_channel.py -v
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

_V1 = Path(__file__).resolve().parents[1]
_REPO = _V1.parent.parent
sys.path.insert(0, str(_REPO / "scripts"))

import queue_monitor as qm  # noqa: E402
import queue_ticket as qt  # noqa: E402

# 沙箱 agents.yaml：qa 链首 codebuddy_oneshot（对齐生产配置），dev 链首 zcode_oneshot。
AGENTS_YAML = """\
roles:
  qa:
    adapters:
      - {type: codebuddy_oneshot, binary: "${CODEBUDDY_BIN}"}
      - {type: zcode_oneshot, binary: "${ZCODE_BIN}"}
      - {type: zcode_app, binary: "${ZCODE_APP_BIN}", session: "${FT_QA_SESSION}"}
      - {type: fs_queue}
  dev:
    adapters:
      - {type: zcode_oneshot, binary: "${ZCODE_BIN}"}
      - {type: zcode_app, binary: "${ZCODE_APP_BIN}", session: "${FT_DEV_SESSION}"}
      - {type: fs_queue}
"""

# fake 二进制：把收到的 argv 追加到 $FAKE_MARKER，立即退出 0。
FAKE_BIN = "#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$FAKE_MARKER\"\nexit 0\n"


class CodebuddyPollChannelTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="dsdev731_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.q = qt.Queue(self.tmp / "queue")
        self.q.log.mkdir(parents=True, exist_ok=True)
        # 沙箱 repo_root：含 agents.yaml（供 _role_poll_head_type 读链首）
        self.repo = self.tmp / "repo"
        cfg = self.repo / "orchestrator" / "v1" / "config"
        cfg.mkdir(parents=True)
        (cfg / "agents.yaml").write_text(AGENTS_YAML, encoding="utf-8")
        # fake 二进制 + marker
        self.marker = self.tmp / "marker.log"
        self.fake_cb = self._write_fake("codebuddy")
        self.fake_zc = self._write_fake("zcode")

    def _write_fake(self, name: str) -> str:
        p = self.tmp / f"fake_{name}.sh"
        p.write_text(FAKE_BIN, encoding="utf-8")
        p.chmod(0o755)
        return str(p)

    def _base_env(self, **extra: str) -> dict[str, str]:
        env = {"PATH": os.environ.get("PATH", ""), "FAKE_MARKER": str(self.marker)}
        env.update(extra)
        return env

    def _wait_marker(self, timeout: float = 3.0) -> str:
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.marker.exists():
                text = self.marker.read_text(encoding="utf-8").strip()
                if text:
                    return text
            time.sleep(0.05)
        return ""

    # ---- C1：qa 真实消费 codebuddy_oneshot -------------------------------- #
    def test_c1_qa_consumes_codebuddy(self) -> None:
        with mock.patch.dict(os.environ, self._base_env(
                CODEBUDDY_BIN=self.fake_cb, ZCODE_BIN=self.fake_zc), clear=True):
            info = qm.poll_role("qa", self.q, self.repo, content="C1 qa")
        self.assertTrue(info["ok"], info)
        self.assertEqual(info["channel"], "codebuddy_oneshot")
        text = self._wait_marker()
        self.assertIn("--model custom-local:never-stuck", text)
        self.assertIn("--session-id qa-poll-", text)
        self.assertIn("-p", text)

    def test_c1_non_qa_chain_unchanged(self) -> None:
        with mock.patch.dict(os.environ, self._base_env(
                CODEBUDDY_BIN=self.fake_cb, ZCODE_BIN=self.fake_zc), clear=True):
            info = qm.poll_role("dev", self.q, self.repo, content="C1 dev")
        self.assertTrue(info["ok"], info)
        self.assertEqual(info["channel"], "zcode_oneshot")
        text = self._wait_marker()
        self.assertIn("--prompt", text)  # zcode 形态，非 codebuddy

    # ---- C2：_spawn_env 注入 CODEBUDDY_BIN -------------------------------- #
    def test_c2_injects_known_bin_when_unset(self) -> None:
        known = self.tmp / "known_cb"
        known.write_text(FAKE_BIN, encoding="utf-8")
        known.chmod(0o755)
        with mock.patch.dict(os.environ, {"PATH": "/usr/bin"}, clear=True), \
                mock.patch.object(qm, "_CODEBUDDY_KNOWN_BIN", str(known)):
            env = qm._spawn_env(self.repo)
        self.assertEqual(env["CODEBUDDY_BIN"], str(known))

    def test_c2_falls_to_which_when_known_missing(self) -> None:
        which_bin = self.tmp / "which_cb"
        which_bin.write_text(FAKE_BIN, encoding="utf-8")
        which_bin.chmod(0o755)
        with mock.patch.dict(os.environ, {"PATH": "/usr/bin"}, clear=True), \
                mock.patch.object(qm, "_CODEBUDDY_KNOWN_BIN", str(self.tmp / "nope")), \
                mock.patch("shutil.which", return_value=str(which_bin)):
            env = qm._spawn_env(self.repo)
        self.assertEqual(env["CODEBUDDY_BIN"], str(which_bin))

    def test_c2_explicit_bin_not_overridden(self) -> None:
        with mock.patch.dict(os.environ, {"PATH": "/usr/bin",
                                          "CODEBUDDY_BIN": "/nonexistent/cb"}, clear=True):
            env = qm._spawn_env(self.repo)
        self.assertEqual(env["CODEBUDDY_BIN"], "/nonexistent/cb")

    def test_c2_codebuddy_spawn_env_has_node(self) -> None:
        """C3：`_codebuddy_spawn` 给 codebuddy 子进程把其父目录（nvm bin 含 node）前置 PATH。"""
        captured: dict = {}

        def fake_popen(argv, **kwargs):
            captured["env"] = kwargs.get("env")
            captured["argv"] = argv
            return mock.MagicMock(pid=99999)

        with mock.patch.dict(os.environ, self._base_env(CODEBUDDY_BIN=self.fake_cb),
                             clear=True), mock.patch("subprocess.Popen", side_effect=fake_popen):
            info = qm._codebuddy_spawn("qa", "C2", self.q, self.repo)
        self.assertTrue(info["ok"], info)
        self.assertEqual(info["channel"], "codebuddy_oneshot")
        cdir = str(Path(self.fake_cb).parent)
        self.assertEqual(captured["env"]["PATH"].split(os.pathsep)[0], cdir)

    # ---- C4：729 PATH 前置保留 ------------------------------------------- #
    def test_c4_spawn_env_keeps_729_structure(self) -> None:
        """C4：`_spawn_env` 严格保持 729 结构（`.venv/bin` 最前 + 原 PATH），不插其他目录。"""
        with mock.patch.dict(os.environ, {"PATH": "/usr/bin"}, clear=True):
            env = qm._spawn_env(self.repo)
        venv_bin = str(self.repo / ".venv" / "bin")
        self.assertEqual(env["PATH"], f"{venv_bin}{os.pathsep}/usr/bin")

    # ---- R1：无 CODEBUDDY_BIN 且 PATH 无 → 回退 zcode -------------------- #
    def test_r1_no_codebuddy_falls_back_to_zcode(self) -> None:
        with mock.patch.dict(os.environ, self._base_env(ZCODE_BIN=self.fake_zc),
                             clear=True), \
                mock.patch.object(qm, "_CODEBUDDY_KNOWN_BIN", str(self.tmp / "nope")), \
                mock.patch("shutil.which", return_value=None):
            info = qm.poll_role("qa", self.q, self.repo, content="R1")
        self.assertTrue(info["ok"], info)
        self.assertEqual(info["channel"], "zcode_oneshot")
        cb = info["attempts"][0]
        self.assertEqual(cb["channel"], "codebuddy_oneshot")
        self.assertFalse(cb["ok"])
        self.assertEqual(cb["detail"], "no_codebuddy_bin")

    # ---- R2：坏 CODEBUDDY_BIN → 回退 zcode，attempts 留痕 ----------------- #
    def test_r2_bad_bin_falls_back_with_trace(self) -> None:
        with mock.patch.dict(os.environ, self._base_env(
                CODEBUDDY_BIN="/nonexistent/codebuddy", ZCODE_BIN=self.fake_zc),
                clear=True):
            info = qm.poll_role("qa", self.q, self.repo, content="R2")
        self.assertTrue(info["ok"], info)
        self.assertEqual(info["channel"], "zcode_oneshot")
        cb = info["attempts"][0]
        self.assertEqual(cb["channel"], "codebuddy_oneshot")
        self.assertFalse(cb["ok"])
        self.assertEqual(cb["detail"], "no_codebuddy_bin")

    # ---- R3：非 qa 绝不投 codebuddy_oneshot ------------------------------ #
    def test_r3_non_qa_never_codebuddy(self) -> None:
        with mock.patch.dict(os.environ, self._base_env(
                CODEBUDDY_BIN=self.fake_cb, ZCODE_BIN=self.fake_zc), clear=True):
            info = qm.poll_role("dev", self.q, self.repo, content="R3")
        channels = [a["channel"] for a in info["attempts"]]
        self.assertNotIn("codebuddy_oneshot", channels)
        self.assertEqual(info["channel"], "zcode_oneshot")

    # ---- R4：通道可辨识 + 日志落盘（真实侧边栏另见实测） ----------------- #
    def test_r4_channel_identifiable_and_logged(self) -> None:
        with mock.patch.dict(os.environ, self._base_env(
                CODEBUDDY_BIN=self.fake_cb, ZCODE_BIN=self.fake_zc), clear=True):
            info = qm.poll_role("qa", self.q, self.repo, content="R4")
        self.assertEqual(info["channel"], "codebuddy_oneshot")
        self.assertTrue(Path(info["log"]).exists())
        self.assertIn("poll-qa-", Path(info["log"]).name)

    # ---- R5：投递成功语义（usage cost=0 另见实测） ----------------------- #
    def test_r5_ok_implies_codebuddy_channel(self) -> None:
        with mock.patch.dict(os.environ, self._base_env(
                CODEBUDDY_BIN=self.fake_cb, ZCODE_BIN=self.fake_zc), clear=True):
            info = qm.poll_role("qa", self.q, self.repo, content="R5")
        self.assertTrue(info["ok"])
        self.assertEqual(info["channel"], "codebuddy_oneshot")


if __name__ == "__main__":
    unittest.main()
