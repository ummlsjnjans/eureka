#!/usr/bin/env python3
"""Repair the Compose lambda DEX outs_size corrupted by the legacy toolbar patch.

The original aAnFuSNNh.invoke(Object,Object) method contains a 15-word
invoke-static/range call. The legacy DEX rewrite leaves outs_size at 5, which
Android's ART verifier rejects. This narrowly raises that method's outs_size,
then recalculates the DEX SHA-1 signature and Adler-32 checksum.
"""
from __future__ import annotations

import argparse
import hashlib
import struct
import zipfile
import zlib
from pathlib import Path

TARGET_CLASS = "LaAnFuSNNh;"
TARGET_METHOD = "invoke"
TARGET_RETURN = "Ljava/lang/Object;"
TARGET_PARAMS = ["Ljava/lang/Object;", "Ljava/lang/Object;"]
REQUIRED_OUTS = 15


def fail(message: str) -> None:
    raise SystemExit("DEX OUTS_SIZE REPAIR FAILED: " + message)


def uleb(data: bytes | bytearray, offset: int) -> tuple[int, int]:
    value = 0
    shift = 0
    for _ in range(5):
        if offset >= len(data):
            fail("Truncated ULEB128 value")
        byte = data[offset]
        offset += 1
        value |= (byte & 0x7F) << shift
        if not (byte & 0x80):
            return value, offset
        shift += 7
    fail("Invalid ULEB128 value")
    raise AssertionError


def read_u32(data: bytes | bytearray, offset: int) -> int:
    if offset < 0 or offset + 4 > len(data):
        fail(f"32-bit read outside DEX at {offset:#x}")
    return struct.unpack_from("<I", data, offset)[0]


def get_string(data: bytes | bytearray, string_index: int) -> str:
    string_count = read_u32(data, 56)
    string_off = read_u32(data, 60)
    if string_index >= string_count:
        fail(f"String index out of range: {string_index}")
    item_off = read_u32(data, string_off + string_index * 4)
    _utf16_size, cursor = uleb(data, item_off)
    end = data.find(b"\x00", cursor)
    if end < 0:
        fail(f"Unterminated string_data_item at {item_off:#x}")
    return bytes(data[cursor:end]).decode("utf-8", "replace")


def get_type(data: bytes | bytearray, type_index: int) -> str:
    type_count = read_u32(data, 64)
    type_off = read_u32(data, 68)
    if type_index >= type_count:
        fail(f"Type index out of range: {type_index}")
    string_index = read_u32(data, type_off + type_index * 4)
    return get_string(data, string_index)


def method_signature(data: bytes | bytearray, proto_index: int) -> tuple[str, list[str]]:
    proto_count = read_u32(data, 72)
    proto_off = read_u32(data, 76)
    if proto_index >= proto_count:
        fail(f"Prototype index out of range: {proto_index}")
    item = proto_off + proto_index * 12
    return_type = get_type(data, struct.unpack_from("<H", data, item + 4)[0])
    parameters_off = read_u32(data, item + 8)
    params: list[str] = []
    if parameters_off:
        count = read_u32(data, parameters_off)
        if parameters_off + 4 + count * 2 > len(data):
            fail("Truncated prototype type_list")
        for index in range(count):
            type_index = struct.unpack_from("<H", data, parameters_off + 4 + index * 2)[0]
            params.append(get_type(data, type_index))
    return return_type, params


def find_target_code_item(data: bytes | bytearray) -> tuple[int, int]:
    if len(data) < 112 or not bytes(data[:4]) == b"dex\n":
        fail("Input is not a valid DEX file")
    if read_u32(data, 32) != len(data) or read_u32(data, 36) != 0x70:
        fail("DEX header size or file size is invalid")

    class_count = read_u32(data, 96)
    class_off = read_u32(data, 100)
    method_off = read_u32(data, 92)
    method_count = read_u32(data, 88)
    matches: list[tuple[int, int]] = []

    for class_number in range(class_count):
        class_item = class_off + class_number * 32
        if class_item + 32 > len(data):
            fail("Truncated class_def_item")
        class_index = read_u32(data, class_item)
        if get_type(data, class_index) != TARGET_CLASS:
            continue

        class_data_off = read_u32(data, class_item + 24)
        if not class_data_off:
            fail("Target class has no class_data_item")
        cursor = class_data_off
        static_fields, cursor = uleb(data, cursor)
        instance_fields, cursor = uleb(data, cursor)
        direct_methods, cursor = uleb(data, cursor)
        virtual_methods, cursor = uleb(data, cursor)

        # Skip encoded_field lists. Each item is field_idx_diff + access_flags.
        for _ in range(static_fields + instance_fields):
            _field_diff, cursor = uleb(data, cursor)
            _access_flags, cursor = uleb(data, cursor)

        for method_list_size in (direct_methods, virtual_methods):
            method_index = 0
            for _ in range(method_list_size):
                diff, cursor = uleb(data, cursor)
                _access_flags, cursor = uleb(data, cursor)
                code_off, cursor = uleb(data, cursor)
                method_index += diff
                if method_index >= method_count:
                    fail("Encoded method index exceeds method_ids_size")
                method_item = method_off + method_index * 8
                _declaring_class, proto_index, name_index = struct.unpack_from(
                    "<HHI", data, method_item
                )
                if get_string(data, name_index) != TARGET_METHOD:
                    continue
                return_type, params = method_signature(data, proto_index)
                if return_type == TARGET_RETURN and params == TARGET_PARAMS:
                    if not code_off:
                        fail("Target invoke method has no code_item")
                    matches.append((code_off, method_index))

    if len(matches) != 1:
        fail(f"Expected exactly one target method, found {len(matches)}")
    return matches[0]


