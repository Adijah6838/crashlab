import random

SECTOR = 8

def put_bytes(files, name, off, data):
    buf = files.setdefault(name, bytearray())
    if len(buf) < off:
        buf.extend(bytes(off - len(buf)))
    buf[off:off + len(data)] = data

class SimFS:
    def __init__(self, files=None):
        self.files = {n: bytearray(d) for n, d in (files or {}).items()}
        self.trace = []
    def read(self, name): return bytes(self.files.get(name, b""))
    def size(self, name): return len(self.files.get(name, b""))
    def write_at(self, name, off, data):
        data = bytes(data)
        if off < 0: raise ValueError("negative offset")
        put_bytes(self.files, name, off, data)
        self.trace.append(("w", name, off, data))
    def append(self, name, data): self.write_at(name, self.size(name), data)
    def fsync(self, name): self.trace.append(("f", name))

def pieces(off, data):
    out, i = [], 0
    while i < len(data):
        a = off + i
        n = min(SECTOR - a % SECTOR, len(data) - i)
        out.append((a, data[i:i + n]))
        i += n
    return out

def split_trace(trace, k):
    t = trace[:k]
    last = {}
    for i, e in enumerate(t):
        if e[0] == "f": last[e[1]] = i
    base, pending = {}, []
    for i, e in enumerate(t):
        if e[0] != "w": continue
        _, name, off, data = e
        if i < last.get(name, -1):
            put_bytes(base, name, off, data)
        else:
            base.setdefault(name, bytearray())
            pending.extend((name, a, p) for a, p in pieces(off, data))
    return base, pending

def subsets(n, rng, exhaustive_max=12, samples=64):
    if n <= exhaustive_max:
        yield from range(1 << n)
        return
    full, seen = (1 << n) - 1, set()
    cand = [0, full] + [(1 << i) - 1 for i in range(1, n)] + [1 << i for i in range(n)] + [full ^ (1 << i) for i in range(n)] + [rng.getrandbits(n) for _ in range(samples)]
    for m in cand:
        if m not in seen:
            seen.add(m)
            yield m

def fingerprint(files):
    return ";".join(f"{n}={bytes(b).hex()}" for n, b in sorted(files.items())) or "-"

def crash_states(trace, k, rng, exhaustive_max=12):
    base, pending = split_trace(trace, k)
    seen = set()
    for mask in subsets(len(pending), rng, exhaustive_max):
        files = {n: bytearray(b) for n, b in base.items()}
        for i, (name, a, p) in enumerate(pending):
            if mask >> i & 1: put_bytes(files, name, a, p)
        fp = fingerprint(files)
        if fp in seen: continue
        seen.add(fp)
        yield {n: bytes(b) for n, b in files.items()}
