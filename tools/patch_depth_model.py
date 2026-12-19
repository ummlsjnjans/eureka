#!/usr/bin/env python3
"""Replace KeyflawX's Detailed depth asset with a pinned LiteRT DA-V2 Small export.

The target APK already loads assets/depth/depth_model.tflite as a fixed
686x518 NCHW FP32-interface model and requests FP32 GPU precision. The pinned
replacement has the same input/output contract and preprocessing.
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import sys
import zipfile

MODEL_SHA256 = "f74509422e4a9270a354b249a9193abdd4903354be63701262238a7f4b869611"
MODEL_REVISION = "178427e448dbf4da93b1e7b1b2abc103ad329bd6"
MODEL_REPO = "https://huggingface.co/litert-community/depth-anything-v2-small"
TARGET_MODEL = "assets/depth/depth_model.tflite"
TARGET_LICENSE = "assets/depth/LICENSE-DEPTH-ANYTHING-V2-SMALL.txt"
TARGET_NOTICE = "assets/depth/NOTICE-DEPTH-ANYTHING-V2-SMALL.txt"
NOTICE = f"""Depth Anything V2 Small — LiteRT model

Model: litert-community/depth-anything-v2-small
Model revision: {MODEL_REVISION}
File: tflite/depth_anything_v2_small_wi8_afp32.tflite
SHA-256: {MODEL_SHA256}

Original model: Depth Anything V2 Small, by Lihe Yang, Bingyi Kang, Zilong
Huang, Zhen Zhao, Xiaogang Xu, Jiashi Feng, and Hengshuang Zhao.
Original project: https://github.com/DepthAnything/Depth-Anything-V2
LiteRT conversion: {MODEL_REPO}

License: Apache License, Version 2.0. The full license is distributed in
{Path(TARGET_LICENSE).name}.

This model estimates relative monocular depth, not calibrated distance in
meters. It uses a fixed RGB input of 686x518, normalized with ImageNet mean
and standard deviation. The existing KeyflawX detailed inference path uses
the matching 686x518 NCHW preprocessing and requests FP32 GPU precision.
"""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rewrite_apk(
    source_apk: Path,
    output_apk: Path,
    model_file: Path,
    license_file: Path,
    expected_sha256: str = MODEL_SHA256,
    minimum_model_size: int = 20_000_000,
) -> None:
    if source_apk.resolve() == output_apk.resolve():
        raise ValueError("Input and output APK paths must be different")
    if not source_apk.is_file() or not model_file.is_file() or not license_file.is_file():
        raise FileNotFoundError("APK, model, or license input is missing")

    model_hash = sha256_file(model_file)
    if model_hash != expected_sha256:
        raise ValueError(
            f"Model SHA-256 mismatch: expected {expected_sha256}, got {model_hash}"
        )
    license_bytes = license_file.read_bytes()
    if b"Apache License" not in license_bytes or b"Version 2.0" not in license_bytes:
        raise ValueError("Downloaded model license is not Apache License 2.0")

    model_bytes = model_file.read_bytes()
    if len(model_bytes) < minimum_model_size or len(model_bytes) > 40_000_000:
        raise ValueError(f"Unexpected model size: {len(model_bytes)} bytes")

    additions = {
        TARGET_LICENSE: license_bytes,
        TARGET_NOTICE: NOTICE.encode("utf-8"),
    }
    output_apk.parent.mkdir(parents=True, exist_ok=True)
    temporary = output_apk.with_suffix(output_apk.suffix + ".tmp")

    try:
        with zipfile.ZipFile(source_apk, "r") as zin:
            bad = zin.testzip()
            if bad:
                raise ValueError(f"Input APK CRC failure in {bad}")
            names = [item.filename for item in zin.infolist()]
            if len(names) != len(set(names)):
                raise ValueError("Input APK contains duplicate ZIP paths")
            if names.count(TARGET_MODEL) != 1:
                raise ValueError(f"Expected exactly one {TARGET_MODEL} in APK")
            if any(name in names for name in additions):
                raise ValueError("Target model license/notice already exists; refusing overwrite")

            with zipfile.ZipFile(temporary, "w") as zout:
                zout.comment = zin.comment
                for info in zin.infolist():
                    if info.filename == TARGET_MODEL:
                        zout.writestr(info, model_bytes)
                    else:
                        zout.writestr(info, zin.read(info.filename))
                for name, data in additions.items():
                    info = zipfile.ZipInfo(name)
                    info.compress_type = zipfile.ZIP_DEFLATED
                    info.external_attr = 0o100644 << 16
                    zout.writestr(info, data)

        with zipfile.ZipFile(temporary, "r") as check:
            bad = check.testzip()
            if bad:
                raise ValueError(f"Output APK CRC failure in {bad}")
            out_names = check.namelist()
            if out_names.count(TARGET_MODEL) != 1:
                raise ValueError("Replacement model missing or duplicated")
            if check.read(TARGET_MODEL) != model_bytes:
                raise ValueError("Replacement model bytes do not match source model")
            if check.read(TARGET_LICENSE) != license_bytes:
                raise ValueError("Model license was not preserved")
            if check.read(TARGET_NOTICE) != NOTICE.encode("utf-8"):
                raise ValueError("Model notice was not preserved")

        os.replace(temporary, output_apk)
    finally:
        if temporary.exists():
            temporary.unlink()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_apk", type=Path)
    parser.add_argument("output_apk", type=Path)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--license", required=True, type=Path)
    args = parser.parse_args()
    try:
        rewrite_apk(args.input_apk, args.output_apk, args.model, args.license)
        print(f"PASS: replaced {TARGET_MODEL} with pinned Depth Anything V2 Small")
        print(f"Model SHA-256: {MODEL_SHA256}")
        print(f"Model size: {args.model.stat().st_size:,} bytes")
        print(f"Output APK: {args.output_apk}")
        return 0
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
