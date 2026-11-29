import random
from crashlab.crash import crash_states

def states(tr, k): return list(crash_states(tr, k, random.Random(0)))

def test_two_sectors_no_fsync():
    ss = states([("w", "f", 0, b"A" * 16)], 1)
    assert len(ss) == 4
    for want in ({"f": b""}, {"f": b"A" * 8}, {"f": bytes(8) + b"A" * 8}, {"f": b"A" * 16}):
        assert want in ss
