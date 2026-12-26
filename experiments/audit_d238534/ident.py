import sys,re; sys.dont_write_bytecode=True
root=sys.argv[1]; sys.path[:0]=[root+'/tests/refinement',root+'/tools']
import run
ok=0
for n,f,p in run.PROOFS+[(n,'sums/sums',n) for n in('sum_bytes','sum_words')]:
    P=run.Proof(root+'/out/proved',n,f,p); M=run.Mir(f'{root}/out/proved/{f}.mir')
    names={i:(nm) for nm,(i,_) in M.functions.items()}
    m=re.search(r'^    runs_kernel \S+ \S+ tables claims "(\w+)" "(\w+)"',P.text,re.M)
    if not m: continue
    fn=next(x for x in P.functions if x.name==m[2]); nm=names[fn.id]
    good = nm.split('::')[-1]==(n if n!='pixel_kernel' else 'pixel_kernel')
    ok+=good
    if not good: print('MISMATCH',n,m[1],m[2],nm)
print('entries whose callee id is the MIR function of that name:',ok)
