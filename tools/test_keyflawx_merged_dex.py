#!/usr/bin/env python3
"""Static checks for the merged KeyflawX 1.0 APK secondary DEX."""
from __future__ import annotations
import argparse
import hashlib
import struct
import sys
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from patch_manifest_identity import parse_axml, r16, r32  # noqa: E402

PACKAGE = "com.eureka.keyflawy"
LAUNCHER = "Lcom/alluka/keyflawx/MainActivity;"
ADS_PROVIDER_DEP = "LF2hTx;"
EXPECTED_SECONDARY_CLASSES = 7057


def require(ok: bool, message: str) -> None:
    if not ok:
        raise SystemExit("KEYFLAWX MERGED DEX TEST FAILED: " + message)


def dex_class_names(data: bytes) -> tuple[set[str], dict[str, int]]:
    require(len(data) >= 112 and data[:4] == b"dex\n", "invalid secondary DEX magic")

    def u32(offset: int) -> int:
        require(0 <= offset <= len(data) - 4, "DEX offset out of bounds")
        return struct.unpack_from("<I", data, offset)[0]

    def uleb(pos: int) -> tuple[int, int]:
        value = shift = 0
        for _ in range(5):
            require(pos < len(data), "truncated ULEB128")
            byte = data[pos]
            pos += 1
            value |= (byte & 0x7F) << shift
            if byte < 0x80:
                return value, pos
            shift += 7
        raise SystemExit("KEYFLAWX MERGED DEX TEST FAILED: invalid ULEB128")

    string_count, string_off = u32(56), u32(60)
    type_count, type_off = u32(64), u32(68)
    class_count, class_off = u32(96), u32(100)
    strings = []
    for index in range(string_count):
        offset = u32(string_off + index * 4)
        _length, offset = uleb(offset)
        end = data.find(b"\0", offset)
        require(end >= 0, "unterminated DEX string")
        strings.append(data[offset:end].decode("utf-8", "replace"))
    types = []
    for index in range(type_count):
        string_index = u32(type_off + index * 4)
        require(string_index < len(strings), "invalid DEX type descriptor index")
        types.append(strings[string_index])
    names = set()
    for index in range(class_count):
        type_index = u32(class_off + index * 32)
        require(type_index < len(types), "invalid class_def type index")
        name = types[type_index]
        require(name not in names, f"duplicate class definition {name}")
        names.add(name)
    counts = {
        "strings": string_count,
        "types": type_count,
        "fields": u32(80),
        "methods": u32(88),
        "classes": class_count,
    }
    return names, counts


def manifest_version(data: bytes) -> tuple[str | None, int | None, str | None]:
    chunks, strings, _ = parse_axml(data)
    package = version = None
    version_code = None
    for kind, offset, _size in chunks:
        if kind != 0x0102 or strings[r32(data, offset + 20)] != "manifest":
            continue
        start, size, count = r16(data, offset + 24), r16(data, offset + 26), r16(data, offset + 28)
        for index in range(count):
            attr = offset + 16 + start + index * size
            name = strings[r32(data, attr + 4)]
            raw = r32(data, attr + 8)
            value_type = data[attr + 15]
            value = r32(data, attr + 16)
            if name == "package":
                package = strings[raw]
            elif name == "versionName":
                version = strings[value if value_type == 3 else raw]
            elif name == "versionCode":
                require(value_type == 0x10, "versionCode is not an integer")
                version_code = value
    return package, version_code, version


def resource_package_names(data: bytes) -> list[str]:
    require(len(data) >= 12 and struct.unpack_from("<H", data, 0)[0] == 2, "invalid resources.arsc")
    pos = struct.unpack_from("<H", data, 2)[0]; names = []
    while pos < len(data):
        typ, header_size, size = struct.unpack_from("<HHI", data, pos)
        require(size >= header_size and pos + size <= len(data), "invalid resource-table chunk")
        if typ == 0x0200:
            require(header_size >= 0x120, "short ResTable_package header")
            names.append(data[pos+12:pos+12+256].decode("utf-16le", "replace").split(chr(0), 1)[0])
        pos += size
    require(pos == len(data), "resource-table chunk sizes do not add up")
    return names

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("apk", type=Path)
    args = parser.parse_args()
    require(args.apk.is_file(), "APK is missing")
    with zipfile.ZipFile(args.apk) as apk:
        require(apk.testzip() is None, "APK ZIP integrity failed")
        names = set(apk.namelist())
        require("classes.dex" in names and "classes2.dex" in names, "primary/secondary DEX missing")
        require("classes3.dex" not in names, "obsolete third DEX still present")
        primary, primary_counts = dex_class_names(apk.read("classes.dex"))
        secondary_raw = apk.read("classes2.dex")
        secondary, counts = dex_class_names(secondary_raw)
        require(LAUNCHER in secondary, "MainActivity is not in classes2.dex")
        require(ADS_PROVIDER_DEP in secondary, "F2hTx provider dependency is not in classes2.dex")
        require("Lcom/alluka/keyflawx/auth/AccountPolicy;" in secondary, "AccountPolicy is missing")
        require("Lcom/alluka/keyflawx/auth/AccountPolicyManager;" in secondary, "AccountPolicyManager is missing")
        require(len(secondary) == EXPECTED_SECONDARY_CLASSES, f"expected {EXPECTED_SECONDARY_CLASSES} secondary classes, found {len(secondary)}")
        require(not (primary & secondary), "class definitions overlap between primary and secondary DEX")
        require(all(counts[key] < 65536 for key in ("strings", "types", "fields", "methods")), "DEX ID limit exceeded")
        require(secondary_raw[12:32] == hashlib.sha1(secondary_raw[32:]).digest(), "secondary DEX SHA-1 invalid")
        require(struct.unpack_from("<I", secondary_raw, 8)[0] == (zlib.adler32(secondary_raw[12:]) & 0xFFFFFFFF), "secondary DEX Adler-32 invalid")
        package, version_code, version_name = manifest_version(apk.read("AndroidManifest.xml"))
        require(package == PACKAGE, f"wrong package: {package}")
        require(resource_package_names(apk.read("resources.arsc")) == [PACKAGE],
                "resources.arsc package name does not match manifest")
        require(version_code == 2 and version_name == "1.0", f"wrong maintenance version: {version_name} ({version_code})")
        require("com.google.android.gms.ads.MobileAdsInitProvider" in apk.read("AndroidManifest.xml").decode("latin1", "ignore") or
                any("com.google.android.gms.ads.MobileAdsInitProvider" == s for s in parse_axml(apk.read("AndroidManifest.xml"))[1]),
                "MobileAdsInitProvider manifest declaration was removed")
    print("KEYFLAWX MERGED DEX TEST PASSED")
    print(f"- classes2.dex contains {counts['classes']} classes, including MainActivity and F2hTx")
    print(f"- merged DEX method IDs: {counts['methods']}")
    print("- classes3.dex removed; primary/secondary class definitions do not overlap")
    print("- package and app version 1.0 (versionCode 2) verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
