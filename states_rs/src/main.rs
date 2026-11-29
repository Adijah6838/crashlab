use std::collections::{BTreeMap, BTreeSet};
use std::{env, fs, process};

const SECTOR: usize = 8;
enum Ev { W(String, usize, Vec<u8>), F(String) }

fn unhex(s: &str) -> Vec<u8> {
    (0..s.len()).step_by(2).map(|i| u8::from_str_radix(&s[i..i + 2], 16).unwrap()).collect()
}
fn hex(b: &[u8]) -> String { b.iter().map(|x| format!("{:02x}", x)).collect() }

fn put(files: &mut BTreeMap<String, Vec<u8>>, name: &str, off: usize, data: &[u8]) {
    let f = files.entry(name.to_string()).or_default();
    if f.len() < off + data.len() { f.resize(off + data.len(), 0); }
    f[off..off + data.len()].copy_from_slice(data);
}

fn pieces(off: usize, data: &[u8]) -> Vec<(usize, Vec<u8>)> {
    let (mut out, mut i) = (vec![], 0);
    while i < data.len() {
        let a = off + i;
        let n = (SECTOR - a % SECTOR).min(data.len() - i);
        out.push((a, data[i..i + n].to_vec()));
        i += n;
    }
    out
}

fn main() {
    let a: Vec<String> = env::args().collect();
    let text = fs::read_to_string(&a[1]).unwrap_or_else(|e| { eprintln!("{e}"); process::exit(2) });
    let k: usize = a[2].parse().unwrap();
    let mut trace = vec![];
    for line in text.lines() {
        let p: Vec<&str> = line.splitn(4, ' ').collect();
        match p[0] {
            "w" => trace.push(Ev::W(p[1].to_string(), p[2].parse().unwrap(), unhex(p.get(3).copied().unwrap_or("")))),
            "f" => trace.push(Ev::F(p[1].to_string())),
            _ => { eprintln!("bad line"); process::exit(2) }
        }
    }
    let t = &trace[..k.min(trace.len())];
    let mut last: BTreeMap<&str, usize> = BTreeMap::new();
    for (i, e) in t.iter().enumerate() { if let Ev::F(n) = e { last.insert(n.as_str(), i); } }
    let mut base: BTreeMap<String, Vec<u8>> = BTreeMap::new();
    let mut pending: Vec<(String, usize, Vec<u8>)> = vec![];
    for (i, e) in t.iter().enumerate() {
        if let Ev::W(name, off, data) = e {
            match last.get(name.as_str()) {
                Some(&l) if i < l => put(&mut base, name, *off, data),
                _ => {
                    base.entry(name.clone()).or_default();
                    for (a, p) in pieces(*off, data) { pending.push((name.clone(), a, p)); }
                }
            }
        }
    }
    if pending.len() > 16 { println!("SKIP"); return; }
    let mut out = BTreeSet::new();
    for mask in 0u32..(1u32 << pending.len()) {
        let mut files = base.clone();
        for (i, (n, a, p)) in pending.iter().enumerate() {
            if mask >> i & 1 == 1 { put(&mut files, n, *a, p); }
        }
        let fp: Vec<String> = files.iter().map(|(n, b)| format!("{}={}", n, hex(b))).collect();
        out.insert(if fp.is_empty() { "-".to_string() } else { fp.join(";") });
    }
    for s in out { println!("{s}"); }
}
