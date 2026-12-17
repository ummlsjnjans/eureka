#!/usr/bin/env python3
"""Static smoke test for the patched KeyflawX classes3.dex.

All table references are resolved by their actual DEX symbols. Never duplicate
hard-coded method/field indexes from another build or from a patcher revision.
"""
from __future__ import annotations
import hashlib
import struct
import sys
import zipfile
import zlib
from pathlib import Path
from dexlite import Dex
from pathlib import Path as _Path
import sys as _sys
ROOT = _Path(__file__).resolve().parents[1]
_sys.path.insert(0, str(ROOT))
from dexdeep_fixed import olen


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"PATCH TEST FAILED: {message}")


def find_method_index(dex: Dex, signature: tuple) -> int:
    try:
        return dex.methods.index(signature)
    except ValueError:
        raise SystemExit(f"PATCH TEST FAILED: missing method symbol {signature}")


def find_field_index(dex: Dex, signature: tuple) -> int:
    try:
        return dex.fields.index(signature)
    except ValueError:
        raise SystemExit(f"PATCH TEST FAILED: missing field symbol {signature}")


def method_code(dex: Dex, cls: str, name: str, ret: str, args: list[str]):
    for class_def in dex.classes:
        if class_def["name"] != cls:
            continue
        for method_idx, _access, code_off, _kind in dex.class_methods(class_def):
            method = dex.methods[method_idx]
            if method[1] == name and method[2] == ret and method[3] == args:
                require(code_off != 0, f"{cls}->{name} has no code")
                return dex.code(code_off)
    raise SystemExit(f"PATCH TEST FAILED: missing method {cls}->{name}")


