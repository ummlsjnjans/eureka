#!/usr/bin/env python3
"""Build the KeyflawX 1.0 mod from the exact 1.7.2 universal APK.

This is deliberately version-locked. It edits only the identified DEX gate,
app-version, and native package/certificate identity values, plus the binary
Android manifest identity/version fields. It updates the resource-table package identity without rebuilding resource entries.
"""
from __future__ import annotations
import argparse
import hashlib
import re
import struct
import sys
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
from dexlite import Dex  # noqa: E402
from dexdeep_fixed import olen  # noqa: E402
from patch_manifest_identity import (  # noqa: E402
    CLASS_PACKAGE_DEFAULT, patch_manifest, patch_dex_media_path,
    parse_axml, parse_string_pool, rebuild_string_pool, r16, r32, w32,
    is_signature_file,
)

SOURCE_APK_SHA256 = "3ee02a7e81a92b9cc895d2c65d08414bce2d1423d0b2f795c926084acd9cf59a"
OLD_PACKAGE = "com.alluka.keyflawx"
DEFAULT_PACKAGE = "com.eureka.keyflawy"
OLD_CERT_SHA256 = bytes.fromhex(
    "9c9b98b07076f8f4830433ea7da55846e26a00f994b0fe9ff889fe451128ecbe"
)
LIBRARIES = {
    "lib/arm64-v8a/libkeyflaw_guard.so": {
        "sha256": "33eeacaeb5fe0494a47dc651a5623c9e43916394c55c29332fdba19973ffb239",
        "cert_occurrences": 1,
    },
    "lib/armeabi-v7a/libkeyflaw_guard.so": {
        "sha256": "33f90a6be1d2f778903ac94528673ad48f4deccf3f7492f77b11e9098f9d1206",
        "cert_occurrences": 2,
    },
}
PACKAGE_KEYS = (85, 93, 102)
ACCOUNT = "Lcom/alluka/keyflawx/auth/"
POLICY = ACCOUNT + "AccountPolicy;"
MANAGER = ACCOUNT + "AccountPolicyManager;"
OVERLAY = ACCOUNT + "TelegramGateOverlay;"
GATE_STATE = ACCOUNT + "AccountPolicy$GateState;"
ACTIVITY = "Landroid/app/Activity;"


def find_method(dex: Dex, cls: str, name: str, ret: str, args: list[str]) -> tuple[int, int]:
    for class_def in dex.classes:
        if class_def["name"] != cls:
            continue
        for method_idx, _access, code_off, _kind in dex.class_methods(class_def):
            if dex.methods[method_idx] == (cls, name, ret, args):
                if not code_off:
                    raise ValueError(f"Method has no code: {cls}->{name}")
                return method_idx, code_off
    raise ValueError(f"Missing method: {cls}->{name}({args}){ret}")


def patch_units(dex: Dex, label: str, cls: str, name: str, ret: str,
                args: list[str], units: list[int], clear_tail: bool = False) -> None:
    _idx, code_off = find_method(dex, cls, name, ret, args)
    _regs, _ins, _outs, tries, _dbg, size, at, _old = dex.code(code_off)
    if len(units) > size:
        raise ValueError(f"{label}: patch {len(units)} code units exceeds {size}")
    if clear_tail:
        if tries:
            raise ValueError(f"{label}: refusing to clear code tail with try/catch metadata")
        out = units + [0] * (size - len(units))
        struct.pack_into("<" + "H" * size, dex.b, at, *out)
    else:
        struct.pack_into("<" + "H" * len(units), dex.b, at, *units)


def patch_noop(dex: Dex, cls: str, name: str, args: list[str]) -> None:
    _idx, code_off = find_method(dex, cls, name, "V", args)
    _regs, _ins, _outs, _tries, _dbg, size, at, units = dex.code(code_off)
    if not units:
        raise ValueError(f"Cannot no-op empty method {cls}->{name}")
    width = olen(units[0] & 0xFF, units[0] >> 8, units, 0, size)
    if width < 1 or width > size:
        raise ValueError(f"Cannot resolve first instruction width in {cls}->{name}")
    struct.pack_into("<" + "H" * width, dex.b, at, *([0x000E] + [0] * (width - 1)))


