# HOLD：DS-DEV-339（索引 #665）

- 时间：2026-12-22T09:45:12Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 读② 台账无该单任何结论回合，索引却标「结案」（无依据）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 665,
    "section": "DS",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-339**（zcode_app 适配器 ENV_RE 常量未定义致全角色投递静默降级 fs_queue",
    "remark": "【PM-1428 派单 · PM-1429 PM 直接应用修复】用户 2026-12-16 点名「没见到开发在工作中，投递还是没有成功吧」；PM 实测：`load_chain('dev', probe_alive=False)[0][0].probe('dev')` 返回 `ProbeResult(status='unknown', detail=\"NameError: name 'ENV_RE' is not defined\")`，内存注入该常量后 probe 返回 `alive/idle` → dev 会话健康、故障纯在代码；根因=`zcode_app.py:272` 使用 ENV_RE 但全模块未定义（`loader.py:51`/`orca_cli.py:33`/`zcode_cli.py:33` 均有定义，唯此文件漏），`_expand` 在 `_resolve_binary`(L447) 被调用；测试未抓到因 `test_e7_real_class_and_binary` 用 `probe_alive=False` 且 binary 保持字面值。修复=PM 直接应用 2 行（`import re` + `_ENV_RE = re.compile(...)`）；实测 `_expand('${ZCODE_BIN}')` 正确解析、正则匹配 `${FT_DEV_SESSION}` group(1)=`FT_DEV_SESSION`；全量 247/247 OK（两次连跑）；patch_md5=8b2912b5a9b94b5988db4dcd48b997b8、patch_sha256=c9d3f8d605fe2a3cd7aa9cc5245b232099646859f482aee19cd1c1d12496a44f；投递链 dev probe `alive/idle`，fs_queue 降级解除；【PM-1430 复核通过】DS-QA-316 独立复核 PASS （`复核报告-DS-QA-316-独立复核-DS-DEV-339-测试质量.md` mtime 2026-12-17 06:31，独立 worktree 亲跑）；全链条实证：指针消息 → 投递至 QA 会话（channel=zcode_app）→ QA 被唤醒 → PASS → DONE 回执落盘 `state/receipts/DONE_DS-DEV-339.md`，ENV_RE 修复后「投递→唤醒→执行→回执」闭环首次跑通；生产 probe 四角色 `alive/idle`；索引 #665 由 结案 → 复核通过（PM-1430 时 close 未签故暂降）；PM-1446 补记结案（对齐已签 close_review_passed@12-16 22:39Z，预取号 PM-1431 未落）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-339",
    "rounds_mentioning": 0,
    "evidence_level": null,
    "judged_rounds": [],
    "subject_rounds": [],
    "peak_level": null,
    "last_judged_round": null,
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-339",
    "deliverables": [
      {
        "name": "交付-DS-DEV-339-zcode_app适配器ENV_RE修复-开发.md",
        "mtime": "2026-12-16T22:29:09Z",
        "epoch": 1797460149.7136242,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-316-独立复核-DS-DEV-339-测试质量.md",
        "mtime": "2026-12-16T22:31:27Z",
        "epoch": 1797460287.0122516,
        "qa_order": "DS-QA-316",
        "order_timing": "no_order_file"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
