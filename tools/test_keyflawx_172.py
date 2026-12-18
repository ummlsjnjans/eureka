#!/usr/bin/env python3
"""Static regression tests for the KeyflawX 1.7.2 -> 1.0 patch."""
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
sys.path.insert(0, str(ROOT))
from dexlite import Dex  # noqa: E402
from patch_manifest_identity import parse_axml, r16, r32  # noqa: E402

EXPECTED_LAUNCHER_DEX_SHA256 = "b8c97851c615f84519c1a19bff1dc52e3f01b0cbb3c3dd549da3155fb24ece0f"
PACKAGE = "com.eureka.keyflawy"
OLD_PACKAGE = "com.alluka.keyflawx"
GATE_STATE = "Lcom/alluka/keyflawx/auth/AccountPolicy$GateState;"
POLICY = "Lcom/alluka/keyflawx/auth/AccountPolicy;"
ACTIVITY = "Landroid/app/Activity;"


def require(ok: bool, message: str) -> None:
    if not ok:
        raise SystemExit("KEYFLAWX 1.0 TEST FAILED: " + message)


def method_code(dex: Dex, cls: str, name: str, ret: str, args: list[str]):
    for c in dex.classes:
        if c["name"] == cls:
            for idx, _access, code, _kind in dex.class_methods(c):
                if dex.methods[idx] == (cls, name, ret, args):
                    require(code != 0, f"{cls}->{name} has no code")
                    return dex.code(code)
    raise SystemExit(f"KEYFLAWX 1.0 TEST FAILED: missing {cls}->{name}")


def manifest_info(data: bytes):
    chunks, strings, _head = parse_axml(data)
    package = version_name = None
    version_code = None
    stale_identity = []
    component_names = []
    for typ, off, _size in chunks:
        if typ != 0x0102:
            continue
        tag = strings[r32(data, off + 20)]
        ast, asz, ac = r16(data, off + 24), r16(data, off + 26), r16(data, off + 28)
        first = off + 16 + ast
        for i in range(ac):
            a = first + i * asz
            name = strings[r32(data, a + 4)]
            raw_idx = r32(data, a + 8)
            value_type, data_idx = data[a + 15], r32(data, a + 16)
            idx = data_idx if value_type == 3 and data_idx != 0xFFFFFFFF else raw_idx
            value = strings[idx] if idx != 0xFFFFFFFF and idx < len(strings) else None
            if tag == "manifest" and name == "package": package = value
            if tag == "manifest" and name == "versionCode" and value_type == 0x10: version_code = data_idx
            if tag == "manifest" and name == "versionName": version_name = value
            if name in {"authorities", "permission", "readPermission", "writePermission"} and value and OLD_PACKAGE in value:
                stale_identity.append(value)
            if name in {"name", "targetActivity", "appComponentFactory"} and value:
                component_names.append(value)
    return package, version_code, version_name, stale_identity, component_names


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

