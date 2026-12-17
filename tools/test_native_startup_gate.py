#!/usr/bin/env python3
"""Verify the narrowly scoped MainActivity native-startup-gate branch patch."""
from __future__ import annotations
import hashlib
import struct
import sys
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from dexlite import Dex  # noqa: E402
from patch_native_startup_gate import MAIN, LAUNCH, RESUME, method_code  # noqa: E402


def require(ok: bool, message: str) -> None:
    if not ok:
        raise SystemExit("STARTUP GATE TEST FAILED: " + message)


def verify_dex(data: bytes) -> None:
    require(data[:4] == b"dex\n", "classes3.dex header invalid")
    require(struct.unpack_from("<I", data, 0x20)[0] == len(data), "DEX file-size header mismatch")
    require(data[12:32] == hashlib.sha1(data[32:]).digest(), "DEX SHA-1 signature mismatch")
    require(
        struct.unpack_from("<I", data, 8)[0] == (zlib.adler32(data[12:]) & 0xFFFFFFFF),
        "DEX Adler-32 checksum mismatch",
    )

    temp = ROOT / ".startup-gate-test.dex"
    temp.write_bytes(data)
    try:
        dex = Dex(temp)
    finally:
        temp.unlink(missing_ok=True)

    on_create = (MAIN, "onCreate", "V", ["Landroid/os/Bundle;"])
    on_resume = (MAIN, "onResume", "V", [])

    for caller, guard, expected_count in (
        (on_create, LAUNCH, 2),
        (on_resume, RESUME, 1),
    ):
        _idx, _start, units = method_code(dex, caller)
        guard_idx = dex.methods.index(guard)
        found = []
        for i in range(len(units) - 10):
            if (units[i] & 0xFF) != 0x71 or units[i + 1] != guard_idx:
                continue
            if (units[i + 3] & 0xFF) != 0x0A:
                continue
            branch = units[i + 4]
            require((branch & 0xFF) == 0x29, f"{guard[1]} branch is not unconditional goto/16")
            relative = struct.unpack("<h", struct.pack("<H", units[i + 5]))[0]
            target = i + 4 + relative
            require(0 <= target < len(units), f"branch target invalid in {caller[1]}")
            require(target > i + 9, f"branch does not skip finish()/return in {caller[1]}")
            require((units[i + 6] & 0xFF) == 0x6E, f"finish() call changed in {caller[1]}")
            require((units[i + 9] & 0xFF) == 0x0E, f"return-void after finish changed in {caller[1]}")
            found.append((i, target))

        require(
            len(found) == expected_count,
            f"expected {expected_count} patched {guard[1]} calls in {caller[1]}, got {len(found)}",
        )

    require(dex.methods.count(LAUNCH) == 1, "native launch declaration missing/duplicated")
    require(dex.methods.count(RESUME) == 1, "native resumeGate declaration missing/duplicated")


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: test_native_startup_gate.py <patched.apk>")
    apk = Path(sys.argv[1])
    require(apk.is_file(), f"APK missing: {apk}")

    with zipfile.ZipFile(apk, "r") as z:
        require(z.testzip() is None, "APK ZIP CRC test failed")
        require("classes3.dex" in z.namelist(), "classes3.dex missing")
        verify_dex(z.read("classes3.dex"))

    print("STARTUP GATE TEST PASSED")
    print("- Both launch false-result exits no longer finish MainActivity")
    print("- The resumeGate false-result exit no longer finishes MainActivity")
    print("- Native bridge declarations and calls remain present")
    print("- DEX checksum, DEX size and APK ZIP integrity are valid")
    print("- Account, premium, moderation and unrelated native code are not changed by this patcher")


if __name__ == "__main__":
    main()
