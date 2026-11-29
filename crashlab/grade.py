import argparse, json, pathlib
from .harness import load, gen_ops, explore, shrink_ops, clean_stats, fmt_op, fmt_ops

REF = pathlib.Path(__file__).resolve().parent.parent / "reference" / "kv_ref.py"
W = {"durability": .30, "consistency": .30, "recovery": .20, "continue": .10, "efficiency": .10}
KIND_LENS = {"lost_acked_write": "durability", "garbage_value": "consistency",
             "non_prefix_state": "consistency", "recovery_crash": "recovery",
             "recovery_hang": "recovery", "continue_broken": "continue"}
ORDER = list(KIND_LENS)
HINT = {
    "lost_acked_write": "an acknowledged write is gone: missing/misplaced fsync, or a delete that was never logged",
    "garbage_value": "a torn record was accepted: no checksum, or lengths/fields trusted without validation",
    "non_prefix_state": "recovered state is not any prefix of the history: reordering or a half-applied operation",
    "recovery_crash": "recovery raised on a torn/partial log: the parser trusts its input",
    "recovery_hang": "recovery looped forever on garbage input",
    "continue_broken": "writes after recovery were lost: new records must start at the end of the VALID prefix, not the end of the file",
}

def zero(cand, why):
    return {"cand": cand, "score": 0.0, "lens": {k: 0.0 for k in W}, "diagnosis": [why], "violation": None}

def grade(path, seeds=60, cap=4000):
    try: KV = load(path)
    except Exception as e: return zero(str(path), f"does_not_load: {e!r}")
    ref = load(REF)
    hits = {l: 0 for l in W if l != "efficiency"}
    first, eff_ok = {}, 0
    for s in range(seeds):
        ops = gen_ops(s)
        try:
            cf, cb = clean_stats(KV, ops); rf, rb = clean_stats(ref, ops)
            found = explore(KV, ops, seed=s, cap=cap)
        except Exception as e:
            return zero(str(path), f"does_not_run: seed {s}, ops {fmt_ops(ops)}: {e!r}")
        eff_ok += cf <= 2 * rf and cb <= 4 * rb
        for lens in {KIND_LENS[k] for k in found}: hits[lens] += 1
        for k in found: first.setdefault(k, (s, ops))
    lens = {l: 1 - h / seeds for l, h in hits.items()}
    lens["efficiency"] = eff_ok / seeds
    diag, viol = [], None
    for kind in ORDER:
        if kind not in first: continue
        s, ops = first[kind]
        m = shrink_ops(KV, list(ops), kind, s)
        v = explore(KV, m, seed=s).get(kind)
        if not v: continue
        diag.append(f"[{kind}] minimal ops: {fmt_ops(m)} | crash after {v['crash_point']} I/O events (acked={v['acked']}, inflight={v['inflight']}) | recovered: {v['recovered'][:120]} | {HINT[kind]}")
        if viol is None: viol = {**v, "ops": [fmt_op(o) for o in m]}
    return {"cand": str(path), "score": round(sum(W[k] * v for k, v in lens.items()), 4),
            "lens": {k: round(v, 4) for k, v in lens.items()}, "diagnosis": diag or ["none"], "violation": viol}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cand", required=True); ap.add_argument("--seeds", type=int, default=60)
    a = ap.parse_args()
    print(json.dumps(grade(a.cand, a.seeds)))
