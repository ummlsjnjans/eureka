#!/usr/bin/env python3
"""Verify the Android-12 clean-install KeyflawX APK artifact."""
from __future__ import annotations
import argparse, hashlib, re, struct, subprocess, zipfile, zlib
from pathlib import Path

PACKAGE="com.eureka.keyflawy"
SIGNER=bytes.fromhex("d1c378b11dec6241dfb8f7c4fa95cf388861ff4d466bd7c3e4502fb351f7448a")
ARM64="lib/arm64-v8a/libkeyflaw_guard.so"
ARM32="lib/armeabi-v7a/libkeyflaw_guard.so"
OLD_PACKAGE="com.eureka.keyflawz"
def u16(b,o): return struct.unpack_from("<H",b,o)[0]
def u32(b,o): return struct.unpack_from("<I",b,o)[0]
def uleb(b,o):
    v=s=0
    for _ in range(5):
        x=b[o];o+=1;v|=(x&127)<<s
        if x<128:return v,o
        s+=7
    raise ValueError("bad ULEB128")
def len8(b,o):
    n=b[o];o+=1
    if n&128:n=((n&127)<<8)|b[o];o+=1
    return n,o
def len16(b,o):
    n=u16(b,o);o+=2
    if n&0x8000:n=((n&0x7fff)<<16)|u16(b,o);o+=2
    return n,o
def manifest_info(b):
    assert u16(b,0)==3 and u32(b,4)==len(b)
    pos=u16(b,2);strings=None;chunks=[]
    while pos<len(b):
        typ,hs,sz=struct.unpack_from("<HHI",b,pos);chunks.append((typ,pos,sz))
        if typ==1:
            count,_styles,flags,so,_sto=struct.unpack_from("<IIIII",b,pos+8);strings=[]
            for i in range(count):
                q=pos+so+u32(b,pos+hs+i*4)
                if flags&0x100:
                    _,q=len8(b,q);n,q=len8(b,q);v=b[q:q+n].decode("utf-8","replace")
                else:
                    n,q=len16(b,q);v=b[q:q+n*2].decode("utf-16le","replace")
                strings.append(v)
        pos+=sz
    package=version=None;code=minimum=target=None
    for typ,off,_ in chunks:
        if typ!=0x0102:continue
        tag=strings[u32(b,off+20)];ast,asz,ac=struct.unpack_from("<HHH",b,off+24);first=off+16+ast
        for i in range(ac):
            a=first+i*asz;name=strings[u32(b,a+4)];raw=u32(b,a+8);dt=b[a+15];value=u32(b,a+16)
            sval=strings[value] if dt==3 and value<len(strings) else None
            if tag=="manifest" and name=="package":package=sval
            elif tag=="manifest" and name=="versionName":version=sval
            elif tag=="manifest" and name=="versionCode":code=value
            elif tag=="uses-sdk" and name=="minSdkVersion":minimum=value
            elif tag=="uses-sdk" and name=="targetSdkVersion":target=value
    return package,version,code,minimum,target
def va_file(b,va):
    phoff=struct.unpack_from("<Q",b,32)[0];entsz,n=struct.unpack_from("<HH",b,54)
    for i in range(n):
        p=phoff+i*entsz;typ,flags,off,vaddr,_pa,sz,_mem,_al=struct.unpack_from("<IIQQQQQQ",b,p)
        if typ==1 and flags&1 and vaddr<=va<vaddr+sz:return off+va-vaddr
    raise ValueError("ELF VA not mapped")
def enc(package,key):
    raw=package.encode("ascii")
    return bytes(x^((key+13*i)&255) for i,x in enumerate(raw))
def main(apk):
    raw=apk.read_bytes()
    with zipfile.ZipFile(apk) as z:
        assert z.testzip() is None,"ZIP CRC error"
        names=z.namelist();assert len(names)==len(set(names)),"duplicate ZIP entries"
        assert manifest_info(z.read("AndroidManifest.xml"))==(PACKAGE,"1.0",6,26,31)
        res=z.read("resources.arsc");pos=u16(res,2);resource_packages=[]
        while pos<len(res):
            typ,hs,size=struct.unpack_from("<HHI",res,pos)
            assert size>=hs and pos+size<=len(res),"resource table chunk"
            if typ==0x0200:resource_packages.append(res[pos+12:pos+12+256].decode("utf-16le","replace").split(chr(0),1)[0])
            pos+=size
        assert resource_packages==[PACKAGE],"manifest/resources.arsc package mismatch"
        assert z.getinfo("resources.arsc").compress_type==zipfile.ZIP_STORED
        libs=[i for i in z.infolist() if i.filename.startswith("lib/") and i.filename.endswith(".so")]
        assert len(libs)==16 and all(i.compress_type==zipfile.ZIP_STORED for i in libs)
        for info in z.infolist():
            if info.compress_type!=zipfile.ZIP_STORED:continue
            h=struct.unpack_from("<IHHHHHIIIHH",raw,info.header_offset)
            off=info.header_offset+30+h[9]+h[10]
            align=16384 if info.filename.startswith("lib/") and info.filename.endswith(".so") else 4
            assert off%align==0,(info.filename,off,align)
        for n in [x for x in names if x.endswith(".dex")]:
            d=z.read(n)
            assert d[12:32]==hashlib.sha1(d[32:]).digest(),n+" SHA-1"
            assert u32(d,8)==(zlib.adler32(d[12:])&0xffffffff),n+" Adler-32"
        for n,count in ((ARM64,1),(ARM32,2)):
            b=z.read(n);assert b.count(SIGNER)==count,n+" signer pins"
            assert all(b.count(enc(PACKAGE,k))==1 and not b.count(enc(OLD_PACKAGE,k)) for k in (85,93,102)),n+" app-ID pins"
        arm=z.read(ARM64);off=va_file(arm,0xC730);ins=u32(arm,off)
        assert ins==0x14000012,"native launch branch"
        delta=(((ins&0x03ffffff)^0x02000000)-0x02000000)*4
        assert 0xC730+delta==0xC778,"native Compose continuation"
        assert "META-INF/MANIFEST.MF" in names
        assert any(n.upper().endswith(".SF") for n in names)
        assert any(n.upper().endswith(".RSA") for n in names)
        eocd=raw.rfind(b"PK\x05\x06");cd=u32(raw,eocd+16)
        assert raw[cd-16:cd]!=b"APK Sig Block 42","expected v1-only signing"
    check=subprocess.run(["jarsigner","-verify",str(apk)],capture_output=True,text=True)
    assert check.returncode==0,check.stdout+check.stderr
    cert=subprocess.run(["keytool","-printcert","-jarfile",str(apk)],capture_output=True,text=True,check=True).stdout
    normalized=re.sub(r"[^0-9A-Fa-f]","",cert.split("SHA256:",1)[1].splitlines()[0]).lower()
    assert normalized==SIGNER.hex(),"v1 signer certificate mismatch"
    print("ANDROID 12 CLEAN APK TEST PASSED")
    print("- unique application ID; versionCode 6; minSdk 26; targetSdk 31")
    print("- JAR/v1 signature and certificate verified; no custom v2 block")
    print("- ZIP, DEX, 16-KiB native and 4-byte resource alignment passed")
    print("- native package/signer pins and Compose continuation verified")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("apk",type=Path);main(p.parse_args().apk)
