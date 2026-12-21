#!/usr/bin/env python3
"""一次性修复脚本：还原 2026-12-17 12:24 被 `git checkout --` 误撤的两行索引。

事故经过：
  12:24 执行 `git checkout -- 虚拟团队/流转/00-任务闭环索引.md` 时，该文件有 2 行
  未提交的追加行（#665 DS-DEV-339、#666 DS-DEV-340），被回退到 HEAD 态。
  恢复依据：
    - state/hold/DS-DEV-339.md（06:40Z 快照）+ state/hold/DS-DEV-340.md（11:00Z 快照）
      的 index 快照（row_head / status_word / remark）
    - 虚拟团队/05-台账.md 未提交 diff 中的 回合 PM-1429 / PM-1430 / PM-1432
      （决定 #665 终态=复核通过、#666 终态=执行中）
  恢复后状态与 12:20 cron run 的三读结果一致（12:20 仍读到两行，且
  DS-DEV-340 因「已派发(1) ≠ 台账证据级 2」被 hold）。
"""
import re
import sys

INDEX = "虚拟团队/流转/00-任务闭环索引.md"

ROW_665 = (
    '| **665** | **DS-DEV-339**（zcode_app 适配器 ENV_RE 常量未定义致全角色投递静默降级 '
    'fs_queue → 开发，R11 适用（适配器常量 + 回归测试），P1） | **复核通过** | '
    '【PM-1428 派单 · PM-1429 PM 直接应用修复】用户 2026-12-16 点名「没见到开发在工作中，'
    '投递还是没有成功吧」；PM 实测：`load_chain(\'dev\', probe_alive=False)[0][0].probe(\'dev\')` '
    '返回 `ProbeResult(status=\'unknown\', detail="NameError: name \'ENV_RE\' is not defined")`，'
    '内存注入该常量后 probe 返回 `alive/idle` → dev 会话健康、故障纯在代码；'
    '根因=`zcode_app.py:272` 使用 ENV_RE 但全模块未定义（`loader.py:51`/`orca_cli.py:33`/'
    '`zcode_cli.py:33` 均有定义，唯此文件漏），`_expand` 在 `_resolve_binary`(L447) 被调用；'
    '测试未抓到因 `test_e7_real_class_and_binary` 用 `probe_alive=False` 且 binary 保持字面值。'
    '修复=PM 直接应用 2 行（`import re` + `_ENV_RE = re.compile(...)`）；'
    '实测 `_expand(\'${ZCODE_BIN}\')` 正确解析、正则匹配 `${FT_DEV_SESSION}` group(1)=`FT_DEV_SESSION`；'
    '全量 247/247 OK（两次连跑）；patch_md5=8b2912b5a9b94b5988db4dcd48b997b8、'
    'patch_sha256=c9d3f8d605fe2a3cd7aa9cc5245b232099646859f482aee19cd1c1d12496a44f；'
    '投递链 dev probe `alive/idle`，fs_queue 降级解除；【PM-1430 复核通过】DS-QA-316 独立复核 PASS '
    '（`复核报告-DS-QA-316-独立复核-DS-DEV-339-测试质量.md` mtime 2026-12-17 06:31，'
    '独立 worktree 亲跑）；全链条实证：指针消息 → 投递至 QA 会话（channel=zcode_app）→ QA 被唤醒 → PASS → '
    'DONE 回执落盘 `state/receipts/DONE_DS-DEV-339.md`，ENV_RE 修复后「投递→唤醒→执行→回执」闭环首次跑通；'
    '生产 probe 四角色 `alive/idle`；索引 #665 由 结案 → 复核通过；结案预取 PM-1431 |'
)

ROW_666 = (
    '| **666** | **DS-DEV-340**（wakeup 角色路由修复：`resolve_role` 仅按卡片状态目录 STATE_ROLE '
    '映射（check→dev、dev→dev），忽略卡片 `role` 字段，致 DE/AR/QA 线单投递指针被误投到 dev 会话，'
    'DE/AR 线单零自动流转案例（用户点名「没见到完整闭环自动流转」根因之一）→ 开发，R11 适用（适配器路由 + '
    '回归测试），P1） | **执行中** |【PM-1432 派单】用户 2026-12-17 点名「没见到一例从派单到结案完整闭环的'
    '自动流转」；PM 实测定位：DS-DE-296 卡片 `role=DE`、`advance` 已正确写 `sessions/de/PENDING_DS-DE-296.md`，'
    '但 `wakeup.jsonl` 中 22 条 DS-DE-296 投递全为 `role=dev`、零 `role=de`，DE 会话从未被真实唤醒；'
    '根因=`wakeup.resolve_role` 用 `STATE_ROLE[card_state]` 忽略卡片 `role`，与 `v1bridge.expected_role` 分歧；'
    '修复=`check/dev` 阶段取卡片 `role` 小写（DE→de、AR→ar、QA→qa、DEV→dev），`test`→qa、'
    '`pm-review/test-review`→pm 不变；补回归测试 `test_role_routed_from_card_role_not_state_dir`；'
    'R11 预取 DS-QA-317；派单 `流转/派单-DS-DEV-340-wakeup角色路由按卡片role解析-开发.md`；'
    '【PM-1432】骨架 create → advance → wakeup 实测投递 de/dev 角色 '
    '【PM-1433 恢复+同步（本会话）：12:24 误 checkout 回退两行后按 hold 快照与台账重建；'
    '索引 status 由 已派发 改为 执行中，与台账证据级 2（DEV-088 "交付"）对齐；'
    'drift hold 解除，三读 ok】 |'
)


def main() -> int:
    text = open(INDEX, encoding="utf-8").read()
    lines = text.split("\n")

    # 定位 row 664（存在）与插入点（664 之后、策略线节之前）
    idx_664 = next((i for i, l in enumerate(lines) if l.startswith("| **664**")), None)
    if idx_664 is None:
        print("ERR: row 664 not found", file=sys.stderr)
        return 1

    # 664 的备注列换行，所以找到 664 所在行后继续扫到「策略线」节头，
    # 插入点 = 节头之前的最后一个空行（无前一行则直接插在 664 行后）。
    boundary = next(
        (i for i in range(idx_664 + 1, len(lines)) if lines[i].startswith("## 策略线任务表")),
        len(lines),
    )
    insert_at = boundary
    for i in range(boundary - 1, idx_664, -1):
        if lines[i].strip() == "":
            insert_at = i
            break

    lines.insert(insert_at, ROW_665)
    lines.insert(insert_at + 1, ROW_666)

    open(INDEX, "w", encoding="utf-8").write("\n".join(lines))
    print(f"OK: inserted rows 665 & 666 at line {insert_at + 1}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
