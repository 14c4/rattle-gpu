import subprocess,sys
def sh(*a): return subprocess.run(a,capture_output=True,text=True).stdout
def f(c,p): return sh('git','show',f'{c}:{p}').splitlines()
ms=sh('git','log','--merges','--since=2026-12-25 23:00','--format=%h','d238534').split()
for m in ms:
    ps=sh('git','log','-1','--format=%P',m).split()
    if len(ps)!=2: continue
    mb=sh('git','merge-base',*ps).strip()
    files=set(sh('git','diff','--name-only',mb,ps[0]).split())&set(sh('git','diff','--name-only',mb,ps[1]).split())
    for p in sorted(files):
        if p.startswith('website') : continue
        b=set(f(mb,p)); r=set(f(m,p)); A,B=f(ps[0],p),f(ps[1],p)
        for who,x,o in (('p1',A,B),('p2',B,A)):
            lost=[l for l in x if l.strip() and l not in b and l not in r]
            for l in lost: print(m,p,who,'LOST-ADD',l[:260])
        new=[l for l in f(m,p) if l.strip() and l not in set(A) and l not in set(B)]
        for l in new: print(m,p,'NEW',l[:260])
