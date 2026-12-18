#!/usr/bin/env python3
"""Static regression checks for the arm64 native Compose launch repair."""
from __future__ import annotations
import argparse,struct,zipfile
from pathlib import Path
ARM64="lib/arm64-v8a/libkeyflaw_guard.so";ARM32="lib/armeabi-v7a/libkeyflaw_guard.so"
LAUNCH=0xC730;TARGET=0xC778;BRANCH=0x14000012

def u16(b,o):return struct.unpack_from("<H",b,o)[0]
def u32(b,o):return struct.unpack_from("<I",b,o)[0]
def ul(b,o):
 v=s=0
 for _ in range(5):
  x=b[o];o+=1;v|=(x&127)<<s
  if x<128:return v,o
  s+=7
 raise ValueError("bad ULEB")
def manifest(data):
 pos=u16(data,2);strings=None;chunks=[]
 while pos<len(data):
  typ,hs,size=struct.unpack_from("<HHI",data,pos)
  if typ==1:
   count,_s,flags,so,_ss=struct.unpack_from("<IIIII",data,pos+8);strings=[]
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
    strings.append(v)
  chunks.append((typ,pos,size));pos+=size
 pkg=ver=None;code=None
 for typ,off,_ in chunks:
  if typ!=0x0102 or strings[u32(data,off+20)]!="manifest":continue
  start,asz,count=struct.unpack_from("<HHH",data,off+24)
  for i in range(count):
   a=off+16+start+i*asz;name=strings[u32(data,a+4)];raw=u32(data,a+8);kind=data[a+15];value=u32(data,a+16)
   if name=="package":pkg=strings[raw]
   elif name=="versionCode":code=value
   elif name=="versionName":ver=strings[value if kind==3 else raw]
 return pkg,code,ver
def va_file(data,va):
 phoff=struct.unpack_from("<Q",data,32)[0];entsz,n=struct.unpack_from("<HH",data,54)
 for i in range(n):
  p=phoff+i*entsz;typ,flags,off,vaddr,_pa,sz,_mem,_al=struct.unpack_from("<IIQQQQQQ",data,p)
  if typ==1 and flags&1 and vaddr<=va<vaddr+sz:return off+va-vaddr
 raise ValueError("VA not mapped")
def main(path,cert):
 with zipfile.ZipFile(path) as z:
  assert z.testzip() is None,"ZIP CRC failure"
  assert {"classes.dex","classes2.dex","AndroidManifest.xml",ARM64,ARM32}<=set(z.namelist())
  assert manifest(z.read("AndroidManifest.xml"))==("com.eureka.keyflawy",6,"1.0")
  res=z.read("resources.arsc");pos=u16(res,2);resource_packages=[]
  while pos<len(res):
   typ,hs,size=struct.unpack_from("<HHI",res,pos)
   assert size>=hs and pos+size<=len(res)
   if typ==0x0200:resource_packages.append(res[pos+12:pos+12+256].decode("utf-16le","replace").split(chr(0),1)[0])
   pos+=size
  assert resource_packages==["com.eureka.keyflawy"],resource_packages
  arm=z.read(ARM64);off=va_file(arm,LAUNCH);ins=struct.unpack_from("<I",arm,off)[0]
  assert ins==BRANCH,hex(ins)
  rel=((ins&0x03ffffff)^0x02000000)-0x02000000
  assert LAUNCH+rel*4==TARGET
  assert struct.unpack_from("<I",arm,va_file(arm,TARGET))[0]==0x2A1F03E0
  assert arm.count(cert)==1 and z.read(ARM32).count(cert)==2
  primary=z.read("classes.dex")
  assert b"setContent" in primary and b"LHZG6iE9;" in primary
  assert z.getinfo("resources.arsc").compress_type==zipfile.ZIP_STORED
  for i in z.infolist():
   if i.compress_type!=zipfile.ZIP_STORED:continue
   with open(path,"rb") as f:f.seek(i.header_offset);h=f.read(30)
   h=struct.unpack("<IHHHHHIIIHH",h);dataoff=i.header_offset+30+h[9]+h[10]
   align=16384 if i.filename.startswith("lib/") and i.filename.endswith(".so") else 4
   assert dataoff%align==0,(i.filename,dataoff,align)
 print("NATIVE COMPOSE STARTUP TEST PASSED")
 print("- AArch64 launch branch reaches original JNI Compose setup block")
 print("- DEX setContent target, signer pins, package/version verified")
 print("- ZIP CRC, resources.arsc, and 4/16-KiB alignment verified")
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("apk",type=Path);p.add_argument("--signer-sha256",required=True);a=p.parse_args();main(a.apk,bytes.fromhex(a.signer_sha256))