def patch_gate_call(dex: Dex, caller_cls: str, caller_name: str, caller_args: list[str],
                    target: tuple[str, str, str, list[str]], result_register: int,
                    expected_calls: int) -> None:
    _caller_idx, off = find_method(dex, caller_cls, caller_name, "V", caller_args)
    try:
        target_idx = dex.methods.index(target)
    except ValueError as exc:
        raise ValueError(f"Missing target method symbol: {target}") from exc
    _regs, _ins, _outs, _tries, _dbg, size, at, units = dex.code(off)
    hits = 0
    i = 0
    while i < size:
        word = units[i]
        op, hi = word & 0xFF, word >> 8
        width = olen(op, hi, units, i, size)
        if op in (0x71, 0x77) and width == 3 and units[i + 1] == target_idx:
            if i + 3 >= size or (units[i + 3] & 0xFF) != 0x0A or (units[i + 3] >> 8) != result_register:
                raise ValueError(f"{caller_cls}->{caller_name}: gate call has unexpected move-result")
            # Skip the UI gate call and feed true to its existing branch.
            struct.pack_into("<HHHH", dex.b, at + 2 * i, 0, 0, 0,
                             ((result_register << 8) | 0x12 | (1 << 12)))
            hits += 1
            i += 4
            continue
        i += width
    if hits != expected_calls:
        raise ValueError(f"{caller_cls}->{caller_name}: expected {expected_calls} gate call(s), found {hits}")


def patch_dex_version_strings(dex: Dex) -> None:
    """Replace every embedded 1.7.2/build-46 display string in place."""
    replacements = 0
    for idx, value in enumerate(dex.strs):
        new_value = value.replace("1.7.2", "1.0.0").replace("(build 46)", "(build 01)").replace("(46)", "(01)")
        if new_value == value:
            continue
        if len(value.encode("utf-8")) != len(new_value.encode("utf-8")):
            raise ValueError(f"Version text replacement changes byte length in string {idx}")
        string_off = struct.unpack_from("<I", dex.b, dex.stro + idx * 4)[0]
        p = string_off
        while True:
            byte = dex.b[p]
            p += 1
            if byte < 0x80:
                break
        end = dex.b.find(0, p)
        if end < 0 or end - p != len(value.encode("utf-8")):
            raise ValueError(f"Unexpected encoded DEX string length at index {idx}")
        dex.b[p:end] = new_value.encode("utf-8")
        replacements += 1
    if replacements < 4:
        raise ValueError(f"Expected multiple embedded version labels, patched only {replacements}")


