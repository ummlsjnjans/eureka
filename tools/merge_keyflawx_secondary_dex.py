#!/usr/bin/env python3
"""Merge the exact KeyflawX 1.7.2 secondary DEX files into classes2.dex.

Some target loaders fail to resolve classes kept in classes3.dex during provider
startup. This uses the official D8 merger to merge classes2.dex + classes3.dex
without shrinking or renaming classes, then removes the obsolete third DEX.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import tempfile
import zipfile
import struct
import zlib
from pathlib import Path

from patch_manifest_identity import parse_axml, r16, r32, w32

PACKAGE = "com.eureka.keyflawx"
LAUNCHER = "Lcom/alluka/keyflawx/MainActivity;"
ADS_PROVIDER_DEP = "LF2hTx;"


def uleb(data: bytes, pos: int) -> tuple[int, int]:
    value = shift = 0
    for _ in range(5):
        byte = data[pos]
        pos += 1
        value |= (byte & 0x7F) << shift
        if byte < 0x80:
            return value, pos
        shift += 7
    raise ValueError("Invalid DEX ULEB128")


def dex_class_names(data: bytes) -> set[str]:
    if len(data) < 112 or data[:4] != b"dex\n" or data[7] != 0:
        raise ValueError("Not a valid standard DEX file")

    def u32(offset: int) -> int:
        if offset < 0 or offset + 4 > len(data):
            raise ValueError("DEX table offset out of range")
        return struct.unpack_from("<I", data, offset)[0]

    file_size = u32(32)
    if file_size != len(data) or u32(36) != 112:
        raise ValueError("DEX header file size/header size mismatch")
    string_count, string_off = u32(56), u32(60)
    type_count, type_off = u32(64), u32(68)
    class_count, class_off = u32(96), u32(100)

    strings: list[str] = []
    for index in range(string_count):
        offset = u32(string_off + index * 4)
        _utf16_size, offset = uleb(data, offset)
        end = data.find(b"\0", offset)
        if end < 0:
            raise ValueError("Unterminated DEX string")
        strings.append(data[offset:end].decode("utf-8", "replace"))

    types: list[str] = []
    for index in range(type_count):
        string_index = u32(type_off + index * 4)
        if string_index >= len(strings):
            raise ValueError("DEX type descriptor string index out of range")
        types.append(strings[string_index])

    names: set[str] = set()
    for index in range(class_count):
        type_index = u32(class_off + index * 32)
        if type_index >= len(types):
            raise ValueError("DEX class_def type index out of range")
        name = types[type_index]
        if name in names:
            raise ValueError(f"Duplicate class definition: {name}")
        names.add(name)
    return names


def check_dex_integrity(data: bytes, label: str) -> None:
    if data[12:32] != hashlib.sha1(data[32:]).digest():
        raise ValueError(f"{label}: DEX SHA-1 signature is invalid")
    if struct.unpack_from("<I", data, 8)[0] != (zlib.adler32(data[12:]) & 0xFFFFFFFF):
        raise ValueError(f"{label}: DEX Adler-32 checksum is invalid")


def patch_version_code(manifest: bytes, version_code: int) -> bytes:
    chunks, strings, _outer_header = parse_axml(manifest)
    out = bytearray(manifest)
    hits = 0
    for chunk_type, offset, _size in chunks:
        if chunk_type != 0x0102:
            continue
        if strings[r32(manifest, offset + 20)] != "manifest":
            continue
        attr_start, attr_size, attr_count = (
            r16(manifest, offset + 24),
            r16(manifest, offset + 26),
            r16(manifest, offset + 28),
        )
        first = offset + 16 + attr_start
        for index in range(attr_count):
            attr = first + index * attr_size
            name = strings[r32(manifest, attr + 4)]
            if name == "versionCode":
                if manifest[attr + 15] != 0x10:
                    raise ValueError("Manifest versionCode is not an integer")
                previous = r32(manifest, attr + 16)
                if previous != 1:
                    raise ValueError(f"Expected source versionCode 1, found {previous}")
                w32(out, attr + 16, version_code)
                hits += 1
    if hits != 1:
        raise ValueError(f"Expected one manifest versionCode attribute, found {hits}")
    parsed, _strings_after, _ = parse_axml(bytes(out))
    if not parsed:
        raise ValueError("Manifest became empty after versionCode patch")
    return bytes(out)


def strip_alignment_fields(extra: bytes) -> bytes:
    result = bytearray()
    pos = 0
    while pos < len(extra):
        if pos + 4 > len(extra):
            raise ValueError("Truncated ZIP extra field")
        field_id, size = struct.unpack_from("<HH", extra, pos)
        end = pos + 4 + size
        if end > len(extra):
            raise ValueError("Invalid ZIP extra field length")
        if field_id != 0xD935:
            result.extend(extra[pos:end])
        pos = end
    return bytes(result)


def merge(apk: Path, output: Path, d8_jar: Path, version_code: int) -> None:
    if not apk.is_file() or not d8_jar.is_file():
        raise ValueError("Input APK or D8 jar is missing")

    with tempfile.TemporaryDirectory(prefix="keyflawx-dexmerge-") as tmp:
        temp = Path(tmp)
        inp = temp / "input"
        dexout = temp / "d8-output"
        inp.mkdir()
        dexout.mkdir()
        with zipfile.ZipFile(apk, "r") as source:
            if source.testzip() is not None:
                raise ValueError("Input APK ZIP integrity failed")
            names = set(source.namelist())
            if not {"classes.dex", "classes2.dex", "classes3.dex", "AndroidManifest.xml"} <= names:
                raise ValueError("Expected primary, second and third DEX files are required")
            dex2 = source.read("classes2.dex")
            dex3 = source.read("classes3.dex")
            classes2 = dex_class_names(dex2)
            classes3 = dex_class_names(dex3)
            if classes2 & classes3:
                raise ValueError("Secondary DEX inputs contain duplicate class definitions")
            if LAUNCHER not in classes3 or ADS_PROVIDER_DEP not in classes2:
                raise ValueError("Expected launcher / provider dependency layout has changed")
            (inp / "classes2.dex").write_bytes(dex2)
            (inp / "classes3.dex").write_bytes(dex3)

        command = [
            "java", "-cp", str(d8_jar), "com.android.tools.r8.D8",
            "--min-api", "26", "--output", str(dexout),
            str(inp / "classes2.dex"), str(inp / "classes3.dex"),
        ]
        subprocess.run(command, check=True)
        outputs = sorted(dexout.glob("classes*.dex"))
        if [path.name for path in outputs] != ["classes.dex"]:
            raise ValueError(f"Expected one merged DEX, D8 produced {[p.name for p in outputs]}")
        merged = outputs[0].read_bytes()
        check_dex_integrity(merged, "merged classes2.dex")
        merged_classes = dex_class_names(merged)
        if merged_classes != classes2 | classes3:
            missing = sorted((classes2 | classes3) - merged_classes)
            added = sorted(merged_classes - (classes2 | classes3))
            raise ValueError(f"D8 changed secondary class set: missing={missing[:5]}, added={added[:5]}")
        if LAUNCHER not in merged_classes or ADS_PROVIDER_DEP not in merged_classes:
            raise ValueError("Merged DEX does not contain both startup-critical classes")
        for offset, label in ((56, "string_ids"), (64, "type_ids"), (80, "field_ids"), (88, "method_ids")):
            count = struct.unpack_from("<I", merged, offset)[0]
            if count >= 65536:
                raise ValueError(f"Merged DEX {label} count exceeds 16-bit limit: {count}")

        with zipfile.ZipFile(apk, "r") as source:
            manifest = patch_version_code(source.read("AndroidManifest.xml"), version_code)
            output.parent.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(output, "w", allowZip64=True) as target:
                target.comment = source.comment
                for old in source.infolist():
                    upper = old.filename.upper()
                    if old.filename == "classes3.dex":
                        continue
                    if upper == "META-INF/MANIFEST.MF" or (
                        upper.startswith("META-INF/")
                        and upper.endswith((".SF", ".RSA", ".DSA", ".EC"))
                    ):
                        continue
                    info = zipfile.ZipInfo(old.filename, old.date_time)
                    for attribute in (
                        "compress_type", "comment", "create_system", "create_version",
                        "extract_version", "flag_bits", "volume", "internal_attr", "external_attr",
                    ):
                        setattr(info, attribute, getattr(old, attribute))
                    info.extra = strip_alignment_fields(old.extra)
                    if old.filename == "classes2.dex":
                        payload = merged
                    elif old.filename == "AndroidManifest.xml":
                        payload = manifest
                    else:
                        payload = source.read(old.filename)
                    target.writestr(info, payload)

    with zipfile.ZipFile(output, "r") as result:
        if result.testzip() is not None:
            raise ValueError("Merged APK ZIP integrity failed")
        entries = set(result.namelist())
        if "classes3.dex" in entries or "classes2.dex" not in entries:
            raise ValueError("Merged APK DEX entry layout is incorrect")
        final_classes = dex_class_names(result.read("classes2.dex"))
        if final_classes != classes2 | classes3:
            raise ValueError("Merged APK lost secondary DEX classes")
    print("KEYFLAWX SECONDARY DEX MERGE PASSED")
    print(f"classes2.dex: {len(merged_classes)} classes")
    print("MainActivity and F2hTx are together in classes2.dex")
    print(f"versionCode: {version_code}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_apk", type=Path)
    parser.add_argument("output_apk", type=Path)
    parser.add_argument("--d8-jar", type=Path, required=True)
    parser.add_argument("--version-code", type=int, default=2)
    args = parser.parse_args()
    if args.version_code <= 1:
        parser.error("--version-code must be greater than the previous 1.0 build")
    merge(args.input_apk, args.output_apk, args.d8_jar, args.version_code)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
