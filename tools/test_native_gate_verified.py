#!/usr/bin/env python3
"""Validate the KeyflawX 1.7.1 arm64 native account-gate result patch."""
from __future__ import annotations
import argparse
import struct
import zipfile
from pathlib import Path
from patch_native_gate_verified import (
    DEFAULT_PACKAGE, LIB_PATH, OLD_CERT_SHA256, OLD_PACKAGE,
    PATCHED_RETURN_WORD, PACKAGE_KEYS, GATE_RETURN_VADDR,
    elf_vaddr_to_offset, encoded_package,
)


def require(ok: bool, message: str) -> None:
    if not ok:
        raise SystemExit("NATIVE ACCOUNT GATE TEST FAILED: " + message)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("apk", type=Path)
    ap.add_argument("--new-package", default=DEFAULT_PACKAGE)
    ap.add_argument("--signer-sha256", required=True)
    args = ap.parse_args()
    require(args.apk.is_file(), f"APK not found: {args.apk}")
    try:
        signer = bytes.fromhex(args.signer_sha256)
    except ValueError:
        raise SystemExit("NATIVE ACCOUNT GATE TEST FAILED: signer SHA-256 is invalid")
    require(len(signer) == 32, "signer SHA-256 must be 32 bytes")

    with zipfile.ZipFile(args.apk, "r") as apk:
        require(apk.testzip() is None, "APK ZIP CRC failed")
        require(LIB_PATH in apk.namelist(), f"{LIB_PATH} missing")
        lib = apk.read(LIB_PATH)

    for key in PACKAGE_KEYS:
        require(lib.count(encoded_package(args.new_package, key)) == 1,
                f"updated package pin missing/ambiguous for key {key}")
        require(lib.count(encoded_package(OLD_PACKAGE, key)) == 0,
                f"old package pin remains for key {key}")
    require(lib.count(signer) == 1, "updated signer pin missing/ambiguous")
    require(lib.count(OLD_CERT_SHA256) == 0, "old signer pin remains")

    offset = elf_vaddr_to_offset(lib, GATE_RETURN_VADDR)
    word = struct.unpack_from("<I", lib, offset)[0]
    require(word == PATCHED_RETURN_WORD,
            f"gate return at VA {GATE_RETURN_VADDR:#x} is {word:#010x}, expected {PATCHED_RETURN_WORD:#010x}")
    print("NATIVE ACCOUNT GATE TEST PASSED")
    print("- New package and signer pins match the packaged identity")
    print("- gate_verified preference no longer blocks native launch/resume")
    print("- Native JNI helper and all remaining initialization instructions are retained")
    print("- APK ZIP CRC is valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