def repair_dex(data: bytes) -> tuple[bytes, int, int]:
    mutable = bytearray(data)
    code_off, _method_index = find_target_code_item(mutable)
    if code_off + 16 > len(mutable):
        fail("Target code_item header is truncated")
    registers_size, ins_size, old_outs, tries_size = struct.unpack_from(
        "<HHHH", mutable, code_off
    )
    if old_outs < REQUIRED_OUTS:
        struct.pack_into("<H", mutable, code_off + 4, REQUIRED_OUTS)

    # DEX signature is SHA-1 over bytes 32..end; checksum is Adler-32 over
    # bytes 12..end, including the updated signature.
    mutable[12:32] = hashlib.sha1(mutable[32:]).digest()
    struct.pack_into("<I", mutable, 8, zlib.adler32(mutable[12:]) & 0xFFFFFFFF)

    verified_off, _ = find_target_code_item(mutable)
    new_outs = struct.unpack_from("<H", mutable, verified_off + 4)[0]
    if new_outs < REQUIRED_OUTS:
        fail(f"outs_size still too small after repair: {new_outs}")
    if hashlib.sha1(mutable[32:]).digest() != bytes(mutable[12:32]):
        fail("DEX SHA-1 signature check failed")
    if (zlib.adler32(mutable[12:]) & 0xFFFFFFFF) != read_u32(mutable, 8):
        fail("DEX Adler-32 checksum check failed")
    return bytes(mutable), old_outs, new_outs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_apk", type=Path)
    parser.add_argument("output_apk", type=Path)
    args = parser.parse_args()
    if not args.input_apk.is_file():
        fail(f"APK not found: {args.input_apk}")
    if args.input_apk.resolve() == args.output_apk.resolve():
        fail("Input and output APK paths must differ")

    args.output_apk.parent.mkdir(parents=True, exist_ok=True)
    repaired: list[tuple[str, int, int]] = []
    with zipfile.ZipFile(args.input_apk, "r") as source:
        bad = source.testzip()
        if bad:
            fail(f"Input APK ZIP CRC failed at {bad}")
        with zipfile.ZipFile(args.output_apk, "w") as output:
            for info in source.infolist():
                payload = source.read(info.filename)
                if info.filename == "classes.dex" or (
                    info.filename.startswith("classes") and info.filename.endswith(".dex")
                ):
                    try:
                        fixed, old_outs, new_outs = repair_dex(payload)
                    except SystemExit as exc:
                        if "Expected exactly one target method, found 0" in str(exc):
                            fixed = payload
                        else:
                            raise
                    else:
                        payload = fixed
                        repaired.append((info.filename, old_outs, new_outs))
                output.writestr(info, payload)

    if len(repaired) != 1:
        fail(f"Expected to repair exactly one DEX file, repaired {len(repaired)}")
    with zipfile.ZipFile(args.output_apk, "r") as check:
        bad = check.testzip()
        if bad:
            fail(f"Output APK ZIP CRC failed at {bad}")
        dex_name, original_outs, repaired_outs = repaired[0]
        final_dex = check.read(dex_name)
        final_code_off, _ = find_target_code_item(final_dex)
        verified_outs = struct.unpack_from("<H", final_dex, final_code_off + 4)[0]
        if verified_outs < REQUIRED_OUTS or verified_outs != repaired_outs:
            fail("Final APK still has an invalid target method outs_size")
        if hashlib.sha1(final_dex[32:]).digest() != final_dex[12:32]:
            fail("Final DEX SHA-1 signature check failed")
        if (zlib.adler32(final_dex[12:]) & 0xFFFFFFFF) != read_u32(final_dex, 8):
            fail("Final DEX Adler-32 checksum check failed")
    print("DEX OUTS_SIZE REPAIR PASSED")
    print(f"Target: {TARGET_CLASS}->{TARGET_METHOD}(Object,Object)")
    print(f"Method outs_size: {original_outs} -> {repaired_outs}")
    print("Final APK DEX SHA-1 and Adler-32 checks passed")


if __name__ == "__main__":
    main()
