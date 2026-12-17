#!/usr/bin/env python3
"""Validate the real account-policy helper entry patch in both native ABIs."""
from __future__ import annotations
import argparse
import zipfile
from pathlib import Path
from patch_native_gate_verified import (
    DEFAULT_PACKAGE, LIBRARIES, OLD_CERT_SHA256, OLD_PACKAGE,
    encoded_package, elf_vaddr_to_offset,
)


def require(ok: bool, message: str) -> None:
    if not ok:
        raise SystemExit("NATIVE ACCOUNT-POLICY TEST FAILED: " + message)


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
        raise SystemExit("NATIVE ACCOUNT-POLICY TEST FAILED: invalid signer SHA-256")
    require(len(signer) == 32, "signer SHA-256 must be 32 bytes")

    with zipfile.ZipFile(args.apk, "r") as apk:
        require(apk.testzip() is None, "APK ZIP CRC failed")
        for path, spec in LIBRARIES.items():
            require(path in apk.namelist(), f"{path} missing")
            lib = apk.read(path)
            for key in (85, 93, 102):
                require(lib.count(encoded_package(args.new_package, key)) == 1,
                        f"{path}: updated package pin missing/ambiguous for key {key}")
                require(lib.count(encoded_package(OLD_PACKAGE, key)) == 0,
                        f"{path}: old package pin remains for key {key}")
            require(lib.count(signer) == spec["cert_occurrences"],
                    f"{path}: signer pin count mismatch")
            require(lib.count(OLD_CERT_SHA256) == 0, f"{path}: original signer pin remains")

            offset = elf_vaddr_to_offset(lib, spec["entry_va"], spec["elf_class"], spec["machine"])
            entry = lib[offset:offset + len(spec["entry_after"])]
            require(entry == spec["entry_after"],
                    f"{path}: account-policy helper entry is {entry.hex()}, expected {spec['entry_after'].hex()}")

            if spec["restore_va"] is not None:
                restore = elf_vaddr_to_offset(lib, spec["restore_va"], spec["elf_class"], spec["machine"])
                actual_restore = lib[restore:restore + 4]
                require(actual_restore == spec["restore_after"],
                        f"{path}: previous wrong success-path patch was not restored")

    print("NATIVE ACCOUNT-POLICY TEST PASSED")
    print("- Both ARM64 and ARMv7 policy helpers return true at function entry")
    print("- gate_verified/gate_uid/gate_seal preference checks are bypassed at the helper")
    print("- Package and signing identity pins match this APK")
    print("- Previous ineffective ARM64 success-path patch is removed")
    print("- APK ZIP CRC is valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
