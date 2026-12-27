# T13 PASS（签名 / 兼容 / 编译）

- `poll_role` 签名未变（`queue_monitor.py:222`）：
  `def poll_role(role: str, q: qt.Queue, repo_root: Path, *, content: str | None = None) -> dict`
- `ensure_pending` 仅新增关键字参数 `bridge: bool = True`（默认 True，旧调用语义不变）；
  仅 D-2 分支传 `bridge=False`。
- `queue_ticket` 子命令与参数未变（`issue/claim/return/expire/seal`）；新增仅内部 helper
  `_session_claimant` / `_write_void` / `_card_stage`。
- `python -m py_compile` 五文件 rc=0：
  `scripts/queue_monitor.py`、`scripts/queue_ticket.py`、`orchestrator/v1/orchestrator.py`、
  `scripts/test_dev361_unit.py`、`scripts/queue_sandbox_t713.py`