def encoded_package(value: str, key: int) -> bytes:
    raw = value.encode("ascii")
    return bytes(x ^ ((key + 13 * i) & 0xFF) for i, x in enumerate(raw))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("apk", type=Path)
    ap.add_argument("--signer-sha256", required=True)
    args = ap.parse_args()
    require(args.apk.is_file(), "APK missing")
    signer = bytes.fromhex(args.signer_sha256)
    require(len(signer) == 32, "signer SHA-256 must be 32 bytes")
    with zipfile.ZipFile(args.apk) as zf:
        require(zf.testzip() is None, "APK ZIP integrity failed")
        names = set(zf.namelist())
        require({"classes.dex", "classes2.dex", "classes3.dex", "AndroidManifest.xml"}.issubset(names), "required APK entries missing")
        dex_raw = zf.read("classes3.dex")
        require(hashlib.sha256(dex_raw).hexdigest() == EXPECTED_LAUNCHER_DEX_SHA256, "classes3.dex differs from verified launcher DEX")
        require(dex_raw[12:32] == hashlib.sha1(dex_raw[32:]).digest(), "launcher DEX SHA-1 invalid")
        require(struct.unpack_from("<I", dex_raw, 8)[0] == (zlib.adler32(dex_raw[12:]) & 0xFFFFFFFF), "launcher DEX Adler-32 invalid")
        tmp = args.apk.parent / (args.apk.stem + ".verify.launcher.dex")
        tmp.write_bytes(dex_raw)
        try:
            d = Dex(tmp)
        finally:
            tmp.unlink(missing_ok=True)
        require(any(cls["name"] == "Lcom/alluka/keyflawx/MainActivity;" for cls in d.classes),
                "launcher MainActivity is not defined in classes3.dex")
        other_tmp = args.apk.parent / (args.apk.stem + ".verify.classes2.dex")
        other_tmp.write_bytes(zf.read("classes2.dex"))
        try:
            other_dex = Dex(other_tmp)
            require(any(cls["name"] == "LF2hTx;" for cls in other_dex.classes),
                    "F2hTx provider dependency is missing from classes2.dex")
        finally:
            other_tmp.unlink(missing_ok=True)
        gate = method_code(d, POLICY, "getGateState", GATE_STATE, [])[-1]
        verified_field = d.fields.index((GATE_STATE, GATE_STATE, "VERIFIED"))
        require(gate[:3] == [0x0062, verified_field, 0x0011] and not any(gate[3:]), "gate state is not a clean VERIFIED return")
        feature = method_code(d, POLICY, "isFeatureAllowed", "Z", ["Ljava/lang/String;"])[-1]
        restricted = d.fields.index((POLICY, "Ljava/util/List;", "restrictedFeatures"))
        contains = d.methods.index(("Ljava/util/List;", "contains", "Z", ["Ljava/lang/Object;"]))
        require(feature[:9] == [0x2054, restricted, 0x2072, contains, 0x0030, 0x000A, 0x00DF, 0x0100, 0x000F], "local restrictedFeatures check missing")
        require(not any(feature[9:]), "feature method has stale tail")
        status = method_code(d, "LsBdI1DoRUZ;", "VjuiSz15", "Z", [])[-1]
        require(status[:2] == [0x1012, 0x000F] and not any(status[2:]), "startup status method malformed")
        require(not any("1.7.2" in s for s in d.strs), "old 1.7.2 display strings remain in launcher DEX")
        package, code, version, stale, components = manifest_info(zf.read("AndroidManifest.xml"))
        require(package == PACKAGE, f"wrong app package: {package}")
        require(resource_package_names(zf.read("resources.arsc")) == [PACKAGE],
                "resources.arsc package name does not match AndroidManifest.xml")
        require(code == 1 and version == "1.0", f"wrong app version: {version} ({code})")
        require(not stale, f"old provider identity remains: {stale}")
        require(OLD_PACKAGE + ".MainActivity" in components, "compiled MainActivity class reference was changed")
        for path, cert_count in (("lib/arm64-v8a/libkeyflaw_guard.so", 1), ("lib/armeabi-v7a/libkeyflaw_guard.so", 2)):
            native = zf.read(path)
            require(native.count(signer) == cert_count, f"{path}: wrong signer pin count")
            for key in (85, 93, 102):
                require(native.count(encoded_package(PACKAGE, key)) == 1, f"{path}: missing new encrypted package pin {key}")
                require(native.count(encoded_package(OLD_PACKAGE, key)) == 0, f"{path}: stale encrypted package pin {key}")
        require(not any(n.startswith("META-INF/") and n.upper().endswith((".SF", ".RSA", ".DSA", ".EC")) for n in names), "old signatures remain in unsigned output")
    print("KEYFLAWX 1.0 TEST PASSED")
    print("- launcher MainActivity is in classes3.dex; exact launcher DEX fingerprint and gate bytecode verified")
    print("- preserved local restrictedFeatures check")
    print("- package ID com.eureka.keyflawy, version 1.0 (code 1), manifest/resource identity matched")
    print("- both native ABI package/certificate pins updated")
    print("- ZIP and DEX integrity verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
