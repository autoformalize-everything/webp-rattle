# Makes extended files with every other size of the 'VP8X' chunk: vp8x_files.py OUT_DIR LIST_OF_FILES OUT_LIST
import sys,os,struct,glob
out=sys.argv[1]; os.makedirs(out,exist_ok=True); src=[]; want={'still':12,'anim':12}
for l in open(sys.argv[2]):
    p=l.strip()
    try:
        if os.path.getsize(p)>20000: continue
        d=open(p,'rb').read()
    except OSError: continue
    if d[:4]!=b'RIFF' or d[12:16]!=b'VP8X' or d[16:20]!=b'\n\0\0\0' or len(d)<40: continue
    k='anim' if d[20]&2 else 'still'
    if want[k]>0: want[k]-=1; src.append(d)
    if not any(want.values()): break
le=lambda n:struct.pack('<I',n&0xffffffff)
n=0; names=[]
def put(d):
    global n
    p=os.path.abspath(f'{out}/{n:05}.webp'); open(p,'wb').write(d); names.append(p); n+=1
def riff(b,delta=0): return b'RIFF'+le(len(b)+4+delta)+b'WEBP'+b
for d in src:
    x=d[20:30]; rest=d[30:]
    for size in list(range(0,26))+[63,64,255,1000,4097]:
        pay=(x+bytes((i*37+1)&255 for i in range(5000)))[:size]
        for fill in (pay, (x+bytes(5000))[:size]):
            b=b'VP8X'+le(size)+fill+(b'\0' if size&1 else b'')+rest
            for delta in (0,-1,-2,2,-10,-(size+size%2)+10,-len(rest),1000): put(riff(b,delta))
            if size&1: put(riff(b'VP8X'+le(size)+fill+rest)); put(riff(b'VP8X'+le(size)+fill+b'\x55'+rest))
        put(riff(b'VP8X'+le(size)+x+rest))      # the size field alone
    for size in (0x7fffffff,0x80000000,0xfffffff5,0xfffffff6,0xfffffff7,0xffffffff,len(rest)+10,len(rest)+11,len(rest)+12): put(riff(b'VP8X'+le(size)+x+rest))
    f=riff(b'VP8X'+le(13)+x+b'abc\0'+rest)
    for c in range(8,min(len(f),70)): put(f[:c])
    put(f[12:])                                  # no RIFF header
    put(riff(b'VP8X'+le(14)+x+b'abcd'+b'VP8X'+le(12)+x+b'ab'+rest))
print(len(src),n); open(sys.argv[3],'w').write('\n'.join(names)+'\n')
