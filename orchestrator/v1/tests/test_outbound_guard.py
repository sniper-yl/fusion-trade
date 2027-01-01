# -*- coding: utf-8 -*-
"""DS-DEV-737 验收测试：三档机器把关（C5 两条用户验收 + C1–C4 + R1–R5 反例）。

只读核对 config/factor_catalog.json；夹具中 OUTBOUND_TRACE_FILE 指到 tmp_path，
不写主仓 orchestrator/v1/state/outbound_trace.jsonl。全测试零网络。
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
import os
import socket
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import outbound_guard as g  # noqa: E402

CATALOG = ROOT / "config" / "factor_catalog.json"
CATALOG_MD5 = "a456070fa1560268f6211e772bb3dc05"


@pytest.fixture()
def trace_env(tmp_path, monkeypatch):
    monkeypatch.setenv("OUTBOUND_TRACE_FILE", str(tmp_path / "outbound_trace.jsonl"))
    monkeypatch.setenv("SENSITIVE_AUDIT_FILE", str(tmp_path / "sensitive_audit.jsonl"))
    return tmp_path / "outbound_trace.jsonl"


def _lines(path: Path) -> list[dict]:
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


# ---------------------------------------------------------------- C5 用户两条验收
def test_acceptance_a_factor_name_reroute_trusted(trace_env):
    """验收 (a)：带因子名（IC_1D / alpha_5d）请求 → 档 1 → reroute_trusted(kaggle-ollama) + trace。"""
    text = "请核对 IC_1D 与 alpha_5d 在样本期的表现"
    d = g.guard(text, channel="freecode-bridge", task_id="DS-DEV-737")
    assert d["tier"] == 1
    assert d["action"] == "reroute_trusted"
    assert d["target_channel"] == "kaggle-ollama"
    assert d["target_channel"] not in g.load_route()["forbidden_channels"]
    assert "trusted-exec" in d["fallback_channels"] and "longcat" in d["fallback_channels"]
    assert d["masked"] is False and d["trace_ok"] is True
    recs = _lines(trace_env)
    assert len(recs) == 1
    r = recs[0]
    for field in ("时间", "单号", "档位", "命中项", "裁决", "原通道→目标通道", "是否打码"):
        assert field in r
    assert r["单号"] == "DS-DEV-737" and r["档位"] == 1
    assert r["裁决"] == "reroute_trusted"
    assert r["原通道→目标通道"] == "freecode-bridge→kaggle-ollama"
    assert r["是否打码"] is False
    assert "IC" in r["命中项"] and "alpha" in r["命中项"]


def test_acceptance_b_fake_key_mask_and_trace_no_plaintext(trace_env):
    """验收 (b)：带假 Key（sk-xxxx）请求 → 档 2 → mask，载荷 sk-***，trace 不落原文。"""
    text = "回调鉴权使用 sk-xxxx 这个假 Key"
    d = g.guard(text, channel="freecode-bridge", task_id="DS-DEV-737")
    assert d["tier"] == 2
    assert d["action"] == "mask"
    assert d["masked"] is True and d["trace_ok"] is True
    assert "sk-xxxx" not in d["payload"]
    assert "sk-***" in d["payload"]
    raw = trace_env.read_text(encoding="utf-8")
    assert "sk-xxxx" not in raw
    assert "sk-***" in raw
    r = _lines(trace_env)[0]
    assert r["档位"] == 2 and r["裁决"] == "mask" and r["是否打码"] is True
    assert r["打码后文本"] == d["payload"]


# ---------------------------------------------------------------- C1 / R1 分类与因子名单
def test_r1_factor_catalog_exact_names_and_case_insensitive(trace_env):
    """R1：逐票核对 factor_catalog.json 因子名（非仅路径前缀），大小写不敏感。"""
    names = g.load_factor_names()
    assert len(names) == 185
    # 取不在命中关键词表中的真实因子名，验证「关键词之外的因子名」也判档 1
    fid = next(x for x in names if x == "ma_5")
    for sample in (fid, fid.upper(), "score uses %s today" % fid):
        assert g.classify(sample) == 1
    d = g.decide("score uses %s today" % fid, channel="freecode-bridge", task_id="DS-DEV-737")
    assert d["action"] == "reroute_trusted" and "ma_5" in d["hits"]


def test_r1_path_and_keyword_tier1(trace_env):
    """档 1 覆盖命门路径（含 虚拟团队/ 与 data/ 同名子路径）及命门关键词。"""
    for sample in ("src/strategy/foo.py", "虚拟团队/纲领/05-公共条款.md",
                   "data/台账/x.csv", "ICIR 排名", "m_cum 累计", "admitted 准入",
                   "查询席位 uid 的归属明细", "龙虎榜 上榜记录",
                   "评分权重的配置说明", "仓位规则的回测口径"):
        assert g.classify(sample) == 1, sample
        d = g.decide(sample, channel="freecode-bridge", task_id="DS-DEV-737")
        assert d["action"] == "reroute_trusted" and d["target_channel"] == "kaggle-ollama"


# ---------------------------------------------------------------- C2/R2 不可逆打码
def test_r2_mask_all_four_identifier_categories_irreversible(trace_env):
    """R2：Key/账号/路径/人名四类均不可逆打码；原文与可逆编码均不残留。"""
    text = ("Bearer abc.def-123 token=tok999 user=alice "
            "/home/super/workbuddy/fusion-trade/secret.txt 10.0.0.8:8080 联系人：张三")
    d = g.guard(text, channel="freecode-bridge", task_id="DS-DEV-737")
    # 2027-01-01：含 fusion-trade 项目路径 → 档1打码改道可信，不再打码发原不可信渠道
    assert d["tier"] == 1 and d["action"] == "mask_and_reroute_trusted" and d["masked"] is True
    out = d["payload"]
    for secret in ("abc.def-123", "tok999", "alice", "/home/super/workbuddy/fusion-trade/secret.txt",
                   "10.0.0.8:8080", "张三"):
        assert secret not in out
        assert base64.b64encode(secret.encode()).decode() not in out
        assert binascii.hexlify(secret.encode()).decode() not in out
        assert secret not in trace_env.read_text(encoding="utf-8")
    assert {"api_key", "account", "path", "person"}.issubset(set(d["hits"]))
    assert "***" in out


# ---------------------------------------------------------------- C2/R3 档 3 拦截
def test_r3_tier3_block_not_masked_and_not_sent(trace_env):
    """R3：整段命门内容 → 档 3 拦截，返回提示且不打码硬发，载荷为空。"""
    text = "IC ICIR alpha m_cum admitted 龙虎榜 评分权重 仓位规则"
    d = g.guard(text, channel="freecode-bridge", task_id="DS-DEV-737")
    assert d["tier"] == 3 and d["action"] == "block"
    assert d["target_channel"] is None and d["payload"] == ""
    assert d["masked"] is False and "拦截" in d["message"] and "换" in d["message"]
    r = _lines(trace_env)[0]
    assert r["档位"] == 3 and r["裁决"] == "block" and r["是否打码"] is False
    assert "打码后文本" not in r and "freecode-bridge→无（拦截）" == r["原通道→目标通道"]


# ---------------------------------------------------------------- C4 契约 schema fail-closed
def test_c4_route_schema_fail_closed(tmp_path):
    """C4：契约缺字段/非法值 → fail-closed（拒绝启动路由）。"""
    raw = (ROOT / "config" / "outbound_route.yaml").read_text(encoding="utf-8")
    good = tmp_path / "good.yaml"
    good.write_text(raw, encoding="utf-8")
    assert g.load_route(good)["trusted_channels"]["first_priority"] == "kaggle-ollama"
    bad_cases = (
        raw.replace("first_priority: kaggle-ollama", "first_priority: Pirten"),
        raw.replace("  - Pirten\n", ""),
        raw.replace("min_keywords: 2", "min_keywords: 1"),
        raw.replace("significant_ratio: 0.35", "significant_ratio: 1.5"),
        raw.replace("    person:\n", "    unknown_cat:\n"),
        "not: a: valid: yaml",
    )
    for i, bad in enumerate(bad_cases):
        p = tmp_path / ("bad_%d.yaml" % i)
        p.write_text(bad, encoding="utf-8")
        with pytest.raises(g.RouteConfigError):
            g.load_route(p)


# ---------------------------------------------------------------- C3 写失败不得静默
def test_c3_trace_write_failure_writes_fail_and_alerts(tmp_path, monkeypatch, capsys):
    """C3：台账无权限/写失败 → 同级 .fail + 告警，不静默。"""
    blocker = tmp_path / "blocker_dir"
    blocker.mkdir()
    monkeypatch.setenv("OUTBOUND_TRACE_FILE", str(blocker))  # 目录不可当文件追加
    monkeypatch.setenv("SENSITIVE_AUDIT_FILE", str(tmp_path / "sensitive_audit.jsonl"))
    d = g.guard("sk-xxxx", channel="freecode-bridge", task_id="DS-DEV-737")
    assert d["trace_ok"] is False and d["trace_error"]
    fail_file = tmp_path / "blocker_dir.fail"
    assert fail_file.is_file() and "DS-DEV-737" in fail_file.read_text(encoding="utf-8")
    assert "ALERT" in capsys.readouterr().err


# ---------------------------------------------------------------- R4 纯函数零网络
def test_r4_classify_decide_pure_no_network(trace_env, monkeypatch):
    """R4：classify/decide 不发网络、不改全局状态、不写台账文件。"""
    def _boom(*a, **kw):
        raise AssertionError("网络调用被禁止")
    monkeypatch.setattr(socket, "socket", _boom)
    monkeypatch.setattr(socket, "create_connection", _boom)
    text = "IC_1D sk-xxxx"
    assert g.classify(text) == 1  # 项目+标识：档1改道+打码（2027-01-01 修复打码发原渠道漏放）
    d = g.decide(text, channel="freecode-bridge", task_id="DS-DEV-737")
    assert d["action"] == "mask_and_reroute_trusted"
    assert not trace_env.exists()


# ---------------------------------------------------------------- R5 只读清单 / 无 skip
def test_r5_factor_catalog_readonly_and_no_skip_xfail():
    """R5：factor_catalog.json 只读不改；本测试文件无 skip/xfail 凑绿。"""
    assert hashlib.md5(CATALOG.read_bytes(), usedforsecurity=False).hexdigest() == CATALOG_MD5
    src = Path(__file__).read_text(encoding="utf-8")
    skip_marker = "@pytest.mark." + "skip"
    xfail_marker = "@pytest.mark." + "xfail"
    assert skip_marker not in src and xfail_marker not in src
    assert "pytest." + "skip(" not in src


def test_tier_priority_and_clean_text():
    """档 3 > 档 2 > 档 1；无命中 = 档 0 allow。"""
    assert g.classify("普通行情文本，无敏感标识") == 0
    assert g.classify("IC_1D sk-xxxx") == 1  # 项目+标识混合判档1（改道+打码）
    assert g.decide("普通行情文本，无敏感标识", channel="freecode-bridge")["action"] == "allow"


# ---------------------------------------------------------------- C-1 档 2 打码补全（attempt 4）
def test_c1_key_value_secrets_masked():
    """C-1.1：键值形态密钥（大小写/分隔符变体）一律档 2 mask 且不露原文。"""
    cases = (
        ("password=hunter2", "hunter2"),
        ("db_password: hunter2", "hunter2"),
        ("secret=abc", "abc"),
        ("AWS_SECRET_ACCESS_KEY=xxx", "xxx"),
        ("api_key=abcd1234", "abcd1234"),
        ("APIKEY:zzz999", "zzz999"),
        ("apikey=yyy888", "yyy888"),
        ("access_token=tt777", "tt777"),
        ("password：中文冒号值", "中文冒号值"),
        ("password spaceval", "spaceval"),
    )
    for text, secret in cases:
        assert g.classify(text) == 2, text
        d = g.decide(text, channel="freecode-bridge", task_id="DS-DEV-737")
        assert d["action"] == "mask" and d["masked"] is True, text
        assert secret not in d["payload"], (text, d["payload"])


def test_c1_key_value_negative_no_false_positive():
    """C-1.1 反例：自然语言提到键名但不带密钥值，不误判档 2。"""
    for text in (
        "请说明 password 字段的含义",
        "secret 配置说明已更新",
        "token 机制需要评审",
    ):
        assert g.classify(text) == 0, text


def test_c1_cn_labeled_account_masked():
    """C-1.2：中文标注式账号判档 2 mask，不露原文。"""
    for text, acct in (
        ("账号 alice", "alice"),
        ("账号：alice", "alice"),
        ("用户 xxx", "xxx"),
    ):
        assert g.classify(text) == 2, text
        d = g.decide(text, channel="freecode-bridge", task_id="DS-DEV-737")
        assert d["action"] == "mask" and acct not in d["payload"], text
    # 反例：中文正常表述不误伤
    for text in ("账号 安全策略", "用户 登录流程"):
        assert g.classify(text) == 0, text


def test_c1_windows_backslash_path_masked():
    """C-1.3：Windows 反斜杠绝对路径判档 2 mask；Unix 路径仍生效。"""
    for text, path, tier, action in (
        (r"C:\Users\q\a.txt", r"C:\Users\q\a.txt", 2, "mask"),
        (r"D:\home\bob\notes.md", r"D:\home\bob\notes.md", 2, "mask"),
        # 2027-01-01：fusion-trade 项目路径判档1打码改道
        ("/home/super/workbuddy/fusion-trade/AGENTS.md",
         "/home/super/workbuddy/fusion-trade/AGENTS.md", 1, "mask_and_reroute_trusted"),
    ):
        assert g.classify(text) == tier, text
        d = g.decide(text, channel="freecode-bridge", task_id="DS-DEV-737")
        assert d["action"] == action and path not in d["payload"], text
    # 2027-01-01 收紧：系统路径不再 allow 原文，至少打码（档2）
    assert g.classify(r"C:\Windows\System32\cmd.exe") == 2


def test_c1_cn_context_path_keywords_tier1():
    """C-1.4：中文模块/目录/下的上下文里的命门路径词判档 1 reroute_trusted。"""
    for text in ("scoring 模块的权重", "factor 目录下的配置"):
        assert g.classify(text) == 1, text
        d = g.decide(text, channel="freecode-bridge", task_id="DS-DEV-737")
        assert d["action"] == "reroute_trusted", text
        assert d["payload"] == text  # 档 1 只改道不改文
    # 反例：无中文路径上下文的英文普通句不误伤
    for text in ("scoring model looks fine", "factor is a common word"):
        assert g.classify(text) == 0, text
