#!/usr/bin/env python3
"""Static structural validation for the KeyflawX 1.7.1 Tools toolbar patch."""
from __future__ import annotations
import hashlib,struct,sys,zipfile,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from dexdeep_fixed import Dex,olen

ROW_CLASS="LaAnFuSNNh;"
ROW_METHOD=(ROW_CLASS,"invoke","Ljava/lang/Object;",["Ljava/lang/Object;","Ljava/lang/Object;"])
BLOCK=[0x0522,889,0x0613,8,0x0370,5431,0x0d65,0x0614,0x4f4c,0x544f,0x0371,23391,0x0156,0x050c,0x0962,5243,0x0a1a,26061,0xa571,48023,0x915c,0x0000]

def require(ok,msg):
 if not ok:raise SystemExit("TOOLS PATCH TEST FAILED: "+msg)

def interfaces(dex,name):
 for ci,c in enumerate(dex.classes):
  if c["name"]==name:
   off=dex.classo+ci*32
   _type,_flags,_super,io,*_=struct.unpack_from("<IIIIIIII",dex.b,off)
   if not io:return set()
   count=struct.unpack_from("<I",dex.b,io)[0]
   return {dex.types[struct.unpack_from("<H",dex.b,io+4+2*i)[0]] for i in range(count)}
 raise ValueError("Missing class "+name)

def main():
 if len(sys.argv)!=2:raise SystemExit("usage: test_bottom_tools_toolbar.py patched.apk")
 apk=Path(sys.argv[1]);require(apk.is_file(),"APK missing")
 with zipfile.ZipFile(apk) as z:
  require(z.testzip() is None,"APK ZIP integrity")
  raw=z.read("classes.dex");raw2=z.read("classes2.dex")
 require(raw[:4]==b"dex\n","classes.dex header")
 require(struct.unpack_from("<I",raw,0x20)[0]==len(raw),"file_size header")
 require(raw[12:32]==hashlib.sha1(raw[32:]).digest(),"DEX SHA-1")
 require(struct.unpack_from("<I",raw,8)[0]==(zlib.adler32(raw[12:])&0xffffffff),"DEX Adler-32")
 temp=apk.parent/(apk.stem+".dex");temp.write_bytes(raw)
 try:dex=Dex(str(temp))
 finally:temp.unlink(missing_ok=True)
 require(dex.strs[26061]=="Tools","Tools string missing")
 require(dex.methods.count(ROW_METHOD)==1,"row builder missing or ambiguous")
 cl=next(c for c in dex.classes if c["name"]==ROW_CLASS)
 mi=dex.methods.index(ROW_METHOD)
 entry=next(x for x in dex.cmethods(cl) if x[0]==mi)
 require(entry[2]==0xb62030,"unexpected expanded row code offset")
 regs,ins,outs,tries,_dbg,n,_start,u=dex.code(entry[2])
 require((regs,ins,outs,tries,n)==(32,3,15,0,378),"row code frame or length mismatch")
 require(u[0xc3:0xc3+len(BLOCK)]==BLOCK,"Tools block does not match checked instructions")
 require(u[0xa0]==209,"visibility branch not extended across Tools")
 require(u[0x1d]==0x158,"packed-switch payload offset not updated")
 require(u[0x174]==0x0100,"packed-switch payload alignment")
 require(dex.fields[5243]==("LGhGzNFfD;","LGhGzNFfD;","VqSO4Lt"),"callback field id mismatch")
 require(dex.methods[5431]==("LGn777sNFu;","<init>","V",["I","LclnTCv2M;"]),"icon lambda ctor mismatch")
 require(dex.methods[23391]==("LahYTF0COw;","ABtCvv","LI5TUgJER;",["I","LEevsR;","LA9wpCYS;"]),"Compose lambda factory signature mismatch")
 require(dex.methods[48023]==("LsmRyB1C;","ul9uLJUM","V",["I","LI5TUgJER;","LA9wpCYS;","LOeH2scV0n;","Ljava/lang/String;"]),"row renderer signature mismatch")
 require("LOeH2scV0n;" in interfaces(dex,"LGhGzNFfD;"),"callback not compatible with item renderer")
 require("LHZG6iE9;" in interfaces(dex,"LGn777sNFu;"),"icon lambda interface mismatch")
 temp2=apk.parent/(apk.stem+".dex2");temp2.write_bytes(raw2)
 try:dex2=Dex(str(temp2))
 finally:temp2.unlink(missing_ok=True)
 require("LEevsR;" in interfaces(dex2,"LHZG6iE9;"),"Compose lambda super-interface mismatch")
 calls=0;i=0
 while i<n:
  op=u[i]&255;ln=olen(op,u[i]>>8,u,i,n)
  if op==0x71 and i+1<n and u[i+1]==48023:calls+=1
  i+=max(1,ln)
 require(calls==9,f"expected 9 renderer calls, found {calls}")
 print("TOOLS PATCH TEST PASSED")
 print("- APK ZIP and DEX signature/checksum valid")
 print("- Tools entry inserted after 3D in the initial bottom row")
 print("- Existing renderer calls retained; one new call added")
 print("- Compose callback and icon-lambda interface types verified")
 print("- Glyph is a temporary existing category glyph; Tools panel is not wired yet")

if __name__=="__main__":main()
