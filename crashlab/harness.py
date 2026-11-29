import contextlib, importlib.util, pathlib, random, threading
from .crash import SimFS, crash_states

EXTRA = [(b"zz", b"1"), (b"yy", b"22")]

class Timeout(Exception): pass

@contextlib.contextmanager
def limit(sec):
    timer = threading.Timer(sec, lambda: (_ for _ in ()).throw(Timeout()))
    timer.start()
    try:
        yield
    finally:
        timer.cancel()

def load_module(path):
    spec = importlib.util.spec_from_file_location("cand_" + pathlib.Path(path).stem, str(path))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def load(path): return load_module(path).KV

def gen_ops(seed, n=6):
    rng = random.Random(seed)
    keys = [b"", b"a", b"bb", b"k" * 20]
    ops = []
    for _ in range(rng.randint(3, n)):
        k = rng.choice(keys)
        if rng.random() < 0.25:
            ops.append(("D", k))
        else:
            ln = rng.choice([0, 1, 7, 8, 9, 16, 33])
            ops.append(("P", k, bytes(rng.randrange(256) for _ in range(ln))))
    return ops

def fmt_op(o): return f"put({o[1]!r},{o[2]!r})" if o[0] == "P" else f"del({o[1]!r})"
def fmt_ops(ops): return " ; ".join(map(fmt_op, ops))

def model_states(ops):
    st, out = {}, [{}]
    for o in ops:
        if o[0] == "P": st[o[1]] = o[2]
        else: st.pop(o[1], None)
        out.append(dict(st))
    return out

def run_workload(make_kv, ops):
    fs = SimFS()
    with limit(5):
        kv = make_kv(fs)
        spans = []
        for o in ops:
            s = len(fs.trace)
            kv.put(o[1], o[2]) if o[0] == "P" else kv.delete(o[1])
            spans.append((s, len(fs.trace)))
    return fs, spans

def clean_stats(make_kv, ops):
    fs, _ = run_workload(make_kv, ops)
    return (sum(1 for e in fs.trace if e[0] == "f"), sum(len(e[3]) for e in fs.trace if e[0] == "w"))

def dump(make_kv, files):
    d = make_kv(SimFS(files)).items()
    return {bytes(a): bytes(b) for a, b in d.items()}

def judge(rec, ms, valid, acked, written):
    if isinstance(rec, Timeout): return "recovery_hang", None
    if isinstance(rec, Exception): return "recovery_crash", None
    for j in valid:
        if rec == ms[j]: return None, j
    if any(rec == ms[j] for j in range(acked)): return "lost_acked_write", None
    if any(v not in written.get(key, ()) for key, v in rec.items()): return "garbage_value", None
    return "non_prefix_state", None

def check_continue(make_kv, files, base_state):
    exp = dict(base_state); exp.update(EXTRA)
    try:
        with limit(4):
            fs2 = SimFS(files); kv = make_kv(fs2)
            for k, v in EXTRA: kv.put(k, v)
            got = dump(make_kv, {n: bytes(b) for n, b in fs2.files.items()})
    except Exception:
        return "continue_broken"
    return None if got == exp else "continue_broken"

def _show(rec):
    return repr(rec) if isinstance(rec, Exception) else repr({k.hex(): v.hex() for k, v in rec.items()})

def _ser(trace):
    return [{"t": "w", "name": e[1], "off": e[2], "len": len(e[3])} if e[0] == "w" else {"t": "f", "name": e[1]} for e in trace]

def explore(make_kv, ops, seed=0, cap=4000, cont=True):
    fs, spans = run_workload(make_kv, ops)
    ms = model_states(ops)
    written = {}
    for o in ops:
        if o[0] == "P": written.setdefault(o[1], set()).add(o[2])
    rng, found, n = random.Random(seed), {}, 0
    for k in range(len(fs.trace) + 1):
        acked = sum(1 for s, e in spans if e <= k)
        inflight = any(s < k < e for s, e in spans)
        valid = [acked] + ([acked + 1] if inflight else [])
        for files in crash_states(fs.trace, k, rng):
            n += 1
            if n > cap: return found
            try:
                with limit(2): rec = dump(make_kv, files)
            except Exception as e:
                rec = e
            kind, j = judge(rec, ms, valid, acked, written)
            if kind is None and cont:
                kind = check_continue(make_kv, files, ms[j])
            if kind and kind not in found:
                found[kind] = {"kind": kind, "crash_point": k, "acked": acked, "inflight": inflight, "trace": _ser(fs.trace), "recovered": _show(rec), "files": {nm: b.hex() for nm, b in files.items()}}
    return found

def shrink_ops(make_kv, ops, kind, seed=0):
    def bad(o):
        try: return bool(o) and kind in explore(make_kv, o, seed)
        except Exception: return False
    if not bad(ops): return ops
    n = 2
    while len(ops) >= 2:
        chunk, reduced = max(1, len(ops) // n), False
        for i in range(0, len(ops), chunk):
            c = ops[:i] + ops[i + chunk:]
            if bad(c): ops, n, reduced = c, max(n - 1, 2), True; break
        if not reduced:
            if n >= len(ops): break
            n = min(len(ops), n * 2)
    for i, o in enumerate(ops):
        if o[0] == "P" and len(o[2]) > 1:
            c = ops[:i] + [("P", o[1], o[2][:1])] + ops[i + 1:]
            if bad(c): ops = c
    return ops
