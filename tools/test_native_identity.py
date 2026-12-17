#!/usr/bin/env python3
"""Regression checks for the narrow KeyflawX native identity patch."""
from __future__ import annotations
import argparse
import hashlib
import re
import zipfile
from pathlib import Path
from patch_native_identity import (
    DEFAULT_PACKAGE, LIBRARIES, OLD_CERT_SHA256, OLD_PACKAGE,
    PACKAGE_KEYS, encoded_package,
)


def require(ok: bool, message: str) -> None:
    if not ok:
        raise SystemExit("NATIVE IDENTITY TEST FAILED: " + message)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("apk", type=Path)
    ap.add_argument("--new-package", default=DEFAULT_PACKAGE)
    ap.add_argument("--signer-sha256", required=True)
    args = ap.parse_args()
    require(args.apk.is_file(), f"APK missing: {args.apk}")
    require(len(args.new_package) == len(OLD_PACKAGE), "package length changed")
    require(bool(re.fullmatch(r"[0-9a-fA-F]{64}", args.signer_sha256)), "invalid signer digest")
    expected = bytes.fromhex(args.signer_sha256)

    with zipfile.ZipFile(args.apk, "r") as apk:
        require(apk.testzip() is None, "APK ZIP CRC failed")
        names = set(apk.namelist())
        require(set(LIBRARIES).issubset(names), "native library missing")
        for path, spec in LIBRARIES.items():
            lib = apk.read(path)
            for key in PACKAGE_KEYS:
                require(lib.count(encoded_package(args.new_package, key)) == 1,
                        f"{path}: updated package pin missing for key {key}")
                require(lib.count(encoded_package(OLD_PACKAGE, key)) == 0,
                        f"{path}: stale original package pin remains for key {key}")
            require(lib.count(expected) == spec["cert_occurrences"],
                    f"{path}: updated certificate pin occurrence count is wrong")
            require(lib.count(OLD_CERT_SHA256) == 0,
                    f"{path}: stale original certificate pin remains")

    print("NATIVE IDENTITY TEST PASSED")
    print("- Updated package identity is present in both ABIs")
    print("- Build signer SHA-256 is pinned in both ABIs")
    print("- No original package or certificate pins remain")
    print("- APK ZIP CRC is valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
