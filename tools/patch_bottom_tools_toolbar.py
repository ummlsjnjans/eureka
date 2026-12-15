#!/usr/bin/env python3
"""Add a UI-only Tools item after 3D in KeyflawX 1.7.1's bottom category row.

This version-specific DEX patch reuses the existing row renderer. Glyph case 8
is a temporary existing category glyph (not a claimed wrench/gear). Its callback
is an inert elapsedRealtime callback. No layer enum or existing layer action is
changed; opening a Tools panel is deliberately left for the next step.
"""
from __future__ import annotations
import argparse, hashlib, struct, sys, zipfile, zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dexdeep_fixed import Dex,uleb,olen

ROW_CLASS="LaAnFuSNNh;"
ROW_METHOD=(ROW_CLASS,"invoke","Ljava/lang/Object;",["Ljava/lang/Object;","Ljava/lang/Object;"])
LABEL_ID=26061
OLD_STRING_ID=26530
CALLBACK_FIELD=5243
ICON_CLASS=889
ICON_CTOR=5431
FACTORY=23391
RENDERER=48023
INSERT_AT=0x0c3
BLOCK=[
 0x0522,ICON_CLASS, 0x0613,8, 0x3070,ICON_CTOR,0x0d65,
 0x0614,0x4f4c,0x544f, 0x3071,FACTORY,0x0156, 0x050c,
 0x0962,CALLBACK_FIELD, 0x0a1a,LABEL_ID,
 0x106e,0xFFFF,0x000a,0x0a0c, 0x5a71,RENDERER,0x915c,0x0000
]
TOOLS_LABEL="Tools" + (" " * 31)
TRIM_METHOD=("Ljava/lang/String;","trim","Ljava/lang/String;",[])

def p32(b,o,v): struct.pack_into("<I",b,o,v)
def p16(b,o,v): struct.pack_into("<H",b,o,v)
def enc_uleb(v):
 out=bytearray()
 while True:
  x=v&127;v>>=7
  if v:out.append(x|128)
  else:out.append(x);return bytes(out)

def class_data_rows(b,o):
 p=o;counts=[]
 for _ in range(4):v,p=uleb(b,p);counts.append(v)
 for count in counts[:2]:
  for _ in range(count):_,p=uleb(b,p);_,p=uleb(b,p)
 rows=[]
 for kind,count in enumerate(counts[2:]):
  prev=0
  for _ in range(count):
   diff,p=uleb(b,p);idx=prev+diff;prev=idx
   acc,p=uleb(b,p);at=p;code,p=uleb(b,p)
   rows.append((idx,acc,code,at,kind))
 return rows