def patch_account_and_ui(dex_bytes: bytes) -> bytes:
    tmp = ROOT / ".keyflawx-172-input.dex"
    tmp.write_bytes(dex_bytes)
    try:
        dex = Dex(tmp)
    finally:
        tmp.unlink(missing_ok=True)

    # Remove the CreditsBridge gate on create/resume, and disable its delayed UI helper.
    credits = "Lcom/alluka/keyflawx/ui/CreditsBridge;"
    patch_gate_call(dex, "Lcom/alluka/keyflawx/MainActivity;", "onCreate", ["Landroid/os/Bundle;"],
                    (credits, "launch", "Z", [ACTIVITY, "Ljava/lang/Object;", "Ljava/lang/Object;"]), 3, 2)
    patch_gate_call(dex, "Lcom/alluka/keyflawx/MainActivity;", "onResume", [],
                    (credits, "resumeGate", "Z", [ACTIVITY]), 1, 1)
    patch_noop(dex, "LYRGtOdXc;", "c3kDDFvK3", [ACTIVITY, "LlavxrMEB;"])
    patch_noop(dex, "LYRGtOdXc;", "w0KhwPmH4", [ACTIVITY, "LlavxrMEB;", "I"])

    # Reset the app's telemetry version/build identifiers to our own 1.0 line.
    _idx, code_off = find_method(dex, "LYRGtOdXc;", "sJLpDVHI", "V", ["Lcom/alluka/keyflawx/MainActivity;"])
    units = dex.code(code_off)[-1]
    if len(units) <= 75 or units[74] != 0x0316 or units[75] != 0x002E:
        raise ValueError("1.7.2 app_build constant no longer matches the verified instruction map")
    struct.pack_into("<H", dex.b, dex.code(code_off)[6] + 75 * 2, 1)
    patch_dex_version_strings(dex)

    # The UI state becomes VERIFIED, while local restrictedFeatures remain active.
    verified = dex.fields.index((GATE_STATE, GATE_STATE, "VERIFIED"))
    patch_units(dex, "AccountPolicy.getGateState", POLICY, "getGateState", GATE_STATE, [],
                [0x0062, verified, 0x0011], clear_tail=True)
    restricted = dex.fields.index((POLICY, "Ljava/util/List;", "restrictedFeatures"))
    contains = dex.methods.index(("Ljava/util/List;", "contains", "Z", ["Ljava/lang/Object;"]))
    patch_units(dex, "AccountPolicy.isFeatureAllowed", POLICY, "isFeatureAllowed", "Z", ["Ljava/lang/String;"],
                [0x2054, restricted, 0x2072, contains, 0x0030, 0x000A, 0x00DF, 0x0100, 0x000F],
                clear_tail=True)

    manager_voids = [
        ("onActivityCreate", [ACTIVITY]),
        ("onActivityResume", [ACTIVITY]),
        ("performSyncInternal", ["Z", "Z"]),
        ("renderGateIfNeeded", [ACTIVITY]),
        ("renderGateOnMain", []),
        ("linkEmailPassword", ["Ljava/lang/String;", "Ljava/lang/String;", ACCOUNT + "AccountPolicyManager$ActionCallback;"]),
        ("manualRefreshNow", [ACTIVITY]),
        ("manualRefreshNow", [ACTIVITY, ACCOUNT + "AccountPolicyManager$ActionCallback;"]),
        ("requestLinkCode", ["Z", ACCOUNT + "AccountPolicyManager$CodeCallback;"]),
        ("signOutAndReset", [ACTIVITY]),
        ("triggerSync", [ACTIVITY, "Z", "Z"]),
        ("unlinkTelegram", [ACCOUNT + "AccountPolicyManager$ActionCallback;"]),
    ]
    for name, args in manager_voids:
        patch_noop(dex, MANAGER, name, args)

    overlay_voids = [
        ("confirmSignOut", [ACTIVITY, MANAGER]),
        ("renderChecking", [ACTIVITY, "Landroid/widget/LinearLayout;", "Landroid/util/DisplayMetrics;"]),
        ("renderOfflinePrompt", [ACTIVITY, MANAGER, "Landroid/widget/LinearLayout;", "Landroid/util/DisplayMetrics;"]),
        ("renderRestrictedLock", [ACTIVITY, MANAGER, POLICY, "Landroid/widget/LinearLayout;", "Landroid/util/DisplayMetrics;"]),
        ("renderTelegramVerify", [ACTIVITY, MANAGER, POLICY, "Z", "Landroid/widget/LinearLayout;", "Landroid/util/DisplayMetrics;"]),
        ("showAccountActionsDialog", [ACTIVITY, MANAGER]),
        ("showAccountSheet", ["Landroid/content/Context;"]),
        ("showLinkEmailDialog", [ACTIVITY, MANAGER]),
        ("showOrUpdate", [ACTIVITY, MANAGER]),
        ("showOrUpdateInternal", [ACTIVITY, MANAGER]),
    ]
    for name, args in overlay_voids:
        patch_noop(dex, OVERLAY, name, args)

    # Java-side startup identity verifier: return immediately; its status query returns true.
    verifier = "LsBdI1DoRUZ;"
    patch_noop(dex, verifier, "GKq38MfC", ["Landroid/content/Context;"])
    _idx, status_off = find_method(dex, verifier, "VjuiSz15", "Z", [])
    _regs, _ins, _outs, tries, _dbg, size, at, _old = dex.code(status_off)
    if tries or size < 2:
        raise ValueError("Unexpected startup integrity status method layout")
    status_units = [0x1012, 0x000F] + [0] * (size - 2)
    struct.pack_into("<" + "H" * size, dex.b, at, *status_units)

    out = bytearray(dex.b)
    out[12:32] = hashlib.sha1(out[32:]).digest()
    struct.pack_into("<I", out, 8, zlib.adler32(out[12:]) & 0xFFFFFFFF)
    return bytes(out)



