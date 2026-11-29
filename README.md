# CRASHLAB

**Crash-Consistency Verification Lab.** Simulates a disk whose volatile cache can lose or tear writes at power failure. A KV store runs a workload. The lab builds every legal post-crash disk image, runs recovery, and checks durability, consistency, recovery robustness, and continuation. Failures are shrunk to minimal workloads and classified.

## Architecture
- `crashlab/crash.py`: Disk model (8-byte sectors, subset enumeration).
- `crashlab/harness.py`: Workload generator, timeout, and prefix-state oracle.
- `crashlab/grade.py`: 5-lens grader.
- `reference/kv_ref.py`: Correct WAL implementation.
- `states_rs/`: Independent Rust crash-state enumerator.

## Limits
- 8-byte sectors (real SSDs tear differently).
- No directory/rename model.
- Exhaustive up to 12 pending sectors; sampled beyond.
- Single-threaded workloads only.

## Verification
- Rust and Python enumerate identical crash states across 1,980 trace/crash-point pairs.
