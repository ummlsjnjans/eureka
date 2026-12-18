#!/usr/bin/env python3
"""Patch APK application identity without decoding/reassembling the app.

Updates both the binary AndroidManifest.xml and resources.arsc package names,
app-owned provider permissions/authorities, and versionCode while preserving
component class names. Also isolates the legacy Android/media directory string
in DEX when present. The package name must be the same length as the original
compiled class namespace so the one DEX path string can be safely replaced.
"""
from __future__ import annotations
import argparse
import hashlib
import struct
import zipfile
import zlib
from pathlib import Path

ANDROID_NS = "http://schemas.android.com/apk/res/android"
CLASS_PACKAGE_DEFAULT = "com.alluka.keyflawx"


def r16(b: bytes | bytearray, p: int) -> int:
    return struct.unpack_from("<H", b, p)[0]

def r32(b: bytes | bytearray, p: int) -> int:
    return struct.unpack_from("<I", b, p)[0]

def w32(b: bytearray, p: int, v: int) -> None:
    struct.pack_into("<I", b, p, v)

def align4(n: int) -> int:
    return (n + 3) & ~3

def read_len8(b: bytes, p: int) -> tuple[int, int]:
    x = b[p]
    p += 1
    if x & 0x80:
        x = ((x & 0x7F) << 8) | b[p]
        p += 1
    return x, p

def write_len8(n: int) -> bytes:
    if n > 0x7FFF:
        raise ValueError("UTF-8 string too long for Android string pool")
    if n > 0x7F:
        return bytes([((n >> 8) & 0x7F) | 0x80, n & 0xFF])
    return bytes([n])

def read_len16(b: bytes, p: int) -> tuple[int, int]:
    x = r16(b, p)
    p += 2
    if x & 0x8000:
        x = ((x & 0x7FFF) << 16) | r16(b, p)
        p += 2
    return x, p

def write_len16(n: int) -> bytes:
    if n > 0x7FFF:
        return struct.pack("<HH", ((n >> 16) & 0x7FFF) | 0x8000, n & 0xFFFF)
    return struct.pack("<H", n)

def decode_mutf8(raw: bytes) -> str:
    out: list[str] = []
    p = 0
    while p < len(raw):
        x = raw[p]
        if x < 0x80:
            out.append(chr(x)); p += 1
        elif x & 0xE0 == 0xC0:
            out.append(chr(((x & 0x1F) << 6) | (raw[p + 1] & 0x3F))); p += 2
        elif x & 0xF0 == 0xE0:
            out.append(chr(((x & 0x0F) << 12) | ((raw[p + 1] & 0x3F) << 6) | (raw[p + 2] & 0x3F))); p += 3
        else:
            raise ValueError("Unexpected four-byte sequence in Android modified UTF-8")
    return "".join(out)

def parse_string_pool(chunk: bytes):
    if r16(chunk, 0) != 0x0001:
        raise ValueError("Expected Android string-pool chunk")
    header_size, size = r16(chunk, 2), r32(chunk, 4)
    if size != len(chunk) or header_size < 28:
        raise ValueError("Invalid Android string-pool header")
    string_count, style_count, flags, strings_start, styles_start = struct.unpack_from("<IIIII", chunk, 8)
    is_utf8 = bool(flags & 0x100)
    string_offsets = [r32(chunk, header_size + i * 4) for i in range(string_count)]
    style_array_start = header_size + string_count * 4
    style_offsets = [r32(chunk, style_array_start + i * 4) for i in range(style_count)]
    strings, raw_entries = [], []
    for rel in string_offsets:
        start = strings_start + rel
        p = start
        if is_utf8:
            _utf16_len, p = read_len8(chunk, p)
            byte_len, p = read_len8(chunk, p)
            raw = chunk[p:p + byte_len]
            end = p + byte_len + 1
            if end > len(chunk) or chunk[p + byte_len] != 0:
                raise ValueError("Malformed UTF-8 string pool entry")
            strings.append(decode_mutf8(raw))
        else:
            utf16_len, p = read_len16(chunk, p)
            byte_len = utf16_len * 2
            raw = chunk[p:p + byte_len]
            end = p + byte_len + 2
            if end > len(chunk):
                raise ValueError("Malformed UTF-16 string pool entry")
            if chunk[p + byte_len:p + byte_len + 2] != b"\0\0":
                raise ValueError("Unterminated UTF-16 string pool entry")
            strings.append(raw.decode("utf-16le", "surrogatepass"))
        raw_entries.append(chunk[start:end])
    style_data = chunk[styles_start:] if style_count and styles_start else b""
    style_offsets_bytes = struct.pack("<" + "I" * len(style_offsets), *style_offsets) if style_offsets else b""
    return strings, raw_entries, header_size, flags, style_count, style_offsets_bytes, style_data

