"""Small read-only DEX table parser used by the KeyflawX patch scripts."""
from __future__ import annotations
import struct
from pathlib import Path


def uleb(data: bytes | bytearray, offset: int) -> tuple[int, int]:
    value = shift = 0
    while True:
        byte = data[offset]
        offset += 1
        value |= (byte & 0x7f) << shift
        if byte < 0x80:
            return value, offset
        shift += 7


def read_mutf8(data: bytes | bytearray, offset: int) -> str:
    _utf16_size, pos = uleb(data, offset)
    out: list[str] = []
    while data[pos] != 0:
        first = data[pos]
        if first < 0x80:
            out.append(chr(first)); pos += 1
        elif first & 0xe0 == 0xc0:
            out.append(chr(((first & 0x1f) << 6) | (data[pos + 1] & 0x3f))); pos += 2
        else:
            out.append(chr(((first & 0x0f) << 12) | ((data[pos + 1] & 0x3f) << 6) | (data[pos + 2] & 0x3f))); pos += 3
    return "".join(out)


class Dex:
    def __init__(self, path: str | Path):
        self.path = str(path)
        self.b = bytearray(Path(path).read_bytes())
        b = self.b
        if b[:4] != b"dex\n" or len(b) < 112:
            raise ValueError("Not a valid DEX file")
        self.strn, self.stro = struct.unpack_from("<II", b, 0x38)
        self.typen, self.typeo = struct.unpack_from("<II", b, 0x40)
        self.proton, self.protoo = struct.unpack_from("<II", b, 0x48)
        self.fieldn, self.fieldo = struct.unpack_from("<II", b, 0x50)
        self.methodn, self.methodo = struct.unpack_from("<II", b, 0x58)
        self.classn, self.classo = struct.unpack_from("<II", b, 0x60)
        self.strs = [read_mutf8(b, struct.unpack_from("<I", b, self.stro + i * 4)[0]) for i in range(self.strn)]
        self.types = [self.strs[struct.unpack_from("<I", b, self.typeo + i * 4)[0]] for i in range(self.typen)]
        self.protos = []
        for i in range(self.proton):
            _shorty, ret_idx, params_off = struct.unpack_from("<III", b, self.protoo + i * 12)
            params = []
            if params_off:
                count = struct.unpack_from("<I", b, params_off)[0]
                params = [self.types[struct.unpack_from("<H", b, params_off + 4 + j * 2)[0]] for j in range(count)]
            self.protos.append((self.types[ret_idx], params))
        self.fields = []
        for i in range(self.fieldn):
            class_idx, type_idx, name_idx = struct.unpack_from("<HHI", b, self.fieldo + i * 8)
            self.fields.append((self.types[class_idx], self.types[type_idx], self.strs[name_idx]))
        self.methods = []
        for i in range(self.methodn):
            class_idx, proto_idx, name_idx = struct.unpack_from("<HHI", b, self.methodo + i * 8)
            ret, params = self.protos[proto_idx]
            self.methods.append((self.types[class_idx], self.strs[name_idx], ret, params))
        self.classes = []
        for i in range(self.classn):
            class_idx, _access, _super, _interfaces, _source, _annotations, class_data_off, _static_values = struct.unpack_from("<IIIIIIII", b, self.classo + i * 32)
            self.classes.append({"name": self.types[class_idx], "class_data_off": class_data_off})

    def class_methods(self, class_def: dict) -> list[tuple[int, int, int, int]]:
        offset = class_def["class_data_off"]
        if not offset:
            return []
        counts = []
        for _ in range(4):
            value, offset = uleb(self.b, offset)
            counts.append(value)
        for count in counts[:2]:
            for _ in range(count):
                _diff, offset = uleb(self.b, offset)
                _access, offset = uleb(self.b, offset)
        result = []
        for kind, count in enumerate(counts[2:]):
            previous = 0
            for _ in range(count):
                diff, offset = uleb(self.b, offset)
                access, offset = uleb(self.b, offset)
                method_idx = previous + diff
                previous = method_idx
                code_off, offset = uleb(self.b, offset)
                result.append((method_idx, access, code_off, kind + 2))
        return result

    def code(self, code_off: int):
        registers, ins, outs, tries = struct.unpack_from("<HHHH", self.b, code_off)
        debug_off, units_count = struct.unpack_from("<II", self.b, code_off + 8)
        insns_off = code_off + 16
        units = list(struct.unpack_from("<" + "H" * units_count, self.b, insns_off)) if units_count else []
        return registers, ins, outs, tries, debug_off, units_count, insns_off, units
