#!/usr/bin/env python3
"""Regression tests for native Tools Studio runtime integration."""
from __future__ import annotations
import argparse
import hashlib
import struct
import sys
import zipfile
import zlib
from pathlib import Path

REQUIRED = (
    b"ToolsClickCallback", b"ToolsOverlay", b"Tools Studio",
    b"Generate detailed depth map", b"Remove background from selected subject",
    b"Register native Relight effect",
    b"com.google.ai.edge.litert.CompiledModel",
    b"com.google.mediapipe.framework.image.BitmapImageBuilder",
    b"Track whole clip", b"Detailed Depth Anything V2",
    b"onActivityResult", b"android/content/Intent;",
    b"depth/depth_model.tflite", b"depth/depth_fast.tflite",
    b"builtin_native_tools",
    b"Performance Lab", b"Run 8-second frame test", b"Copy diagnostics",
    b"Choreographer", b"getCurrentThermalStatus", b"FrameSampler",
    b"UI frame pacing only", b"System available:",
)
FORBIDDEN = (
    b"MODULE SLOT", b"MODULE ACTIONS ARE NOT WIRED YET",
    b"Relight_Lite_Studio_1.0.0.kfplug", b"Manage effect suites",
)

def verify_dex(path: str, data: bytes) -> None:
    if len(data) < 112 or not data.startswith(b"dex\n") or data[7] != 0:
        raise ValueError(f"{path}: invalid DEX magic/header")
    if hashlib.sha1(data[32:]).digest() != data[12:32]:
        raise ValueError(f"{path}: DEX SHA-1 signature mismatch")
    if (zlib.adler32(data[12:]) & 0xFFFFFFFF) != struct.unpack_from("<I", data, 8)[0]:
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
            dex_names = [n for n in names if n == "classes.dex" or (n.startswith("classes") and n.endswith(".dex"))]
            expected = {"classes.dex", "classes2.dex", "classes3.dex", "classes4.dex"}
            if not expected.issubset(set(dex_names)):
                raise ValueError(f"Expected all four DEX files, found {dex_names}")
            for name in dex_names:
                verify_dex(name, archive.read(name))
            joined = b"\n".join(archive.read(name) for name in dex_names)
            for item in REQUIRED:
                if item not in joined:
                    raise ValueError(f"Native Tools integration string missing: {item.decode('utf-8', 'replace')}")
            for item in FORBIDDEN:
                if item in joined:
                    raise ValueError(f"Deprecated placeholder/extension UI remains: {item.decode('utf-8', 'replace')}")
        print("PASS Tools Studio DEX integrity, Performance Lab diagnostics, and APK archive checks")
        return 0
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
