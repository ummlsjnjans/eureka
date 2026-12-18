#!/usr/bin/env python3
"""Carry only DEX edits from the obfuscated toolbar patch into a clean APK.

The toolbar patcher's ZIP rewrite also mutates AndroidManifest.xml. That is
outside its intended scope and produced a malformed binary-XML chunk. This
step copies the already identity-patched APK as the authoritative archive and
substitutes only DEX payloads which differ in the patcher's output.
"""
from __future__ import annotations

import argparse
import hashlib
import zipfile
from pathlib import Path


def fail(message: str) -> None:
    raise SystemExit("DEX PATCH ISOLATION FAILED: " + message)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original_apk", type=Path)
    parser.add_argument("patched_apk", type=Path)
    parser.add_argument("output_apk", type=Path)
    args = parser.parse_args()

    for path in (args.original_apk, args.patched_apk):
        if not path.is_file():
            fail(f"APK not found: {path}")

    args.output_apk.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.original_apk, "r") as original, zipfile.ZipFile(args.patched_apk, "r") as patched:
        bad = original.testzip()
        if bad:
            fail(f"Original APK ZIP CRC failed at {bad}")
        bad = patched.testzip()
        if bad:
            fail(f"Toolbar-patched APK ZIP CRC failed at {bad}")

        original_names = original.namelist()
        patched_names = patched.namelist()
        if len(original_names) != len(set(original_names)) or len(patched_names) != len(set(patched_names)):
            fail("Duplicate ZIP entry names are not supported")
        if set(original_names) != set(patched_names):
            fail(
                "Toolbar patch changed archive entry set; "
                f"missing={sorted(set(original_names) - set(patched_names))}, "
                f"added={sorted(set(patched_names) - set(original_names))}"
            )

        if "AndroidManifest.xml" not in original_names or "resources.arsc" not in original_names:
            fail("Original APK is missing AndroidManifest.xml or resources.arsc")

        manifest_before = original.read("AndroidManifest.xml")
        resources_before = original.read("resources.arsc")
        changed_dex: list[str] = []
        ignored_non_dex: list[str] = []

        for name in original_names:
            before = original.read(name)
            after = patched.read(name)
            if before == after:
                continue
            if name.endswith(".dex") and name.startswith("classes"):
                changed_dex.append(name)
            else:
                ignored_non_dex.append(name)

        if not changed_dex:
            fail("Toolbar patch produced no changed classes*.dex payloads")

        with zipfile.ZipFile(args.output_apk, "w") as output:
            for info in original.infolist():
                name = info.filename
                payload = patched.read(name) if name in changed_dex else original.read(name)
                output.writestr(info, payload)

    with zipfile.ZipFile(args.output_apk, "r") as output, zipfile.ZipFile(args.original_apk, "r") as original:
        bad = output.testzip()
        if bad:
            fail(f"Isolated APK ZIP CRC failed at {bad}")
        if output.read("AndroidManifest.xml") != manifest_before:
            fail("AndroidManifest.xml did not remain byte-identical to the identity-patched input")
        if output.read("resources.arsc") != resources_before:
            fail("resources.arsc did not remain byte-identical to the identity-patched input")
        for name in original.namelist():
            if name not in changed_dex and output.read(name) != original.read(name):
                fail(f"Unexpected non-DEX payload change in {name}")

    print("DEX PATCH ISOLATION PASSED")
    print("Changed DEX payloads: " + ", ".join(changed_dex))
    print("AndroidManifest.xml and resources.arsc preserved byte-for-byte")
    if ignored_non_dex:
        print("Ignored out-of-scope toolbar patch rewrites: " + ", ".join(ignored_non_dex))
    print("Output: " + str(args.output_apk))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
