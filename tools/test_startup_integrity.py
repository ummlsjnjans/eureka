#!/usr/bin/env python3
"""Verify the startup package/signer anti-tamper gate is disabled in classes3.dex."""
from __future__ import annotations
import argparse
import hashlib
import struct
import sys
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from dexlite import Dex  # noqa: E402

CLASS = "LsBdI1DoRUZ;"
STARTUP_VERIFY = (CLASS, "GKq38MfC", "V", ["Landroid/content/Context;"])
STATUS_CHECK = (CLASS, "VjuiSz15", "Z", [])


def require(ok: bool, message: str) -> None:
    if not ok:
        raise SystemExit("STARTUP INTEGRITY TEST FAILED: " + message)


def method_units(dex: Dex, signature: tuple) -> list[int]:
    for class_def in dex.classes:
        if class_def["name"] != CLASS:
            continue
        for method_idx, _access, code_off, _kind in dex.class_methods(class_def):
            if dex.methods[method_idx] == signature:
                require(code_off != 0, f"no code item for {signature}")
                return dex.code(code_off)[-1]
    raise SystemExit(f"STARTUP INTEGRITY TEST FAILED: missing method {signature}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("apk", type=Path)
    args = ap.parse_args()
    require(args.apk.is_file(), f"APK not found: {args.apk}")
    with zipfile.ZipFile(args.apk, "r") as source:
        require(source.testzip() is None, "APK ZIP CRC failed")
        raw = source.read("classes3.dex")

    require(raw[:4] == b"dex\n", "classes3.dex magic invalid")
    require(struct.unpack_from("<I", raw, 0x20)[0] == len(raw), "DEX file size mismatch")
    require(raw[12:32] == hashlib.sha1(raw[32:]).digest(), "DEX SHA-1 signature mismatch")
    require(struct.unpack_from("<I", raw, 8)[0] == (zlib.adler32(raw[12:]) & 0xFFFFFFFF),
            "DEX Adler-32 checksum mismatch")

    temp = args.apk.parent / (args.apk.stem + ".startup-check.dex")
    temp.write_bytes(raw)
    try:
        dex = Dex(temp)
    finally:
        temp.unlink(missing_ok=True)

    startup = method_units(dex, STARTUP_VERIFY)
    status = method_units(dex, STATUS_CHECK)
    require(startup[0] == 0x000E,
            f"startup verifier does not return immediately: first unit={startup[0]:#06x}")
    require(status[:3] == [0x1012, 0x000F, 0x0000],
            f"integrity status does not replace the complete original 3-unit const: first units={status[:3]}")
    print("STARTUP INTEGRITY TEST PASSED")
    print("- MainActivity's package/signer process-kill verifier is disabled")
    print("- Later anti-tamper status query returns true")
    print("- DEX size, SHA-1, Adler-32 and APK ZIP integrity are valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
