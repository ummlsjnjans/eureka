#!/usr/bin/env python3
"""Check ZIP data alignment required by Android APKs.

All uncompressed entries must be 4-byte aligned. Uncompressed native shared
libraries are checked at the requested page size (16 KiB by default), which
also satisfies 4 KiB Android devices.
"""
from __future__ import annotations
import argparse
import struct
import zipfile
from pathlib import Path


def local_data_offset(raw: bytes, info: zipfile.ZipInfo) -> int:
    off = info.header_offset
    if off + 30 > len(raw):
        raise ValueError(f"Truncated local header: {info.filename}")
    (sig, _ver, _flag, method, _time, _date, _crc, _csize, _usize,
     name_len, extra_len) = struct.unpack_from("<IHHHHHIIIHH", raw, off)
    if sig != 0x04034B50:
        raise ValueError(f"Bad local header signature: {info.filename}")
    if method != info.compress_type:
        raise ValueError(f"Local/central compression mismatch: {info.filename}")
    return off + 30 + name_len + extra_len


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("apk", type=Path)
    ap.add_argument("--native-alignment", type=int, default=16384,
                    choices=(4096, 16384))
    args = ap.parse_args()
    if not args.apk.is_file():
        ap.error("APK does not exist")
    raw = args.apk.read_bytes()
    unaligned: list[str] = []
    with zipfile.ZipFile(args.apk) as zf:
        bad = zf.testzip()
        if bad:
            raise SystemExit(f"APK ZIP CRC failure: {bad}")
        for info in zf.infolist():
            if info.compress_type != zipfile.ZIP_STORED:
                continue
            offset = local_data_offset(raw, info)
            alignment = (args.native_alignment
                         if info.filename.startswith("lib/") and info.filename.endswith(".so")
                         else 4)
            if offset % alignment:
                unaligned.append(
                    f"{info.filename}: offset {offset} is not {alignment}-byte aligned"
                )
    if unaligned:
        raise SystemExit("APK ALIGNMENT TEST FAILED:\n" + "\n".join(unaligned[:30]))
    print("APK ALIGNMENT TEST PASSED")
    print("- all stored entries are 4-byte aligned")
    print(f"- uncompressed native libraries are {args.native_alignment}-byte aligned")
    print("- ZIP CRC/integrity check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
