#!/usr/bin/env python3
"""Disable the package/signer anti-tamper gate that kills KeyflawX at startup.

In 1.7.1, MainActivity.onCreate calls sBdI1DoRUZ.GKq38MfC(Context) before
building/attaching the Compose editor. That method requires the original
com.alluka.keyflawx package and original signing certificate, then kills the
process when either check fails. A later status method is also used by editor
feature managers. This targeted patch disables only that integrity guard.
"""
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


def locate_method(dex: Dex, signature: tuple) -> tuple[int, int]:
    for class_def in dex.classes:
        if class_def["name"] != CLASS:
            continue
        for method_idx, _access, code_off, _kind in dex.class_methods(class_def):
            if dex.methods[method_idx] == signature:
                if not code_off:
                    raise RuntimeError(f"Integrity method has no code item: {signature}")
                return method_idx, code_off
    raise RuntimeError(f"Could not locate integrity method: {signature}")


def patch_method(dex: Dex, signature: tuple, label: str, units: list[int]) -> None:
    _method_idx, code_off = locate_method(dex, signature)
    registers, ins, outs, tries, debug, count, insns_off, original = dex.code(code_off)
    if len(units) > count:
        raise RuntimeError(f"{label}: replacement needs {len(units)} units, method has {count}")
    if not original:
        raise RuntimeError(f"{label}: empty code item")
    # Preserve all original code-item sizes, try metadata and instruction
    # boundaries. The new return makes the original integrity body unreachable.
    struct.pack_into("<" + "H" * len(units), dex.b, insns_off, *units)
    print(
        f"patched {label}: registers={registers}, ins={ins}, outs={outs}, "
        f"tries={tries}, code_units={count}, replacement_units={len(units)}"
    )


def patch_dex(data: bytes) -> bytes:
    temp = ROOT / ".startup-integrity-input.dex"
    temp.write_bytes(data)
    try:
        dex = Dex(temp)
    finally:
        temp.unlink(missing_ok=True)

    # MainActivity/YRGtOdXc/f3UpLYpsfx call this before or during editor
    # lifecycle startup. It must no longer run the old package+certificate
    # verification that calls Process.killProcess/System.exit on mismatch.
    patch_method(dex, STARTUP_VERIFY, "startup package/signer verifier", [0x000E])

    # MotionBlurLayerManager and LayerStyleManager consult this status method.
    # Return true so the stale original verification state cannot trigger its
    # delayed failure path after the startup verifier has been disabled.
    # The original first instruction is a 31i const (three code units). Replace
    # all three units so its high literal half is not misread as a new opcode.
    patch_method(dex, STATUS_CHECK, "integrity status query", [0x1012, 0x000F, 0x0000])

    out = bytearray(dex.b)
    out[12:32] = hashlib.sha1(out[32:]).digest()
    struct.pack_into("<I", out, 8, zlib.adler32(out[12:]) & 0xFFFFFFFF)
    return bytes(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input_apk", type=Path)
    ap.add_argument("output_apk", type=Path)
    args = ap.parse_args()
    if not args.input_apk.is_file():
        ap.error(f"Input APK not found: {args.input_apk}")
    args.output_apk.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(args.input_apk, "r") as source:
        if "classes3.dex" not in source.namelist():
            raise SystemExit("Expected classes3.dex in KeyflawX 1.7.1 APK")
        patched = patch_dex(source.read("classes3.dex"))
        with zipfile.ZipFile(args.output_apk, "w") as destination:
            for info in source.infolist():
                payload = patched if info.filename == "classes3.dex" else source.read(info.filename)
                destination.writestr(info, payload)

    print("STARTUP INTEGRITY PATCH PASSED")
    print("- Process-killing package/certificate verification no longer runs")
    print("- Follow-up integrity status query returns valid")
    print("- Only classes3.dex changed")
    print(f"Wrote {args.output_apk}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
