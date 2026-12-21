# Recursion cycles, 128-bit uses, generic calls and statics reached from a function.  usage: detail.py DIR FUNCTION_NAME
import re, sys, glob, collections
import os
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'closure.py')).read().split("root = ")[0])
root = [h for h,(n,_) in funcs.items() if n == sys.argv[2]][0]
seen=set(); order=[]; st=[root]; edges=collections.defaultdict(set)
while st:
    h=st.pop()
    if h in seen: continue
    seen.add(h); order.append(h)
    for c in re.findall(r'Function\(ItemId \{ hash: (\d+) \}', '\n'.join(funcs[h][1])):
        if c in funcs: edges[h].add(c); st.append(c)
# cycles via DFS
def cycles():
    res=[]; color={}
    def dfs(u,path):
        color[u]=1; path.append(u)
        for v in edges[u]:
            if color.get(v)==1: res.append([funcs[x][0] for x in path[path.index(v):]])
            elif v not in color: dfs(v,path)
        path.pop(); color[u]=2
    dfs(root,[]); return res
print('recursion cycles:', cycles())
print('\n128-bit uses:')
for h in order:
    n,b=funcs[h]
    hits=[l.strip() for l in b if 'U128' in l or 'I128' in l]
    if hits: print(' ', n, len(hits)); [print('     ', x[:160]) for x in hits[:6]]
print('\ngeneric calls (with type arguments):')
for h in order:
    for l in funcs[h][1]:
        m=re.search(r'Function\(ItemId \{ hash: (\d+) \}, \[(.+?)\]\)', l)
        if m and m.group(2): print('  ', funcs[h][0], '->', names.get(m.group(1)), m.group(2))
print('\nstatics, Unreachable, SizeOf, ChooseBits samples:')
for h in order:
    for l in funcs[h][1]:
        if any(k in l for k in ('StaticPointer','Unreachable','SizeOf','ConstValue')): print('  ', funcs[h][0], '|', l.strip()[:150])
print()
for h in order:
    for l in funcs[h][1]:
        if 'ChooseBits' in l or 'RoundingCast' in l: print('  sample', funcs[h][0], '|', l.strip()[:150]); break
