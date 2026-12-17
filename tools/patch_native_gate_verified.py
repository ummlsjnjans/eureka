#!/usr/bin/env python3
"""Remove only KeyflawX's native account-policy startup gate in both ABIs.

Targets the exact 1.7.1 libkeyflaw_guard.so binaries. The gate helper reads
keyflaw_policy_cache (gate_verified, gate_uid, gate_seal). Its callers use the
boolean solely as an account-policy precondition. We return true from that
helper before it reads preferences, preserving the surrounding JNI launch,
resume, rendering, package-identity and native-initialization code.

The earlier patch changed only the helper's success-path return instruction;
that did not affect the false-preference branches. This version patches the
actual helper entry in ARM64 and ARMv7, and restores the old success-path edit.
"""
from __future__ import annotations
import argparse
import struct
import zipfile
from pathlib import Path

OLD_PACKAGE = "com.alluka.keyflawx"
DEFAULT_PACKAGE = "com.eureka.keyflawx"
OLD_CERT_SHA256 = bytes.fromhex(
    "9c9b98b07076f8f4830433ea7da55846e26a00f994b0fe9ff889fe451128ecbe"
)
PACKAGE_KEYS = (85, 93, 102)
LIBRARIES = {
    "lib/arm64-v8a/libkeyflaw_guard.so": {
        "elf_class": 2, "machine": 183, "cert_occurrences": 1,
        "entry_va": 0x116D4,
        "entry_before": bytes.fromhex("610400b4ff4306d1"),
        "entry_after": bytes.fromhex("20008052c0035fd6"),  # mov w0,#1; ret
        "restore_va": 0x11D24,
        "restore_before": (bytes.fromhex("e003192a"), bytes.fromhex("20008052")),
        "restore_after": bytes.fromhex("e003192a"),        # original mov w0,w25
    },
    "lib/armeabi-v7a/libkeyflaw_guard.so": {
        "elf_class": 1, "machine": 40, "cert_occurrences": 2,
        "entry_va": 0x110B0,
        "entry_before": bytes.fromhex("f04f2de91cb08de2"),
        "entry_after": bytes.fromhex("0100a0e31eff2fe1"),  # mov r0,#1; bx lr
        "restore_va": None,
        "restore_before": None,
        "restore_after": None,
    },
}


def encoded_package(package: str, key: int) -> bytes:
    raw = package.encode("ascii")
    return bytes(value ^ ((key + 13 * i) & 0xFF) for i, value in enumerate(raw))


def elf_vaddr_to_offset(data: bytes, address: int, elf_class: int, machine: int) -> int:
    if data[:4] != b"\x7fELF" or data[4] != elf_class or data[5] != 1:
        raise ValueError(f"Expected little-endian ELF class {elf_class}")
    if struct.unpack_from("<H", data, 18)[0] != machine:
        raise ValueError(f"Unexpected ELF machine; expected {machine}")
    if elf_class == 2:
        phoff = struct.unpack_from("<Q", data, 0x20)[0]
        phentsize, phnum = struct.unpack_from("<HH", data, 0x36)
        fmt = "<IIQQQQQQ"
    else:
        phoff = struct.unpack_from("<I", data, 0x1C)[0]
        phentsize, phnum = struct.unpack_from("<HH", data, 0x2A)
        fmt = "<IIIIIIII"

    for index in range(phnum):
        at = phoff + index * phentsize
        values = struct.unpack_from(fmt, data, at)
        p_type = values[0]
        if elf_class == 2:
            p_offset, p_vaddr, p_filesz = values[2], values[3], values[5]
        else:
            p_offset, p_vaddr, p_filesz = values[1], values[2], values[4]
        if p_type == 1 and p_vaddr <= address < p_vaddr + p_filesz:
            return p_offset + address - p_vaddr
    raise ValueError(f"No file-backed PT_LOAD segment contains VA {address:#x}")


def validate_identity(data: bytes, path: str, package: str, signer: bytes) -> None:
    spec = LIBRARIES[path]
    for key in PACKAGE_KEYS:
        new_pin = encoded_package(package, key)
        old_pin = encoded_package(OLD_PACKAGE, key)
        if data.count(new_pin) != 1:
            raise ValueError(f"{path}: package identity pin for key {key} missing/ambiguous")
        if data.count(old_pin) != 0:
            raise ValueError(f"{path}: original package pin for key {key} remains")
    if data.count(signer) != spec["cert_occurrences"]:
        raise ValueError(f"{path}: signer pin occurrence count does not match build certificate")
    if data.count(OLD_CERT_SHA256) != 0:
        raise ValueError(f"{path}: original signer pin remains")


def patch_library(data: bytes, path: str, package: str, signer: bytes) -> bytes:
    spec = LIBRARIES[path]
    validate_identity(data, path, package, signer)
    entry_off = elf_vaddr_to_offset(data, spec["entry_va"], spec["elf_class"], spec["machine"])
    actual = data[entry_off:entry_off + len(spec["entry_before"])]
    if actual != spec["entry_before"]:
        raise ValueError(
            f"{path}: account-policy helper entry changed: {actual.hex()} "
            f"(expected {spec['entry_before'].hex()}); refusing unknown binary"
        )

    out = bytearray(data)
    out[entry_off:entry_off + len(spec["entry_after"])] = spec["entry_after"]

    if spec["restore_va"] is not None:
        restore_off = elf_vaddr_to_offset(data, spec["restore_va"], spec["elf_class"], spec["machine"])
        prior = data[restore_off:restore_off + 4]
        if prior not in spec["restore_before"]:
            accepted = ", ".join(value.hex() for value in spec["restore_before"])
            raise ValueError(
                f"{path}: unexpected success-path instruction at {spec['restore_va']:#x}: "
                f"{prior.hex()} (expected one of: {accepted})"
            )
        out[restore_off:restore_off + 4] = spec["restore_after"]
    return bytes(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input_apk", type=Path)
    ap.add_argument("output_apk", type=Path)
    ap.add_argument("--new-package", default=DEFAULT_PACKAGE)
    ap.add_argument("--signer-sha256", required=True)
    args = ap.parse_args()
    if not args.input_apk.is_file():
        ap.error(f"Input APK not found: {args.input_apk}")
    if len(args.new_package) != len(OLD_PACKAGE):
        ap.error(f"Package must be exactly {len(OLD_PACKAGE)} ASCII characters")
    try:
        args.new_package.encode("ascii")
        signer = bytes.fromhex(args.signer_sha256)
    except (UnicodeEncodeError, ValueError):
        ap.error("Package must be ASCII and signer SHA-256 must be hexadecimal")
    if len(signer) != 32:
        ap.error("--signer-sha256 must be 64 hexadecimal digits")

    with zipfile.ZipFile(args.input_apk, "r") as source:
        missing = set(LIBRARIES) - set(source.namelist())
        if missing:
            raise SystemExit(f"APK is missing native libraries: {sorted(missing)}")
        patched = {
            path: patch_library(source.read(path), path, args.new_package, signer)
            for path in LIBRARIES
        }
        args.output_apk.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(args.output_apk, "w") as destination:
            for info in source.infolist():
                destination.writestr(info, patched.get(info.filename, source.read(info.filename)))

    print("NATIVE ACCOUNT-POLICY GATE PATCH PASSED")
    print("- ARM64 helper entry now returns true before gate_verified/gate_uid/gate_seal checks")
    print("- ARMv7 helper entry receives the equivalent return-true patch")
    print("- Previous incorrect ARM64 success-path patch restored")
    print("- Other native launch/resume initialization code is unchanged")
    print(f"Wrote {args.output_apk}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