def patch_resource_table_package(data: bytes, old_package: str, new_package: str) -> bytes:
    """Keep the ResTable_package name in resources.arsc aligned with manifest package."""
    if len(data) < 12 or struct.unpack_from("<H", data, 0)[0] != 0x0002:
        raise ValueError("resources.arsc is not a resource table")
    if struct.unpack_from("<I", data, 4)[0] != len(data):
        raise ValueError("resources.arsc table size mismatch")
    if len(old_package.encode("utf-16le")) != len(new_package.encode("utf-16le")):
        raise ValueError("resource package replacement must preserve UTF-16 length")
    out = bytearray(data); pos = struct.unpack_from("<H", data, 2)[0]; hits = 0
    while pos < len(data):
        typ, header_size, chunk_size = struct.unpack_from("<HHI", data, pos)
        if chunk_size < header_size or pos + chunk_size > len(data):
            raise ValueError(f"invalid resources.arsc chunk at {pos}")
        if typ == 0x0200:
            if header_size < 0x120:
                raise ValueError("ResTable_package header is too small")
            name = data[pos + 12:pos + 12 + 256].decode("utf-16le", "replace").split(chr(0), 1)[0]
            if name != old_package:
                raise ValueError(f"unexpected resource package name: {name!r}")
            encoded = new_package.encode("utf-16le")
            out[pos + 12:pos + 12 + 256] = encoded + bytes(256 - len(encoded))
            hits += 1
        pos += chunk_size
    if pos != len(data) or hits != 1:
        raise ValueError(f"expected one resource package chunk, found {hits}")
    return bytes(out)

def encoded_package(package: str, key: int) -> bytes:
    raw = package.encode("ascii")
    return bytes(value ^ ((key + 13 * i) & 0xFF) for i, value in enumerate(raw))


def replace_exact(data: bytes, old: bytes, new: bytes, count: int, label: str) -> bytes:
    found = data.count(old)
    if found != count:
        raise ValueError(f"{label}: expected {count} occurrence(s), found {found}")
    return data.replace(old, new)


def patch_native(data: bytes, path: str, package: str, cert: bytes) -> bytes:
    spec = LIBRARIES[path]
    digest = hashlib.sha256(data).hexdigest()
    if digest != spec["sha256"]:
        raise ValueError(f"Unsupported 1.7.2 library {path}: sha256={digest}")
    out = data
    for key in PACKAGE_KEYS:
        out = replace_exact(out, encoded_package(OLD_PACKAGE, key), encoded_package(package, key), 1,
                            f"{path} encrypted package key {key}")
    out = replace_exact(out, OLD_CERT_SHA256, cert, spec["cert_occurrences"], f"{path} old signer pin")
    return out