def method_units(dex: Dex, cls: str, name: str, ret: str, args: list[str]) -> list[int]:
    return method_code(dex, cls, name, ret, args)[-1]


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: test_account_verification_patch.py patched.apk")
    apk = Path(sys.argv[1])
    require(apk.is_file(), "APK file missing")
    with zipfile.ZipFile(apk) as zf:
        require(zf.testzip() is None, "APK ZIP integrity check failed")
        raw = zf.read("classes3.dex")
    require(raw[:4] == b"dex\n", "classes3.dex magic invalid")
    require(raw[12:32] == hashlib.sha1(raw[32:]).digest(), "DEX SHA-1 signature invalid")
    require(struct.unpack_from("<I", raw, 8)[0] == (zlib.adler32(raw[12:]) & 0xFFFFFFFF), "DEX Adler-32 checksum invalid")

    tmp = apk.parent / (apk.stem + ".classes3.dex")
    tmp.write_bytes(raw)
    try:
        d = Dex(str(tmp))
    finally:
        tmp.unlink(missing_ok=True)

    policy = "Lcom/alluka/keyflawx/auth/AccountPolicy;"
    manager = "Lcom/alluka/keyflawx/auth/AccountPolicyManager;"
    overlay = "Lcom/alluka/keyflawx/auth/TelegramGateOverlay;"
    gate_state = "Lcom/alluka/keyflawx/auth/AccountPolicy$GateState;"

    banned = find_method_index(d, (policy, "isBannedOrSuspended", "Z", []))
    list_contains = find_method_index(d, ("Ljava/util/List;", "contains", "Z", ["Ljava/lang/Object;"]))
    restricted = find_field_index(d, (policy, "Ljava/util/List;", "restrictedFeatures"))
    locked = find_field_index(d, (gate_state, gate_state, "RESTRICTED_LOCK"))
    verified = find_field_index(d, (gate_state, gate_state, "VERIFIED"))

    gate = method_units(d, policy, "getGateState", gate_state, [])
    require(gate[:12] == [
        0x106e, banned, 0x0001,
        0x000a,
        0x0038, 0x0005,
        0x0062, locked,
        0x0011,
        0x0062, verified,
        0x0011,
    ], "gate-state ban check / verified fallback malformed")
    require(not any(gate[12:]),
            "AccountPolicy.getGateState still contains stale unreachable instructions")

    feature_code = method_code(d, policy, "isFeatureAllowed", "Z", ["Ljava/lang/String;"])
    feature_regs, feature_ins = feature_code[0], feature_code[1]
    feature = feature_code[-1]
    require((feature_regs, feature_ins) == (4, 2),
            f"AccountPolicy.isFeatureAllowed register layout changed: registers={feature_regs}, ins={feature_ins}")
    require(feature[:17] == [
        0x106e, banned, 0x0002,       # invoke ban check on v2 (p0=this)
        0x000a,                       # move-result v0
        0x0038, 0x0004,
        0x0012, 0x000f,               # banned -> return false from v0
        0x2054, restricted,            # v0 = this.restrictedFeatures (this=v2)
        0x2072, list_contains, 0x0030, # contains(v3=String argument)
        0x000a,                       # move-result v0
        0x00df, 0x0100,               # invert contains result
        0x000f,                       # return boolean v0
    ], "policy ban/restrictedFeatures method uses invalid registers or malformed logic")
    require(not any(feature[17:]),
            "AccountPolicy.isFeatureAllowed still contains stale unreachable instructions")

    instance_field = find_field_index(d, (manager, manager, "instance"))
    current_policy = find_field_index(d, (manager, policy, "currentPolicy"))
    policy_check = find_method_index(d, (policy, "isFeatureAllowed", "Z", ["Ljava/lang/String;"]))
    manager_code = method_code(d, manager, "isFeatureAllowed", "Z", ["Ljava/lang/String;"])
    manager_regs, manager_ins = manager_code[0], manager_code[1]
    manager_gate = manager_code[-1]
    require((manager_regs, manager_ins) == (2, 1),
            f"AccountPolicyManager.isFeatureAllowed register layout changed: registers={manager_regs}, ins={manager_ins}")
    require(manager_gate[:15] == [
        0x0062, instance_field,
        0x0038, 0x000b,
        0x0054, current_policy,
        0x0038, 0x0007,
        0x206e, policy_check, 0x0010,
        0x000a,                      # move-result v0, not String parameter v1
        0x000f,                      # return v0
        0x1012,                      # no manager/policy -> true in v0
        0x000f,                      # return v0
    ], "manager feature fallback uses invalid registers or malformed control flow")
    require(not any(manager_gate[15:]),
            "AccountPolicyManager.isFeatureAllowed retains orphaned old move-result/return instructions")

    void_methods = [
        (manager, "onActivityCreate", ["Landroid/app/Activity;"]),
        (manager, "onActivityResume", ["Landroid/app/Activity;"]),
        (manager, "performSyncInternal", ["Z", "Z"]),
        (manager, "renderGateIfNeeded", ["Landroid/app/Activity;"]),
        (manager, "renderGateOnMain", []),
        (manager, "triggerSync", ["Landroid/app/Activity;", "Z", "Z"]),
        (manager, "manualRefreshNow", ["Landroid/app/Activity;"]),
        (manager, "manualRefreshNow", ["Landroid/app/Activity;", "Lcom/alluka/keyflawx/auth/AccountPolicyManager$ActionCallback;"]),
        (manager, "linkEmailPassword", ["Ljava/lang/String;", "Ljava/lang/String;", "Lcom/alluka/keyflawx/auth/AccountPolicyManager$ActionCallback;"]),
        (manager, "requestLinkCode", ["Z", "Lcom/alluka/keyflawx/auth/AccountPolicyManager$CodeCallback;"]),
        (manager, "unlinkTelegram", ["Lcom/alluka/keyflawx/auth/AccountPolicyManager$ActionCallback;"]),
        (manager, "signOutAndReset", ["Landroid/app/Activity;"]),
        (overlay, "showOrUpdate", ["Landroid/app/Activity;", manager]),
        (overlay, "showOrUpdateInternal", ["Landroid/app/Activity;", manager]),
        (overlay, "showAccountSheet", ["Landroid/content/Context;"]),
        (overlay, "showAccountActionsDialog", ["Landroid/app/Activity;", manager]),
        (overlay, "showLinkEmailDialog", ["Landroid/app/Activity;", manager]),
        (overlay, "confirmSignOut", ["Landroid/app/Activity;", manager]),
    ]
    # The 1.7.1 baseline's first instruction widths, read from its original
    # smali, are locked here. Every disabled method must replace the complete
    # first instruction, not merely its first code unit.
    expected_noop_widths = {
        (manager, "onActivityCreate", ("Landroid/app/Activity;",)): 2,
        (manager, "onActivityResume", ("Landroid/app/Activity;",)): 2,
        (manager, "performSyncInternal", ("Z", "Z")): 2,
        (manager, "renderGateIfNeeded", ("Landroid/app/Activity;",)): 2,
        (manager, "renderGateOnMain", ()): 2,
        (manager, "triggerSync", ("Landroid/app/Activity;", "Z", "Z")): 2,
        (manager, "manualRefreshNow", ("Landroid/app/Activity;",)): 1,
        (manager, "manualRefreshNow", ("Landroid/app/Activity;", "Lcom/alluka/keyflawx/auth/AccountPolicyManager$ActionCallback;")): 2,
        (manager, "linkEmailPassword", ("Ljava/lang/String;", "Ljava/lang/String;", "Lcom/alluka/keyflawx/auth/AccountPolicyManager$ActionCallback;")): 2,
        (manager, "requestLinkCode", ("Z", "Lcom/alluka/keyflawx/auth/AccountPolicyManager$CodeCallback;")): 2,
        (manager, "unlinkTelegram", ("Lcom/alluka/keyflawx/auth/AccountPolicyManager$ActionCallback;",)): 2,
        (manager, "signOutAndReset", ("Landroid/app/Activity;",)): 2,
        (overlay, "showOrUpdate", ("Landroid/app/Activity;", manager)): 3,
        (overlay, "showOrUpdateInternal", ("Landroid/app/Activity;", manager)): 2,
        (overlay, "showAccountSheet", ("Landroid/content/Context;",)): 2,
        (overlay, "showAccountActionsDialog", ("Landroid/app/Activity;", manager)): 3,
        (overlay, "showLinkEmailDialog", ("Landroid/app/Activity;", manager)): 3,
        (overlay, "confirmSignOut", ("Landroid/app/Activity;", manager)): 2,
    }
    for (cls, name, args), width in expected_noop_widths.items():
        units = method_units(d, cls, name, "V", list(args))
        expected = [0x000e] + [0x0000] * (width - 1)
        require(units[:width] == expected,
                f"{cls}->{name} does not replace complete {width}-unit first instruction: {units[:width]}")

    # Ensure the custom replacement blocks consist entirely of whole DEX
    # instructions and never terminate halfway through an operand.
    for label, units in [
        ("getGateState", gate),
        ("AccountPolicy.isFeatureAllowed", feature),
        ("AccountPolicyManager.isFeatureAllowed", manager_gate),
    ]:
        offset = 0
        while offset < len(units):
            first = units[offset]
            width = olen(first & 0xff, first >> 8, units, offset, len(units))
            require(width > 0 and offset + width <= len(units),
                    f"{label} replacement ends inside an instruction at {offset}")
            offset += width
        require(offset == len(units), f"{label} replacement instruction boundary mismatch")

    print("PATCH TEST PASSED")
    print("- DEX ZIP/checksum/signature integrity verified")
    print("- All no-op replacements preserve original instruction boundaries")
    print("- Custom policy replacements contain only complete DEX instructions")
    print("- Telegram verification gate disabled")
    print("- Lifecycle account sync and account-linking UI disabled")
    print("- Banned/suspended and restrictedFeatures checks remain in place")

    print("PATCH TEST PASSED")
    print("- DEX ZIP/checksum/signature integrity verified")
    print("- Telegram verification gate disabled")
    print("- Lifecycle account sync and account-linking UI disabled")
    print("- Banned/suspended and restrictedFeatures checks remain in place")


if __name__ == "__main__":
    main()
