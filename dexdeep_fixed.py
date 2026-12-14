import struct,sys,re
from pathlib import Path

def uleb(b,o):
 v=0;s=0
 while True:
  x=b[o];o+=1;v|=(x&127)<<s
  if x<128:return v,o
  s+=7

def u32(b,o):return struct.unpack_from('<I',b,o)[0]
def u16(b,o):return struct.unpack_from('<H',b,o)[0]
def mstr(b,o):
 _,p=uleb(b,o); out=[]
 while b[p]:
  x=b[p]
  if x<128:out.append(chr(x));p+=1
  elif x&0xe0==0xc0:out.append(chr(((x&31)<<6)|(b[p+1]&63)));p+=2
  else:out.append(chr(((x&15)<<12)|((b[p+1]&63)<<6)|((b[p+2]&63)<<0)));p+=3
 return ''.join(out)
class Dex:
 def __init__(self,p):
  self.path=p;self.b=bytearray(Path(p).read_bytes());b=self.b
  self.strn,self.stro=struct.unpack_from('<II',b,0x38);self.typen,self.typeo=struct.unpack_from('<II',b,0x40);self.proton,self.protoo=struct.unpack_from('<II',b,0x48);self.fieldn,self.fieldo=struct.unpack_from('<II',b,0x50);self.methodn,self.methodo=struct.unpack_from('<II',b,0x58);self.classn,self.classo=struct.unpack_from('<II',b,0x60)
  self.strs=[mstr(b,u32(b,self.stro+i*4)) for i in range(self.strn)]
  self.types=[self.strs[u32(b,self.typeo+i*4)] for i in range(self.typen)]
  self.protos=[]
  for i in range(self.proton):
   sh,ret,po=struct.unpack_from('<III',b,self.protoo+i*12); ps=[]
   if po:
    n=u32(b,po);ps=[self.types[u16(b,po+4+j*2)] for j in range(n)]
   self.protos.append((self.types[ret],ps))
  self.fields=[]
  for i in range(self.fieldn):
   ci,ti,ni=struct.unpack_from('<HHI',b,self.fieldo+i*8);self.fields.append((self.types[ci],self.types[ti],self.strs[ni]))
  self.methods=[]
  for i in range(self.methodn):
   ci,pi,ni=struct.unpack_from('<HHI',b,self.methodo+i*8);ret,ps=self.protos[pi];self.methods.append((self.types[ci],self.strs[ni],ret,ps))
  self.classes=[]
  for i in range(self.classn):
   ci,af,si,io,sf,ao,co,sv=struct.unpack_from('<IIIIIIII',b,self.classo+i*32);self.classes.append({'idx':ci,'name':self.types[ci],'af':af,'super':self.types[si] if si!=0xffffffff else '', 'co':co})
 def cmethods(self,cl):
  off=cl['co'];b=self.b;res=[]
  if not off:return res
  counts=[]
  for z in range(4):v,off=uleb(b,off);counts.append(v)
  for typ,cnt in enumerate(counts[:2]):
   prev=0
   for _ in range(cnt):
    diff,off=uleb(b,off);acc,off=uleb(b,off);prev+=diff
  for typ,cnt in enumerate(counts[2:]):
   prev=0
   for _ in range(cnt):
    diff,off=uleb(b,off);acc,off=uleb(b,off);idx=prev+diff;prev=idx
    code,off=uleb(b,off)
    res.append((idx,acc,code,typ+2))
  return res
 def cfields(self,cl):
  off=cl['co'];b=self.b;res=[]
  if not off:return res
  counts=[]
  for z in range(4):v,off=uleb(b,off);counts.append(v)
  for typ,cnt in enumerate(counts[:2]):
   prev=0
   for _ in range(cnt):
    diff,off=uleb(b,off);acc,off=uleb(b,off);idx=prev+diff;prev=idx;res.append((idx,acc,typ))
  return res
 def method_name(self,i):
  c,n,r,ps=self.methods[i];return f'{r} {c}->{n}({", ".join(ps)})'
 def field_name(self,i):
  c,t,n=self.fields[i];return f'{c}->{n}:{t}'
 def code(self,off):
  b=self.b;regs,ins,outs,tries=struct.unpack_from('<HHHH',b,off);dbg=u32(b,off+8);n=u32(b,off+12);start=off+16
  units=list(struct.unpack_from('<'+'H'*n,b,start)) if n else []
  return regs,ins,outs,tries,dbg,n,start,units
 def dis(self,off):
  regs,ins,outs,tries,dbg,n,start,u=self.code(off);i=0;out=[]
  while i<n:
   w=u[i];op=w&255;hi=w>>8; ln=olen(op,hi,u,i,n)
   if i+ln>n:ln=1
   aa=[]
   if op==0x1a and ln>=2: aa=[f'str@{u[i+1]}:{self.strs[u[i+1]]}']
   elif op==0x1b and ln>=3:
    ix=u[i+1]|(u[i+2]<<16);aa=[f'str@{ix}:{self.strs[ix]}']
   elif op in range(0x52,0x6e) and ln>=2:
    ix=u[i+1];aa=[f'field@{ix}:{self.field_name(ix)}']
   elif op in [0x6e,0x6f,0x70,0x71,0x72,0x74,0x75,0x76,0x77,0x78] and ln>=3:
    ix=u[i+1];aa=[f'method@{ix}:{self.method_name(ix)}']
   elif op in [0x24,0x25] and ln>=3:
    ix=u[i+1];aa=[f'type@{ix}:{self.types[ix]}']
   elif op in [0x1c,0x1f,0x20,0x22,0x23] and ln>=2:
    ix=u[i+1];aa=[f'type@{ix}:{self.types[ix]}']
   elif op==0x28:aa=[f'goto {((hi+128)%256-128):+d}']
   elif op==0x29:aa=[f'goto {struct.unpack("<h",struct.pack("<H",u[i+1]))[0]:+d}']
   elif op==0x2a:aa=[f'goto {struct.unpack("<i",struct.pack("<HH",u[i+1],u[i+2]))[0]:+d}']
   elif op in range(0x32,0x3e) and ln>=2:aa=[f'branch {struct.unpack("<h",struct.pack("<H",u[i+1]))[0]:+d}']
   elif op in [0x0f,0x10,0x11,0x0a,0x0b,0x0c,0x12]:aa=[f'v{hi&15}']
   elif op in range(0xd0,0xe3) and ln>=2:aa=[f'raw={u[i+1]:04x}']
   else:
    if ln==1:aa=[f'hi={hi:02x}']
    elif ln==2:aa=[f'{u[i+1]:04x}']
    else:aa=[f'{u[i+1]:04x} {u[i+2]:04x}']
   out.append((i,op,ln,' '.join(aa)))
   if op in (0x00,) and hi in (1,2,3):
    if hi==1:ln=4+u[i+1]*2
    elif hi==2:ln=2+u[i+1]*4
    elif hi==3:
     es=u[i+1];sz=u[i+2]|u[i+3]<<16;ln=4+(es*sz+1)//2
   i+=ln
  return regs,ins,outs,tries,dbg,n,out

