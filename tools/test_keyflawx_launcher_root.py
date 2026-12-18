#!/usr/bin/env python3
"""Check KeyflawX's manifest launcher resolves to its original Compose-root activity."""
from __future__ import annotations
import argparse, hashlib, struct, zipfile, zlib, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dexlite import Dex
from patch_manifest_identity import parse_axml

PACKAGE = "com.eureka.keyflawy"
ACTIVITY = "com.angkin.keyflow.MainActivity"
ANDROID_NS = "http://schemas.android.com/apk/res/android"

def u16(b,p): return struct.unpack_from("<H",b,p)[0]
def u32(b,p): return struct.unpack_from("<I",b,p)[0]
def fail(msg): raise SystemExit("LAUNCHER ROOT TEST FAILED: " + msg)

def manifest_info(data):
    chunks, strings, _ = parse_axml(data)
    values = {"package":None,"versionName":None,"versionCode":None,"min":None,"target":None,"launcher":[]}
    current_activity = None
    main_action = False
    for typ,off,_ in chunks:
        if typ != 0x0102: continue
        tag = strings[u32(data,off+20)]
        start,asz,count = struct.unpack_from("<HHH",data,off+24)
        attrs = {}
        for i in range(count):
            a=off+16+start+i*asz
            ns,ni,raw=struct.unpack_from("<III",data,a)
            dtype=data[a+15];value=u32(data,a+16)
            name=strings[ni];namespace=strings[ns] if ns!=0xFFFFFFFF else ""
            index=value if dtype==3 and value!=0xFFFFFFFF else raw
            val=strings[index] if index!=0xFFFFFFFF else value
            attrs[(namespace,name)] = val
        if tag=="manifest":
            values["package"]=attrs.get(("", "package"))
            values["versionName"]=attrs.get((ANDROID_NS,"versionName"),attrs.get(("", "versionName")))
            values["versionCode"]=attrs.get((ANDROID_NS,"versionCode"))
        elif tag=="uses-sdk":
            values["min"]=attrs.get((ANDROID_NS,"minSdkVersion"))
            values["target"]=attrs.get((ANDROID_NS,"targetSdkVersion"))
        elif tag=="activity":
            current_activity=attrs.get((ANDROID_NS,"name"))
        elif tag=="action" and attrs.get((ANDROID_NS,"name"))=="android.intent.action.MAIN":
            main_action=True
        elif tag=="category" and attrs.get((ANDROID_NS,"name"))=="android.intent.category.LAUNCHER":
            if current_activity: values["launcher"].append(current_activity)
    if not main_action: fail("MAIN action missing")
    return values

