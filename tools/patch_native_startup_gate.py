#!/usr/bin/env python3
"""Keep KeyflawX editor startup alive when the native app-identity gate rejects a repackaged build.

This patches only MainActivity's three finish-on-false branches:
CreditsBridge.launch (two paths in onCreate) and CreditsBridge.resumeGate
(onResume). It leaves the native bridge and account/premium/moderation policy
code intact.
"""
from __future__ import annotations
import argparse
import hashlib
import struct
import sys
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from dexlite import Dex  # noqa: E402

MAIN = "Lcom/alluka/keyflawx/MainActivity;"
BRIDGE = "Lcom/alluka/keyflawx/ui/CreditsBridge;"
ACTIVITY = "Landroid/app/Activity;"
LAUNCH = (BRIDGE, "launch", "Z", [ACTIVITY, "Ljava/lang/Object;", "Ljava/lang/Object;"])
RESUME = (BRIDGE, "resumeGate", "Z", [ACTIVITY])
FINISH = (ACTIVITY, "finish", "V", [])


def signed16(value: int) -> int:
    return struct.unpack("<h", struct.pack("<H", value))[0]


def invoke35c(unit: int, third: int) -> tuple[int, list[int]]:
    count = (unit >> 12) & 0xF
    g = (unit >> 8) & 0xF
    regs = [
        third & 0xF,
        (third >> 4) & 0xF,
        (third >> 8) & 0xF,
        (third >> 12) & 0xF,
    ][:min(count, 4)]
    if count == 5:
        regs.append(g)
    return count, regs


def method_code(dex: Dex, signature: tuple) -> tuple[int, int, list[int]]:
    matches = []
    for class_def in dex.classes:
        if class_def["name"] != signature[0]:
            continue
        for method_idx, _access, code_off, _kind in dex.class_methods(class_def):
            if dex.methods[method_idx] == signature:
                matches.append((method_idx, code_off))
    if len(matches) != 1 or not matches[0][1]:
        raise ValueError(f"Expected one coded method {signature}, found {len(matches)}")
    method_idx, code_off = matches[0]
    _regs, _ins, _outs, _tries, _debug, _count, start, units = dex.code(code_off)
    return method_idx, start, units


def locate_guard_branch(
    dex: Dex,
    caller_sig: tuple,
    guard_sig: tuple,
    expected_calls: int,
    expected_registers: list[int] | None = None,
) -> list[tuple[int, int, int]]:
    """Return (absolute byte offset, branch code-unit index, signed target) rows."""
    _caller_idx, start, units = method_code(dex, caller_sig)
    guard_idx = dex.methods.index(guard_sig)
    finish_idx = dex.methods.index(FINISH)
    found = []

    for i in range(len(units) - 10):
        first = units[i]
        # invoke-static (35c), then move-result, then if-nez.
        if (first & 0xFF) != 0x71 or units[i + 1] != guard_idx:
            continue
        count, regs = invoke35c(first, units[i + 2])
        expected_arg_count = len(expected_registers) if expected_registers is not None else 1
        if count != expected_arg_count:
            continue
        if expected_registers is not None and regs != expected_registers:
            continue

        result_unit = units[i + 3]
        branch_unit = units[i + 4]
        if (result_unit & 0xFF) != 0x0A:
            continue
        result_register = (result_unit >> 8) & 0xFF
        if (branch_unit & 0xFF) != 0x39 or ((branch_unit >> 8) & 0xFF) != result_register:
            continue

        target = i + 4 + signed16(units[i + 5])
        if not (0 <= target < len(units)):
            raise ValueError(f"Guard branch target outside {caller_sig[1]} code: {target}")

        # The false-result path must be exactly finish(); return-void.
        finish_call = units[i + 6]
        if (finish_call & 0xFF) != 0x6E or units[i + 7] != finish_idx:
            raise ValueError(f"Unexpected finish() call after {guard_sig[1]} in {caller_sig[1]}")
        finish_count, _finish_regs = invoke35c(finish_call, units[i + 8])
        if finish_count != 1 or (units[i + 9] & 0xFF) != 0x0E:
            raise ValueError(f"Unexpected finish()/return sequence in {caller_sig[1]}")
        if target <= i + 9:
            raise ValueError(f"Guard branch does not skip finish/return in {caller_sig[1]}")

        found.append((start + (i + 4) * 2, i + 4, target))

    if len(found) != expected_calls:
        raise ValueError(
            f"Expected {expected_calls} {guard_sig[1]} guard branches in "
            f"{caller_sig[1]}, found {len(found)}"
        )
    return found


def patch_dex(data: bytes) -> bytes:
    temp = ROOT / ".startup-gate-check.dex"
    temp.write_bytes(data)
    try:
        dex = Dex(temp)
    finally:
        temp.unlink(missing_ok=True)

    on_create = (MAIN, "onCreate", "V", ["Landroid/os/Bundle;"])
    on_resume = (MAIN, "onResume", "V", [])
    launch_branches = locate_guard_branch(dex, on_create, LAUNCH, 2, [1, 2, 0])
    resume_branches = locate_guard_branch(dex, on_resume, RESUME, 1)
    patches = launch_branches + resume_branches

    out = bytearray(data)
    for absolute, _index, _target in patches:
        if out[absolute] != 0x39:
            raise ValueError("Startup-gate branch opcode changed; refusing to patch")
        # goto/16 has the same two-unit width as if-nez. Preserve the relative
        # destination but clear the old condition-register byte.
        struct.pack_into("<H", out, absolute, 0x0029)

    out[12:32] = hashlib.sha1(out[32:]).digest()
    struct.pack_into("<I", out, 8, zlib.adler32(out[12:]) & 0xFFFFFFFF)
    return bytes(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input_apk", type=Path)
    ap.add_argument("output_apk", type=Path)
    args = ap.parse_args()
    if not args.input_apk.is_file():
        ap.error(f"Input APK not found: {args.input_apk}")
    args.output_apk.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(args.input_apk, "r") as src:
        if "classes3.dex" not in src.namelist():
            raise SystemExit("Expected classes3.dex missing")
        patched = patch_dex(src.read("classes3.dex"))
        with zipfile.ZipFile(args.output_apk, "w") as dst:
            for info in src.infolist():
                data = patched if info.filename == "classes3.dex" else src.read(info.filename)
                dst.writestr(info, data)

    print("STARTUP GATE PATCH PASSED: patched 2 launch branches and 1 resume branch")
    print(f"Wrote {args.output_apk}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