def olen(op,hi,u,i,n):
 if op==0x00 and hi in (1,2,3):
  if i+1>=n:return 1
  if hi==1:return 4+u[i+1]*2
  if hi==2:return 2+u[i+1]*4
  if i+3>=n:return 1
  es=u[i+1];sz=u[i+2]|u[i+3]<<16;return 4+(es*sz+1)//2
 if op in [0x02,0x05,0x08,0x13,0x16,0x19,0x1a,0x1c,0x1f,0x22,0x29,0x20,0x23,0x25,0x26,0x2b,0x2c,0x2d,0x2e,0x2f,0x30,0x31,0x32,0x33,0x34,0x35,0x36,0x37,0x38,0x39,0x3a,0x3b,0x3c,0x3d,0x44,0x45,0x46,0x47,0x48,0x49,0x4a,0x4b,0x4c,0x4d,0x4e,0x4f,0x50,0x51,0x52,0x53,0x54,0x55,0x56,0x57,0x58,0x59,0x5a,0x5b,0x5c,0x5d,0x5e,0x5f,0x60,0x61,0x62,0x63,0x64,0x65,0x66,0x67,0x68,0x69,0x6a,0x6b,0x6c,0x6d,0x74,0x75,0x76,0x77,0x78,0xd0,0xd1,0xd2,0xd3,0xd4,0xd5,0xd6,0xd7,0xd8,0xd9,0xda,0xdb,0xdc,0xdd,0xde,0xdf,0xe0,0xe1,0xe2]:return 2
 if op in [0x03,0x06,0x09,0x14,0x17,0x1b,0x24,0x26,0x2a,0x6e,0x6f,0x70,0x71,0x72,0xfa,0xfb,0xfc,0xfd,0xfe,0xff]:return 3
 if op in range(0x6e,0x73) or op in range(0x74,0x79):return 3
 if op in range(0x01,0x02) or op in range(0x04,0x05) or op in range(0x07,0x08):return 1
 if op in range(0x0a,0x14):return 1
 if op in range(0x18,0x1a):return 2 if op==0x19 else 5
 if op in range(0x21,0x23):return 1 if op==0x21 else 2
 if op in [0x27,0x28]:return 1
 if op in range(0x3e,0x44):return 1
 if op in range(0x7b,0x90):return 1
 if op in range(0x90,0xb0):return 2
 if op in range(0xb0,0xd0):return 1
 if op in [0x00,0x0e,0x0d,0x10,0x11]:return 1
 if op in [0x12,0x1d,0x1e]:return 1
 return 1
