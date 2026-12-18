#!/usr/bin/env python3
"""Switch the KeyflawX 1.0 launcher to the editor activity with a real Compose root."""
from __future__ import annotations
import argparse, hashlib, struct, zipfile, zlib
from pathlib import Path
from patch_manifest_identity import parse_axml, rebuild_string_pool, is_signature_file

PACKAGE = "com.eureka.keyflawy"
OLD_ACTIVITY = "com.alluka.keyflawx.MainActivity"
NEW_ACTIVITY = "com.angkin.keyflow.MainActivity"
ANDROID_NS = "http://schemas.android.com/apk/res/android"

def u16(b, p): return struct.unpack_from("<H", b, p)[0]
def u32(b, p): return struct.unpack_from("<I", b, p)[0]
def w32(b, p, v): struct.pack_into("<I", b, p, v)

def patch_manifest(data: bytes) -> bytes:
    chunks, strings, outer = parse_axml(data)
    pool_chunk = next((x for x in chunks if x[0] == 1), None)
    if pool_chunk is None:
        raise ValueError("manifest string pool missing")
    pool_off, pool_size = pool_chunk[1], pool_chunk[2]
    replacements = {}
    activity_hits = version_hits = package_hits = 0

    for typ, off, _size in chunks:
        if typ != 0x0102:
            continue
        tag = strings[u32(data, off + 20)]
        start, attr_size, count = struct.unpack_from("<HHH", data, off + 24)
        for i in range(count):
            a = off + 16 + start + i * attr_size
            ns, name_idx, raw_idx = struct.unpack_from("<III", data, a)
            name = strings[name_idx]
            namespace = strings[ns] if ns != 0xFFFFFFFF else ""
            value_type = data[a + 15]
            value_idx = u32(data, a + 16)
            index = value_idx if value_type == 3 and value_idx != 0xFFFFFFFF else raw_idx
            value = strings[index] if index != 0xFFFFFFFF else None

            if tag == "manifest" and name == "package" and namespace == "":
                if value != PACKAGE:
                    raise ValueError(f"unexpected package ID: {value}")
                package_hits += 1
            if tag == "activity" and name == "name" and namespace == ANDROID_NS and value == OLD_ACTIVITY:
                replacements[index] = NEW_ACTIVITY
                activity_hits += 1
            if tag == "manifest" and name == "versionCode" and namespace == ANDROID_NS:
                if value_type != 0x10 or value_idx != 6:
                    raise ValueError(f"expected versionCode 6, found {value_idx}")
                version_hits += 1

    if (package_hits, activity_hits, version_hits) != (1, 1, 1):
        raise ValueError(f"unexpected manifest matches: package={package_hits}, activity={activity_hits}, version={version_hits}")

    new_pool = rebuild_string_pool(data[pool_off:pool_off + pool_size], replacements)
    out = bytearray(data[:outer])
    for typ, off, size in chunks:
        if typ == 1:
            chunk = new_pool
        else:
            chunk = bytearray(data[off:off + size])
            if typ == 0x0102 and strings[u32(data, off + 20)] == "manifest":
                start, attr_size, count = struct.unpack_from("<HHH", data, off + 24)
                for i in range(count):
                    a = 16 + start + i * attr_size
                    name = strings[u32(data, off + a + 4)]
                    ns_idx = u32(data, off + a)
                    namespace = strings[ns_idx] if ns_idx != 0xFFFFFFFF else ""
                    if name == "versionCode" and namespace == ANDROID_NS:
                        w32(chunk, a + 16, 7)
            chunk = bytes(chunk)
        out.extend(chunk)
    w32(out, 4, len(out))

    # Reparse the output: no unverified string-pool edit is allowed.
    final_chunks, final_strings, _ = parse_axml(bytes(out))
    found_package = found_activity = found_version = False
    for typ, off, _size in final_chunks:
        if typ != 0x0102:
            continue
        tag = final_strings[u32(out, off + 20)]
        start, attr_size, count = struct.unpack_from("<HHH", out, off + 24)
        for i in range(count):
            a = off + 16 + start + i * attr_size
            name_idx = u32(out, a + 4)
            raw_idx = u32(out, a + 8)
            value_type = out[a + 15]
            value_idx = u32(out, a + 16)
            index = value_idx if value_type == 3 and value_idx != 0xFFFFFFFF else raw_idx
            value = final_strings[index] if index != 0xFFFFFFFF else value_idx
            name = final_strings[name_idx]
            if tag == "manifest" and name == "package":
                found_package = value == PACKAGE
            elif tag == "manifest" and name == "versionCode":
                found_version = value == 7
            elif tag == "activity" and name == "name":
                found_activity = value == NEW_ACTIVITY
    if not (found_package and found_version and found_activity):
        raise ValueError("post-patch manifest validation failed")
    return bytes(out)

def repack(src_path: Path, dst_path: Path) -> None:
    with zipfile.ZipFile(src_path) as src:
        if src.testzip() is not None:
            raise ValueError("input APK ZIP CRC failure")
        manifest = patch_manifest(src.read("AndroidManifest.xml"))
        with zipfile.ZipFile(dst_path, "w", allowZip64=True) as dst:
            dst.comment = src.comment
            for old in src.infolist():
                if is_signature_file(old.filename):
                    continue
                info = zipfile.ZipInfo(old.filename, old.date_time)
                for attr in ("compress_type", "comment", "create_system", "create_version",
                             "extract_version", "flag_bits", "volume", "internal_attr", "external_attr"):
                    setattr(info, attr, getattr(old, attr))
                info.extra = b""
                payload = manifest if old.filename == "AndroidManifest.xml" else src.read(old.filename)
                if info.compress_type == zipfile.ZIP_STORED:
                    alignment = 16384 if old.filename.startswith("lib/") and old.filename.endswith(".so") else 4
                    base = dst.fp.tell() + 30 + len(old.filename.encode("utf-8"))
                    padding = (-(base + 4)) % alignment
                    info.extra = struct.pack("<HH", 0xD935, padding) + b"\0" * padding
                dst.writestr(info, payload, compress_type=info.compress_type, compresslevel=9)

    with zipfile.ZipFile(dst_path) as result:
        if result.testzip() is not None:
            raise ValueError("output APK ZIP CRC failure")
        with zipfile.ZipFile(src_path) as source:
            if set(result.namelist()) != set(source.namelist()):
                raise ValueError("APK entry set changed unexpectedly")
            for name in result.namelist():
                if name != "AndroidManifest.xml" and result.read(name) != source.read(name):
                    raise ValueError(f"unexpected payload change: {name}")
        for name in (n for n in result.namelist() if n.endswith(".dex")):
            dex = result.read(name)
            if dex[12:32] != hashlib.sha1(dex[32:]).digest():
                raise ValueError(f"{name} SHA-1 mismatch")
            if u32(dex, 8) != (zlib.adler32(dex[12:]) & 0xFFFFFFFF):
                raise ValueError(f"{name} Adler-32 mismatch")

    print("LAUNCHER ROOT PATCH PASSED")
    print(f"Application ID retained: {PACKAGE}")
    print(f"Launcher: {NEW_ACTIVITY}")
    print("Version code: 7; all non-manifest APK payloads preserved")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_apk", type=Path)
    parser.add_argument("output_apk", type=Path)
    args = parser.parse_args()
    repack(args.input_apk, args.output_apk)

if __name__ == "__main__":
    main()