def patch(dex_bytes):
 tmp=ROOT/".tools-base.dex";tmp.write_bytes(dex_bytes)
 try:dex=Dex(str(tmp))
 finally:tmp.unlink(missing_ok=True)
 if dex.methods.count(ROW_METHOD)!=1:raise ValueError("Bottom toolbar builder not uniquely found")
 if dex.strs[LABEL_ID]!="ToolbarRequester is not initialized.":raise ValueError("Unexpected sorted label slot")
 if dex.strs[OLD_STRING_ID]!="Unexpected state ":raise ValueError("Expected replacement string slot changed")
 if len(TOOLS_LABEL)!=36 or not (dex.strs[LABEL_ID-1] < TOOLS_LABEL < dex.strs[LABEL_ID+1]):
  raise ValueError("Padded Tools label must preserve the original sorted string_id position")
 trim_method_idx=dex.methods.index(TRIM_METHOD)
 block=BLOCK.copy();block[19]=trim_method_idx
 row=next(c for c in dex.classes if c["name"]==ROW_CLASS)
 mid=dex.methods.index(ROW_METHOD)
 entry=next(x for x in dex.cmethods(row) if x[0]==mid)
 regs,ins,outs,tries,dbg,n,start,units=dex.code(entry[2])
 if (regs,ins,outs,tries,n)!=(32,3,15,0,356):raise ValueError("Bottom toolbar bytecode doesn't match 1.7.1 baseline")
 if units[0x9f]&255!=0x38 or units[0xa0]!=187:raise ValueError("Visibility branch changed")
 if units[0x1c]&255!=0x2b or units[0x1d]!=0x142:raise ValueError("Packed switch changed")
 # Find and redirect the sole old error-message const-string reference.
 found=[]
 for c in dex.classes:
  for mi,acc,co,kind in dex.cmethods(c):
   if not co:continue
   *_,length,_,u=dex.code(co);i=0
   while i<length:
    op=u[i]&255;ln=olen(op,u[i]>>8,u,i,length)
    if op==0x1a and i+1<length and u[i+1]==LABEL_ID:found.append((co,i))
    elif op==0x1b and i+2<length and (u[i+1]|u[i+2]<<16)==LABEL_ID:found.append((co,i))
    i+=max(1,ln)
 if len(found)!=1:raise ValueError(f"Expected 1 old error-string reference, found {len(found)}")
 co,ix=found[0];abspos=co+16+2*ix
 if dex.b[abspos]!=0x1a:raise ValueError("Old string reference isn't const-string")
 p16(dex.b,abspos+2,OLD_STRING_ID)
 # Replace the 36-unit string with a same-sized label. DEX string_data items are
 # traversed sequentially by ART; shortening this item without rebuilding every
 # following offset corrupts the packed string_data section. Padding is trimmed
 # immediately before rendering so the visible label remains exactly "Tools".
 string_count,string_ids_off=struct.unpack_from("<II",dex.b,0x38)
 if LABEL_ID>=string_count:raise ValueError("Label string id out of range")
 string_off=struct.unpack_from("<I",dex.b,string_ids_off+LABEL_ID*4)[0]
 old_len,content_off=uleb(dex.b,string_off)
 old_end=dex.b.find(0,content_off)
 if old_end<0:raise ValueError("Original Tools label string is unterminated")
 old_item_size=old_end+1-string_off
 replacement=enc_uleb(old_len)+TOOLS_LABEL.encode("utf-8")+b"\x00"
 if old_len!=36 or len(replacement)!=old_item_size:
  raise ValueError("Padded Tools label must preserve the exact original string_data item size")
 dex.b[string_off:string_off+old_item_size]=replacement
 if len(block)!=26:raise AssertionError("Tools block size changed")
 new_units=units[:INSERT_AT]+block+units[INSERT_AT:]
 new_units[0xa0]=213
 new_units[0x1d]=0x15c
 if len(new_units)!=382:raise AssertionError("Expanded toolbar method size changed")
 # No existing if-eqz branch may jump into the inserted code.
 i=0
 while i<len(new_units):
  op=new_units[i]&255;hi=new_units[i]>>8;ln=olen(op,hi,new_units,i,len(new_units))
  if op==0x38:
   rel=struct.unpack("<h",struct.pack("<H",new_units[i+1]))[0];target=i+rel
   if INSERT_AT<=target<INSERT_AT+len(block):raise ValueError("Branch enters inserted Tools block")
  i+=max(1,ln)
 code=bytearray(struct.pack("<HHHHII",regs,ins,outs,tries,0,len(new_units)))
 code+=struct.pack("<"+"H"*len(new_units),*new_units)
 code+=b"\x00"*((-len(code))%4)
 if len(code)!=0x30c:raise AssertionError("Expanded code_item must be 0x30c bytes")
 b=dex.b;mapoff=struct.unpack_from("<I",b,0x34)[0]
 mapn=struct.unpack_from("<I",b,mapoff)[0]
 entries=[struct.unpack_from("<HHII",b,mapoff+4+i*12) for i in range(mapn)]
 codemap=next(x for x in entries if x[0]==0x2001)
 datamap=next(x for x in entries if x[0]==0x2000)
 if codemap[3]!=0x45ac50 or datamap[3]!=0xb62030:raise ValueError("DEX section boundary changed")
 rows=class_data_rows(b,row["co"])
 rowrow=next(x for x in rows if x[0]==mid)
 newoff=datamap[3]
 enc=enc_uleb(newoff)
 if len(enc)!=len(enc_uleb(rowrow[2])):raise ValueError("code_off ULEB length changes")
 b[rowrow[3]:rowrow[3]+len(enc)]=enc
 b[newoff:newoff]=code
 classn,classoff=struct.unpack_from("<II",b,0x60)
 for j in range(classn):
  at=classoff+j*32+24;v=struct.unpack_from("<I",b,at)[0]
  if v:
   if v<newoff:raise ValueError("Unexpected class_data item before insertion")
   p32(b,at,v+len(code))
 p32(b,0x20,struct.unpack_from("<I",b,0x20)[0]+len(code))
 p32(b,0x34,mapoff+len(code))
 p32(b,0x68,struct.unpack_from("<I",b,0x68)[0]+len(code))
 newmap=mapoff+len(code);newmapn=struct.unpack_from("<I",b,newmap)[0]
 for j in range(newmapn):
  at=newmap+4+j*12;typ,unused,size,itemoff=struct.unpack_from("<HHII",b,at)
  if typ==0x2001:p32(b,at+4,size+1)
  elif typ==0x2000:p32(b,at+8,itemoff+len(code))
  elif typ==0x1000:p32(b,at+8,newmap)
 b[12:32]=hashlib.sha1(b[32:]).digest()
 p32(b,8,zlib.adler32(b[12:])&0xffffffff)
 return bytes(b)

def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument("input_apk",type=Path);ap.add_argument("output_apk",type=Path)
 a=ap.parse_args()
 with zipfile.ZipFile(a.input_apk) as z:
  base=z.read("classes.dex")
  expected="0b896ea7ffa2a62f59dcdcf802134396af986e2511d98a96d679ccbf779e332d"
  actual=hashlib.sha256(base).hexdigest()
  if actual!=expected:raise SystemExit(f"Refusing unexpected classes.dex SHA-256: {actual}")
  patched=patch(base)
  a.output_apk.parent.mkdir(parents=True,exist_ok=True)
  with zipfile.ZipFile(a.output_apk,"w") as out:
   for info in z.infolist():out.writestr(info,patched if info.filename=="classes.dex" else z.read(info.filename))
 print("Wrote",a.output_apk)

if __name__=="__main__":main()
