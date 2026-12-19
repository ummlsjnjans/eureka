#!/usr/bin/env python3
"""Fix the Tools tab renderer callback register in KeyflawX's injected DEX block.

The tab renderer signature is:
  (int, I5TUgJER, A9wpCYS, OeH2scV0n, String) -> void

This is an intermediate verifier repair only. v9 is a String and cannot be
passed as arg4; v3 is type-correct but is the Camera action callback. The
subsequent tools/build_tools_workspace.py step MUST replace that temporary
Camera callback with ToolsClickCallback.INSTANCE before the APK is packaged.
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
RENDER_SIG = (
    "LsmRyB1C;", "ul9uLJUM", "V",
    ["I", "LI5TUgJER;", "LA9wpCYS;", "LOeH2scV0n;", "Ljava/lang/String;"],
)
WRAP_SIG = (
    "LahYTF0COw;", "ABtCvv", "LI5TUgJER;",
    ["I", "LEevsR;", "LA9wpCYS;"],
)


def fail(message: str) -> None:
    raise SystemExit("TOOLS CALLBACK REPAIR FAILED: " + message)


def read_u32(data: bytes | bytearray, off: int) -> int:
    return struct.unpack_from("<I", data, off)[0]


def uleb(data: bytes | bytearray, off: int) -> tuple[int, int]:
    value = shift = 0
    for _ in range(5):
        if off >= len(data):
            fail("Truncated ULEB128")
        b = data[off]
        off += 1
        value |= (b & 0x7F) << shift
        if not b & 0x80:
            return value, off
        shift += 7
    fail("Invalid ULEB128")
    raise AssertionError


class Dex:
    def __init__(self, raw: bytes):
        self.data = bytearray(raw)
        b = self.data
        if len(b) < 112 or b[:4] != b"dex\n":
            fail("Not a DEX file")
        if read_u32(b, 32) != len(b) or read_u32(b, 36) != 0x70:
            fail("DEX header size/file size mismatch")
        self.string_count, self.string_off = read_u32(b, 56), read_u32(b, 60)
        self.type_count, self.type_off = read_u32(b, 64), read_u32(b, 68)
        self.proto_count, self.proto_off = read_u32(b, 72), read_u32(b, 76)
        self.method_count, self.method_off = read_u32(b, 88), read_u32(b, 92)
        self.class_count, self.class_off = read_u32(b, 96), read_u32(b, 100)
        self.strings = [self.string_at(i) for i in range(self.string_count)]
        self.types = [
            self.strings[read_u32(b, self.type_off + i * 4)]
            for i in range(self.type_count)
        ]
        self.protos = []
        for i in range(self.proto_count):
            _shorty, ret_type, params_off = struct.unpack_from(
                "<III", b, self.proto_off + i * 12
            )
            params = []
            if params_off:
                count = read_u32(b, params_off)
                for j in range(count):
                    type_idx = struct.unpack_from("<H", b, params_off + 4 + j * 2)[0]
                    params.append(self.types[type_idx])
            self.protos.append((self.types[ret_type], params))
        self.methods = []
        for i in range(self.method_count):
            class_idx, proto_idx, name_idx = struct.unpack_from(
                "<HHI", b, self.method_off + i * 8
            )
            ret, params = self.protos[proto_idx]
            self.methods.append((self.types[class_idx], self.strings[name_idx], ret, params))

    def string_at(self, idx: int) -> str:
        if idx >= self.string_count:
            fail(f"String index out of bounds: {idx}")
        item = read_u32(self.data, self.string_off + idx * 4)
        _utf16_len, pos = uleb(self.data, item)
        end = self.data.find(b"\x00", pos)
        if end < 0:
            fail("Unterminated DEX string")
        return bytes(self.data[pos:end]).decode("utf-8", "replace")

    def method_index(self, signature) -> int:
        try:
            return self.methods.index(signature)
        except ValueError:
            fail(f"Method signature not found: {signature}")
            raise AssertionError

    def target_code_off(self) -> int:
        found = []
        for i in range(self.class_count):
            cdef = self.class_off + i * 32
            class_idx = read_u32(self.data, cdef)
            if self.types[class_idx] != TARGET_CLASS:
                continue
            class_data = read_u32(self.data, cdef + 24)
            if not class_data:
                fail("Target class has no class_data_item")
            pos = class_data
            counts = []
            for _ in range(4):
                v, pos = uleb(self.data, pos)
                counts.append(v)
            for _ in range(counts[0] + counts[1]):
                _, pos = uleb(self.data, pos)
                _, pos = uleb(self.data, pos)
            for n in (counts[2], counts[3]):
                idx = 0
                for _ in range(n):
                    diff, pos = uleb(self.data, pos)
                    idx += diff
                    _, pos = uleb(self.data, pos)
                    code_off, pos = uleb(self.data, pos)
                    if self.methods[idx] == (
                        TARGET_CLASS, TARGET_METHOD, TARGET_RETURN, TARGET_PARAMS
                    ):
                        found.append(code_off)
        if len(found) != 1 or not found[0]:
            fail(f"Expected one target invoke code item, found {len(found)}")
        return found[0]


def java_hash(text: str) -> int:
    value = 0
    for ch in text:
        value = (31 * value + ord(ch)) & 0xFFFFFFFF
    return value


def repair_dex(raw: bytes) -> tuple[bytes, int]:
    dex = Dex(raw)
    b = dex.data
    code_off = dex.target_code_off()
    registers, ins, outs, tries = struct.unpack_from("<HHHH", b, code_off)
    units = read_u32(b, code_off + 12)
    if units != 426 or registers < 30 or ins != 3:
        fail(f"Unexpected target code_item shape regs={registers}, ins={ins}, units={units}")
    words = list(struct.unpack_from("<" + "H" * units, b, code_off + 16))
    render_idx = dex.method_index(RENDER_SIG)
    wrap_idx = dex.method_index(WRAP_SIG)
    h = java_hash("Tools")
    expected = [
        0x1914, h & 0xFFFF, (h >> 16) & 0xFFFF,
        0x1A08, 22, 0x1B08, 1,
        0x0377, wrap_idx, 25, 0x1A0C,
        0x1902, 12,
        0x1B08, 1,
        0x1C08, 9,
        0x1D08, 20,
        0x0577, render_idx, 25,
    ]
    hits = [
        i for i in range(0, len(words) - len(expected) + 1)
        if words[i:i + len(expected)] == expected
    ]
    if len(hits) != 1:
        fail(f"Expected one exact Tools renderer sequence, found {len(hits)}")
    start = hits[0]
    source_word = start + expected.index(0x1C08) + 1
    if words[source_word] != 9:
        fail("The renderer callback source register is not the expected v9")
    # Intermediate only: v3 is type-correct; final workspace builder replaces it.
    words[source_word] = 3
    struct.pack_into("<" + "H" * units, b, code_off + 16, *words)

    # Recalculate DEX SHA-1 and Adler-32.
    b[12:32] = hashlib.sha1(b[32:]).digest()
    struct.pack_into("<I", b, 8, zlib.adler32(b[12:]) & 0xFFFFFFFF)

    check = Dex(bytes(b))
    check_off = check.target_code_off()
    check_words = struct.unpack_from("<" + "H" * units, b, check_off + 16)
    verify_hits = [
        i for i in range(0, len(check_words) - len(expected) + 1)
        if list(check_words[i:i + len(expected)]) == expected[:expected.index(0x1C08)]
            + [0x1C08, 3, 0x1D08, 20, 0x0577, render_idx, 25]
    ]
    if len(verify_hits) != 1:
        fail("Patched Tools renderer callback sequence did not re-parse")
    if hashlib.sha1(b[32:]).digest() != bytes(b[12:32]):
        fail("DEX SHA-1 verification failed")
    if (zlib.adler32(b[12:]) & 0xFFFFFFFF) != read_u32(b, 8):
        fail("DEX Adler-32 verification failed")
    return bytes(b), 9


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_apk", type=Path)
    parser.add_argument("output_apk", type=Path)
    args = parser.parse_args()
    if not args.input_apk.is_file() or args.input_apk.resolve() == args.output_apk.resolve():
        fail("Input APK is missing or output path equals input")
    args.output_apk.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(args.input_apk) as src:
        bad = src.testzip()
        if bad:
            fail(f"Input ZIP CRC failed at {bad}")
        if "classes.dex" not in src.namelist():
            fail("classes.dex not found")
        fixed_dex, old_register = repair_dex(src.read("classes.dex"))
        with zipfile.ZipFile(args.output_apk, "w") as dst:
            for info in src.infolist():
                payload = fixed_dex if info.filename == "classes.dex" else src.read(info.filename)
                dst.writestr(info, payload)

    with zipfile.ZipFile(args.output_apk) as check:
        bad = check.testzip()
        if bad:
            fail(f"Output ZIP CRC failed at {bad}")
        Dex(check.read("classes.dex"))
    print("TOOLS CALLBACK REPAIR PASSED")
    print("Intermediate callback type repair: v9 (String) -> v3 (OeH2scV0n)")
    print("NOTE: final Tools workspace builder must replace v3 with ToolsClickCallback.INSTANCE")
    print("Changed payload: classes.dex only")
    print("DEX SHA-1, Adler-32 and APK ZIP CRC checks passed")


if __name__ == "__main__":
    main()
