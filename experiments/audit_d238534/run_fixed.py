"""tests/refinement/run.py with the true size of each function's statements (region.py's header decoder)."""
import sys,re; root=sys.argv[1]
src=open(root+'/tests/refinement/run.py').read()
old="size = next(n for n in range(len(body)) if body[-n - 4:-n or None][:4] == n.to_bytes(4, \"little\"))"
assert src.count(old)==1
src=src.replace(old,"size = TRUE_SIZE(body)")
reg=open(sys.argv[2]).read(); reg=reg[reg.index('class R'):reg.index('def heur')]
src=src.replace("MOUNTS = {}\n",reg+"\ndef TRUE_SIZE(b): return function(b)[2]\n\nMOUNTS = {}\n",1)
open(root+'/tests/refinement/run_fixed.py','w').write(src)
