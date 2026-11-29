import pathlib, sys, tempfile
from crashlab.grade import grade

SRC = pathlib.Path("reference/kv_ref.py").read_text(encoding="utf-8")
MUT = [
    ("no_fsync", "        self.fs.fsync(LOG)\n", "        pass\n", "durability"),
    ("delete_not_logged", '        self._log(2, key, b"")\n', "        pass\n", "durability"),
    ("no_crc_check", "        if zlib.crc32(data[pos:end - 4]) != crc: break\n", "        pass\n", "consistency"),
    ("raise_on_bad_magic", "        if data[pos:pos + 2] != MAGIC: break\n", "        raise ValueError('bad magic')\n", "recovery"),
    ("no_length_check", "        if t not in (1, 2) or end > len(data): break\n", "        if t not in (1, 2): break\n", "recovery"),
    ("append_at_file_size", "        self.fs.write_at(LOG, self.end, rec)\n", "        self.fs.write_at(LOG, self.fs.size(LOG), rec)\n", "continue"),
]

print("Running baseline grade on reference... (this may take 20-30s)")
base = grade("reference/kv_ref.py", seeds=10) # reduced seeds for speed
if not all(v == 1.0 for v in base["lens"].values()):
    print(f"WARNING: Reference is not clean: {base}")

bad = []
for name, old, new, lens in MUT:
    if SRC.count(old) != 1:
        print(f"ERROR: {name} pattern not found exactly once.")
        bad.append(name)
        continue
    p = pathlib.Path(tempfile.mkdtemp()) / f"{name}.py"
    p.write_text(SRC.replace(old, new, 1), encoding="utf-8")
    
    print(f"Testing {name}...", end=" ", flush=True)
    r = grade(str(p), seeds=10)
    ok = r["lens"][lens] < 1.0
    print(f"{'KILLED' if ok else 'SURVIVED'} {lens}={r['lens'][lens]}")
    if r["diagnosis"] and r["diagnosis"][0] != "none":
        print(f"  -> {r['diagnosis'][0][:100]}")
    if not ok: bad.append(name)

print(f"\nKilled {len(MUT) - len(bad)}/{len(MUT)}")
if bad: sys.exit(f"GATE FAILED: {bad}")
