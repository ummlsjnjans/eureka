#!/usr/bin/env python3
"""Update KeyflawX native identity pins to the package and signer of this build.

Only two identity values are rewritten in libkeyflaw_guard.so:
- the encrypted Android package path string
- the pinned SHA-256 certificate digest

The native JNI launch/resume implementations and their normal initialization
paths remain intact. This is version-locked to the exact KeyflawX 1.7.1
libraries used by the build workflow.
"""
from __future__ import annotations
import argparse
import hashlib
import re
import zipfile
from pathlib import Path

OLD_PACKAGE = "com.alluka.keyflawx"
DEFAULT_PACKAGE = "com.eureka.keyflawx"
OLD_CERT_SHA256 = bytes.fromhex(
    "9c9b98b07076f8f4830433ea7da55846e26a00f994b0fe9ff889fe451128ecbe"
)
LIBRARIES = {
    "lib/arm64-v8a/libkeyflaw_guard.so": {
        "sha256": "fc3f732f428f7c82c8ff9188253aaec2f039e4b07394bd4460793f01f134fdf9",
        "cert_occurrences": 1,
    },
    "lib/armeabi-v7a/libkeyflaw_guard.so": {
        "sha256": "f583c5b6896ab364253d4ec6645dcbc5709ce25ff806a02e18e4850678aded25",
        "cert_occurrences": 2,
    },
}
PACKAGE_KEYS = (85, 93, 102)


def encoded_package(package: str, key: int) -> bytes:
    raw = package.encode("ascii")
    return bytes(value ^ ((key + 13 * i) & 0xFF) for i, value in enumerate(raw))


def replace_all_exact(data: bytes, old: bytes, new: bytes, expected_count: int, label: str) -> bytes:
    count = data.count(old)
    if count != expected_count:
        raise ValueError(f"{label}: expected {expected_count} occurrence(s), found {count}")
    return data.replace(old, new)


def patch_library(data: bytes, path: str, new_package: str, signer_digest: bytes) -> bytes:
    spec = LIBRARIES[path]
    original_hash = hashlib.sha256(data).hexdigest()
    if original_hash != spec["sha256"]:
        raise ValueError(
            f"{path}: unsupported native library SHA-256 {original_hash}; "
            "refusing to patch a different KeyflawX version"
        )

    result = data
    for key in PACKAGE_KEYS:
        result = replace_all_exact(
            result,
            encoded_package(OLD_PACKAGE, key),
            encoded_package(new_package, key),
            1,
            f"{path} encrypted package pin (key {key})",
        )

    result = replace_all_exact(
        result,
        OLD_CERT_SHA256,
        signer_digest,
        spec["cert_occurrences"],
        f"{path} signing certificate pin",
    )
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input_apk", type=Path)
    ap.add_argument("output_apk", type=Path)
    ap.add_argument("--new-package", default=DEFAULT_PACKAGE)
    ap.add_argument("--signer-sha256", required=True, help="64 hex digits, no colons")
    args = ap.parse_args()

    if not args.input_apk.is_file():
        ap.error(f"Input APK not found: {args.input_apk}")
    if len(args.new_package) != len(OLD_PACKAGE):
        ap.error(f"New package must be exactly {len(OLD_PACKAGE)} ASCII characters")
    try:
        args.new_package.encode("ascii")
    except UnicodeEncodeError:
        ap.error("New package must be ASCII")
    if not re.fullmatch(r"[0-9a-fA-F]{64}", args.signer_sha256):
        ap.error("--signer-sha256 must contain exactly 64 hexadecimal digits")
    signer_digest = bytes.fromhex(args.signer_sha256)

    args.output_apk.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.input_apk, "r") as source:
        missing = set(LIBRARIES) - set(source.namelist())
        if missing:
            raise SystemExit(f"APK missing required native library entries: {sorted(missing)}")
        patched = {path: patch_library(source.read(path), path, args.new_package, signer_digest)
                   for path in LIBRARIES}
        with zipfile.ZipFile(args.output_apk, "w") as destination:
            for info in source.infolist():
                payload = patched.get(info.filename)
                if payload is None:
                    payload = source.read(info.filename)
                destination.writestr(info, payload)

    print("NATIVE IDENTITY PATCH PASSED")
    print(f"- Package path pin updated: {OLD_PACKAGE} -> {args.new_package}")
    print(f"- Native certificate pin updated: {args.signer_sha256.lower()}")
    print("- Both ARM64 and ARMv7 native libraries patched")
    print("- Native launch/resume initialization code was not changed")
    print(f"Wrote {args.output_apk}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
