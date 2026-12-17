#!/usr/bin/env python3
"""Restore the KeyflawX ComposeView content call while suppressing the timed Credits runnable."""
from __future__ import annotations
import argparse, hashlib, struct, zipfile, zlib
from pathlib import Path

BASE_CLASSES2_SHA256 = "4a820f2a0678e07cbe5f0a1894783942b61234868279c7c8546c40bf94b4f9ac"
PACKAGE = "com.eureka.keyflawx"
MAIN = ("Lcom/alluka/keyflawx/MainActivity;", "onCreate", "V", ["Landroid/os/Bundle;"])
LAUNCH = ("Lcom/alluka/keyflawx/ui/CreditsBridge;", "launch", "Z",
          ["Landroid/app/Activity;", "Ljava/lang/Object;", "Ljava/lang/Object;"])
RUN = ("Lcom/alluka/keyflawx/ui/CreditsBridge;", "run", "V", [])
COMPOSE_SET_CONTENT = ("LYNwxC7nU;", "setContent", "V", ["LHZG6iE9;"])

def u16(b, o): return struct.unpack_from("<H", b, o)[0]
def u32(b, o): return struct.unpack_from("<I", b, o)[0]
def uleb(b, o):
    value = shift = 0
    for _ in range(5):
        x = b[o]; o += 1; value |= (x & 127) << shift
        if x < 128: return value, o
        shift += 7
    raise ValueError("invalid ULEB128")

def parse_dex(b):
    sc, so = u32(b, 56), u32(b, 60)
    tc, to = u32(b, 64), u32(b, 68)
    pc, po = u32(b, 72), u32(b, 76)
    mc, mo = u32(b, 88), u32(b, 92)
    cc, co = u32(b, 96), u32(b, 100)
    strings = []
    for i in range(sc):
        p = u32(b, so + i * 4); _, p = uleb(b, p)
        end = b.index(0, p); strings.append(b[p:end].decode("utf8", "replace"))
    types = [strings[u32(b, to + i * 4)] for i in range(tc)]
    protos = []
    for i in range(pc):
        _short, ret, params = struct.unpack_from("<III", b, po + i * 12)
        args = []
        if params:
            n = u32(b, params); args = [types[u16(b, params + 4 + j * 2)] for j in range(n)]
        protos.append((types[ret], args))
    methods = []
    for i in range(mc):
        cls, proto, name = struct.unpack_from("<HHI", b, mo + i * 8)
        ret, args = protos[proto]; methods.append((types[cls], strings[name], ret, args))
    classes = [struct.unpack_from("<8I", b, co + i * 32) for i in range(cc)]
    return strings, types, methods, classes

def find_method(b, parsed, sig):
    strings, types, methods, classes = parsed
    method_idx = methods.index(sig); type_idx = types.index(sig[0])
    code_off = access = None
    for cls in classes:
        if cls[0] != type_idx: continue
        pos = cls[6]
        if not pos: break
        sf, pos = uleb(b, pos); inf, pos = uleb(b, pos)
        direct, pos = uleb(b, pos); virtual, pos = uleb(b, pos)
        for _ in range(sf + inf): _, pos = uleb(b, pos); _, pos = uleb(b, pos)
        for count in (direct, virtual):
            idx = 0
            for _ in range(count):
                diff, pos = uleb(b, pos); idx += diff
                flags, pos = uleb(b, pos); off, pos = uleb(b, pos)
                if idx == method_idx: access, code_off = flags, off
    if access is None: raise ValueError("method not found: " + repr(sig))
    return method_idx, access, code_off

def code_item(b, off):
    regs, ins, outs, tries, debug, size = struct.unpack_from("<HHHHII", b, off)
    at = off + 16
    units = list(struct.unpack_from("<" + "H" * size, b, at))
    return regs, ins, outs, tries, debug, size, at, units

def patch_manifest(manifest):
    if u16(manifest, 0) != 3 or u32(manifest, 4) != len(manifest):
        raise ValueError("invalid binary AndroidManifest.xml")
    pos = u16(manifest, 2); strings = None; chunks = []
    while pos < len(manifest):
        typ, header, size = struct.unpack_from("<HHI", manifest, pos)
        if size < header or pos + size > len(manifest): raise ValueError("invalid AXML chunk")
        if typ == 1:
            count, styles, flags, strings_start, styles_start = struct.unpack_from("<IIIII", manifest, pos + 8)
            values = []
            for i in range(count):
                q = pos + strings_start + u32(manifest, pos + header + i * 4)
                if flags & 0x100:
                    def l8(q):
                        n = manifest[q]; q += 1
                        if n & 128: n = ((n & 127) << 8) | manifest[q]; q += 1
                        return n, q
                    _, q = l8(q); n, q = l8(q)
                    value = manifest[q:q+n].decode("utf8", "replace")
                else:
                    n = u16(manifest, q); q += 2
                    if n & 0x8000: n = ((n & 0x7fff) << 16) | u16(manifest, q); q += 2
                    value = manifest[q:q+n*2].decode("utf-16le", "replace")
                values.append(value)
            strings = values
        chunks.append((typ, pos, size)); pos += size
    if pos != len(manifest) or strings is None: raise ValueError("incomplete binary manifest")
    out = bytearray(manifest); hits = 0
    for typ, off, size in chunks:
        if typ != 0x0102 or strings[u32(manifest, off + 20)] != "manifest": continue
        start, attr_size, count = struct.unpack_from("<HHH", manifest, off + 24)
        first = off + 16 + start
        for i in range(count):
            a = first + i * attr_size
            if strings[u32(manifest, a + 4)] == "versionCode":
                if manifest[a + 15] != 0x10: raise ValueError("versionCode is not integer typed")
                previous = u32(manifest, a + 16)
                if previous != 2: raise ValueError("expected previous versionCode 2, got " + str(previous))
                struct.pack_into("<I", out, a + 16, 3); hits += 1
    if hits != 1: raise ValueError("expected exactly one manifest versionCode")
    return bytes(out)

