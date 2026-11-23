# -*- coding: utf-8 -*-
"""DA-CMN-02 / DA-CMN-06 admission 补改（守门人 SL-208/SL-209 补令）
仅新增 admission 字段 = 'admitted'；其余字段零改动。改前备份 + 改后 diff 校验。
"""
import json, hashlib, shutil, sys, os

LEDGER = "data/底座-数据资产台账.json"
TARGETS = {1: "DA-CMN-02", 5: "DA-CMN-06"}  # idx -> data_id

def md5(b): return hashlib.md5(b).hexdigest()
def dump_bytes(obj):
    return json.dumps(obj, ensure_ascii=False, indent=1).replace("\n", "\r\n").encode("utf-8")

def load():
    return json.loads(open(LEDGER, "rb").read())

def field_snapshot(a):
    """除 admission 外的全字段快照，用于证明零改动"""
    return {k: v for k, v in a.items() if k != "admission"}

def patch_one(idx, data_id, obj, before_raw):
    a = obj["assets"][idx]
    assert a["data_id"] == data_id, f"idx{idx} data_id mismatch: {a['data_id']}"
    before_other = field_snapshot(a)
    before_adm = a.get("admission", "<missing>")

    # 备份
    bak = LEDGER + f".bak_admission_{data_id}"
    shutil.copy2(LEDGER, bak)

    # 补改：仅设置 admission
    a["admission"] = "admitted"

    after_raw = dump_bytes(obj)
    # 写后重载校验
    obj2 = json.loads(after_raw)
    a2 = obj2["assets"][idx]
    after_other = field_snapshot(a2)
    changed_keys = [k for k in before_other if before_other[k] != after_other.get(k, "<missing>")]
    ok = (changed_keys == [] and a2["admission"] == "admitted"
          and len(obj2["assets"]) == len(obj["assets"]))
    print(f"[{data_id}] idx{idx} admission {before_adm!r} -> {a2['admission']!r} | "
          f"other-fields-changed={changed_keys} | len_ok={len(obj2['assets'])==len(obj['assets'])} | "
          f"md5 {md5(before_raw)[:12]} -> {md5(after_raw)[:12]} | bak={bak}")
    return ok, after_raw

def main():
    obj = load()
    before_raw = open(LEDGER, "rb").read()
    # 幂等：已 admitted 则跳过
    results = []
    for idx, did in TARGETS.items():
        a = obj["assets"][idx]
        assert a["data_id"] == did
        if a.get("admission") == "admitted":
            print(f"[{did}] already admitted, skip")
            results.append(True)
            continue
        ok, after_raw = patch_one(idx, did, obj, before_raw)
        if not ok:
            print(f"[{did}] DIFF CHECK FAILED, abort without write"); sys.exit(2)
        # 逐步写回（每改一个重载，保证只累计目标字段变化）
        open(LEDGER, "wb").write(after_raw)
        obj = load()
        before_raw = after_raw
        results.append(ok)
    print("ALL OK" if all(results) else "SOME FAILED")

if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)) + "/..")
    main()
