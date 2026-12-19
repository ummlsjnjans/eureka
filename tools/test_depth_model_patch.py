#!/usr/bin/env python3
"""Unit tests for the APK depth-model asset replacement."""
from __future__ import annotations

import hashlib
from pathlib import Path
import tempfile
import zipfile

from patch_depth_model import (
    NOTICE,
    TARGET_LICENSE,
    TARGET_MODEL,
    TARGET_NOTICE,
    rewrite_apk,
)


def write_zip(path: Path, items: dict[str, bytes]) -> None:
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in items.items():
            archive.writestr(name, data)


def main() -> None:
    test_model = b"MODEL-DATA-" * 1024
    test_license = b"Apache License, Version 2.0\nTerms"
    expected = hashlib.sha256(test_model).hexdigest()
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        source = root / "source.apk"
        output = root / "output.apk"
        model = root / "model.tflite"
        license_file = root / "LICENSE"
        model.write_bytes(test_model)
        license_file.write_bytes(test_license)
        base = {
            "AndroidManifest.xml": b"manifest",
            TARGET_MODEL: b"old-depth-model",
            "classes.dex": b"dex-payload",
            "assets/depth/LICENSE-MIT-MiDaS.txt": b"keep-old-license",
        }
        write_zip(source, base)

        rewrite_apk(source, output, model, license_file, expected_sha256=expected, minimum_model_size=1)
        with zipfile.ZipFile(output, "r") as archive:
            assert archive.testzip() is None
            assert archive.read(TARGET_MODEL) == test_model
            assert archive.read("classes.dex") == base["classes.dex"]
            assert archive.read("AndroidManifest.xml") == base["AndroidManifest.xml"]
            assert archive.read("assets/depth/LICENSE-MIT-MiDaS.txt") == base[
                "assets/depth/LICENSE-MIT-MiDaS.txt"
            ]
            assert archive.read(TARGET_LICENSE) == test_license
            assert archive.read(TARGET_NOTICE) == NOTICE.encode("utf-8")
            assert len(archive.namelist()) == len(set(archive.namelist()))

        try:
            rewrite_apk(source, root / "bad.apk", model, license_file, expected_sha256="0" * 64, minimum_model_size=1)
        except ValueError as error:
            assert "SHA-256 mismatch" in str(error)
        else:
            raise AssertionError("Wrong model hash should have been rejected")

    print("PASS depth model APK patcher: exact replacement, legal files, preserved entries, CRC and hash rejection")


if __name__ == "__main__":
    main()