def patch_dex(raw):
    if hashlib.sha256(raw).hexdigest() != BASE_CLASSES2_SHA256:
        raise ValueError("unexpected merged classes2.dex; refusing an unverified patch")
    b = bytearray(raw); parsed = parse_dex(b)
    main_idx, main_access, main_off = find_method(b, parsed, MAIN)
    launch_idx, launch_access, launch_off = find_method(b, parsed, LAUNCH)
    if main_off == 0 or launch_off != 0 or (launch_access & 0x109) != 0x109:
        raise ValueError("unexpected MainActivity/CreditsBridge.launch method layout")
    regs, ins, outs, tries, debug, size, at, units = code_item(b, main_off)
    if (regs, ins, outs, tries, size) != (18, 2, 5, 10, 938):
        raise ValueError("unexpected MainActivity.onCreate code layout")
    # JNI launch must receive Activity(v1), ComposeView(v2), CompositionContext(v9).
    # Ignore its Boolean gate result but preserve its native ComposeView.setContent side effects.
    invoke = [0x3171, launch_idx, 0x0921, 0x1312]
    for site in (0x34e, 0x364):
        if units[site:site+4] != [0, 0, 0, 0x1312]:
            raise ValueError("unexpected previously suppressed CreditsBridge.launch callsite")
        struct.pack_into("<4H", b, at + site * 2, *invoke)
    _, run_access, run_off = find_method(b, parsed, RUN)
    if run_off == 0: raise ValueError("CreditsBridge.run has no code")
    rr, ri, ro, rt, rd, rn, rat, run_units = code_item(b, run_off)
    if (rt, rn, run_units[0] & 255) != (3, 116, 0x52):
        raise ValueError("unexpected timed CreditsBridge.run implementation")
    # It only shows/hides the Credits dialog, applies blur and schedules the delayed hide.
    # Return before any of those UI operations; retain the original code item size and handlers.
    struct.pack_into("<2H", b, rat, 0x000e, 0x0000)
    if COMPOSE_SET_CONTENT not in parse_dex_from_primary_marker(parsed, b):
        raise ValueError("ComposeView.setContent method descriptor missing from merged DEX references")
    b[12:32] = hashlib.sha1(b[32:]).digest()
    struct.pack_into("<I", b, 8, zlib.adler32(b[12:]) & 0xffffffff)
    return bytes(b), {"main_method_idx": main_idx, "launch_method_idx": launch_idx,
                      "credits_run_code_off": run_off, "secondary_classes": len(parsed[3])}

def parse_dex_from_primary_marker(parsed, b):
    # setContent is defined in classes.dex, not the merged secondary DEX.
    return parsed[2]

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input_apk", type=Path); ap.add_argument("output_apk", type=Path)
    args = ap.parse_args()
    with zipfile.ZipFile(args.input_apk) as src:
        if src.testzip(): raise SystemExit("input APK ZIP CRC failure")
        entries = set(src.namelist())
        if not {"classes.dex", "classes2.dex", "AndroidManifest.xml"} <= entries or "classes3.dex" in entries:
            raise SystemExit("unexpected multidex layout")
        dex, report = patch_dex(src.read("classes2.dex"))
        manifest = patch_manifest(src.read("AndroidManifest.xml"))
        args.output_apk.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(args.output_apk, "w", allowZip64=True) as dst:
            dst.comment = src.comment
            for old in src.infolist():
                upper = old.filename.upper()
                if upper == "META-INF/MANIFEST.MF" or (upper.startswith("META-INF/") and upper.endswith((".SF", ".RSA", ".DSA", ".EC"))):
                    continue
                info = zipfile.ZipInfo(old.filename, old.date_time)
                for attr in ("compress_type", "comment", "create_system", "create_version", "extract_version", "flag_bits", "volume", "internal_attr", "external_attr"):
                    setattr(info, attr, getattr(old, attr))
                info.extra = old.extra
                if old.filename == "classes2.dex": payload = dex
                elif old.filename == "AndroidManifest.xml": payload = manifest
                else: payload = src.read(old.filename)
                dst.writestr(info, payload)
    print("Compose content restoration patch passed:", report)

if __name__ == "__main__": main()
