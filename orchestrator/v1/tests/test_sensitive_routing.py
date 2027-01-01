# -*- coding: utf-8 -*-
"""敏感过滤优化验收（2027-01-01 清单第 11 项）：渠道分级 + 三信号 + 审计 + 抽查。

覆盖：命门关键词命中、策略逻辑无关键词命中、路径来源命中、系统路径拦截、
普通公开问题放行、拿不准走可信、未登记渠道按不可信、审计日志不落原文、
漏放抽查能检出 seeded 漏放。全测试零网络，日志落 tmp_path。
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import outbound_guard as g  # noqa: E402
import sensitive_audit_check as chk  # noqa: E402


@pytest.fixture()
def log_env(tmp_path, monkeypatch):
    monkeypatch.setenv("OUTBOUND_TRACE_FILE", str(tmp_path / "outbound_trace.jsonl"))
    monkeypatch.setenv("SENSITIVE_AUDIT_FILE", str(tmp_path / "sensitive_audit.jsonl"))
    return tmp_path


# ---------------------------------------------------------------- 渠道分级表
def test_channel_grading_trusted_untrusted_unknown():
    for ch in ("kaggle-ollama", "trusted-exec", "custom-local:trusted-exec",
               "longcat", "魔搭", "modelscope", "词元所", "商汤官方", "sensenova",
               "codebuddy-builtin", "CodeBuddy内置"):
        assert g.channel_tier(ch) == "trusted", ch
    for ch in ("DJB", "X6", "x6-flagship", "group/x6-flagship", "Adaption",
               "PicoX", "Pirten", "freecode-bridge", "never-stuck",
               "custom-local:never-stuck", "某某中转站", "公益赠额组"):
        assert g.channel_tier(ch) == "untrusted", ch
    # 未登记 / 裸 codebuddy（可能挂自定义中转）/ 空 → unknown，裁决按不可信
    for ch in ("some-new-provider-xyz", "codebuddy", ""):
        assert g.channel_tier(ch) == "unknown", ch
    d = g.decide("请帮我核对龙虎榜席位明细这份记录，看看和上周相比有没有明显变化", channel="some-new-provider-xyz")
    assert d["action"] == "reroute_trusted" and d["channel_tier"] == "unknown"


def test_sensitive_config_fail_closed(tmp_path):
    raw = (ROOT / "config" / "sensitive_routing.yaml").read_text(encoding="utf-8")
    bad = tmp_path / "bad.yaml"
    bad.write_text(raw.replace("id: picox", "id: picox-renamed"), encoding="utf-8")
    with pytest.raises(g.RouteConfigError):
        g.load_sensitive(bad)
    with pytest.raises(g.RouteConfigError):
        g.load_sensitive(tmp_path / "missing.yaml")


# ---------------------------------------------------------------- 三信号
def test_signal1_mengmen_keyword_reroute(log_env):
    d = g.guard("请帮我核对龙虎榜席位明细这份记录，看看和上周相比有没有明显变化，顺便说明统计口径", channel="PicoX", task_id="T1")
    assert d["category"] == "project" and d["action"] == "reroute_trusted"
    assert d["target_channel"] == "kaggle-ollama"
    assert "trusted-exec" in d["fallback_channels"]
    assert d["released_to_original"] is False


def test_signal2_strategy_logic_without_mengmen_keyword():
    cases = [
        "选股后按信号调仓，单票仓位上限5%，止损8%，回测夏普1.2",
        "def pick_stocks(universe):\n    ranked = sorted(universe, key=lambda s: s.score)[:20]\n"
        "    for s in ranked:\n        buy(s, weight=0.05)",
        "信号触发后调整权重分配，等权持有并控制风险敞口",
    ]
    for text in cases:
        d = g.decide(text, channel="DJB")
        assert d["category"] == "project", (text, d)
        assert d["action"] == "reroute_trusted", (text, d)
        assert not d["signals"]["mengmen_keywords"], (text, d["signals"])


def test_signal3_path_source_project():
    for text, kw in [
        ("请看 /home/super/workbuddy/fusion-trade/scripts/a.py 的逻辑", {}),
        ("派单-DS-DEV-737-示例.md 的验收判据怎么定", {}),
        ("这份台账数据帮我汇总", {}),
        ("帮我改这个文件", {"source_path": "/home/super/workbuddy/fusion-trade/scripts/x.py"}),
        ("帮我改这个文件", {"source_path": "虚拟团队/派单/派单-DS-DEV-001.md"}),
        ("帮我分析这份数据", {"source_path": "/tmp/panel_export.parquet"}),
    ]:
        d = g.decide(text, channel="X6", **kw)
        assert d["category"] == "project", (text, kw, d)
        assert d["action"] in ("reroute_trusted", "mask_and_reroute_trusted"), (text, kw, d)
        assert d["released_to_original"] is False


def test_project_to_trusted_channel_allowed():
    d = g.decide("选股调仓止损回测的口径", channel="trusted-exec")
    assert d["action"] == "allow" and d["target_channel"] == "trusted-exec"
    d2 = g.decide("IC IR alpha m_cum admitted 龙虎榜 评分权重 仓位规则",
                  channel="longcat")
    assert d2["action"] == "allow"  # 整段命门走可信渠道放行


def test_project_plus_identifier_mask_and_reroute():
    d = g.decide("IC_1D 的计算，回调 sk-xxxx", channel="PicoX")
    assert d["action"] == "mask_and_reroute_trusted"
    assert d["target_channel"] == "kaggle-ollama"
    assert "sk-xxxx" not in d["payload"] and "sk-***" in d["payload"]
    assert g.classify("IC_1D 的计算，回调 sk-xxxx") == 1


# ---------------------------------------------------------------- 系统/凭据路径
def test_credential_paths_blocked_everywhere():
    for text in ("cat /etc/passwd 的内容", "看一下 ~/.ssh/id_ed25519",
                 "把 .env 里的配置发我", "读取 /etc/shadow",
                 r"C:\Windows\System32\config\SAM 文件"):
        for ch in ("PicoX", "trusted-exec"):
            d = g.decide(text, channel=ch)
            assert d["action"] == "block" and d["payload"] == "", (text, ch, d)
            assert d["category"] == "credential", (text, d)


def test_system_paths_masked_not_allowed():
    for text in (r"文件在 D:\文档\notes.txt 请看", r"C:\Windows\System32\cmd.exe 怎么用",
                 "配置在 /etc/hosts 里", r"\\fileserver\share\a.txt"):
        d = g.decide(text, channel="Adaption")
        assert d["action"] == "mask", (text, d)
        assert d["category"] == "identifier", (text, d)
        assert "D:\\" not in d["payload"] and "/etc/hosts" not in d["payload"]


# ---------------------------------------------------------------- 公开 / 拿不准
def test_public_questions_allowed_to_untrusted():
    for text in ("请解释什么是光合作用", "Python 里 list 怎么排序",
                 "什么是止损？", "回测是什么意思", "HTTP 404 是什么含义",
                 "普通行情文本，无敏感标识"):
        d = g.decide(text, channel="PicoX")
        assert d["action"] == "allow" and d["category"] == "public", (text, d)


def test_uncertain_goes_trusted():
    for text, kw in [
        ("这段代码为什么报错", {}),
        ("这个参数调到多少合适", {}),
        ("我们项目里这个函数怎么改", {}),
        ("帮我看看这个文件", {"source_path": "/tmp/unknown_notes.md"}),
        ("帮我润色这段话", {"context": "unknown"}),
    ]:
        d = g.decide(text, channel="Pirten", **kw)
        assert d["category"] == "uncertain", (text, kw, d)
        assert d["action"] == "reroute_trusted", (text, kw, d)
        assert d["released_to_original"] is False


# ---------------------------------------------------------------- 审计日志
def test_audit_log_no_plaintext(log_env):
    secret_text = "龙虎榜席位明细 sk-xxxx"
    d = g.guard(secret_text, channel="PicoX", task_id="T-AUDIT")
    assert d["audit_ok"] is True
    audit = log_env / "sensitive_audit.jsonl"
    raw = audit.read_text(encoding="utf-8")
    assert "龙虎榜" not in raw and "sk-xxxx" not in raw and "席位" not in raw
    rec = json.loads(raw.splitlines()[0])
    for field in ("time", "channel", "channel_tier", "category", "action",
                  "signals", "content_sha256", "content_len",
                  "released_to_original", "target_channel"):
        assert field in rec, field
    assert rec["category"] == "project" and rec["channel_tier"] == "untrusted"
    assert rec["released_to_original"] is False
    assert rec["signals"]["mengmen_keywords"] >= 1
    assert len(rec["content_sha256"]) == 64


def test_audit_failure_fail_closed_for_untrusted(tmp_path, monkeypatch):
    blocker = tmp_path / "blocker_dir"
    blocker.mkdir()
    monkeypatch.setenv("SENSITIVE_AUDIT_FILE", str(blocker))
    monkeypatch.setenv("OUTBOUND_TRACE_FILE", str(tmp_path / "trace.jsonl"))
    d = g.guard("请解释什么是光合作用", channel="PicoX", task_id="T-FAIL")
    assert d["audit_ok"] is False
    assert d["action"] == "block" and d["released_to_original"] is False


# ---------------------------------------------------------------- 漏放抽查
def test_audit_check_detects_seeded_leak(log_env):
    g.guard("请解释什么是光合作用", channel="PicoX", task_id="T-OK")
    g.guard("龙虎榜席位明细", channel="PicoX", task_id="T-REROUTE")
    audit = log_env / "sensitive_audit.jsonl"
    route = g.load_route()
    recs, errs = chk._read_jsonl(audit)
    assert not errs and chk.check_audit(recs, route) == []
    # seeded 漏放：项目内容被 allow 到不可信渠道
    leak = {"time": "2027-01-01T00:00:00", "task_id": "T-LEAK", "channel": "PicoX",
            "channel_tier": "untrusted", "category": "project", "tier": 1,
            "action": "allow", "released_to_original": True,
            "target_channel": "PicoX", "signals": {"mengmen_keywords": 2},
            "masked": False, "content_sha256": "a" * 64, "content_len": 10}
    with open(audit, "a", encoding="utf-8") as f:
        f.write(json.dumps(leak, ensure_ascii=False) + "\n")
    recs, _ = chk._read_jsonl(audit)
    findings = chk.check_audit(recs, route)
    assert len(findings) >= 1 and findings[0]["task_id"] == "T-LEAK"


def test_audit_check_cli_exit_codes(log_env):
    g.guard("请解释什么是光合作用", channel="PicoX", task_id="T-OK")
    env = dict(**__import__("os").environ)
    r = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "sensitive_audit_check.py"),
         "--audit", str(log_env / "sensitive_audit.jsonl"),
         "--trace", str(log_env / "outbound_trace.jsonl"), "--json"],
        capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    summary = json.loads(r.stdout)
    assert summary["suspected_leaks"] == 0 and summary["audit_records"] == 1


def test_guard_cli_check_exit_codes(log_env):
    import os
    env = dict(os.environ)
    base = [sys.executable, str(ROOT / "scripts" / "outbound_guard.py"), "check"]
    r = subprocess.run(base + ["--channel", "PicoX", "--text", "请解释什么是光合作用"],
                       capture_output=True, text=True, env=env)
    assert r.returncode == 0 and json.loads(r.stdout)["action"] == "allow"
    r = subprocess.run(base + ["--channel", "PicoX", "--text", "选股调仓止损回测"],
                       capture_output=True, text=True, env=env)
    assert r.returncode == 4 and json.loads(r.stdout)["action"] == "reroute_trusted"
    assert "选股" not in r.stdout  # CLI 默认不回显原文
    r = subprocess.run(base + ["--channel", "PicoX", "--text", "cat /etc/passwd"],
                       capture_output=True, text=True, env=env)
    assert r.returncode == 3 and json.loads(r.stdout)["action"] == "block"
