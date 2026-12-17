#!/usr/bin/env python3
"""Move the KeyflawX launcher DEX from the third to the first secondary slot.

The DEX payloads are not rewritten: classes2.dex and classes3.dex are swapped
as ZIP entries. This preserves every DEX ID, class definition and code item.
"""
from __future__ import annotations

import argparse
import hashlib
import zipfile
from pathlib import Path

EXPECTED_LAUNCHER_DEX_SHA256 = "b8c97851c615f84519c1a19bff1dc52e3f01b0cbb3c3dd549da3155fb24ece0f"
LAUNCHER = "Lcom/alluka/keyflawx/MainActivity;"


def read_uleb(data: bytes, pos: int) -> tuple[int, int]:
    value = shift = 0
    for _ in range(5):
        byte = data[pos]
        pos += 1
        value |= (byte & 0x7F) << shift
        if byte < 0x80:
            return value, pos
        shift += 7
    raise ValueError("Invalid ULEB128 value")


def class_names(data: bytes) -> set[str]:
    if data[:4] != b"dex\\n":
        raise ValueError("Entry is not a DEX file")

    def u32(pos: int) -> int:
        import struct
        return struct.unpack_from("<I", data, pos)[0]

    string_count, string_off = u32(56), u32(60)
    type_count, type_off = u32(64), u32(68)
    class_count, class_off = u32(96), u32(100)

    strings: list[str] = []
    for index in range(string_count):
        pos = u32(string_off + index * 4)
        _utf16_len, pos = read_uleb(data, pos)
        end = data.index(0, pos)
        strings.append(data[pos:end].decode("utf-8", "replace"))

    types = [strings[u32(type_off + index * 4)] for index in range(type_count)]
    result: set[str] = set()
    for index in range(class_count):
        type_index = u32(class_off + index * 32)
        if type_index >= len(types):
            raise ValueError(f"class_def {index} has an invalid type index")
        result.add(types[type_index])
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_apk", type=Path)
    parser.add_argument("output_apk", type=Path)
    args = parser.parse_args()
    if not args.input_apk.is_file():
        parser.error("Input APK does not exist")
    if args.input_apk.resolve() == args.output_apk.resolve():
        parser.error("Input and output APK paths must differ")

    args.output_apk.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.input_apk, "r") as source:
        names = set(source.namelist())
        if not {"classes.dex", "classes2.dex", "classes3.dex"} <= names:
            raise SystemExit("Expected classes.dex, classes2.dex and classes3.dex")

        dex2 = source.read("classes2.dex")
        dex3 = source.read("classes3.dex")
        if hashlib.sha256(dex3).hexdigest() != EXPECTED_LAUNCHER_DEX_SHA256:
            raise SystemExit("Unsupported classes3.dex fingerprint; refusing to reorder")
        if LAUNCHER not in class_names(dex3):
            raise SystemExit("Launcher class is not defined in classes3.dex")
        if LAUNCHER in class_names(dex2):
            raise SystemExit("Launcher class already exists in classes2.dex")

        replacement = {"classes2.dex": dex3, "classes3.dex": dex2}
        with zipfile.ZipFile(args.output_apk, "w", allowZip64=True) as target:
            target.comment = source.comment
            for old in source.infolist():
                info = zipfile.ZipInfo(old.filename, old.date_time)
                for attribute in (
                    "compress_type", "comment", "extra", "create_system",
                    "create_version", "extract_version", "flag_bits", "volume",
                    "internal_attr", "external_attr",
                ):
                    setattr(info, attribute, getattr(old, attribute))
                payload = replacement.get(old.filename)
                if payload is None:
                    payload = source.read(old.filename)
                target.writestr(info, payload)

    with zipfile.ZipFile(args.output_apk, "r") as result:
        if result.testzip() is not None:
            raise SystemExit("ZIP integrity check failed after DEX slot reorder")
        if LAUNCHER not in class_names(result.read("classes2.dex")):
            raise SystemExit("Launcher did not land in classes2.dex")
        if LAUNCHER in class_names(result.read("classes3.dex")):
            raise SystemExit("Launcher is still present in classes3.dex")

    print("KEYFLAWX LAUNCHER DEX SLOT TEST PASSED")
    print("Launcher class moved to classes2.dex; original DEX payloads preserved.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
