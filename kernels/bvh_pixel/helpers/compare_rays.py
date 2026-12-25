#!/usr/bin/env python3
"""Sends each ray of some pixels of `town` down a tree and through the loop on the CPU, and counts the same answers, ties and other times.

usage: compare_rays.py [KERNEL...]     a kernel of experiments/bvh_speed that kernel/narrow.rt has (default: tree_4), after its build.py. Half a minute

`tie` is another thing at the same time, which is fine. `time` would be a mistake, and `full` is a ray that the stack was too small for.
"""
import sys,os,subprocess,hashlib; root=os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))); sys.path.insert(0,root+'/experiments/bvh_speed'); sys.dont_write_bytecode=True
import build,shutil
from concurrent.futures import ThreadPoolExecutor
real=build.work; top=root+'/out/bvh_pixel/rays'
def one(job):
    w,d=job; at=f'{top}/{w}'; shutil.rmtree(at,ignore_errors=True); os.makedirs(at)
    shutil.copytree(f'{real}/{w}/single',f'{at}/single')
    build.change(f'{at}/single/src/search.rt',("    if !tree.walk(rays, wanted, stack) {",'''    let start = *rays;
    let mut other = start;
    cast(solids, &mut other, wanted);
    let is_whole = tree.walk(rays, wanted, stack);
    let (a, b) = (rays.t.get(0), other.t.get(0));
    let what = if let Wanted::Any = wanted { "shadow" } else { "first" };
    if a.to_bits() != b.to_bits() {
        eprintln!("time {} tree {} loop {} {} {}", what, a, b, rays.thing.one(), other.thing.one());
    } else if rays.thing.one() != other.thing.one() {
        eprintln!("tie {}", what);
    } else {
        eprintln!("same {}", what);
    }
    if !is_whole {
        eprintln!("full {}", what);'''))
    crates=build.crates_of(w); b=f'{real}/base'; h=build.here; crates['single']=(f'{at}/single/src/lib.rt',crates['single'][1])
    crates["scenes"]=(f"{b}/scenes/src/lib.rt",["optics"]); uses=["optics","lanes","single"]
    crates["branches"]=(f"{h}/{build.KERNELS[w][1]}_branches.rs",uses); crates["builder"]=(f"{h}/narrow_builder.rs",[*uses,"branches"]); crates["dump"]=(f"{h}/dump.rs",["optics","scenes","single","builder"])
    build.run([f"{build.home}/bin/rattle","build","--unproved","--crate-name","dump","--output",f"{at}/dump","--library-crates",",".join(build.library),*(f"{n}={build.home}/lib/{n}.rti" for n in build.library),*(f"{n}={p},{','.join(['core','std',*q])}" for n,(p,q) in crates.items())])
    ps=[subprocess.Popen([f'{at}/dump','pixels','town','64','48',str(k),'24'],stdout=subprocess.DEVNULL,stderr=open(f'{at}/err{k}','w')) for k in range(4)]
    [p.wait() for p in ps]
    from collections import Counter
    c=Counter(); odd=[]
    for k in range(4):
        for l in open(f'{at}/err{k}'):
            f=l.split(); c[f[0],f[1]]+=1
            if f[0]=='time': odd.append(l.strip())
    return f'{w}: {dict(c)}\n   '+'\n   '.join(odd[:6])
for w in sys.argv[1:] or ['tree_4']: print(one((w,64)),flush=True)
