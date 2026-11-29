import random, subprocess, sys, tempfile
from crashlab.crash import split_trace, crash_states, fingerprint

def rand_trace(rng):
    tr = []
    for _ in range(rng.randint(1, 5)):
        name = rng.choice(["f", "g"])
        if rng.random() < .25: tr.append(("f", name))
        else: tr.append(("w", name, rng.randint(0, 30), bytes(rng.randrange(256) for _ in range(rng.randint(0, 14)))))
    return tr

def dump(tr):
    return "\n".join(f"w {e[1]} {e[2]} {e[3].hex()}" if e[0] == "w" else f"f {e[1]}" for e in tr) + "\n"

exe, n_ok = sys.argv[1], 0
print("Starting cross-check...")
for seed in range(500):
    rng = random.Random(seed); tr = rand_trace(rng)
    for k in range(len(tr) + 1):
        if len(split_trace(tr, k)[1]) > 14: continue
        py = sorted({fingerprint(s) for s in crash_states(tr, k, rng, exhaustive_max=14)})
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write(dump(tr))
            fname = f.name
        
        try:
            res = subprocess.run([exe, fname, str(k)], capture_output=True, text=True, timeout=5)
            rs = res.stdout.splitlines()
        except subprocess.TimeoutExpired:
            print(f"TIMEOUT! Rust hung on seed={seed} k={k}\ntrace={tr}"); sys.exit(1)
            
        if py != rs:
            print(f"DISAGREE seed={seed} k={k}\ntrace={tr}\npython={py}\nrust={rs}"); sys.exit(1)
        n_ok += 1
print(f"{n_ok} (trace, crash point) pairs: Python and Rust enumerate identical crash states")
