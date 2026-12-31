#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_adapters.py —— DS-DEV-316 自流转适配层 M1+M2 测试

覆盖派单 §三-A E2~E10 与 §三-B R1~R8（E1/E8 为 git 面证据，见交付件）：
  契约：null / fs_queue / 未实现占位 / 异常兜底（E2、§一.1）
  配置：正常链、缺文件、坏 YAML、未定义 env、注册表覆盖/损坏、密钥拒绝（E5/E6、R3~R5）
  幂等：同 task+stage 不重写；stage 变化同文件更新（E4）
  守卫：role/task_id 非法字符与越界一律拒、不落盘（R6）；DONE_* 写路径被 safeio 拒绝留痕（R1）
  隔离：tasks/ 与 state/hold/ 全程字节不变（R2）；只标准库+pyyaml、无 subprocess（R7）；
        核心六文件与 proto 零改动（R8，见 git 面）
  端到端：fs_queue 投递 → 假 watcher 写回执 → v1bridge 校验接受（E10，夹具沙箱）
  零平台回归：适配器在场时 board/selfcheck/advance/sign 入口退出码与基线一致（E9，夹具沙箱）

运行：cd orchestrator/v1 && python3 -m unittest -v tests.test_adapters
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

import orchestrator  # noqa: E402
import safeio  # noqa: E402
import three_read  # noqa: E402
import v1bridge  # noqa: E402
from adapters import loader  # noqa: E402
from adapters.base import (DeliveryResult, ExceptionSafeAdapter, ProbeResult,  # noqa: E402
                           SessionAdapter, UnimplementedAdapter)
from adapters.fs_queue import FsQueueAdapter  # noqa: E402
from adapters.null import NullAdapter  # noqa: E402

ADAPTERS_DIR = BASE / "adapters"
PLATFORM_WORDS = ("orca", "zcode", "trae", "workbuddy", "mira", "dsh")
ROLE_TOKEN = re.compile(r"[A-Za-z0-9_-]+\Z")


def tree_snapshot(root: Path) -> dict[str, str]:
    """相对路径 → 内容 sha256（含 mtime 粗指纹由调用方单查），目录树全量。"""
    out: dict[str, str] = {}
    if not root.exists():
        return out
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
        elif p.is_dir():
            out[str(p.relative_to(root)) + "/"] = "dir"
    return out


