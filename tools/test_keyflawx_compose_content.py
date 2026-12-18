#!/usr/bin/env python3
"""Verify KeyflawX Compose startup restoration and suppression of the timed dialog."""
from __future__ import annotations
import argparse, hashlib, struct, zipfile, zlib
from pathlib import Path

PACKAGE = "com.eureka.keyflawy"
MAIN = ("Lcom/alluka/keyflawx/MainActivity;", "onCreate", "V", ["Landroid/os/Bundle;"])
LAUNCH = ("Lcom/alluka/keyflawx/ui/CreditsBridge;", "launch", "Z", ["Landroid/app/Activity;", "Ljava/lang/Object;", "Ljava/lang/Object;"])
RUN = ("Lcom/alluka/keyflawx/ui/CreditsBridge;", "run", "V", [])
CONTENT = ("LYNwxC7nU;", "setContent", "V", ["LHZG6iE9;"])

def u16(b,o): return struct.unpack_from("<H",b,o)[0]
def u32(b,o): return struct.unpack_from("<I",b,o)[0]
def uleb(b,o):
    value=shift=0
    for _ in range(5):
        x=b[o];o+=1;value|=(x&127)<<shift
        if x<128:return value,o
        shift+=7
    raise ValueError("bad ULEB")

def parse_dex(b):
    sc,so=u32(b,56),u32(b,60);tc,to=u32(b,64),u32(b,68);pc,po=u32(b,72),u32(b,76);mc,mo=u32(b,88),u32(b,92);cc,co=u32(b,96),u32(b,100)
    strings=[]
    for i in range(sc):
        p=u32(b,so+4*i);_,p=uleb(b,p);e=b.index(0,p);strings.append(b[p:e].decode("utf8","replace"))
    types=[strings[u32(b,to+4*i)] for i in range(tc)]
    protos=[]
    for i in range(pc):
        _short,ret,params=struct.unpack_from("<III",b,po+i*12);args=[]
        if params:
            n=u32(b,params);args=[types[u16(b,params+4+j*2)] for j in range(n)]
        protos.append((types[ret],args))
    methods=[]
    for i in range(mc):
        cls,proto,name=struct.unpack_from("<HHI",b,mo+i*8);ret,args=protos[proto];methods.append((types[cls],strings[name],ret,args))
    classes=[struct.unpack_from("<8I",b,co+i*32) for i in range(cc)]
    return strings,types,methods,classes

def method_item(b,p,sig):
    strings,types,methods,classes=p;mi=methods.index(sig);ti=types.index(sig[0])
    for cls in classes:
        if cls[0]!=ti:continue
        pos=cls[6]
        if not pos:break
        sf,pos=uleb(b,pos);inf,pos=uleb(b,pos);direct,pos=uleb(b,pos);virtual,pos=uleb(b,pos)
        for _ in range(sf+inf):_,pos=uleb(b,pos);_,pos=uleb(b,pos)
        for count in (direct,virtual):
            idx=0
            for _ in range(count):
                diff,pos=uleb(b,pos);idx+=diff;access,pos=uleb(b,pos);off,pos=uleb(b,pos)
                if idx==mi:return access,off
    raise ValueError("code item missing: "+repr(sig))

def version(data):
    if u16(data,0)!=3 or u32(data,4)!=len(data):raise ValueError("invalid binary manifest")
    pos=u16(data,2);strings=None;chunks=[]
    while pos<len(data):
        typ,hs,size=struct.unpack_from("<HHI",data,pos)
        if size<hs or pos+size>len(data):raise ValueError("invalid manifest chunk")
        if typ==1:
            count,styles,flags,so,styleso=struct.unpack_from("<IIIII",data,pos+8);values=[]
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
                values.append(v)
            strings=values
        chunks.append((typ,pos,size));pos+=size
    package=vername=None;code=None
    for typ,off,size in chunks:
        if typ!=0x0102 or strings[u32(data,off+20)]!="manifest":continue
        start,asz,count=struct.unpack_from("<HHH",data,off+24)
        for i in range(count):
            a=off+16+start+i*asz;name=strings[u32(data,a+4)];raw=u32(data,a+8);kind=data[a+15];value=u32(data,a+16)
            if name=="package":package=strings[raw]
            elif name=="versionName":vername=strings[value if kind==3 else raw]
            elif name=="versionCode":code=value
    return package,code,vername

