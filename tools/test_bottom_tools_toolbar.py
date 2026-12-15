#!/usr/bin/env python3
"""Validate the Tools row item in both the raw-patched and rebuilt APK.

DEX method, field, type, and string indexes are resolved from symbols each run.
This catches malformed invoke-35c argument counts that a byte-pattern-only
pre-rebuild test would miss.
"""
from __future__ import annotations
import hashlib
import struct
import sys
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dexdeep_fixed import Dex, olen  # noqa: E402

ROW_CLASS = "LaAnFuSNNh;"
ROW_METHOD = (ROW_CLASS, "invoke", "Ljava/lang/Object;", ["Ljava/lang/Object;", "Ljava/lang/Object;"])
ICON_CLASS = "LGn777sNFu;"
ICON_CTOR = (ICON_CLASS, "<init>", "V", ["I", "LclnTCv2M;"])
FACTORY = ("LahYTF0COw;", "ABtCvv", "LI5TUgJER;", ["I", "LEevsR;", "LA9wpCYS;"])
RENDERER = ("LsmRyB1C;", "ul9uLJUM", "V", ["I", "LI5TUgJER;", "LA9wpCYS;", "LOeH2scV0n;", "Ljava/lang/String;"])
CALLBACK_FIELD = ("LGhGzNFfD;", "LGhGzNFfD;", "VqSO4Lt")
TOOLS_LABEL_PADDED = "Tools" + (" " * 31)
TRIM_METHOD = ("Ljava/lang/String;", "trim", "Ljava/lang/String;", [])


def require(ok: bool, message: str) -> None:
    if not ok:
        raise SystemExit("TOOLS PATCH TEST FAILED: " + message)


def symbol_index(items: list, signature: tuple, label: str) -> int:
    try:
        return items.index(signature)
    except ValueError:
        raise SystemExit(f"TOOLS PATCH TEST FAILED: missing {label} symbol {signature}")


def decode_invoke35c(first: int, register_word: int) -> tuple[int, list[int]]:
    # Format 35c: A=count in bits 12..15, G in bits 8..11, C/D/E/F
    # in the third code unit's four nibbles.
    count = (first >> 12) & 0xF
    g = (first >> 8) & 0xF
    cdef = [
        register_word & 0xF,
        (register_word >> 4) & 0xF,
        (register_word >> 8) & 0xF,
        (register_word >> 12) & 0xF,
    ]
    regs = cdef[:min(count, 4)]
    if count == 5:
        regs.append(g)
    require(0 <= count <= 5, f"invalid invoke-35c argument count {count}")
    return count, regs



def read_uleb(data: bytes, offset: int) -> tuple[int, int]:
    value = shift = 0
    for _ in range(5):
        require(offset < len(data), "truncated ULEB128 in DEX string table")
        byte = data[offset]
        offset += 1
        value |= (byte & 0x7F) << shift
        if byte < 0x80:
            return value, offset
        shift += 7
    raise SystemExit("TOOLS PATCH TEST FAILED: overlong ULEB128 in DEX string table")