def front_of(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    out: dict[str, str] = {}
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, _, v = line.partition(":")
                out[k.strip()] = v.strip().strip("'\"")
    return out


class FsSandbox(unittest.TestCase):
    """通用夹具：隔离 v1_root 到临时目录，safeio.V1_ROOT 打补丁（实盘零触碰）。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="v1ut_adapters_")
        self.root = Path(self._tmp.name)
        (self.root / "state").mkdir(parents=True, exist_ok=True)
        p = mock.patch.object(safeio, "V1_ROOT", self.root)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(self._tmp.cleanup)
        self.ad = FsQueueAdapter()  # 默认走打补丁后的 V1_ROOT
        self.dispatch = self.root / "state" / "dispatch"

    def deliver(self, role="dev", task_id="DS-DEV-901",
                pointer="/abs/path/派单-DS-DEV-901-开发.md", stage="dev", ad=None):
        return (ad or self.ad).deliver(role, task_id, pointer, stage)


class TestContract(FsSandbox):
    """§一.1/E2：契约对象与三通道基础行为。"""

    def test_delivery_result_fields(self):
        r = DeliveryResult(ok=True, channel="x")
        self.assertEqual((r.ok, r.channel, r.detail, r.retryable), (True, "x", "", True))

    def test_probe_status_whitelist(self):
        self.assertEqual(loader.DEFAULT_FALLBACK, "fs_queue")
        for st in ("alive", "needs_attention", "dead", "unknown"):
            self.assertEqual(ProbeResult(status=st).status, st)

    def test_null_semantics_and_no_write(self):
        """E2：链中只有 null 时 deliver ok、channel=null、文件树前后逐字节一致。"""
        before = tree_snapshot(self.root)
        r = NullAdapter().deliver("dev", "DS-DEV-901", "/x/y.md", "dev")
        self.assertEqual((r.ok, r.channel, r.detail), (True, "null", "noop"))
        self.assertEqual(NullAdapter().probe("dev"), ProbeResult(status="alive", detail="null"))
        self.assertEqual(tree_snapshot(self.root), before)

    def test_null_probe_alive(self):
        self.assertEqual(NullAdapter().probe("dev").status, "alive")

    def test_unimplemented_placeholder(self):
        """§一.5：未实现占位 deliver 恒 ok=False retryable=True，detail 指明归 318。"""
        ad = UnimplementedAdapter("some_app")
        r = ad.deliver("dev", "DS-DEV-901", "/x/y.md", "dev")
        self.assertEqual((r.ok, r.retryable), (False, True))
        self.assertIn("adapter not implemented (DS-DEV-318)", r.detail)
        self.assertEqual(ad.probe("dev").status, "unknown")

    def test_protocols_satisfied(self):
        for ad in (NullAdapter(), FsQueueAdapter(), UnimplementedAdapter("x")):
            self.assertIsInstance(ad, SessionAdapter)

    def test_exception_never_escapes(self):
        """§一.1 硬约束：适配器内异常一律转 DeliveryResult/ProbeResult，不得抛给调用方。"""
        class Boom(ExceptionSafeAdapter):
            name = "boom"

            def _deliver(self, *a):
                raise RuntimeError("内部炸了")

            def _probe(self, *a):
                raise RuntimeError("内部炸了")
        ad = Boom()
        r = ad.deliver("dev", "T", "p", "dev")
        self.assertEqual((r.ok, r.retryable, r.channel), (False, True, "boom"))
        self.assertIn("RuntimeError", r.detail)
        self.assertEqual(ad.probe("dev").status, "unknown")

    def test_bad_probe_status_downgraded(self):
        class BadProbe(ExceptionSafeAdapter):
            name = "bad"

            def _probe(self, *a):
                return ProbeResult(status="nonsense")
        self.assertEqual(BadProbe().probe("dev").status, "unknown")


class TestFsQueue(FsSandbox):
    """§一.3：指针落盘、正文纪律、原子写、幂等、probe、路径守卫。"""

    def test_pointer_written(self):
        """E3：路径 state/dispatch/<role>/<task_id>.md；front-matter 五字段；正文一行指针说明。"""
        r = self.deliver()
        self.assertTrue(r.ok, r.detail)
        target = self.dispatch / "dev" / "DS-DEV-901.md"
        self.assertTrue(target.exists())
        fm = front_of(target)
        for k in ("task_id", "role", "stage", "pointer_path", "created_at"):
            self.assertIn(k, fm)
        self.assertEqual(fm["pointer_path"], "/abs/path/派单-DS-DEV-901-开发.md")
        self.assertRegex(fm["created_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        body = target.read_text(encoding="utf-8").split("---\n", 2)[2].strip()
        self.assertEqual(body, "请阅读任务单后执行；本文件由骨架投递，勿手改。")
        # 不变量 2：正文不含提示词/范围/判据类内容
        for word in ("提示词", "判据", "验收", "身份："):
            self.assertNotIn(word, body)

    def test_atomic_no_tmp_leftover(self):
        """E3：同目录临时文件 + os.replace，成功后不留 .tmp。"""
        self.deliver()
        self.assertEqual(list((self.dispatch / "dev").glob("*.tmp")), [])
        src = (ADAPTERS_DIR / "fs_queue.py").read_text(encoding="utf-8")
        self.assertIn("os.replace", src)

    def test_idempotent_same_triple(self):
        """E4：同 task_id+stage+pointer_path 连投两次，第二次不重写（mtime/内容不变）。"""
        r1 = self.deliver()
        target = self.dispatch / "dev" / "DS-DEV-901.md"
        m1, c1 = target.stat().st_mtime_ns, target.read_bytes()
        self.assertIn("unchanged", self.deliver().detail)
        self.assertEqual((target.stat().st_mtime_ns, target.read_bytes()), (m1, c1))
        self.assertTrue(r1.ok)

    def test_stage_update_same_file(self):
        """E4：stage 变化 → 更新同一文件，不产生第二份；created_at 保留首投值。"""
        self.deliver(stage="dev")
        target = self.dispatch / "dev" / "DS-DEV-901.md"
        created0 = front_of(target)["created_at"]
        r = self.deliver(stage="pm-review")
        self.assertTrue(r.ok)
        fm = front_of(target)
        self.assertEqual(fm["stage"], "pm-review")
        self.assertEqual(fm["created_at"], created0)
        files = sorted(p.name for p in (self.dispatch / "dev").iterdir())
        self.assertEqual(files, ["DS-DEV-901.md"])

    def test_probe_counts_pending(self):
        self.deliver(task_id="DS-DEV-901")
        self.deliver(task_id="DS-DEV-902")
        p = self.ad.probe("dev")
        self.assertEqual(p.status, "alive")
        self.assertEqual(p.detail, "2")

    def test_path_guard_rejects(self):
        """E3/R6：role 含 ../、绝对路径，task_id 含 /、空、非法字符 → 拒且零落盘。"""
        for role in ("../x", "/tmp/x", "a\\b", "d.v", "", "dev/x"):
            r = self.deliver(role=role)
            self.assertFalse(r.ok, f"role={role!r} 应被拒")
            self.assertFalse(r.retryable)
        for tid in ("a/b", "..", "", "a\\b"):
            r = self.deliver(task_id=tid)
            self.assertFalse(r.ok, f"task_id={tid!r} 应被拒")
            self.assertFalse(r.retryable)
        # 全程没有任何文件落在 dispatch 之外 / dispatch 未被守卫拒绝的调用创建
        self.assertFalse(self.dispatch.exists())

    def test_root_escape_still_contained(self):
        """root 被注入为奇怪路径时，目标仍必须在 dispatch 下（解析后 containment）。"""
        weird = FsQueueAdapter(v1_root=self.root / ".." / self.root.name)
        r = weird.deliver("dev", "DS-DEV-901", "p", "dev")
        self.assertTrue(r.ok, r.detail)
        rp = (weird.dispatch_dir / "dev" / "DS-DEV-901.md").resolve()
        self.assertIn("state/dispatch/dev/DS-DEV-901.md", str(rp))


class TestWriteGuard(FsSandbox):
    """R1/R2：DONE_* 代写被 safeio 拒绝并留痕；tasks/、state/hold/ 全程不动。"""

    def test_done_name_blocked_and_logged(self):
        """R1 证据：任何写 DONE_* 的路径（含经适配器名空间）被 guard 拒绝 + violations.jsonl 留痕。"""
        viol = self.root / "state" / "violations.jsonl"
        self.assertFalse(viol.exists())
        r = self.deliver(task_id="DONE_DS-FAKE")  # task_id 过 token 正则，但文件名以 DONE_ 起头
        self.assertFalse(r.ok, "DONE_* 文件名不得放行")
        self.assertFalse(r.retryable)
        self.assertTrue(viol.exists(), "违规尝试必须留痕")
        last = json.loads(viol.read_text(encoding="utf-8").splitlines()[-1])
        self.assertIn("DONE", last["guard"])
        self.assertFalse((self.dispatch / "dev" / "DONE_DS-FAKE.md").exists())

    def test_tasks_and_hold_untouched(self):
        """R2：deliver 前后 tasks/ 与 state/hold/ 字节级不变。"""
        for d in ("tasks/check", "state/hold", "state"):
            (self.root / d).mkdir(parents=True, exist_ok=True)
        (self.root / "tasks" / "check" / "DS-DEV-901.json").write_text('{"a":1}', encoding="utf-8")
        (self.root / "state" / "hold" / "DS-DEV-901.md").write_text("hold\n", encoding="utf-8")
        before_tasks = tree_snapshot(self.root / "tasks")
        before_hold = tree_snapshot(self.root / "state" / "hold")
        self.assertTrue(self.deliver().ok)
        self.assertEqual(tree_snapshot(self.root / "tasks"), before_tasks)
        self.assertEqual(tree_snapshot(self.root / "state" / "hold"), before_hold)

    def test_no_done_code_path_in_adapters(self):
        """R1 静态面：适配器源码不存在写回执文件（DONE_*）的代码路径字样与调用。"""
        for f in ("base.py", "null.py", "fs_queue.py", "loader.py", "__init__.py"):
            src = (ADAPTERS_DIR / f).read_text(encoding="utf-8").lower()
            self.assertNotIn("done_", src, f)

    def test_no_platform_names_no_abs_paths(self):
        """E7/R7 静态面：四个适配器实现文件不含平台专名、绝对家目录路径与 ~；
        只用标准库 + 既有 pyyaml；不用 subprocess。"""
        for f in ("base.py", "null.py", "fs_queue.py", "loader.py"):
            src = (ADAPTERS_DIR / f).read_text(encoding="utf-8")
            low = src.lower()
            for w in PLATFORM_WORDS:
                self.assertNotIn(w, low, f"{f} 含平台专名 {w}")
            self.assertNotIn("/home/", src, f)
            self.assertNotIn("~", src, f)
            self.assertNotIn("subprocess", low, f)
            self.assertNotIn("requests", low, f)


class TestLoader(unittest.TestCase):
    """§一.4/E5/E6 + R3/R4/R5：配置加载与降级语义。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="v1ut_loader_")
        self.root = Path(self._tmp.name)
        self.cfg = self.root / "agents.yaml"
        self.reg = self.root / "agents_runtime.json"
        self.addCleanup(self._tmp.cleanup)

    def chain(self, role="dev", yaml_text=None, registry=None, env=None):
        if yaml_text is not None:
            self.cfg.write_text(yaml_text, encoding="utf-8")
        if registry is not None:
            self.reg.write_text(registry, encoding="utf-8")
        return loader.load_chain(role, config_path=self.cfg, runtime_path=self.reg,
                                 env=env if env is not None else {})

    def types_of(self, chain):
        return [a.adapter_type if isinstance(a, UnimplementedAdapter) else a.name
                for a in chain]

    def test_normal_chain(self):
        """正常配置（env 已定义）：zcode_app（DS-DEV-318 起为真实类）→ fs_queue；链尾不重复。"""
        ch, warns = self.chain(yaml_text=(
            "roles:\n"
            "  dev:\n"
            "    adapters:\n"
            "      - {type: zcode_app, session: \"${FT_DEV_SESSION}\"}\n"
            "      - {type: fs_queue}\n"
            "fallback: fs_queue\n"), env={"FT_DEV_SESSION": "sess_abc"})
        self.assertEqual(self.types_of(ch), ["zcode_app", "fs_queue"])
        self.assertNotIsInstance(ch[0], UnimplementedAdapter)
        self.assertEqual(ch[0].name, "zcode_app")
        self.assertEqual(warns, [])

    def test_missing_yaml(self):
        """E5/R4：yaml 缺失 → 不抛异常，落 fs_queue，告警可读。"""
        ch, warns = self.chain()
        self.assertEqual(self.types_of(ch), ["fs_queue"])
        self.assertTrue(any("缺失" in w for w in warns), warns)

    def test_broken_yaml(self):
        ch, warns = self.chain(yaml_text="roles: [ { 坏语法")
        self.assertEqual(self.types_of(ch), ["fs_queue"])
        self.assertTrue(any("解析失败" in w for w in warns), warns)

    def test_env_undefined(self):
        """E5/R5：${VAR} 未定义 → 跳过该适配器并告警，绝不把字面 ${VAR} 当会话标识。"""
        ch, warns = self.chain(yaml_text=(
            "roles:\n"
            "  dev:\n"
            "    adapters:\n"
            "      - {type: zcode_app, session: \"${FT_NO_SUCH}\"}\n"), env={})
        self.assertEqual(self.types_of(ch), ["fs_queue"])
        self.assertTrue(any("FT_NO_SUCH" in w and "未定义" in w for w in warns), warns)
        for a in ch:
            self.assertNotIn("${", getattr(a, "_session", "") or "")

    def test_secret_literal_hex_rejected(self):
        """R3/E5：字面 40 位 hex → 判非法告警，该条不进入链。"""
        ch, warns = self.chain(yaml_text=(
            "roles:\n"
            "  dev:\n"
            "    adapters:\n"
            "      - {type: zcode_app, session: \"0123456789abcdef0123456789abcdef01234567\"}\n"
            "      - {type: fs_queue}\n"))
        self.assertEqual(self.types_of(ch), ["fs_queue"])
        self.assertTrue(any("密钥" in w for w in warns), warns)

    def test_secret_keyvalue_rejected(self):
        """R3：含 token/secret/key= 的字面值判非法。"""
        for s in ("token=abc123", "SECRET", "my_key=1"):
            ch, warns = self.chain(yaml_text=(
                "roles:\n"
                "  dev:\n"
                "    adapters:\n"
                f"      - {{type: zcode_app, session: \"{s}\"}}\n"
                "      - {type: fs_queue}\n"))
            self.assertEqual(self.types_of(ch), ["fs_queue"], s)
            self.assertTrue(any("密钥" in w or "判非法" in w for w in warns), (s, warns))

    def test_plain_literal_rejected(self):
        """session 只允许 ${ENV_NAME} 形式——普通字面值同样判非法（不变量 5）。"""
        ch, warns = self.chain(yaml_text=(
            "roles:\n"
            "  dev:\n"
            "    adapters:\n"
            "      - {type: zcode_app, session: \"sess_literal_id\"}\n"
            "      - {type: fs_queue}\n"))
        self.assertEqual(self.types_of(ch), ["fs_queue"])
        self.assertTrue(any("${" in w or "ENV" in w for w in warns), warns)

    def test_runtime_registry_beats_yaml(self):
        """E6 优先级 1：env 未定义但注册表在 → 注册表 session 生效。"""
        ch, warns = self.chain(
            yaml_text=("roles:\n  dev:\n    adapters:\n"
                       "      - {type: zcode_app, session: \"${FT_DEV_SESSION}\"}\n"),
            registry='{"dev": {"zcode_app": "sess_runtime"}}', env={})
        self.assertEqual(self.types_of(ch), ["zcode_app", "fs_queue"])

    def test_registry_override_value_used(self):
        """E6：注册表值优先于 env 展开值（直接断言解析层）。"""
        warns: list[str] = []
        ok, sess = loader._resolve_session(
            {"session": "${FT_DEV_SESSION}"}, "zcode_app", "dev",
            {"dev": {"zcode_app": "sess_runtime"}}, {"FT_DEV_SESSION": "sess_env"}, warns)
        self.assertEqual((ok, sess), (True, "sess_runtime"))
        ok2, sess2 = loader._resolve_session(
            {"session": "${FT_DEV_SESSION}"}, "zcode_app", "dev",
            {}, {"FT_DEV_SESSION": "sess_env"}, warns)
        self.assertEqual((ok2, sess2), (True, "sess_env"))

    def test_registry_corrupt_falls_back_yaml(self):
        """E6：注册表损坏 → 告警 + 回落 yaml 展开，不影响链。"""
        ch, warns = self.chain(
            yaml_text=("roles:\n  dev:\n    adapters:\n"
                       "      - {type: zcode_app, session: \"${FT_DEV_SESSION}\"}\n"),
            registry="{坏json", env={"FT_DEV_SESSION": "sess_abc"})
        self.assertEqual(self.types_of(ch), ["zcode_app", "fs_queue"])
        self.assertTrue(any("注册表" in w for w in warns), warns)

    def test_registry_missing_all_fallback(self):
        """E6 末端：角色无配置、注册表无 → fs_queue。"""
        ch, warns = self.chain(role="nope", yaml_text="roles: {}\nfallback: fs_queue\n")
        self.assertEqual(self.types_of(ch), ["fs_queue"])
        self.assertTrue(any("nope" in w for w in warns), warns)

    def test_chain_always_ends_fallback(self):
        ch, _ = self.chain(yaml_text="roles:\n  dev:\n    adapters: []\nfallback: fs_queue\n")
        self.assertEqual(self.types_of(ch)[-1], "fs_queue")

    def test_real_config_file_loads(self):
        """本单交付的 config/agents.yaml：七角色齐、全 env 形式、链尾 fs_queue。

        DS-DEV-330 P1-1 起 pm/dev/qa 链中段注册 orca_cli（PM-1382 白名单授权：
        守卫断言按 zcode_* + orca_cli 扩展，强度不降）。
        """
        real = BASE / "config" / "agents.yaml"
        env = {f"FT_{r.upper()}_SESSION": f"sess_{r}"
               for r in ("pm", "dev", "qa", "ar", "de", "guardian", "supervisor")}
        env.update({f"FT_{r.upper()}_ORCA_SESSION": f"orca_{r}"
                    for r in ("pm", "dev", "qa")})
        env["ORCA_BIN"] = "orca-ide"
        for role, expect in (("pm", ["zcode_oneshot", "zcode_app", "orca_cli", "fs_queue"]),
                             # DS-DEV-356 E1：dev 链按派单字面恢复为三项（PM-1519 实删三行含
                             # dev orca_cli；补不补第四行待 PM 裁定，本单不擅自扩范围）
                             ("dev", ["zcode_oneshot", "zcode_app", "fs_queue"]),
                             # DS-DEV-727：qa 链首插 codebuddy_oneshot（灰度，删本行即回滚）
                             ("qa", ["codebuddy_oneshot", "zcode_oneshot", "zcode_app", "orca_cli", "fs_queue"]),
                             # DS-DEV-357 D9（PM-1569 R7）：ar/guardian/supervisor 补
                             # zcode_oneshot 兜底（[zcode_app, zcode_oneshot, fs_queue]）
                             # DS-DEV-361 M2（PM-1610 · AR-077 A6/A8）：ar 属 worker，
                             #   链首改 oneshot 随用随建，app 降为可选兜底。
                             ("ar", ["zcode_oneshot", "zcode_app", "fs_queue"]),
                             ("de", ["zcode_oneshot", "zcode_app", "fs_queue"]),
                             ("guardian", ["zcode_app", "zcode_oneshot", "fs_queue"]),
                             ("supervisor", ["zcode_app", "zcode_oneshot", "fs_queue"])):
            ch, warns = loader.load_chain(role, config_path=real,
                                          runtime_path=self.reg, env=env)
            self.assertEqual(self.types_of(ch), expect, role)
            self.assertEqual(warns, [], (role, warns))
        wk, _ = loader.load_wakeup(config_path=real)
        self.assertEqual(wk, dict(loader.DEFAULT_WAKEUP))

    def test_wakeup_defaults(self):
        wk, warns = loader.load_wakeup(config_path=self.root / "不存在.yaml")
        self.assertEqual(wk, dict(loader.DEFAULT_WAKEUP))
        self.assertTrue(any("缺失" in w for w in warns), warns)

    def test_load_chain_never_raises(self):
        """失败语义：任意坏输入组合都不向调用方抛异常。"""
        weird = self.root / "weird.yaml"
        weird.write_bytes(b"\xff\xfe bad bytes for utf-8 yaml")
        try:
            ch, warns = loader.load_chain("dev", config_path=weird,
                                          runtime_path=self.reg, env={})
            self.assertEqual(self.types_of(ch), ["fs_queue"])
            self.assertTrue(warns)
        except Exception as exc:  # noqa: BLE001
            self.fail(f"load_chain 抛异常：{exc!r}")


