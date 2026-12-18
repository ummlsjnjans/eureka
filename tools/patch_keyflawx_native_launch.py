#!/usr/bin/env python3
"""Patch the arm64 CreditsBridge native preflight so Compose setContent is reached."""
from __future__ import annotations
import argparse, struct, zipfile
from pathlib import Path

ARM64="lib/arm64-v8a/libkeyflaw_guard.so"
ARM32="lib/armeabi-v7a/libkeyflaw_guard.so"
OLD_CERT=bytes.fromhex("71db5199d4aa636a284edaafb0a1d761217d0520dd7b7ef2016385ae5e69a804")
LAUNCH_VA=0xC730
COMPOSE_VA=0xC778
OLD_INSN=0x94000EE0
TARGET_INSN=0x2A1F03E0

def u16(b,o): return struct.unpack_from("<H",b,o)[0]
def u32(b,o): return struct.unpack_from("<I",b,o)[0]
def ul(b,o):
    v=s=0
    for _ in range(5):
        x=b[o];o+=1;v|=(x&127)<<s
        if x<128:return v,o
        s+=7
    raise ValueError("invalid ULEB128")

def manifest_code(data, old, new):
    if u16(data,0)!=3 or u32(data,4)!=len(data): raise ValueError("invalid binary manifest")
    pos=u16(data,2); strings=None; chunks=[]
    while pos<len(data):
        typ,hs,size=struct.unpack_from("<HHI",data,pos)
        if size<hs or pos+size>len(data): raise ValueError("invalid AXML chunk")
        if typ==1:
            count,_styles,flags,so,_styleoff=struct.unpack_from("<IIIII",data,pos+8)
            vals=[]
            for i in range(count):
                q=pos+so+u32(data,pos+hs+i*4)
                if flags&0x100:
                    def l8(q):
                        n=data[q];q+=1
                        if n&128:n=((n&127)<<8)|data[q];q+=1
                        return n,q
                    _,q=l8(q);n,q=l8(q);v=data[q:q+n].decode("utf8","replace")
                else:
                    n=u16(data,q);q+=2
                    if n&0x8000:n=((n&0x7fff)<<16)|u16(data,q);q+=2
                    v=data[q:q+n*2].decode("utf-16le","replace")
                vals.append(v)
            strings=vals
        chunks.append((typ,pos,size));pos+=size
    if strings is None or pos!=len(data):raise ValueError("incomplete manifest")
    out=bytearray(data);hits=0
    for typ,off,_size in chunks:
        if typ!=0x0102 or strings[u32(data,off+20)]!="manifest":continue
        start,asz,count=struct.unpack_from("<HHH",data,off+24)
        for i in range(count):
            a=off+16+start+i*asz
            if strings[u32(data,a+4)]=="versionCode":
                if data[a+15]!=0x10 or u32(data,a+16)!=old:raise ValueError("unexpected versionCode")
                struct.pack_into("<I",out,a+16,new);hits+=1
    if hits!=1:raise ValueError("expected one versionCode")
    return bytes(out)

def va_file(data,va):
    if data[:4]!=b"\x7fELF" or data[4]!=2 or data[5]!=1:raise ValueError("not ELF64 little-endian")
    if struct.unpack_from("<H",data,18)[0]!=183:raise ValueError("not AArch64")
    phoff=struct.unpack_from("<Q",data,32)[0];entsz,n=struct.unpack_from("<HH",data,54)
    for i in range(n):
        p=phoff+i*entsz
        typ,flags,off,vaddr,_pa,filesz,_memsz,_align=struct.unpack_from("<IIQQQQQQ",data,p)
        if typ==1 and flags&1 and vaddr<=va<vaddr+filesz:return off+va-vaddr
    raise ValueError("native virtual address not mapped")

def patch_native(data):
    off=va_file(data,LAUNCH_VA);target=va_file(data,COMPOSE_VA)
    old=struct.unpack_from("<I",data,off)[0]
    if old!=OLD_INSN:raise ValueError(f"unexpected launch instruction {old:#x}")
    if struct.unpack_from("<I",data,target)[0]!=TARGET_INSN:raise ValueError("Compose continuation changed")
    imm=((COMPOSE_VA-LAUNCH_VA)//4)&0x03ffffff
    branch=0x14000000|imm
    out=bytearray(data);struct.pack_into("<I",out,off,branch)
    decoded=LAUNCH_VA+((((branch&0x03ffffff)^0x02000000)-0x02000000)*4)
    if decoded!=COMPOSE_VA:raise ValueError("branch target validation failed")
    return bytes(out),off,branch

def write_aligned(src,dst,repls):
    with zipfile.ZipFile(dst,"w",allowZip64=True) as out:
        out.comment=src.comment
        for old in src.infolist():
            upper=old.filename.upper()
            if upper=="META-INF/MANIFEST.MF" or (upper.startswith("META-INF/") and upper.endswith((".SF",".RSA",".DSA",".EC"))):continue
            info=zipfile.ZipInfo(old.filename,old.date_time)
            for k in ("compress_type","comment","create_system","create_version","extract_version","flag_bits","volume","internal_attr","external_attr"):setattr(info,k,getattr(old,k))
            info.extra=b""
            payload=repls.get(old.filename)
            if payload is None:payload=src.read(old.filename)
            if info.compress_type==zipfile.ZIP_STORED:
                align=16384 if info.filename.startswith("lib/") and info.filename.endswith(".so") else 4
                base=out.fp.tell()+30+len(info.filename.encode("utf-8"))
                pad=(-(base+4))%align
                info.extra=struct.pack("<HH",0xD935,pad)+b"\0"*pad
            out.writestr(info,payload)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("input_apk",type=Path);ap.add_argument("output_apk",type=Path)
    ap.add_argument("--signer-sha256",required=True)
    a=ap.parse_args();cert=bytes.fromhex(a.signer_sha256)
    if len(cert)!=32:raise SystemExit("invalid signer SHA-256")
    with zipfile.ZipFile(a.input_apk) as src:
        if src.testzip():raise SystemExit("input ZIP CRC failure")
        arm64,off,branch=patch_native(src.read(ARM64))
        repl={ARM64:arm64}
        for name,count in ((ARM64,1),(ARM32,2)):
            b=repl.get(name,src.read(name))
            old_count=b.count(OLD_CERT);new_count=b.count(cert)
            if OLD_CERT==cert:
                if old_count!=count:raise SystemExit(f"{name}: signer pin count mismatch")
            elif old_count==count and new_count==0:
                b=b.replace(OLD_CERT,cert)
            elif new_count==count and old_count==0:
                pass
            else:
                raise SystemExit(f"{name}: expected {count} pins for either old or requested signer")
            repl[name]=b
        repl["AndroidManifest.xml"]=manifest_code(src.read("AndroidManifest.xml"),3,4)
        a.output_apk.parent.mkdir(parents=True,exist_ok=True)
        write_aligned(src,a.output_apk,repl)
    print(f"NATIVE LAUNCH PATCH PASSED: VA 0x{LAUNCH_VA:x} -> 0x{COMPOSE_VA:x}; file offset 0x{off:x}; B=0x{branch:08x}")
    print("Native signer pins refreshed; versionCode=4; output is unsigned.")

if __name__=="__main__":main()