def check_compose_root(dex_path):
    dex=Dex(dex_path)
    main="Lcom/angkin/keyflow/MainActivity;"
    cls=next((c for c in dex.classes if c["name"]==main),None)
    if cls is None: fail("editor MainActivity class is missing")
    sig=(main,"onCreate","V",["Landroid/os/Bundle;"])
    methods=[x for x in dex.class_methods(cls) if dex.methods[x[0]]==sig]
    if len(methods)!=1 or methods[0][2]==0: fail("editor onCreate code is missing")
    code=dex.code(methods[0][2])[-1]

    field=None
    for i in range(dex.fieldn):
        c,t,n=struct.unpack_from("<HHI",dex.b,dex.fieldo+i*8)
        if (dex.types[c],dex.types[t],dex.strs[n])==("Luz;","LI5TUgJER;","whjgU"):
            field=i;break
    if field is None: fail("static Compose root field not found")
    if not any((code[i]&0xff)==0x62 and code[i+1]==field for i in range(len(code)-1)):
        fail("onCreate does not load the actual Compose root object")

    content_sig=("LYNwxC7nU;","setContent","V",["LHZG6iE9;"])
    if content_sig not in dex.methods: fail("ComposeView.setContent method is missing")
    content_idx=dex.methods.index(content_sig)
    content_calls=[i for i in range(len(code)-2) if (code[i]&0xff) in (0x6e,0x74) and code[i+1]==content_idx]
    if len(content_calls)<2: fail("both ComposeView branches must install root content")
    set_view=[i for i in range(len(code)-2) if (code[i]&0xff) in (0x6e,0x74)
              and code[i+1]<dex.methodn and dex.methods[code[i+1]][1]=="setContentView"]
    if not set_view or max(content_calls)>=min(set_view):
        fail("Compose root must be installed before Activity.setContentView")

    impl=next((c for c in dex.classes if c["name"]=="LI5TUgJER;"),None)
    if impl is None: fail("Compose root lambda implementation is missing")
    class_index=dex.classes.index(impl)
    header=struct.unpack_from("<8I",dex.b,dex.classo+class_index*32)
    if not header[3]: fail("Compose root lambda has no interface list")
    n=u32(dex.b,header[3])
    interfaces=[dex.types[u16(dex.b,header[3]+4+j*2)] for j in range(n)]
    if "LHZG6iE9;" not in interfaces: fail("root object does not implement Compose content interface")
    holder=next((c for c in dex.classes if c["name"]=="Luz;"),None)
    if holder is None: fail("static Compose root holder class is missing")
    clinit=("Luz;","<clinit>","V",[])
    initializer=next((off for idx,access,off,kind in dex.class_methods(holder) if dex.methods[idx]==clinit),0)
    if not initializer: fail("static Compose root initializer is missing")
    init_code=dex.code(initializer)[-1]
    impl_type=dex.types.index("LI5TUgJER;")
    if not any((init_code[i]&0xff)==0x22 and init_code[i+1]==impl_type for i in range(len(init_code)-1)):
        fail("Compose root object is not instantiated in the static initializer")
    if not any((init_code[i]&0xff)==0x69 and init_code[i+1]==field for i in range(len(init_code)-1)):
        fail("Compose root object is not stored in the static field")
    return {"field_id":field,"root_loads":sum((code[i]&0xff)==0x62 and code[i+1]==field for i in range(len(code)-1)),
            "setContent_calls":len(content_calls),"setContentView_calls":len(set_view)}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("apk",type=Path)
    p.add_argument("--expected-version-code",type=int,default=7)
    a=p.parse_args()
    with zipfile.ZipFile(a.apk) as z:
        if z.testzip() is not None: fail("ZIP CRC failure")
        m=manifest_info(z.read("AndroidManifest.xml"))
        if (m["package"],m["versionName"],m["versionCode"],m["min"],m["target"],m["launcher"]) != (
            PACKAGE,"1.0",a.expected_version_code,26,31,[ACTIVITY]):
            fail("manifest identity/launcher/version mismatch: "+repr(m))
        if "classes.dex" not in z.namelist(): fail("primary classes.dex missing")
        tmp=a.apk.parent/".launcher-root-primary.dex"
        tmp.write_bytes(z.read("classes.dex"))
        try: root=check_compose_root(tmp)
        finally: tmp.unlink(missing_ok=True)
        packages=[]
        res=z.read("resources.arsc")
        pos=u16(res,2)
        while pos<len(res):
            typ,hs,size=struct.unpack_from("<HHI",res,pos)
            if size<hs or pos+size>len(res): fail("resources.arsc chunk invalid")
            if typ==0x0200: packages.append(res[pos+12:pos+268].decode("utf-16le","replace").split("\0",1)[0])
            pos+=size
        if packages != [PACKAGE]: fail("resource package identity mismatch")
        for name in (n for n in z.namelist() if n.endswith(".dex")):
            d=z.read(name)
            if d[12:32] != hashlib.sha1(d[32:]).digest(): fail(name+" SHA-1 mismatch")
            if u32(d,8) != (zlib.adler32(d[12:]) & 0xffffffff): fail(name+" Adler-32 mismatch")
    print("LAUNCHER ROOT TEST PASSED")
    print("Launcher:",ACTIVITY)
    print("Compose root proof:",root)
    print("Manifest/resource package identity, ZIP CRC and DEX checksums: PASS")

if __name__=="__main__": main()
