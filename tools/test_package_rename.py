#!/usr/bin/env python3
"""Verify application-ID rename preserves original compiled/reflection names."""
from __future__ import annotations
import argparse
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dexlite import Dex

ANDROID = "{http://schemas.android.com/apk/res/android}"
OLD = "com.alluka.keyflawx"
NEW = "com.eureka.bru"

def fail(message: str) -> None:
    raise SystemExit("PACKAGE RENAME TEST FAILED: " + message)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("rebuilt_apk", type=Path)
    parser.add_argument("decoded_manifest", type=Path)
    args = parser.parse_args()

    if not args.rebuilt_apk.is_file():
        fail("rebuilt APK missing")
    if not args.decoded_manifest.is_file():
        fail("decoded manifest missing")

    root = ET.parse(args.decoded_manifest).getroot()
    if root.get("package") != NEW:
        fail(f"manifest package is {root.get('package')!r}, expected {NEW!r}")

    component_names = []
    for element in root.iter():
        for key in (ANDROID + "name", ANDROID + "targetActivity", ANDROID + "appComponentFactory"):
            value = element.get(key)
            if value and ("Activity" in value or value.endswith(".App")):
                component_names.append(value)
    if not any(value.endswith(".MainActivity") and value.startswith(OLD + ".") for value in component_names):
        fail("original MainActivity class name was not preserved in manifest")

    with zipfile.ZipFile(args.rebuilt_apk, "r") as zf:
        if zf.testzip() is not None:
            fail("APK ZIP integrity failed")
        if "classes3.dex" not in zf.namelist():
            fail("classes3.dex missing")
        dex_bytes = zf.read("classes3.dex")

    temp = args.rebuilt_apk.parent / ".package-rename-check.dex"
    temp.write_bytes(dex_bytes)
    try:
        dex = Dex(str(temp))
    finally:
        temp.unlink(missing_ok=True)

    required_strings = [
        OLD + ".security.NativeGuardBridge",
        OLD + ".export.ExportCodecCompatHelper",
    ]
    for value in required_strings:
        if value not in dex.strs:
            fail(f"reflection/stacktrace class string was rewritten or lost: {value}")
    forbidden_strings = [
        NEW + ".security.NativeGuardBridge",
        NEW + ".export.ExportCodecCompatHelper",
    ]
    for value in forbidden_strings:
        if value in dex.strs:
            fail(f"bad new-package class string found: {value}")

    class_names = {item["name"] for item in dex.classes}
    if "Lcom/alluka/keyflawx/security/NativeGuardBridge;" not in class_names:
        fail("NativeGuardBridge DEX class descriptor missing")
    if "Lcom/alluka/keyflawx/export/ExportCodecCompatHelper;" not in class_names:
        fail("ExportCodecCompatHelper DEX class descriptor missing")

    print("PACKAGE RENAME TEST PASSED")
    print("- Manifest application ID is com.eureka.bru")
    print("- MainActivity remains in the original compiled class namespace")
    print("- NativeGuardBridge reflective Class.forName target preserved")
    print("- ExportCodecCompatHelper stack-trace matching string preserved")

if __name__ == "__main__":
    main()
