#!/usr/bin/env python3
"""Verify the compiled Android DEX for the isolated Performance Lab helper."""
from __future__ import annotations
import hashlib
import struct
import sys
import zlib
from pathlib import Path

REQUIRED = (
    b"Performance Lab",
    b"Run 8-second frame test",
    b"Copy diagnostics",
    b"Choreographer",
    b"FrameSampler",
    b"getCurrentThermalStatus",
    b"UI frame pacing only",
)

def main() -> int:
    if len(sys.argv) != 2:
        print("usage: test_performance_lab_dex.py classes.dex", file=sys.stderr)
        return 2
    data = Path(sys.argv[1]).read_bytes()
    if len(data) < 112 or not data.startswith(b"dex\n") or data[7] != 0:
        raise SystemExit("FAIL invalid DEX header")
    file_size, header_size = struct.unpack_from("<II", data, 32)
    if file_size != len(data) or header_size != 0x70:
        raise SystemExit("FAIL DEX size/header mismatch")
    if hashlib.sha1(data[32:]).digest() != data[12:32]:
        raise SystemExit("FAIL DEX SHA-1 signature mismatch")
    if (zlib.adler32(data[12:]) & 0xFFFFFFFF) != struct.unpack_from("<I", data, 8)[0]:
        raise SystemExit("FAIL DEX Adler-32 checksum mismatch")
    missing = [item.decode() for item in REQUIRED if item not in data]
    if missing:
        raise SystemExit("FAIL Performance Lab DEX strings missing: " + ", ".join(missing))
    print("PASS Performance Lab Android DEX header, checksums and feature strings")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