def verify_packed_string_data(data: bytes, dex_name: str) -> None:
    # ART verifies string_data_item records sequentially using the DEX map list,
    # not only by following the string_id offsets. A short in-place replacement
    # can leave stale bytes between items and make this sequential walk fail.
    require(data[:3] == b"dex", f"{dex_name}: invalid DEX magic")
    string_count, string_ids_off = struct.unpack_from("<II", data, 0x38)
    map_off = struct.unpack_from("<I", data, 0x34)[0]
    map_count = struct.unpack_from("<I", data, map_off)[0]
    string_data_count = string_data_off = None
    for i in range(map_count):
        item_type, _unused, item_count, item_off = struct.unpack_from("<HHII", data, map_off + 4 + i * 12)
        if item_type == 0x2002:  # TYPE_STRING_DATA_ITEM
            string_data_count, string_data_off = item_count, item_off
            break
    require(string_data_count is not None, f"{dex_name}: missing string_data_item map entry")
    require(string_data_count == string_count, f"{dex_name}: string_id and string_data counts differ")

    offset = string_data_off
    starts = []
    for item_index in range(string_data_count):
        starts.append(offset)
        utf16_size, offset = read_uleb(data, offset)
        for char_index in range(utf16_size):
            require(offset < len(data),
                    f"{dex_name}: string {item_index} exceeds end of DEX")
            first = data[offset]
            offset += 1
            require(first != 0,
                    f"{dex_name}: string {item_index} ends at UTF-16 unit {char_index}, "
                    f"before declared size {utf16_size:x}")
            lead = first >> 4
            extra = 1 if lead in (0xC, 0xD) else 2 if lead == 0xE else 0
            require(lead not in (0x8, 0x9, 0xA, 0xB, 0xF),
                    f"{dex_name}: illegal modified-UTF8 lead byte {first:02x}")
            for _ in range(extra):
                require(offset < len(data) and (data[offset] & 0xC0) == 0x80,
                        f"{dex_name}: invalid modified-UTF8 continuation byte")
                offset += 1
        require(offset < len(data) and data[offset] == 0,
                f"{dex_name}: missing string terminator after item {item_index}")
        offset += 1

    for index, expected_offset in enumerate(starts):
        actual_offset = struct.unpack_from("<I", data, string_ids_off + index * 4)[0]
        require(actual_offset == expected_offset,
                f"{dex_name}: string_id {index} points to {actual_offset:#x}, "
                f"but sequential item starts at {expected_offset:#x}")


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: test_bottom_tools_toolbar.py <patched-or-rebuilt.apk>")
    apk = Path(sys.argv[1])
    require(apk.is_file(), f"APK not found: {apk}")

    with zipfile.ZipFile(apk, "r") as zf:
        require(zf.testzip() is None, "APK ZIP integrity failed")
        require("classes.dex" in zf.namelist(), "classes.dex missing")
        dex_blobs = [(name, zf.read(name)) for name in zf.namelist()
                     if name.startswith("classes") and name.endswith(".dex")]
        raw = zf.read("classes.dex")

    require(raw[:4] == b"dex\n", "classes.dex header is invalid")
    for dex_name, dex_raw in dex_blobs:
        verify_packed_string_data(dex_raw, dex_name)

    require(struct.unpack_from("<I", raw, 0x20)[0] == len(raw), "DEX file_size header mismatch")
    require(raw[12:32] == hashlib.sha1(raw[32:]).digest(), "DEX SHA-1 signature mismatch")
    require(struct.unpack_from("<I", raw, 8)[0] == (zlib.adler32(raw[12:]) & 0xFFFFFFFF), "DEX Adler-32 checksum mismatch")

    temp = apk.parent / (apk.stem + ".tools-check.dex")
    temp.write_bytes(raw)
    try:
        dex = Dex(str(temp))
    finally:
        temp.unlink(missing_ok=True)

    require(dex.methods.count(ROW_METHOD) == 1, "bottom toolbar row builder missing or ambiguous")
    row_class = next((item for item in dex.classes if item["name"] == ROW_CLASS), None)
    require(row_class is not None, "row builder class missing")
    row_method_idx = dex.methods.index(ROW_METHOD)
    method_entry = next((entry for entry in dex.cmethods(row_class) if entry[0] == row_method_idx), None)
    require(method_entry is not None and method_entry[2] != 0, "row builder code item missing")

    _registers, _ins, _outs, _tries, _debug, count, _start, units = dex.code(method_entry[2])

    icon_type = symbol_index(dex.types, ICON_CLASS, "Tools icon composable class")
    ctor_idx = symbol_index(dex.methods, ICON_CTOR, "Tools icon constructor")
    factory_idx = symbol_index(dex.methods, FACTORY, "Compose lambda factory")
    renderer_idx = symbol_index(dex.methods, RENDERER, "bottom toolbar item renderer")
    callback_field_idx = symbol_index(dex.fields, CALLBACK_FIELD, "inert click callback")
    tools_string_idx = symbol_index(dex.strs, TOOLS_LABEL_PADDED, "fixed-size Tools label string")
    trim_method_idx = symbol_index(dex.methods, TRIM_METHOD, "String.trim()")

    expected_block = [
        0x0522, icon_type,                 # new-instance v5, LGn777sNFu
        0x0613, 0x0008,                    # const/16 v6, 8 (temporary existing glyph)
        0x3070, ctor_idx, 0x0D65,          # invoke-direct {v5,v6,v13}
        0x0614, 0x4F4C, 0x544F,            # const v6, 0x544f4f4c (Tools stable key)
        0x3071, factory_idx, 0x0156,       # invoke-static {v6,v5,v1}
        0x050C,                            # move-result-object v5
        0x0962, callback_field_idx,        # sget-object v9, inert elapsedRealtime callback
        0x0A1A, tools_string_idx,          # const-string v10, fixed-size Tools string
        0x106E, trim_method_idx, 0x000A,   # invoke-virtual {v10}, String.trim()
        0x0A0C,                            # move-result-object v10 ("Tools")
        0x5A71, renderer_idx, 0x915C,      # invoke-static {v12,v5,v1,v9,v10}
        0x0000,                            # nop
    ]
    require(len(expected_block) == 26, "internal expected block size incorrect")

    matches = [i for i in range(0, count - len(expected_block) + 1) if units[i:i + len(expected_block)] == expected_block]
    require(len(matches) == 1, f"expected one correctly encoded Tools block, found {len(matches)}")
    at = matches[0]

    # Verify all three invoke formats independently so an accidental nibble change
    # is caught with a clear reason before an APK is offered for installation.
    c1 = units[at + 4]
    count1, regs1 = decode_invoke35c(c1, units[at + 6])
    require((c1 & 0xFF) == 0x70 and (count1, regs1) == (3, [5, 6, 13]),
            "icon constructor invoke arguments are not {v5,v6,v13}")

    c2 = units[at + 10]
    count2, regs2 = decode_invoke35c(c2, units[at + 12])
    require((c2 & 0xFF) == 0x71 and (count2, regs2) == (3, [6, 5, 1]),
            "Compose lambda factory invoke arguments are not {v6,v5,v1}")

    ct = units[at + 18]
    countt, regst = decode_invoke35c(ct, units[at + 20])
    require((ct & 0xFF) == 0x6E and (countt, regst) == (1, [10]),
            "String.trim() invoke arguments are not {v10}")
    require(units[at + 21] == 0x0A0C, "String.trim() result is not moved back to v10")

    c3 = units[at + 22]
    count3, regs3 = decode_invoke35c(c3, units[at + 24])
    require((c3 & 0xFF) == 0x71 and (count3, regs3) == (5, [12, 5, 1, 9, 10]),
            "toolbar renderer invoke arguments are not {v12,v5,v1,v9,v10}")

    renderer_calls = 0
    i = 0
    while i < count:
        op = units[i] & 0xFF
        length = olen(op, units[i] >> 8, units, i, count)
        if op == 0x71 and i + 1 < count and units[i + 1] == renderer_idx:
            renderer_calls += 1
        i += max(1, length)
    require(renderer_calls == 9, f"expected original 8 renderer calls plus Tools, found {renderer_calls}")

    print("TOOLS PATCH TEST PASSED")
    print(f"- Correctly encoded Tools block found at code unit 0x{at:x}")
    print("- Constructor, Compose factory, and row-renderer argument registers verified")
    print("- Existing eight toolbar items and one Tools item are present")
    print(f"- Packed DEX string_data sections verified in all {len(dex_blobs)} DEX files")
    print("- APK ZIP and DEX checksums are valid")
    print("- Tools panel remains an empty placeholder; glyph is temporary")


if __name__ == "__main__":
    main()
