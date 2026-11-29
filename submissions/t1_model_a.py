import struct
import zlib

LOG = "wal.log"
MAGIC = b"\xa5\x5a"
HDR = 9

def encode(t, key, val):
    body = MAGIC + bytes([t]) + struct.pack("<HI", len(key), len(val)) + key + val
    return body + struct.pack("<I", zlib.crc32(body))

def scan(data):
    pos, state = 0, {}
    while True:
        if pos + HDR > len(data): break
        if data[pos:pos + 2] != MAGIC: break
        t = data[pos + 2]
        klen, vlen = struct.unpack_from("<HI", data, pos + 3)
        end = pos + HDR + klen + vlen + 4
        if t not in (1, 2) or end > len(data): break
        (crc,) = struct.unpack_from("<I", data, end - 4)
        if zlib.crc32(data[pos:end - 4]) != crc: break
        key = data[pos + HDR:pos + HDR + klen]
        val = data[pos + HDR + klen:end - 4]
        if t == 1: state[key] = val
        else: state.pop(key, None)
        pos = end
    return state, pos

class KV:
    def __init__(self, fs):
        self.fs = fs
        self.state, self.end = scan(fs.read(LOG))

    def _log(self, t, key, val):
        rec = encode(t, key, val)
        self.fs.write_at(LOG, self.end, rec)
        pass # BUG: Missing fsync here!
        self.end += len(rec)

    def put(self, key, value):
        self._log(1, key, value)
        self.state[key] = value

    def delete(self, key):
        self._log(2, key, b"")
        self.state.pop(key, None)

    def get(self, key): return self.state.get(key)
    def items(self): return dict(self.state)
