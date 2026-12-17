#!/usr/bin/env python3
"""Accept the native account-verification result during KeyflawX startup.

Version locked to the KeyflawX 1.7.1 arm64 libkeyflaw_guard.so. The JNI helper
still executes normally, but its final boolean return is made successful so
CreditsBridge.launch/resumeGate can continue through the existing native UI
initialization instead of requiring a prior gate_verified account preference.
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
LIB_PATH = "lib/arm64-v8a/libkeyflaw_guard.so"
GATE_RETURN_VADDR = 0x11D24
EXPECTED_RETURN_WORD = 0x2A1903E0  # mov w0, w25
PATCHED_RETURN_WORD = 0x52800020   # movz w0, #1


def encoded_package(package: str, key: int) -> bytes:
    raw = package.encode("ascii")
    return bytes(value ^ ((key + 13 * i) & 0xFF) for i, value in enumerate(raw))


def elf_vaddr_to_offset(data: bytes, address: int) -> int:
    if data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1:
        raise ValueError("Expected little-endian ELF64 native library")
    machine = struct.unpack_from("<H", data, 18)[0]
    if machine != 183:
        raise ValueError(f"Expected AArch64 ELF (e_machine=183), got {machine}")
    phoff = struct.unpack_from("<Q", data, 0x20)[0]
    phentsize, phnum = struct.unpack_from("<HH", data, 0x36)
    for i in range(phnum):
        at = phoff + i * phentsize
        p_type, _flags, p_offset, p_vaddr, _paddr, p_filesz, _p_memsz, _align = struct.unpack_from(
            "<IIQQQQQQ", data, at
        )
        if p_type == 1 and p_vaddr <= address < p_vaddr + p_filesz:
            return p_offset + address - p_vaddr
    raise ValueError(f"No file-backed PT_LOAD segment contains virtual address {address:#x}")


def patch_library(data: bytes, package: str, signer: bytes) -> bytes:
    for key in PACKAGE_KEYS:
        new_pin = encoded_package(package, key)
        old_pin = encoded_package(OLD_PACKAGE, key)
        if data.count(new_pin) != 1:
            raise ValueError(f"Updated package pin for key {key} is missing/ambiguous; run native identity patch first")
        if data.count(old_pin) != 0:
            raise ValueError(f"Old package pin for key {key} remains")
    if data.count(signer) != 1:
        raise ValueError("Build signer digest does not match the native identity pin")
    if data.count(OLD_CERT_SHA256) != 0:
        raise ValueError("Old signer digest remains in native library")

    file_offset = elf_vaddr_to_offset(data, GATE_RETURN_VADDR)
    word = struct.unpack_from("<I", data, file_offset)[0]
    if word != EXPECTED_RETURN_WORD:
        raise ValueError(
            f"Unexpected account-gate return instruction at VA {GATE_RETURN_VADDR:#x}: {word:#010x}"
        )

    out = bytearray(data)
    struct.pack_into("<I", out, file_offset, PATCHED_RETURN_WORD)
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
    except UnicodeEncodeError:
        ap.error("Package must be ASCII")
    if len(args.signer_sha256) != 64:
        ap.error("--signer-sha256 must be 64 hex digits")
    try:
        signer = bytes.fromhex(args.signer_sha256)
    except ValueError:
        ap.error("--signer-sha256 must be 64 hex digits")

    with zipfile.ZipFile(args.input_apk, "r") as src:
        if LIB_PATH not in src.namelist():
            raise SystemExit(f"APK missing {LIB_PATH}; this patch targets the arm64 KeyflawX 1.7.1 build")
        patched = patch_library(src.read(LIB_PATH), args.new_package, signer)
        args.output_apk.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(args.output_apk, "w") as dst:
            for info in src.infolist():
                payload = patched if info.filename == LIB_PATH else src.read(info.filename)
                dst.writestr(info, payload)
    print("NATIVE ACCOUNT GATE PATCH PASSED")
    print(f"- SharedPreferences gate_verified result forced true at VA {GATE_RETURN_VADDR:#x}")
    print("- Native JNI verification helper still executes; only its final boolean is adjusted")
    print("- Startup/resume continue through the original native initialization path")
    print("- Only arm64 libkeyflaw_guard.so changed")
    print(f"Wrote {args.output_apk}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
