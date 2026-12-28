#!/usr/bin/env python3
"""DS-DEV-315：文档自检本机识别 + Gitea 镜像只读状态与降级口径。"""
from __future__ import annotations

import importlib.util
import io
import json
import sys
import urllib.error
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "doc_maintenance_check.py"


def _load():
    spec = importlib.util.spec_from_file_location("doc_maintenance_check", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


mc = _load()


class TestLocalRemoteDetection:
    def test_env_forces_local(self, monkeypatch):
        monkeypatch.setenv("FT_DOC_LOCAL", "1")
        assert mc._is_local_remote() is True
        monkeypatch.setenv("FT_DOC_LOCAL", "0")
        assert mc._is_local_remote() is False

    def test_same_root_detected_as_local(self, monkeypatch):
        monkeypatch.delenv("FT_DOC_LOCAL", raising=False)
        monkeypatch.setattr(mc, "ROOT", Path(mc.REMOTE_DIR))
        assert mc._is_local_remote() is True

    def test_check_backup_and_git_local_avoids_ssh(self, monkeypatch):
        monkeypatch.setenv("FT_DOC_LOCAL", "1")
        monkeypatch.setattr(mc, "GITEA_TOKEN_FILE", Path("/nonexistent/gitea.env"))
        monkeypatch.delenv("GITEA_TOKEN", raising=False)
        with mock.patch.object(mc.subprocess, "run") as run_mock:
            run_mock.return_value = mock.Mock(
                returncode=0, stdout="d93f942\n", stderr="")
            status, notes, _ = mc.check_backup_and_git(True)
        assert "本机识别" in notes
        assert "直接本地核对" in notes
        assert "Gitea 镜像状态：未核对" in notes
        for call in run_mock.call_args_list:
            assert "ssh" not in call.args[0]


class TestGiteaToken:
    def test_env_token_priority(self, monkeypatch, tmp_path):
        monkeypatch.setenv("GITEA_TOKEN", "env-token-000")
        monkeypatch.setattr(mc, "GITEA_TOKEN_FILE", tmp_path / "gitea.env")
        (tmp_path / "gitea.env").write_text("FILE_TOKEN_111", encoding="utf-8")
        assert mc._read_gitea_token() == "env-token-000"

    def test_raw_and_keyed_file_token(self, monkeypatch, tmp_path):
        monkeypatch.delenv("GITEA_TOKEN", raising=False)
        f = tmp_path / "gitea.env"
        monkeypatch.setattr(mc, "GITEA_TOKEN_FILE", f)
        f.write_text("GITEA_TOKEN=FILE_TOKEN_111\n", encoding="utf-8")
        assert mc._read_gitea_token() == "FILE_TOKEN_111"
        f.write_text("FILE_TOKEN_222\n", encoding="utf-8")
        assert mc._read_gitea_token() == "FILE_TOKEN_222"
        f.write_text("", encoding="utf-8")
        assert mc._read_gitea_token() is None

    def test_no_token_returns_unchecked(self, monkeypatch, tmp_path):
        monkeypatch.delenv("GITEA_TOKEN", raising=False)
        monkeypatch.setattr(mc, "GITEA_TOKEN_FILE", tmp_path / "absent.env")
        assert "未核对" in mc._gitea_mirror_status()


class FakeResp:
    def __init__(self, payload):
        self._data = json.dumps(payload).encode("utf-8")

    def read(self, _n=None):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class TestGiteaMirrorStatus:
    def test_success_reports_branch_and_head_without_token_leak(self, monkeypatch):
        monkeypatch.setenv("GITEA_TOKEN", "SUPER_SECRET_TOKEN_999")
        responses = [
            FakeResp({"default_branch": "master"}),
            FakeResp({"commit": {"id": "d93f94295b647683a7207425bccf9d198d2a992a"}}),
        ]
        with mock.patch.object(mc.urllib.request, "urlopen", side_effect=responses) as up:
            note = mc._gitea_mirror_status()
        assert "分支 master" in note and "HEAD d93f942" in note
        assert "SUPER_SECRET_TOKEN_999" not in note
        for call in up.call_args_list:
            assert "SUPER_SECRET_TOKEN_999" not in str(call)

    def test_api_error_degrades_to_unchecked(self, monkeypatch):
        monkeypatch.setenv("GITEA_TOKEN", "SUPER_SECRET_TOKEN_999")
        with mock.patch.object(mc.urllib.request, "urlopen",
                               side_effect=urllib.error.URLError("offline")):
            note = mc._gitea_mirror_status()
        assert "未核对" in note
        assert "SUPER_SECRET_TOKEN_999" not in note

    def test_branch_head_failure_still_keeps_repo_status(self, monkeypatch):
        monkeypatch.setenv("GITEA_TOKEN", "SUPER_SECRET_TOKEN_999")
        with mock.patch.object(mc.urllib.request, "urlopen",
                               side_effect=[FakeResp({"default_branch": "master"}),
                                            urllib.error.HTTPError("url", 404, "nf", {}, io.BytesIO())]):
            note = mc._gitea_mirror_status()
        assert "分支 master" in note and "未核对" not in note

    def test_script_stdout_has_no_token(self, monkeypatch, capsys):
        monkeypatch.setenv("GITEA_TOKEN", "SUPER_SECRET_TOKEN_999")
        monkeypatch.setenv("FT_DOC_LOCAL", "1")
        with mock.patch.object(mc.urllib.request, "urlopen",
                               side_effect=urllib.error.URLError("offline")):
            mc.check_backup_and_git(True)
        out = capsys.readouterr().out
        assert "SUPER_SECRET_TOKEN_999" not in out