def resource_package_names(data):
    if len(data)<12 or u16(data,0)!=2 or u32(data,4)!=len(data):
        raise ValueError("invalid resources.arsc")
    pos=u16(data,2); names=[]
    while pos<len(data):
        typ,hs,size=struct.unpack_from("<HHI",data,pos)
        if size<hs or pos+size>len(data):raise ValueError("invalid resource-table chunk")
        if typ==0x0200:
            if hs<0x120:raise ValueError("short ResTable_package header")
            names.append(data[pos+12:pos+268].decode("utf-16le","replace").split(chr(0),1)[0])
        pos+=size
    if pos!=len(data):raise ValueError("resource-table size mismatch")
    return names

def require(v,msg):
    if not v:raise SystemExit("COMPOSE CONTENT TEST FAILED: "+msg)

def main(path, signer, expected_version_code):
    with zipfile.ZipFile(path) as apk:
        require(apk.testzip() is None,"ZIP CRC failure")
        names=set(apk.namelist())
        require({"classes.dex","classes2.dex","AndroidManifest.xml"}<=names and "classes3.dex" not in names,"multidex layout incorrect")
        primary=apk.read("classes.dex");secondary=apk.read("classes2.dex")
        require(secondary[12:32]==hashlib.sha1(secondary[32:]).digest(),"secondary DEX SHA-1 invalid")
        require(u32(secondary,8)==(zlib.adler32(secondary[12:])&0xffffffff),"secondary DEX Adler invalid")
        p=parse_dex(secondary);require(len(p[3])==7057,"secondary class count changed")
        access,code=method_item(secondary,p,MAIN);require(code!=0,"MainActivity has no code")
        regs,ins,outs,tries,dbg,size=struct.unpack_from("<HHHHII",secondary,code)
        units=list(struct.unpack_from("<"+"H"*size,secondary,code+16))
        require((regs,ins,outs,tries,size)==(18,2,5,10,938),"MainActivity code layout differs")
        launch_idx=p[2].index(LAUNCH)
        expected=[0x3171,launch_idx,0x0921,0x1312]
        for site in (0x34e,0x364):require(units[site:site+4]==expected,"native Compose setup call not restored at "+hex(site))
        launch_access,launch_code=method_item(secondary,p,LAUNCH)
        require(launch_code==0 and (launch_access&0x109)==0x109,"CreditsBridge.launch is not native static")
        _access,run_code=method_item(secondary,p,RUN)
        ru=struct.unpack_from("<HHHHII",secondary,run_code)
        rununits=list(struct.unpack_from("<"+"H"*ru[5],secondary,run_code+16))
        require(rununits[:2]==[0x000e,0],"CreditsBridge.run still schedules/shows the timed dialog")
        pp=parse_dex(primary)
        require(any(pp[1][c[0]]=="LYNwxC7nU;" for c in pp[3]),"ComposeView implementation missing from primary DEX")
        require(CONTENT in pp[2],"ComposeView.setContent JNI target missing")
        require(version(apk.read("AndroidManifest.xml"))==(PACKAGE,expected_version_code,"1.0"),"wrong app package/version")
        require(resource_package_names(apk.read("resources.arsc"))==[PACKAGE],"manifest/resources.arsc package mismatch")
        for lib,count in (("lib/arm64-v8a/libkeyflaw_guard.so",1),("lib/armeabi-v7a/libkeyflaw_guard.so",2)):
            require(apk.read(lib).count(signer)==count,"native signer pin mismatch: "+lib)
        raw=path.read_bytes()
        for info in apk.infolist():
            if info.compress_type!=zipfile.ZIP_STORED:continue
            off=info.header_offset;h=struct.unpack_from("<IHHHHHIIIHH",raw,off)
            dataoff=off+30+h[9]+h[10]
            align=16384 if info.filename.startswith("lib/") and info.filename.endswith(".so") else 4
            require(dataoff%align==0,"APK alignment failed: "+info.filename)
        require(apk.getinfo("resources.arsc").compress_type==zipfile.ZIP_STORED,"resources.arsc compressed")
    print("COMPOSE CONTENT STARTUP TEST PASSED")
    print("- CreditsBridge.launch preserved on both MainActivity ComposeView branches")
    print("- native JNI ComposeView.setContent target verified")
    print("- timed CreditsBridge dialog runnable disabled")
    print("- 7,057 secondary classes, DEX checksums, package/version and native identity pass")
    print("- ZIP integrity, resources.arsc and 4/16-KiB alignment pass")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("apk",type=Path)
    parser.add_argument("--signer-sha256",required=True)
    parser.add_argument("--expected-version-code",type=int,default=6)
    args=parser.parse_args()
    main(args.apk,bytes.fromhex(args.signer_sha256),args.expected_version_code)
