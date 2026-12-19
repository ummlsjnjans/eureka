#!/usr/bin/env python3
"""Regression checks for the compact Tools overlay APK integration."""
from __future__ import annotations

import argparse
import hashlib
import struct
import sys
import zlib
import zipfile
from pathlib import Path

REQUIRED_DEX_STRINGS = (
    b"ToolsOverlay",
    b"ToolsClickCallback",
    b"Manage effect suites",
    b"Effect Suites is unavailable in this build.",
    b"com.alluka.keyflawx.effects.loader.SuiteOnClick",
    b"Your current project and timeline are left unchanged.",
    b"Depth Anything V2 Small",
    b"Background Remover",
    b"Roto Brush",
    b"Relight Lite",
    b"Relight_Lite_Studio_1.0.0.kfplug",
    b"Settings",
)
FORBIDDEN_UI_STRINGS = (b"MODULE SLOT", b"MODULE ACTIONS ARE NOT WIRED YET")


def verify_dex(path: str, data: bytes) -> None:
    if len(data) < 112 or not data.startswith(b"dex\n") or data[7] != 0:
        raise ValueError(f"{path}: invalid DEX magic/header")
    expected_signature = data[12:32]
    actual_signature = hashlib.sha1(data[32:]).digest()
    if actual_signature != expected_signature:
        raise ValueError(f"{path}: DEX SHA-1 signature mismatch")
    expected_checksum = struct.unpack_from("<I", data, 8)[0]
    actual_checksum = zlib.adler32(data[12:]) & 0xFFFFFFFF
    if actual_checksum != expected_checksum:
        raise ValueError(f"{path}: DEX Adler-32 checksum mismatch")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path)
    args = parser.parse_args()
    try:
        with zipfile.ZipFile(args.apk, "r") as archive:
            bad = archive.testzip()
            if bad:
                raise ValueError(f"APK ZIP CRC failure: {bad}")
            names = archive.namelist()
            if len(names) != len(set(names)):
                raise ValueError("APK contains duplicate ZIP paths")
            dex_names = [name for name in names if name == "classes.dex" or (name.startswith("classes") and name.endswith(".dex"))]
            if not {"classes.dex", "classes2.dex", "classes3.dex", "classes4.dex"}.issubset(set(dex_names)):
                raise ValueError(f"Expected all four DEX files, found {dex_names}")
            for name in dex_names:
                verify_dex(name, archive.read(name))

            joined = b"\n".join(archive.read(name) for name in dex_names)
            for value in REQUIRED_DEX_STRINGS:
                if value not in joined:
                    raise ValueError(f"Expected Tools integration string missing: {value.decode('utf-8', 'replace')}")
            for value in FORBIDDEN_UI_STRINGS:
                if value in joined:
                    raise ValueError(f"Old placeholder UI string remains: {value.decode('utf-8', 'replace')}")

        print("PASS compact Tools workspace DEX signatures, callback/UI strings and ZIP CRC")
        return 0
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
