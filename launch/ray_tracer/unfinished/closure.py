#!/usr/bin/env python3
"""UNFINISHED: see final.py. Collects the checked files that a verdict and the closing theorem reach, for `antt-core`.

usage: closure.py BAZEL_BIN OUT_DIR MODULE...        (the modules tried: Program Rattle-one_call-crate-proofs.Closing)

This is as it was tried, and it is wrong: it takes the first file that has a module's name, and for the seven library crates it also looks in their `typing`
caches. The verdict has its own versions of those modules, such as `Rattle-os-crate-slice`. Leave "typing" out for the library.
"""
import os,re,sys
B=sys.argv[1]
def caches():
    L=[]
    for c in ["core","os","access","heap","global","alloc","std"]: L+=[f"library/{c}/{c}.{s}.cache" for s in ("contracts","theorem","typing")]
    for c in ["examples/ray_tracer/optics","examples/ray_tracer/lemmas","gpu/plain_gpu","gpu/ask"]: L+=[f"{c}/{c.split('/')[-1]}.{s}.cache" for s in ("contracts","theorem","typing")]
    return L+["gpu/one_call/one_call.theorem.cache","gpu/one_call/one_call.verdict.cache"]
where={}; imports={}
for i,c in enumerate(caches()):
    for r,_,fs in os.walk(f"{B}/{c}"):
        for f in fs:
            if not f.endswith(".oantt"): continue
            p=f"{r}/{f}"; h=open(p,"rb").read(200000); h=h[:h.find(b"--@ interface")]
            name=re.search(rb"--@ module (.*)\n",h)[1].decode()
            if name not in where: where[name]=(i,p); imports[name]=[x.decode().split(" ")[0] for x in re.findall(rb"--@ import (.*)\n",h)]
if __name__=="__main__":
    todo=sys.argv[3:]; seen=set()
    while todo:
        m=todo.pop()
        if m in seen: continue
        seen.add(m); todo+=[x for x in imports.get(m,[]) if x in where]
    size=sum(os.path.getsize(where[m][1]) for m in seen if m in where); print(len(where),len(seen),size//2**20,"MB; missing",[m for m in seen if m not in where][:5])
    out=sys.argv[2]; os.makedirs(out,exist_ok=True)
    for m in seen:
        if m in where: 
            q=f"{out}/{os.path.basename(where[m][1])}"
            if not os.path.exists(q): os.link(where[m][1],q) if os.stat(where[m][1]).st_dev==os.stat(out).st_dev else __import__("shutil").copy(where[m][1],q)
