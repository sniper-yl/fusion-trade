#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-257 · 消费面扫描（src/web/scripts 三档 + 伪引用排除）

产出 data/dsde257/consumer_matrix.json：每表三档引用计数 + LIVE/DORMANT/META 判定原料。
读法：SELECT/FROM 读点；INSERT/UPDATE/DELETE/REPLACE/CREATE 写点。
伪引用排除：读点文件与写点文件相同 → 不计为真实消费者。
只读扫描，不连库、不写库。
"""
import json
import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "dsde257"
OUT.mkdir(parents=True, exist_ok=True)

# 扫描目标池（跳过 dist/node_modules/__pycache__/.venv）
SCANS = {
    "src": ROOT / "src",
    "web": ROOT / "web",
    "scripts": ROOT / "scripts",
}
SKIP_DIR = {"dist", "node_modules", "__pycache__", ".venv", ".git", "build"}

# 表名清单：来自 db survey（data/dsde257/_table_survey.json 的 55 表 + 修正）
TABLES = [
    "announcement_raw", "backtest_equity", "backtest_results", "backtest_trades",
    "backtest_unfilled", "concept_block", "concept_membership", "custom_factor_registry",
    "daily_market_cap", "data_source_registry", "dirty_data_ledger", "etl_run_log",
    "etl_state", "factor_pool_scale", "factor_validation_results", "ft_column_comment",
    "industry_tree", "macro_indicator", "market_judgement", "market_snapshot",
    "position_snapshot", "quality_ledger", "selection_results", "share_capital",
    "signals", "sqlite_sequence", "stock_consensus_eps", "stock_daily",
    "stock_disclosure_schedule", "stock_dzjy_detail", "stock_dzjy_factor",
    "stock_gdhq_change", "stock_industry", "stock_l4_fund_flow_eastmoney",
    "stock_lhb_detail", "stock_lhb_hm_map", "stock_lhb_inst_portrait_daily",
    "stock_lhb_seat", "stock_lhb_seat_alias", "stock_lhb_seat_label_dict",
    "stock_lianban", "stock_limit_up", "stock_meta", "stock_st_history",
    "stock_st_period", "stock_xdxr_event", "stock_yjkb_report", "stock_yjyg_report",
    "stock_zhaaban", "strategy_iteration_count", "trade_abandoned", "trade_calendar",
    "trade_log", "universe_snapshot", "zs_index",
]

READ_PAT = re.compile(r"\b(SELECT|FROM|JOIN)\b\s+[\"'`]?({})\b".format("|".join(re.escape(t) for t in TABLES)), re.IGNORECASE)
WRITE_PAT = re.compile(r"\b(INSERT\s+INTO|UPDATE|DELETE\s+FROM|REPLACE\s+INTO|CREATE\s+TABLE(?:\s+IF\s+NOT\s+EXISTS)?)\s+[\"'`]?({})\b".format("|".join(re.escape(t) for t in TABLES)), re.IGNORECASE)
# SQL 字符串整体里出现表名也计（兼容 f-string / 变量拼 SQL）
SQL_MENTION = re.compile(r"\b({})\b".format("|".join(re.escape(t) for t in TABLES)))


def scan_pool(pool_name, base: Path):
    """返回 {table: {'read': set(files), 'write': set(files), 'read_lines': {}, 'write_lines': {}}}"""
    res = {}
    if not base.exists():
        return res
    for p in base.rglob("*"):
        if not p.is_file() or p.suffix not in (".py", ".ts", ".tsx", ".js", ".jsx", ".yaml", ".yml", ".md"):
            continue
        if any(part in SKIP_DIR for part in p.parts):
            continue
        # 排除明显非消费方的文档/测试命名（保留 tests 但单独标）
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        rel = str(p.relative_to(ROOT))
        for i, line in enumerate(text.splitlines(), 1):
            if not line.strip() or line.strip().startswith("#") or line.strip().startswith("//"):
                continue
            for t in TABLES:
                if not SQL_MENTION.search(line):
                    continue
                is_write = bool(WRITE_PAT.search(line))
                is_read = bool(READ_PAT.search(line))
                if not is_write and not is_read:
                    # 提及但不是明确读写语句（如注释外的字符串）→ 记 mention 归入 read 保守档
                    if SQL_MENTION.search(line):
                        is_read = True
                if not is_write and not is_read:
                    continue
                d = res.setdefault(t, {"read": {}, "write": {}})
                if is_write:
                    d["write"].setdefault(rel, []).append(i)
                if is_read:
                    d["read"].setdefault(rel, []).append(i)
    return res


def main():
    print("=== DS-DE-257 消费面扫描 ===", flush=True)
    t0 = time.time()
    matrix = {}
    for pool in ("src", "web", "scripts"):
        r = scan_pool(pool, SCANS[pool])
        print(f"[{pool}] 命中表数: {len(r)}", flush=True)
        for t, d in r.items():
            m = matrix.setdefault(t, {})
            m[pool] = {
                "read_files": sorted(d["read"].keys()),
                "write_files": sorted(d["write"].keys()),
                "read_refs": sum(len(v) for v in d["read"].values()),
                "write_refs": sum(len(v) for v in d["write"].values()),
            }
    # 伪引用排除：读点文件 ∈ 写点文件（同文件读写自写自读）→ 剔除该档读引用
    # 分文件级判断：read_files 中与 write_files 相同的文件不算真实消费
    pseudo_note = {}
    for t, pools in matrix.items():
        for pool, d in pools.items():
            real_read = [f for f in d["read_files"] if f not in set(d["write_files"])]
            pseudo = [f for f in d["read_files"] if f in set(d["write_files"])]
            if pseudo:
                pseudo_note.setdefault(t, {})[pool] = pseudo
            d["real_read_files"] = real_read
            d["pseudo_read_files"] = pseudo
    for t, pools in matrix.items():
        pools["_pseudo"] = pseudo_note.get(t, {})

    out_path = OUT / "consumer_matrix.json"
    out_path.write_text(json.dumps(matrix, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[done] {len(matrix)} 表 → {out_path} ({out_path.stat().st_size}B) 耗时 {time.time()-t0:.1f}s", flush=True)
    # 摘要：每表三档真实读文件数
    for t in TABLES:
        m = matrix.get(t, {})
        row = {"table": t}
        for pool in ("src", "web", "scripts"):
            d = m.get(pool)
            row[pool] = len(d.get("real_read_files", [])) if d else 0
            row[pool + "_w"] = len(d.get("write_files", [])) if d else 0
        print(json.dumps(row, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
