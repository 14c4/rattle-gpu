import sys,re,os
root=sys.argv[1]; sys.path[:0]=[root+'/tests/refinement',root+'/tools']; sys.dont_write_bytecode=True
import run
class R:
    def __init__(s,b): s.b=b; s.i=0
    def byte(s): s.i+=1; return s.b[s.i-1]
    def four(s): s.i+=4; return int.from_bytes(s.b[s.i-4:s.i],'little')
    def u32(s):
        n=s.byte(); return s.four() if n==255 else n
    def u64(s): s.i+=8; return int.from_bytes(s.b[s.i-8:s.i],'little')
    def raw(s):
        c=s.u32()
        if c==0: return 0,s.i,0
        n=s.four(); at=s.i; s.i+=n; return c,at,n
def ty(r):
    t=r.byte()
    if t in(6,7,8): r.byte()
    elif t==9: r.u32()
def function(b):
    r=R(b); r.u32(); r.raw(); r.raw(); ty(r); r.raw(); e=r.byte(); assert e==0,e
    c,at,n=r.raw(); assert r.i==len(b),(r.i,len(b)); return c,at,n
def heur(body): return next(n for n in range(len(body)) if body[-n-4:-n or None][:4]==n.to_bytes(4,'little'))
bad=[];seen={};tot=0
def scan(proved,proofs):
    global tot
    for name,mirf,ptx in proofs:
        try: P=run.Proof(proved,name,mirf,ptx)
        except FileNotFoundError as e: print('skip',name,e); continue
        broken={f.id for f in run.to_break(P)}
        for k,(id,body) in enumerate(P.mir):
            c,at,n=function(body); h=heur(body)
            tot+=1; key=(mirf,id); seen[key]=1
            if h!=n:
                fn=[f.name for f in P.functions if f.id==id]
                bad.append((name,fn[0],'true',n,'taken',h,'MUTATED' if id in broken else 'not mutated in this proof'))
scan(root+'/out/proved',run.PROOFS+[(n,'sums/sums',n) for n in('sum_bytes','sum_words')])
print('proof-functions',tot,'distinct',len(seen)); 
for b in bad: print(*b)
