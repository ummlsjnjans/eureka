#!/usr/bin/env python3
"""Remove KeyflawX Telegram/account verification gates from classes3.dex.

This patch disables account linking/authentication UI and remote policy refresh,
while retaining moderation bans/suspensions and the local restrictedFeatures
checks (e.g. premium-only feature gating). It does not delete DEX classes or
native libraries, avoiding broken references elsewhere in the app.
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
sys.path.insert(0, str(ROOT.parent))
from dexdeep_fixed import olen  # noqa: E402

AUTH = "Lcom/alluka/keyflawx/auth/"
ACCOUNT_POLICY = AUTH + "AccountPolicy;"
ACCOUNT_MANAGER = AUTH + "AccountPolicyManager;"
GATE_OVERLAY = AUTH + "TelegramGateOverlay;"
GATE_STATE = AUTH + "AccountPolicy$GateState;"


def find_method(dex: Dex, cls: str, name: str, ret: str, args: list[str]) -> tuple[int, int]:
    for class_def in dex.classes:
        if class_def["name"] != cls:
            continue
        for method_idx, _access, code_off, _kind in dex.class_methods(class_def):
            method = dex.methods[method_idx]
            if method[1] == name and method[2] == ret and method[3] == args:
                if not code_off:
                    raise RuntimeError(f"Target method has no code: {cls}->{name}")
                return method_idx, code_off
    raise RuntimeError(f"Could not locate method {cls}->{name}({args}){ret}")


def patch_code(
    dex: Dex, label: str, cls: str, name: str, ret: str,
    args: list[str], units: list[int], *, clear_tail: bool = False,
) -> None:
    _method_idx, code_off = find_method(dex, cls, name, ret, args)
    _regs, _ins, _outs, tries, _dbg, insns_size, insns_off, _old_units = dex.code(code_off)
    if len(units) > insns_size:
        raise RuntimeError(f"Patch for {label} needs {len(units)} units but code has {insns_size}")
    if clear_tail:
        if tries:
            raise RuntimeError(f"Refusing to clear {label}: code item has try/catch blocks")
        # The old tail can contain move-result instructions whose original
        # invoke was overwritten. Replace every unused code unit with NOPs so
        # ART cannot inspect orphaned old instructions after our early returns.
        replacement = units + [0x0000] * (insns_size - len(units))
        struct.pack_into("<" + "H" * insns_size, dex.b, insns_off, *replacement)
    else:
        struct.pack_into("<" + "H" * len(units), dex.b, insns_off, *units)
    print(
        f"patched {label}: code_off=0x{code_off:x}, "
        f"{len(units)} active code units, {insns_size} total"
    )


def no_op(dex: Dex, label: str, cls: str, name: str, args: list[str]) -> None:
    # return-void is one code unit, but the original first instruction may be
    # two or three units (e.g. if-nez, iget, invoke-static). Overwrite the
    # complete original instruction so its operands are not reinterpreted as
    # new opcodes by ART's verifier.
    _method_idx, code_off = find_method(dex, cls, name, "V", args)
    original = dex.code(code_off)[-1]
    if not original:
        raise RuntimeError(f"Cannot disable empty method: {label}")
    first = original[0]
    width = olen(first & 0xFF, first >> 8, original, 0, len(original))
    if width < 1 or width > len(original):
        raise RuntimeError(f"Cannot determine first instruction width for {label}: {width}")
    replacement = [0x000E] + [0x0000] * (width - 1)
    patch_code(dex, label, cls, name, "V", args, replacement)


def patch_dex(dex_bytes: bytes) -> bytes:
    work = ROOT / ".classes3.patch-input.dex"
    work.write_bytes(dex_bytes)
    try:
        dex = Dex(str(work))
    finally:
        work.unlink(missing_ok=True)

    # Retain a moderation lock for banned/suspended accounts, but no longer
    # require Telegram linking or periodic account verification.
    banned_method = next(
        i for i, m in enumerate(dex.methods)
        if m == (ACCOUNT_POLICY, "isBannedOrSuspended", "Z", [])
    )
    locked_field = next(
        i for i, f in enumerate(dex.fields)
        if f == (GATE_STATE, GATE_STATE, "RESTRICTED_LOCK")
    )
    verified_field = next(
        i for i, f in enumerate(dex.fields)
        if f == (GATE_STATE, GATE_STATE, "VERIFIED")
    )
    get_gate_state_units = [
        0x106e, banned_method, 0x0001,
        0x000a,
        0x0038, 0x0005,
        0x0062, locked_field,
        0x0011,
        0x0062, verified_field,
        0x0011,
    ]
    patch_code(dex, "AccountPolicy.getGateState", ACCOUNT_POLICY, "getGateState",
               GATE_STATE, [], get_gate_state_units, clear_tail=True)

    # Preserve ban/suspension and restrictedFeatures checks. Remove checks for
    # telegramLinked, verificationRequired, and Telegram-only cloud flags.
    list_contains = next(
        i for i, m in enumerate(dex.methods)
        if m == ("Ljava/util/List;", "contains", "Z", ["Ljava/lang/Object;"])
    )
    restricted_features_field = next(
        i for i, f in enumerate(dex.fields)
        if f == (ACCOUNT_POLICY, "Ljava/util/List;", "restrictedFeatures")
    )
    # AccountPolicy.isFeatureAllowed is an instance method with .locals 2:
    # v2=this and v3=feature String. v0/v1 are the only local registers.
    # Keep moderation bans and the local restrictedFeatures list, but remove
    # Telegram-linked / verificationRequired / cloud-only gating.
    is_feature_allowed_units = [
        0x106e, banned_method, 0x0002,  # invoke-virtual {v2}, isBannedOrSuspended
        0x000a,                         # move-result v0
        0x0038, 0x0004,                # if-eqz v0, +4 -> restricted list
        0x0012,                         # const/4 v0, 0 (banned)
        0x000f,                         # return v0
        0x2054, restricted_features_field,  # iget-object v0, v2, restrictedFeatures
        0x2072, list_contains, 0x0030,      # invoke-interface {v0, v3}, List.contains
        0x000a,                         # move-result v0
        0x00df, 0x0100,                # xor-int/lit8 v0, v0, 1
        0x000f,                         # return v0
    ]
    patch_code(dex, "AccountPolicy.isFeatureAllowed", ACCOUNT_POLICY, "isFeatureAllowed",
               "Z", ["Ljava/lang/String;"], is_feature_allowed_units, clear_tail=True)

    # Missing policy must not block local editor operations. When a policy is
    # present, its bans and restrictedFeatures list still apply.
    instance_field = next(
        i for i, f in enumerate(dex.fields)
        if f == (ACCOUNT_MANAGER, ACCOUNT_MANAGER, "instance")
    )
    current_policy_field = next(
        i for i, f in enumerate(dex.fields)
        if f == (ACCOUNT_MANAGER, ACCOUNT_POLICY, "currentPolicy")
    )
    policy_is_feature_allowed = next(
        i for i, m in enumerate(dex.methods)
        if m == (ACCOUNT_POLICY, "isFeatureAllowed", "Z", ["Ljava/lang/String;"])
    )
    # This is static with .locals 1: v0 is local and v1 is the String p0.
    # All boolean results must stay in v0; v1 must remain the String argument.
    manager_is_feature_units = [
        0x0062, instance_field,       # sget-object v0, instance
        0x0038, 0x000b,              # if-eqz v0, +11 -> allow when no manager
        0x0054, current_policy_field, # iget-object v0, v0, currentPolicy
        0x0038, 0x0007,              # if-eqz v0, +7 -> allow when no policy
        0x206e, policy_is_feature_allowed, 0x0010,  # invoke-virtual {v0, v1}
        0x000a,                       # move-result v0 (boolean)
        0x000f,                       # return v0
        0x1012,                       # const/4 v0, 1 (no policy -> local editor allowed)
        0x000f,                       # return v0
    ]
    patch_code(dex, "AccountPolicyManager.isFeatureAllowed", ACCOUNT_MANAGER,
               "isFeatureAllowed", "Z", ["Ljava/lang/String;"], manager_is_feature_units,
               clear_tail=True)

    # Disable forced login/sync, account-link APIs, and sign-out reset.
    no_op(dex, "AccountPolicyManager.onActivityCreate", ACCOUNT_MANAGER, "onActivityCreate", ["Landroid/app/Activity;"])
    no_op(dex, "AccountPolicyManager.onActivityResume", ACCOUNT_MANAGER, "onActivityResume", ["Landroid/app/Activity;"])
    no_op(dex, "AccountPolicyManager.performSyncInternal", ACCOUNT_MANAGER, "performSyncInternal", ["Z", "Z"])
    no_op(dex, "AccountPolicyManager.renderGateIfNeeded", ACCOUNT_MANAGER, "renderGateIfNeeded", ["Landroid/app/Activity;"])
    no_op(dex, "AccountPolicyManager.renderGateOnMain", ACCOUNT_MANAGER, "renderGateOnMain", [])
    no_op(dex, "AccountPolicyManager.triggerSync", ACCOUNT_MANAGER, "triggerSync", ["Landroid/app/Activity;", "Z", "Z"])
    no_op(dex, "AccountPolicyManager.manualRefreshNow", ACCOUNT_MANAGER, "manualRefreshNow", ["Landroid/app/Activity;"])
    no_op(dex, "AccountPolicyManager.manualRefreshNow(callback)", ACCOUNT_MANAGER, "manualRefreshNow",
          ["Landroid/app/Activity;", AUTH + "AccountPolicyManager$ActionCallback;"])
    no_op(dex, "AccountPolicyManager.linkEmailPassword", ACCOUNT_MANAGER, "linkEmailPassword",
          ["Ljava/lang/String;", "Ljava/lang/String;", AUTH + "AccountPolicyManager$ActionCallback;"])
    no_op(dex, "AccountPolicyManager.requestLinkCode", ACCOUNT_MANAGER, "requestLinkCode",
          ["Z", AUTH + "AccountPolicyManager$CodeCallback;"])
    no_op(dex, "AccountPolicyManager.unlinkTelegram", ACCOUNT_MANAGER, "unlinkTelegram",
          [AUTH + "AccountPolicyManager$ActionCallback;"])
    no_op(dex, "AccountPolicyManager.signOutAndReset", ACCOUNT_MANAGER, "signOutAndReset", ["Landroid/app/Activity;"])

    # Hide the verification overlay and account/linking dialogs. The separate
    # premium-feature restriction dialog remains untouched.
    no_op(dex, "TelegramGateOverlay.showOrUpdate", GATE_OVERLAY, "showOrUpdate", ["Landroid/app/Activity;", ACCOUNT_MANAGER])
    no_op(dex, "TelegramGateOverlay.showOrUpdateInternal", GATE_OVERLAY, "showOrUpdateInternal", ["Landroid/app/Activity;", ACCOUNT_MANAGER])
    no_op(dex, "TelegramGateOverlay.showAccountSheet", GATE_OVERLAY, "showAccountSheet", ["Landroid/content/Context;"])
    no_op(dex, "TelegramGateOverlay.showAccountActionsDialog", GATE_OVERLAY, "showAccountActionsDialog", ["Landroid/app/Activity;", ACCOUNT_MANAGER])
    no_op(dex, "TelegramGateOverlay.showLinkEmailDialog", GATE_OVERLAY, "showLinkEmailDialog", ["Landroid/app/Activity;", ACCOUNT_MANAGER])
    no_op(dex, "TelegramGateOverlay.confirmSignOut", GATE_OVERLAY, "confirmSignOut", ["Landroid/app/Activity;", ACCOUNT_MANAGER])

    result = bytearray(dex.b)
    result[12:32] = hashlib.sha1(result[32:]).digest()
    struct.pack_into("<I", result, 8, zlib.adler32(result[12:]) & 0xFFFFFFFF)
    return bytes(result)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_apk", type=Path)
    parser.add_argument("output_apk", type=Path)
    args = parser.parse_args()
    if not args.input_apk.is_file():
        parser.error(f"Input APK not found: {args.input_apk}")
    args.output_apk.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(args.input_apk, "r") as src:
        if "classes3.dex" not in src.namelist():
            raise SystemExit("Expected classes3.dex was not found in the APK.")
        patched_dex = patch_dex(src.read("classes3.dex"))
        with zipfile.ZipFile(args.output_apk, "w") as dst:
            for info in src.infolist():
                data = patched_dex if info.filename == "classes3.dex" else src.read(info.filename)
                dst.writestr(info, data)

    print(f"Wrote account-verification-patched APK: {args.output_apk}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
