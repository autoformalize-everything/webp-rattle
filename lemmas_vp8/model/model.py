import random
M32=(1<<32)-1; M64=(1<<64)-1
class Spec:
    def __init__(s,buf,start,sz):
        s.input=buf
        if sz>=2:
            s.pos=start+2; s.len=sz-2; s.range=255; s.value=((buf[start]<<8)&M32)|buf[start+1]; s.bc=0
        else:
            s.pos=0; s.len=0; s.range=255; s.value=0; s.bc=0
    def shift_once(s):
        s.value=(s.value<<1)&M32; s.range=(s.range<<1)&M32; s.bc+=1
        if s.bc==8:
            s.bc=0
            if s.len!=0:
                s.value|= s.input[s.pos] if s.pos<len(s.input) else 0
                s.pos+=1; s.len-=1
    def get(s,p):
        split=(1+((((s.range-1)&M32)*(p&M32)&M32)>>8))&M32
        SPLIT=(split<<8)&M32
        if SPLIT<=s.value:
            s.range=(s.range-split)&M32; s.value=(s.value-SPLIT)&M32; bit=1
        else:
            s.range=split; bit=0
        n=8
        while n>0 and s.range<128:
            s.shift_once(); n-=1
        return bit
class Port:
    def __init__(b,buf):
        b.range=254; b.value=0; b.bits=-8; b.eof=False
        b.buf=buf; b.pos=0; size=len(buf)
        b.buf_max = size-8+1 if size>=8 else 0
        b.load_new()
        b.ok = (b.value>>b.bits) <= b.range
    def load_new(b):
        if b.pos<b.buf_max:
            inb=int.from_bytes(bytes(b.buf[b.pos:b.pos+8]),'big')
            b.pos+=7
            bits=inb>>8
            assert (b.value<<56)<=M64
            b.value=bits|((b.value<<56)&M64); b.bits+=56
        else: b.load_final()
    def load_final(b):
        if b.pos<len(b.buf):
            b.bits+=8; b.value=b.buf[b.pos]|((b.value<<8)&M64); b.pos+=1
        elif not b.eof:
            b.value=(b.value<<8)&M64; b.bits+=8; b.eof=True
        else: b.bits=0
    def get_bit(b,prob):
        rng=b.range
        if b.bits<0: b.load_new()
        pos=b.bits
        assert rng*prob<=M32
        split=(rng*prob)>>8
        value=(b.value>>pos)&M32
        bit=value>split
        if bit:
            assert split<=rng
            rng-=split
            assert ((split+1)<<pos) <= b.value
            b.value-=(split+1)<<pos
        else: rng=split+1
        shift=7^(rng.bit_length()-1)
        rng=(rng<<shift)&M32
        b.bits-=shift
        b.range=rng-1
        return int(bit)
    def get_signed(b,v):
        if b.bits<0: b.load_new()
        pos=b.bits
        split=b.range>>1
        value=(b.value>>pos)&M32
        d=(split-value)&M32
        mask=-1 if d>>31 else 0
        b.bits-=1
        b.range=(b.range+(mask&M32))&M32
        b.range|=1
        b.value=(b.value-((((split+1)&(mask&M32)))<<pos))&M64
        return (v^mask)-mask
def vbyte(buf,i): return buf[i] if i<len(buf) else 0
def be(buf,m):
    x=0
    for i in range(m): x=x*256+vbyte(buf,i)
    return x
def position(b):
    l=b.pos+(1 if b.eof else 0); e=b.bits+8
    return 8*l-e
def rel(b,d,buf,off,full):
    N=len(buf)
    l=b.pos+(1 if b.eof else 0); e=b.bits+8
    if not (1<=e and e<=8*l and l<=N+1): return 'frame0'
    n=8*l-e; a=n//8; bc=n%8; g=l-1-a; v=a+2
    if g<0: return 'g'
    if d.bc!=bc: return 'bc'
    if d.pos!=off+min(v,N): return 'pos %d %d'%(d.pos,off+min(v,N))
    if d.len!=N-min(v,N): return 'len'
    if d.range!=b.range+1: return 'range'
    if not(128<=d.range<=255): return 'rng'
    if not d.value<d.range*256: return 'vb'
    X=b.value*256+vbyte(buf,l)
    if (X>>(8*g))<<bc != d.value: return 'star'
    if X%(1<<(8*g)) != be(buf,l+1)%(1<<(8*g)): return 'tail'
    if not b.eof and b.pos>N: return 'eofpos'
    if b.eof and b.pos!=N: return 'eofpos2'
    return None
random.seed(1)
stats={'div_within':0,'div_beyond':0,'calls':0}
firstdiv=None
for trial in range(40000):
    N=random.choice([2,2,3,4,5,7,8,9,10,15,16,17,20])
    off=random.randrange(0,4)
    part=[random.choice([0,0xff,random.randrange(256),random.randrange(256)]) for _ in range(N)]
    if part[0]==0xff: part[0]=random.randrange(255)
    full=[random.randrange(256) for _ in range(off)]+part+[random.randrange(256) for _ in range(3)]
    d=Spec(full,off,N); b=Port(part)
    assert b.ok
    r=rel(b,d,part,off,full); assert r is None,(r,'init',part)
    agree=True
    steps=0
    while steps<8*N+40:
        steps+=1
        n=position(b); within = n<=8*N; fresh = n+8<=8*N; oldeof=b.eof
        started = d.range<=254
        mode=random.random()
        if mode<0.15 and started:
            vb=b.get_signed(5); vd=d.get(128); vd= -5 if vd else 5
        else:
            p=random.choice([0,1,128,255,random.randrange(256)])
            vb=b.get_bit(p); vd=d.get(p)
        assert d.range<=254
        # eof meaning
        if within:
            assert b.eof == (oldeof or not fresh), (part,n,oldeof,fresh,b.eof)
            assert vb==vd,(part,steps)
            r=rel(b,d,part,off,full); assert r is None,(r,part,steps,n)
            assert n<=position(b)<=n+7
        else:
            if vb!=vd:
                stats['div_beyond']+=1
                if firstdiv is None or len(part)<len(firstdiv[0]): firstdiv=(part,steps,n)
            break
        stats['calls']+=1
print(stats, firstdiv)