def encode_pool_entry(value: str, is_utf8: bool) -> bytes:
    if is_utf8:
        data = value.encode("utf-8")
        utf16_len = len(value.encode("utf-16le", "surrogatepass")) // 2
        return write_len8(utf16_len) + write_len8(len(data)) + data + b"\0"
    data = value.encode("utf-16le", "surrogatepass")
    return write_len16(len(data) // 2) + data + b"\0\0"

def rebuild_string_pool(original: bytes, replacements: dict[int, str]) -> bytes:
    strings, raw_entries, header_size, flags, style_count, style_offsets, style_data = parse_string_pool(original)
    is_utf8 = bool(flags & 0x100)
    for index, value in replacements.items():
        if index < 0 or index >= len(strings):
            raise ValueError(f"String index out of range: {index}")
        raw_entries[index] = encode_pool_entry(value, is_utf8)
    string_count = len(strings)
    style_array_start = header_size + string_count * 4
    arrays_end = style_array_start + style_count * 4
    strings_start = align4(arrays_end)
    string_data, new_offsets = bytearray(), []
    for entry in raw_entries:
        new_offsets.append(len(string_data))
        string_data.extend(entry)
    if style_count:
        string_data.extend(b"\0" * (align4(len(string_data)) - len(string_data)))
        styles_start = strings_start + len(string_data)
    else:
        styles_start = 0
    total_size = align4(strings_start + len(string_data) + len(style_data))
    rebuilt = bytearray(total_size)
    rebuilt[:header_size] = original[:header_size]
    w32(rebuilt, 4, total_size)
    w32(rebuilt, 20, strings_start)
    w32(rebuilt, 24, styles_start)
    pos = header_size
    for rel in new_offsets:
        w32(rebuilt, pos, rel); pos += 4
    if style_count:
        rebuilt[pos:pos + len(style_offsets)] = style_offsets
    rebuilt[strings_start:strings_start + len(string_data)] = string_data
    if style_count:
        rebuilt[styles_start:styles_start + len(style_data)] = style_data
    return bytes(rebuilt)

def parse_axml(data: bytes):
    if len(data) < 8 or r16(data, 0) != 0x0003:
        raise ValueError("APK AndroidManifest.xml is not binary XML")
    outer_header = r16(data, 2)
    if r32(data, 4) != len(data):
        raise ValueError("AndroidManifest.xml size header mismatch")
    chunks, strings, off = [], None, outer_header
    while off < len(data):
        if off + 8 > len(data):
            raise ValueError("Truncated binary XML chunk")
        typ, hsize, size = r16(data, off), r16(data, off + 2), r32(data, off + 4)
        if size < hsize or off + size > len(data):
            raise ValueError("Invalid binary XML chunk size")
        chunks.append((typ, off, size))
        if typ == 0x0001:
            if strings is not None:
                raise ValueError("Multiple string-pool chunks in manifest")
            strings = parse_string_pool(data[off:off + size])[0]
        off += size
    if off != len(data) or strings is None:
        raise ValueError("Binary XML missing string pool or has trailing bytes")
    return chunks, strings, outer_header

def string_index_value(strings: list[str], raw_idx: int, data_type: int, data_idx: int):
    indexes = []
    if raw_idx != 0xFFFFFFFF:
        indexes.append(raw_idx)
    if data_type == 0x03 and data_idx != 0xFFFFFFFF and data_idx not in indexes:
        indexes.append(data_idx)
    if not indexes:
        return None, []
    idx = data_idx if data_type == 0x03 and data_idx != 0xFFFFFFFF else indexes[0]
    if idx >= len(strings):
        raise ValueError("Attribute string index out of range")
    return strings[idx], indexes

def patch_manifest(data: bytes, new_package: str, class_package: str):
    chunks, strings, outer_header = parse_axml(data)
    replacements: dict[int, str] = {}
    root_package = None
    version_code = None
    found_root = found_version = False
    stringpool = next((x for x in chunks if x[0] == 0x0001), None)
    if stringpool is None:
        raise ValueError("Manifest string pool not found")
    pool_off, pool_size = stringpool[1], stringpool[2]
    pool_data = data[pool_off:pool_off + pool_size]
    _ss, _raw, _hs, flags, _sc, _so, _sd = parse_string_pool(pool_data)
    identity_prefixes: set[str] = set()

    def assign(idx: int, value: str) -> None:
        if replacements.get(idx, strings[idx]) != value:
            replacements[idx] = value

    for typ, off, _size in chunks:
        if typ != 0x0102:
            continue
        tag = strings[r32(data, off + 20)]
        attr_start, attr_size, attr_count = r16(data, off + 24), r16(data, off + 26), r16(data, off + 28)
        if attr_size < 20:
            raise ValueError("Unexpected binary XML attribute size")
        first_attr = off + 16 + attr_start
        for i in range(attr_count):
            a = first_attr + i * attr_size
            ns_idx, name_idx, raw_idx = struct.unpack_from("<III", data, a)
            value_type, value_idx = data[a + 15], r32(data, a + 16)
            if name_idx >= len(strings):
                raise ValueError("Attribute name index out of range")
            name = strings[name_idx]
            namespace = strings[ns_idx] if ns_idx != 0xFFFFFFFF and ns_idx < len(strings) else ""
            value, idxs = string_index_value(strings, raw_idx, value_type, value_idx)
            if tag == "manifest" and name == "package" and namespace == "":
                if value is None:
                    raise ValueError("Manifest package attribute is not a string")
                root_package = value
                identity_prefixes.add(value)
                found_root = True
                for idx in idxs:
                    assign(idx, new_package)
            elif tag == "manifest" and name == "versionCode" and namespace == ANDROID_NS:
                if value_type != 0x10:
                    raise ValueError("Manifest versionCode is not an integer")
                version_code = value_idx
                found_version = True
            elif value is not None:
                # Point the launch entry directly at the editor Activity. The
                # old obfuscated toolbar patcher attempted this as part of a
                # broad ZIP rewrite, which also damaged binary XML alignment.
                if name in {"name", "targetActivity"} and value == class_package + ".MainActivity":
                    for idx in idxs:
                        assign(idx, "com.angkin.keyflow.MainActivity")
                    continue
                update = False
                if tag in {"permission", "permission-tree", "uses-permission", "uses-permission-sdk-23", "uses-permission-sdk-m"} and name == "name":
                    update = any(value.startswith(p + ".") for p in (root_package or class_package, class_package, *identity_prefixes))
                elif name in {"authorities", "permission", "readPermission", "writePermission", "process", "taskAffinity", "targetPackage", "permissionGroup", "permissionTree"}:
                    update = any(p in value for p in (root_package or class_package, class_package, *identity_prefixes))
                if update:
                    new_value = value
                    for prefix in sorted({root_package or class_package, class_package, *identity_prefixes}, key=len, reverse=True):
                        new_value = new_value.replace(prefix, new_package)
                    for idx in idxs:
                        assign(idx, new_value)

    if not found_root or not found_version or root_package is None:
        raise ValueError("Manifest package/versionCode attributes were not found")
    if root_package == new_package:
        raise ValueError("New application ID is already active; refusing double patch")
    if len(new_package) != len(class_package):
        raise ValueError(f"New package must be {len(class_package)} characters to preserve DEX string layout")

    new_pool = rebuild_string_pool(pool_data, replacements)
    # Android's binary XML reader requires every ResChunk_header size and
    # every following chunk offset to be 4-byte aligned. The original app's
    # manifest string pool can end on a 2-byte boundary; preserve its data
    # but explicitly add alignment padding before appending subsequent chunks.
    if len(new_pool) % 4:
        new_pool = bytearray(new_pool)
        new_pool.extend(bytes((0,)) * ((-len(new_pool)) % 4))
        w32(new_pool, 4, len(new_pool))
        new_pool = bytes(new_pool)
    if len(new_pool) % 4 or r32(new_pool, 4) != len(new_pool):
        raise ValueError("Rebuilt manifest string-pool chunk is not 4-byte aligned")
    output = bytearray(data[:outer_header])
    updated_version = version_code + 1
    for typ, off, size in chunks:
        chunk = new_pool if typ == 0x0001 else data[off:off + size]
        if typ == 0x0102:
            tag = strings[r32(data, off + 20)]
            attr_start, attr_size, attr_count = r16(data, off + 24), r16(data, off + 26), r16(data, off + 28)
            first_attr = off + 16 + attr_start
            for i in range(attr_count):
                a = first_attr + i * attr_size
                name = strings[r32(data, a + 4)]
                if tag == "manifest" and name == "versionCode" and data[a + 15] == 0x10:
                    mutable = bytearray(chunk)
                    w32(mutable, a - off + 16, updated_version)
                    chunk = bytes(mutable)
        output.extend(chunk)
    w32(output, 4, len(output))
    patched = bytes(output)

    # Verify Android binary XML alignment before writing the APK.
    if len(patched) % 4:
        raise ValueError(f"Rebuilt AndroidManifest.xml size is not 4-byte aligned: {len(patched)}")
    chunks_check, _strings_check, _header_check = parse_axml(patched)
    for chunk_type, chunk_offset, chunk_size in chunks_check:
        if chunk_offset % 4 or chunk_size % 4:
            raise ValueError(
                f"Unaligned binary XML chunk type={chunk_type:#x} "
                f"offset={chunk_offset:#x} size={chunk_size:#x}"
            )

    # Re-read the manifest to ensure package, permission and authority identities changed.
    chunks2, strings2, _ = parse_axml(patched)
    packages, permissions, authorities, component_names = [], [], [], []
    for typ, off, _size in chunks2:
        if typ != 0x0102:
            continue
        tag = strings2[r32(patched, off + 20)]
        attr_start, attr_size, attr_count = r16(patched, off + 24), r16(patched, off + 26), r16(patched, off + 28)
        for i in range(attr_count):
            a = off + 16 + attr_start + i * attr_size
            name = strings2[r32(patched, a + 4)]
            raw_idx = r32(patched, a + 8)
            value_type, data_idx = patched[a + 15], r32(patched, a + 16)
            idx = data_idx if value_type == 3 and data_idx != 0xFFFFFFFF else raw_idx
            value = strings2[idx] if idx != 0xFFFFFFFF and idx < len(strings2) else None
            if tag == "manifest" and name == "package": packages.append(value)
            if tag in {"permission", "permission-tree", "uses-permission", "uses-permission-sdk-23", "uses-permission-sdk-m"} and name == "name" and value:
                permissions.append(value)
            if name == "authorities" and value: authorities.append(value)
            if name in {"name", "targetActivity", "appComponentFactory"} and value:
                component_names.append(value)
    if packages != [new_package]:
        raise ValueError(f"Post-patch manifest package check failed: {packages}")
    if any(v.startswith(class_package + ".") for v in permissions + authorities):
        raise ValueError("Stale app-owned permission or provider authority remains")
    if not any(v == "com.angkin.keyflow.MainActivity" for v in component_names):
        raise ValueError("Editor MainActivity launcher reference was not installed")
    return patched, {"old_package": root_package, "new_package": new_package, "version_code": updated_version}

def patch_resource_table_package(data: bytes, old_package: str, new_package: str) -> bytes:
    """Keep the ResTable_package name synchronized with AndroidManifest.xml."""
    if len(data) < 12 or r16(data, 0) != 0x0002:
        raise ValueError("resources.arsc is not a resource table")
    if r32(data, 4) != len(data):
        raise ValueError("resources.arsc table size mismatch")
    encoded = new_package.encode("utf-16le", "surrogatepass")
    if len(encoded) > 256:
        raise ValueError("New package name exceeds the ResTable_package name field")
    out = bytearray(data)
    pos = r16(data, 2)
    hits = 0
    while pos < len(data):
        if pos + 8 > len(data):
            raise ValueError(f"Truncated resources.arsc chunk at {pos}")
        typ, header_size, chunk_size = struct.unpack_from("<HHI", data, pos)
        if chunk_size < header_size or pos + chunk_size > len(data):
            raise ValueError(f"Invalid resources.arsc chunk at {pos}")
        if typ == 0x0200:
            if header_size < 0x120:
                raise ValueError("ResTable_package header is too small")
            old = data[pos + 12:pos + 12 + 256].decode("utf-16le", "replace").split(chr(0), 1)[0]
            if old != old_package:
                raise ValueError(f"Unexpected resource package name: {old!r}")
            out[pos + 12:pos + 12 + 256] = encoded + bytes(256 - len(encoded))
            hits += 1
        pos += chunk_size
    if pos != len(data) or hits != 1:
        raise ValueError(f"Expected one ResTable_package chunk, found {hits}")
    return bytes(out)


def patch_dex_media_path(data: bytes, class_package: str, new_package: str):
    if data[:4] != b"dex\n" or len(data) < 112:
        return data, 0
    string_count, string_ids_off = struct.unpack_from("<II", data, 0x38)
    target = f"/storage/emulated/0/Android/media/{class_package}"
    replacement = f"/storage/emulated/0/Android/media/{new_package}"
    if len(target.encode()) != len(replacement.encode()):
        raise ValueError("Media path replacement changes DEX string length")
    output = bytearray(data)
    changed, seen_offsets = 0, set()
    for i in range(string_count):
        string_off = r32(output, string_ids_off + i * 4)
        p, utf16_len, shift = string_off, 0, 0
        while True:
            x = output[p]; p += 1
            utf16_len |= (x & 0x7F) << shift
            if x < 0x80: break
            shift += 7
        end = output.find(0, p)
        if end < 0:
            raise ValueError("Unterminated DEX string")
        value = bytes(output[p:end]).decode("utf-8", "replace")
        if value == target and string_off not in seen_offsets:
            old = target.encode()
            if end - p != len(old):
                raise ValueError("Unexpected DEX media path byte length")
            output[p:end] = replacement.encode()
            seen_offsets.add(string_off)
            changed += 1
    if changed:
        output[12:32] = hashlib.sha1(output[32:]).digest()
        w32(output, 8, zlib.adler32(output[12:]) & 0xFFFFFFFF)
    return bytes(output), changed

def is_signature_file(name: str) -> bool:
    upper = name.upper()
    return upper == "META-INF/MANIFEST.MF" or (
        upper.startswith("META-INF/") and upper.endswith((".SF", ".RSA", ".DSA", ".EC"))
    )

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_apk", type=Path)
    parser.add_argument("output_apk", type=Path)
    parser.add_argument("--new-package", default="com.eureka.keyflawx")
    parser.add_argument("--class-package", default=CLASS_PACKAGE_DEFAULT)
    args = parser.parse_args()
    if len(args.new_package) != len(args.class_package):
        parser.error(f"--new-package must be {len(args.class_package)} characters for in-place DEX media-path replacement")
    if not args.input_apk.is_file():
        parser.error(f"Input APK not found: {args.input_apk}")
    args.output_apk.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(args.input_apk, "r") as source, zipfile.ZipFile(args.output_apk, "w") as destination:
        if "AndroidManifest.xml" not in source.namelist():
            raise SystemExit("AndroidManifest.xml missing")
        manifest, report = patch_manifest(source.read("AndroidManifest.xml"), args.new_package, args.class_package)
        if "resources.arsc" not in source.namelist():
            raise SystemExit("resources.arsc is missing")
        resources = patch_resource_table_package(
            source.read("resources.arsc"), args.class_package, args.new_package
        )
        removed = []
        for info in source.infolist():
            name = info.filename
            if is_signature_file(name):
                removed.append(name)
                continue
            if name == "AndroidManifest.xml":
                content = manifest
            elif name == "resources.arsc":
                content = resources
            elif name.startswith("classes") and name.endswith(".dex"):
                content, count = patch_dex_media_path(source.read(name), args.class_package, args.new_package)
                if count:
                    print(f"Updated media path in {name}: {count} string(s)")
            else:
                content = source.read(name)
            destination.writestr(info, content)
    print(f"Removed stale v1 signing metadata: {removed}")
    print(f"MANIFEST IDENTITY PATCH PASSED: {report}")
    print(f"Wrote {args.output_apk}")

if __name__ == "__main__":
    main()