def set_manifest_version(manifest: bytes, version_code: int, version_name: str) -> bytes:
    chunks, strings, outer_header = parse_axml(manifest)
    pool_chunk = next((x for x in chunks if x[0] == 0x0001), None)
    if pool_chunk is None:
        raise ValueError("Manifest string pool is missing")
    pool_off, pool_size = pool_chunk[1], pool_chunk[2]
    pool = manifest[pool_off:pool_off + pool_size]
    name_replacements: dict[int, str] = {}
    found_code = found_name = False
    for typ, off, _size in chunks:
        if typ != 0x0102 or strings[r32(manifest, off + 20)] != "manifest":
            continue
        attr_start, attr_size, attr_count = r16(manifest, off + 24), r16(manifest, off + 26), r16(manifest, off + 28)
        first = off + 16 + attr_start
        for i in range(attr_count):
            a = first + i * attr_size
            name = strings[r32(manifest, a + 4)]
            value_type = manifest[a + 15]
            data_index = r32(manifest, a + 16)
            if name == "versionCode":
                if value_type != 0x10:
                    raise ValueError("Manifest versionCode is not an integer")
                found_code = True
            elif name == "versionName":
                raw_index = r32(manifest, a + 8)
                idx = data_index if value_type == 0x03 and data_index != 0xFFFFFFFF else raw_index
                if idx == 0xFFFFFFFF or idx >= len(strings):
                    raise ValueError("Manifest versionName is not a string")
                name_replacements[idx] = version_name
                found_name = True
    if not found_code or not found_name:
        raise ValueError("Manifest package versionCode/versionName fields are missing")
    new_pool = rebuild_string_pool(pool, name_replacements)
    out = bytearray(manifest[:outer_header])
    for typ, off, size in chunks:
        if typ == 0x0001:
            out.extend(new_pool)
        elif typ == 0x0102:
            chunk = bytearray(manifest[off:off + size])
            if strings[r32(manifest, off + 20)] == "manifest":
                attr_start, attr_size, attr_count = r16(manifest, off + 24), r16(manifest, off + 26), r16(manifest, off + 28)
                first = 16 + attr_start
                for i in range(attr_count):
                    a = first + i * attr_size
                    if strings[r32(manifest, off + a + 4)] == "versionCode":
                        w32(chunk, a + 16, version_code)
            out.extend(chunk)
        else:
            out.extend(manifest[off:off + size])
    w32(out, 4, len(out))
    return bytes(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input_apk", type=Path)
    ap.add_argument("output_apk", type=Path)
    ap.add_argument("--new-package", default=DEFAULT_PACKAGE)
    ap.add_argument("--signer-sha256", required=True, help="SHA-256 certificate digest, 64 hex characters")
    ap.add_argument("--version-name", default="1.0")
    ap.add_argument("--version-code", type=int, default=1)
    args = ap.parse_args()
    if len(args.new_package) != len(OLD_PACKAGE) or not args.new_package.isascii():
        ap.error(f"--new-package must be {len(OLD_PACKAGE)} ASCII characters")
    if not re.fullmatch(r"[0-9a-fA-F]{64}", args.signer_sha256):
        ap.error("--signer-sha256 must be 64 hexadecimal characters")
    if not args.input_apk.is_file():
        ap.error("Input APK does not exist")
    source_hash = hashlib.sha256(args.input_apk.read_bytes()).hexdigest()
    if source_hash != SOURCE_APK_SHA256:
        raise SystemExit(f"Unsupported source APK SHA-256 {source_hash}; expected exact 1.7.2 universal build")

    signer = bytes.fromhex(args.signer_sha256)
    args.output_apk.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.input_apk, "r") as src, zipfile.ZipFile(args.output_apk, "w") as dst:
        names = set(src.namelist())
        if "classes3.dex" not in names:
            raise SystemExit("Expected classes3.dex is missing")
        if set(LIBRARIES) - names:
            raise SystemExit(f"Required native libraries missing: {sorted(set(LIBRARIES)-names)}")
        dex3 = patch_account_and_ui(src.read("classes3.dex"))
        manifest, _report = patch_manifest(src.read("AndroidManifest.xml"), args.new_package, CLASS_PACKAGE_DEFAULT)
        manifest = set_manifest_version(manifest, args.version_code, args.version_name)
        resources = patch_resource_table_package(src.read("resources.arsc"), CLASS_PACKAGE_DEFAULT, args.new_package)
        native = {p: patch_native(src.read(p), p, args.new_package, signer) for p in LIBRARIES}
        for info in src.infolist():
            name = info.filename
            if is_signature_file(name):
                continue
            if name == "AndroidManifest.xml":
                payload = manifest
            elif name == "resources.arsc":
                payload = resources
            elif name == "classes3.dex":
                payload = dex3
                payload, _count = patch_dex_media_path(payload, CLASS_PACKAGE_DEFAULT, args.new_package)
            elif name.startswith("classes") and name.endswith(".dex"):
                payload, _count = patch_dex_media_path(src.read(name), CLASS_PACKAGE_DEFAULT, args.new_package)
            elif name in native:
                payload = native[name]
            else:
                payload = src.read(name)
            dst.writestr(info, payload)
    print("KEYFLAWX 1.0 PATCH PASSED")
    print(f"Source SHA-256: {SOURCE_APK_SHA256}")
    print(f"Application ID: {args.new_package}")
    print(f"Version: {args.version_name} ({args.version_code})")
    print("CreditsBridge create/resume checks disabled")
    print("Telegram/account overlays disabled; restrictedFeatures list retained")
    print("Java startup identity check disabled; native package/certificate pins updated")
    print("resources.arsc package name updated to match AndroidManifest.xml")
    print("Wrote", args.output_apk)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
