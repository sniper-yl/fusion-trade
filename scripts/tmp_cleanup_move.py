import pathlib, datetime, json, shutil

root = pathlib.Path(".")
data_dir = root / "data"
dest = data_dir / "_cleanup_pending_review"
dest.mkdir(parents=True, exist_ok=True)

# 保护目录（不移动其中的文件）
PROTECT_DIRS = {
    "dsde125", "dsde126", "dsde127", "dsde128", "dsde129",
    "dsqa051", "dsqa054", "dsqa055", "dsqa056", "dsqa057", "dsqa058",
    "_cleanup_pending_review", "_tmp", "guard_log",
}
# 保护文件名（不移动）
PROTECT_NAMES = {
    "fusiontrader.db", "store_str_minute_history.db", "store_sys_realtime.db",
    "store_sys_margin.db", "fusiontrader_slim.db", "fusiontrader_sim.db",
    "store_sys_benchmark.db",
}

moved = []
total_bytes = 0

for p in sorted(data_dir.rglob("*")):
    if not p.is_file():
        continue
    try:
        sz = p.stat().st_size
    except OSError:
        continue
    if sz < 50 * 1024 * 1024:
        continue

    name_lower = p.name.lower()
    rel = p.relative_to(root)
    rel_str = str(rel)

    # 跳过生产库
    if p.name in PROTECT_NAMES:
        continue
    # 跳过保护目录中的文件
    if len(rel.parts) > 1 and rel.parts[1] in PROTECT_DIRS:
        continue
    # 跳过已经移过的
    if "_cleanup_pending_review" in rel_str:
        continue

    # 判断是否可移
    is_backup = any(k in name_lower for k in ["backup", "replica", ".bak"])
    is_dat = name_lower.endswith(".dat") or name_lower.endswith(".jsonl")
    is_staging = "staging" in name_lower
    is_workcopy = "workcopy" in name_lower
    is_probe = "sizing" in name_lower or "probe" in name_lower
    age_days = (datetime.datetime.now().timestamp() - p.stat().st_mtime) / 86400
    is_old = age_days > 1.5

    if not ((is_backup or is_dat or is_staging or is_workcopy or is_probe) and is_old):
        continue

    # 移到 _cleanup_pending_review/<原相对路径>/
    rel_to_data = rel.relative_to(data_dir)
    dest_dir = dest / rel_to_data.parent
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_file = dest_dir / p.name
    if dest_file.exists():
        print(f"  跳过（目标已存在）：{rel}")
        continue

    shutil.move(str(p), str(dest_file))
    moved.append({
        "original": rel_str,
        "moved_to": str(dest_file.relative_to(root)),
        "size_mb": round(sz / 1024 / 1024, 1),
    })
    total_bytes += sz
    print(f"  已移: {rel_str} ({sz/1024/1024:.1f} MB)")

manifest = dest / "_manifest.json"
manifest.write_text(
    json.dumps({"moved_at": datetime.datetime.now().isoformat(), "total_mb": round(total_bytes/1024/1024,1), "files": moved}, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
print(f"\n共移动 {len(moved)} 个文件，释放 {total_bytes/1024/1024/1024:.2f} GB")
print(f"清单：{manifest}")