class _E2EBase(unittest.TestCase):
    """E10 夹具沙箱：fs_queue 投递 → 假 watcher → v1bridge 校验接受。

    隔离方式同 tests/test_min_loop_contract.py：全部模块级路径常量打补丁，
    实盘 tasks/state/sessions 零触碰。
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="v1ut_e2e_")
        self.root = Path(self._tmp.name)
        for d in ("tasks/inbox", "tasks/check", "tasks/dev", "tasks/pm-review",
                  "tasks/test", "tasks/test-review", "tasks/done", "tasks/rejected",
                  "state/hold", "state/done_inbox", "state/receipts",
                  "sessions/dev", "sessions/qa", "sessions/pm", "虚拟团队/流转"):
            (self.root / d).mkdir(parents=True, exist_ok=True)
        patches = [
            mock.patch.object(safeio, "V1_ROOT", self.root),
            mock.patch.object(orchestrator, "V1_ROOT", self.root),
            mock.patch.object(orchestrator, "TASKS", self.root / "tasks"),
            mock.patch.object(orchestrator, "STATE", self.root / "state"),
            mock.patch.object(orchestrator, "HOLD", self.root / "state" / "hold"),
            mock.patch.object(orchestrator, "SESSIONS", self.root / "sessions"),
            mock.patch.object(v1bridge, "SESSIONS", self.root / "sessions"),
            mock.patch.object(v1bridge, "STATE", self.root / "state"),
            mock.patch.object(v1bridge, "TASKS", self.root / "tasks"),
            mock.patch.object(v1bridge, "V1_ROOT", self.root),
            # D5/D7：交付件查找走 three_read.AUTHORITY["flow"]，rebind 到沙箱流转区
            mock.patch.object(three_read, "AUTHORITY",
                              {**three_read.AUTHORITY,
                               "flow": self.root / "虚拟团队" / "流转"}),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self._tmp.cleanup)
        self.tid = "DS-DEV-901"

    def make_task_card(self, pending_stage="dev"):
        pending = time.time()
        task = {"task_id": self.tid, "index_row": 9901, "role": "DEV", "line": "DS",
                "title": "样例", "state": pending_stage, "pm_step": None,
                "created_at": "2026-12-13T00:00:00Z", "history": [],
                "pending_at": {pending_stage: pending}}
        return task

    def fake_watcher(self, pointer: Path):
        """假执行方：读指针 → 按其 task_id/role 在 sessions/<role>/ 写回执（执行方自落盘）。"""
        fm = front_of(pointer)
        role_dir = self.root / "sessions" / fm["role"]
        done = role_dir / f"DONE_{fm['task_id']}.md"
        time.sleep(0.01)  # 保证 mtime 严格晚于 PENDING 登记
        done.write_text("---\n"
                        f"task_id: {fm['task_id']}\n"
                        f"role: {fm['role']}\n"
                        "at: 2026-12-13T00:00:00Z\n"
                        "---\n\n已完成，见交付件。\n", encoding="utf-8")
        return done


class TestEndToEnd(_E2EBase):
    def test_e10_full_loop_accept(self):
        """E10：deliver 指针 → watcher 写 DONE → v1bridge 三项校验（单号/角色自证/mtime）通过。"""
        task = self.make_task_card("dev")
        # D5 落盘闸门：交付件必须在案且 >200B（C-6：防「假回执/占位件」混过收取）
        (self.root / "虚拟团队" / "流转" / f"交付-{self.tid}-开发.md").write_text(
            "# 交付：夹具\n\n" + "x" * 400, encoding="utf-8")
        ad = FsQueueAdapter()
        r = ad.deliver("dev", self.tid, "/abs/派单-DS-DEV-901-开发.md", "dev")
        self.assertTrue(r.ok, r.detail)
        pointer = self.root / "state" / "dispatch" / "dev" / f"{self.tid}.md"
        self.assertTrue(pointer.exists())
        self.fake_watcher(pointer)
        verdict, info = v1bridge.collect(task)
        self.assertEqual(verdict, "accepted", info)
        inbox = self.root / "state" / "done_inbox" / f"{self.tid}__dev.json"
        self.assertTrue(inbox.exists())

    def test_e10_wrong_role_dir_rejected(self):
        """角色自证：watcher 若把回执投错角色目录，v1bridge 必须拒收（错投不当作交付）。"""
        task = self.make_task_card("dev")
        ad = FsQueueAdapter()
        self.assertTrue(ad.deliver("dev", self.tid, "/abs/x.md", "dev").ok)
        pointer = self.root / "state" / "dispatch" / "dev" / f"{self.tid}.md"
        fm = front_of(pointer)
        done = self.root / "sessions" / "qa" / f"DONE_{fm['task_id']}.md"
        time.sleep(0.01)
        done.write_text(f"---\ntask_id: {fm['task_id']}\nrole: qa\n---\n\nx\n",
                        encoding="utf-8")
        verdict, info = v1bridge.collect(task)
        self.assertEqual(verdict, "rejected", "错投目录必须拒收")
        self.assertTrue(any("sessions" in x or "目录" in x for x in info["reasons"]), info)

    def test_e10_missing_pending_epoch_rejected(self):
        """mtime 时序不可证（无 PENDING 登记）→ 拒收，不默认放行。"""
        task = self.make_task_card("dev")
        task["pending_at"] = {}
        ad = FsQueueAdapter()
        self.assertTrue(ad.deliver("dev", self.tid, "/abs/x.md", "dev").ok)
        pointer = self.root / "state" / "dispatch" / "dev" / f"{self.tid}.md"
        self.fake_watcher(pointer)
        verdict, _info = v1bridge.collect(task)
        self.assertEqual(verdict, "rejected")


class TestZeroPlatformRegression(_E2EBase):
    """E9：新增适配器包不进入核心 import 链；核心四入口在夹具上退出码与基线一致。"""

    CORE = ("orchestrator.py", "v1bridge.py", "state_map.py",
            "sign_gate.py", "three_read.py", "heartbeat.py")

    def test_core_does_not_import_adapters(self):
        for f in self.CORE:
            src = (BASE / f).read_text(encoding="utf-8")
            self.assertNotIn("adapters", src, f"核心文件 {f} 不应引用适配层")

    def test_core_files_untouched_by_this_task(self):
        """R8/E8 机械面：核心六文件与 proto/ 在本 worktree 相对基线零改动（git 面另证）。"""
        diff = subprocess.run(
            ["git", "diff", "--name-only", "HEAD", "--", *self.CORE, "orchestrator/proto/"],
            cwd=str(BASE.parent), capture_output=True, text=True)
        if diff.returncode == 0:  # worktree 内可跑；非 git 环境跳过（交付件另有 git 证据）
            self.assertEqual(diff.stdout.strip(), "", f"核心文件被改动：{diff.stdout}")

    def _run(self, cmd: str, only=None):
        a = argparse.Namespace(cmd=cmd, only=only, id="DS-DEV-901",
                               who="pm", step=None, reason="", back_to=None, verdict=None)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            rc = {"advance": orchestrator.cmd_advance, "board": orchestrator.cmd_board,
                   "selfcheck": orchestrator.cmd_selfcheck,
                   "sign": orchestrator.cmd_sign}[cmd](a)
        return rc, out.getvalue()

    def test_board_selfcheck_advance_sign_codes(self):
        """空夹具：board=0，selfcheck=0，advance=0（无任务空转），sign 无卡=2——与基线口径一致。"""
        self.assertEqual(self._run("board")[0], 0)
        self.assertEqual(self._run("selfcheck")[0], 0)
        self.assertEqual(self._run("advance")[0], 0)
        self.assertEqual(self._run("sign")[0], 2)

    def test_advance_only_missing_card_zero(self):
        self.assertEqual(self._run("advance", only="DS-DEV-999")[0], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
