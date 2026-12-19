#!/usr/bin/env python3
"""Verify the final APK carries the pinned Depth Anything V2 model and license."""
from __future__ import annotations

import argparse
import hashlib
import sys
import zipfile
from pathlib import Path

EXPECTED_SHA256 = "f74509422e4a9270a354b249a9193abdd4903354be63701262238a7f4b869611"
MODEL_PATH = "assets/depth/depth_model.tflite"
LICENSE_PATH = "assets/depth/LICENSE-DEPTH-ANYTHING-V2-SMALL.txt"
NOTICE_PATH = "assets/depth/NOTICE-DEPTH-ANYTHING-V2-SMALL.txt"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path)
    args = parser.parse_args()
    try:
        with zipfile.ZipFile(args.apk, "r") as archive:
            if archive.testzip() is not None:
                raise ValueError("APK ZIP CRC check failed")
            names = archive.namelist()
            for name in (MODEL_PATH, LICENSE_PATH, NOTICE_PATH):
                if names.count(name) != 1:
                    raise ValueError(f"Expected exactly one {name}")
            model = archive.read(MODEL_PATH)
            actual = hashlib.sha256(model).hexdigest()
            if actual != EXPECTED_SHA256:
                raise ValueError(f"Detailed model SHA-256 mismatch: {actual}")
            license_text = archive.read(LICENSE_PATH)
            if b"Apache License" not in license_text or b"Version 2.0" not in license_text:
                raise ValueError("Apache 2.0 model license missing or invalid")
            notice = archive.read(NOTICE_PATH)
            if b"relative monocular depth" not in notice:
                raise ValueError("Relative-depth notice missing")
        print(f"PASS final APK Depth Anything V2 model asset ({len(model):,} bytes; SHA-256 verified)")
        return 0
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
