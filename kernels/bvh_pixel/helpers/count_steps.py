#!/usr/bin/env python3
"""What a simulated pixel executes, by kind: loads and stores of the thread's frame and of the scene, and the rest.

usage: count_steps.py FILE.ptx ENTRY DUMP INDEX...     (well under a minute for a pixel of `stairs`)
A lot of traffic with the frame made the first trees slow on a GPU (E112), so compare a new kernel's with tree_4's.
"""
import sys,collections,re,os; root=os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))); sys.path.insert(0,root+'/tools'); sys.dont_write_bytecode=True
src=open(root+'/tools/ptxsim.py').read()
a="            op, _, rest = ins.rstrip(';').partition(' ')\n"; assert src.count(a)==1
src=src.replace(a,a+"            COUNT(self, name, op, rest, regs)\n").replace("if __name__ == '__main__':\n    main()","")
C=collections.Counter()
def COUNT(self,name,op,rest,regs):
    k=op.split('.')[0]
    if k in('ld','st') and '.param' not in op:
        w=re.search(r'\[(%\w+)(?:\+(-?\d+))?\]',rest)
        if w:
            x=regs.get(w[1],0); own='frame' if x>=G['LOCAL'] and not any(r[0]<=x<r[0]+len(r[1]) for r in D.regions) else 'scene'
        else: own='static'
        k=k+' '+own
    elif '.param' in op: k='param'
    elif k not in('call','bra'): k='other'
    C[k]+=1
G={'__name__':'q','COUNT':COUNT}; exec(compile(src,'q','exec'),G)
m=G['Machine'](*G['parse'](sys.argv[1])); D=G['load_dump'](m,sys.argv[3])
for i in map(int,sys.argv[4:]):
    C.clear(); got=G['run_entry'](m,D,[i],sys.argv[2]); s=G['element_size'](D.scalars); ok=got==D.results[s*i:s*i+s]
    print(sys.argv[1].split('/')[-1],i,'same' if ok else 'DIFF',sum(C.values()),dict(C.most_common()))
