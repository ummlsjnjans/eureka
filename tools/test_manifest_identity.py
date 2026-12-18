#!/usr/bin/env python3
"""Assert direct APK identity rewriting touches only the manifest and app media path."""
from __future__ import annotations
import argparse
import struct
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from patch_manifest_identity import (  # noqa: E402
    CLASS_PACKAGE_DEFAULT, parse_axml, patch_dex_media_path, patch_manifest,
    patch_resource_table_package, r16, r32
)

def is_signature_file(name: str) -> bool:
    up = name.upper()
    return up == "META-INF/MANIFEST.MF" or (
        up.startswith("META-INF/") and up.endswith((".SF", ".RSA", ".DSA", ".EC"))
    )

def manifest_identity(data: bytes):
    chunks, strings, _ = parse_axml(data)
    package = None
    version_code = None
    permission_values, authority_values, component_names = [], [], []
    for typ, off, _size in chunks:
        if typ != 0x0102:
            continue
        tag = strings[r32(data, off + 20)]
        attr_start, attr_size, attr_count = r16(data, off + 24), r16(data, off + 26), r16(data, off + 28)
        for i in range(attr_count):
            a = off + 16 + attr_start + i * attr_size
            name = strings[r32(data, a + 4)]
            raw_idx = r32(data, a + 8)
            value_type, data_idx = data[a + 15], r32(data, a + 16)
            value_idx = data_idx if value_type == 3 and data_idx != 0xFFFFFFFF else raw_idx
            value = strings[value_idx] if value_idx != 0xFFFFFFFF and value_idx < len(strings) else None
            if tag == "manifest" and name == "package":
                package = value
            if tag == "manifest" and name == "versionCode" and value_type == 0x10:
                version_code = data_idx
            if tag in {"permission", "permission-tree", "uses-permission", "uses-permission-sdk-23", "uses-permission-sdk-m"} and name == "name" and value:
                permission_values.append(value)
            if name == "authorities" and value:
                authority_values.append(value)
            if name in {"name", "targetActivity", "appComponentFactory"} and value:
                component_names.append(value)
    if package is None or version_code is None:
        raise AssertionError("Manifest package/versionCode is missing")
    return package, version_code, permission_values, authority_values, component_names

def assert_manifest_chunk_alignment(data: bytes) -> None:
    if len(data) % 4:
        raise AssertionError(f"AndroidManifest.xml size is not 4-byte aligned: {len(data):#x}")
    chunks, _strings, header_size = parse_axml(data)
    if header_size % 4:
        raise AssertionError(f"XML header is not aligned: {header_size:#x}")
    for typ, off, size in chunks:
        if off % 4 or size % 4:
            raise AssertionError(
                f"Unaligned manifest chunk type={typ:#x} offset={off:#x} size={size:#x}"
            )


def resource_package_names(data: bytes) -> list[str]:
    if len(data) < 12 or r16(data, 0) != 0x0002 or r32(data, 4) != len(data):
        raise AssertionError("resources.arsc header is invalid")
    names = []
    pos = r16(data, 2)
    while pos < len(data):
        if pos + 8 > len(data):
            raise AssertionError("resources.arsc chunk header is truncated")
        typ, header_size, chunk_size = struct.unpack_from("<HHI", data, pos)
        if chunk_size < header_size or pos + chunk_size > len(data):
            raise AssertionError("resources.arsc chunk size is invalid")
        if typ == 0x0200:
            if header_size < 0x120:
                raise AssertionError("ResTable_package header is too small")
            name = data[pos + 12:pos + 12 + 256].decode("utf-16le", "replace").split(chr(0), 1)[0]
            names.append(name)
        pos += chunk_size
    if pos != len(data):
        raise AssertionError("resources.arsc chunks do not end at file boundary")
    return names


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input_apk", type=Path)
    parser.add_argument("output_apk", type=Path)
    parser.add_argument("--new-package", default="com.eureka.keyflawx")
    parser.add_argument("--class-package", default=CLASS_PACKAGE_DEFAULT)
    args = parser.parse_args()
    if not args.input_apk.is_file() or not args.output_apk.is_file():
        raise SystemExit("Input or output APK does not exist")

    with zipfile.ZipFile(args.input_apk) as src, zipfile.ZipFile(args.output_apk) as out:
        bad = out.testzip()
        if bad:
            raise SystemExit(f"Output ZIP CRC failed at {bad}")
        source_names = set(src.namelist())
        expected_names = {n for n in source_names if not is_signature_file(n)}
        output_names = set(out.namelist())
        if expected_names != output_names:
            raise SystemExit(f"Archive entries changed unexpectedly: missing={expected_names-output_names}; extra={output_names-expected_names}")

        expected_manifest, report = patch_manifest(src.read("AndroidManifest.xml"), args.new_package, args.class_package)
        if out.read("AndroidManifest.xml") != expected_manifest:
            raise SystemExit("Manifest does not match the expected narrow identity transformation")
        assert_manifest_chunk_alignment(out.read("AndroidManifest.xml"))

        for name in sorted(expected_names):
            if name == "AndroidManifest.xml":
                continue
            before, after = src.read(name), out.read(name)
            if name.startswith("classes") and name.endswith(".dex"):
                expected_dex, _count = patch_dex_media_path(before, args.class_package, args.new_package)
                if after != expected_dex:
                    raise SystemExit(f"Unexpected DEX modification in {name}")
            elif name == "resources.arsc":
                expected_arsc = patch_resource_table_package(
                    before, CLASS_PACKAGE_DEFAULT, args.new_package
                )
                if after != expected_arsc:
                    raise SystemExit("Resource table package identity was not patched exactly")
            elif before != after:
                raise SystemExit(f"Unexpected payload modification: {name}")

        package, version_code, permissions, authorities, components = manifest_identity(out.read("AndroidManifest.xml"))
        resource_packages = resource_package_names(out.read("resources.arsc"))
        if resource_packages != [args.new_package]:
            raise SystemExit(
                f"Manifest/resource package mismatch: manifest={package}, resources={resource_packages}"
            )
        if package != args.new_package:
            raise SystemExit(f"Wrong app ID: {package}")
        if version_code != report["version_code"]:
            raise SystemExit("Version code did not increment as expected")
        stale = [v for v in permissions + authorities if args.class_package in v]
        if stale:
            raise SystemExit(f"Old app-owned permission/authority remains: {stale}")
        if not any(v == "com.angkin.keyflow.MainActivity" for v in components):
            raise SystemExit("Editor MainActivity launcher reference was not installed")
        if any(is_signature_file(n) for n in out.namelist()):
            raise SystemExit("Stale original v1 signature metadata remains")

    print("DIRECT IDENTITY TEST PASSED")
    print(f"- App ID: {package}")
    print(f"- Version code: {version_code}")
    print("- The final manifest and each binary-XML chunk meet Android 4-byte alignment requirements")
    print("- Manifest and resources.arsc package identities match")
    print("- App-owned custom permission and provider authorities were renamed")
    print("- Manifest launcher points to com.angkin.keyflow.MainActivity")
    print("- All DEX files except the same-length media path are unchanged")
    print("- Only the intended manifest, resource-table package field and media-path DEX string changed")
    print("- All remaining resources, native libraries, assets and archive payloads are unchanged")
    print("- Stale v1 signature metadata removed before re-signing")

if __name__ == "__main__":
    main()
