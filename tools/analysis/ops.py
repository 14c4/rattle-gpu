# Every operator and cast, by type, reached from a function.  usage: ops.py DIR FUNCTION_NAME
import re, sys, collections
import os
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'closure.py')).read().split("root = ")[0])
root = [h for h,(n,_) in funcs.items() if n == sys.argv[2]][0]
seen=set(); order=[]; st=[root]
while st:
    h=st.pop()
    if h in seen: continue
    seen.add(h); order.append(h)
    for c in re.findall(r'Function\(ItemId \{ hash: (\d+) \}', '\n'.join(funcs[h][1])):
        if c in funcs: st.append(c)
pat = collections.Counter()
for h in order:
    for l in funcs[h][1]:
        for m in re.finditer(r'(RoundingCast|TruncatingCast|SaturatingCast|BitCast|Cast)\((?:(\w+), )?([A-Za-z]+\(?\w*\)?), ([A-Za-z]+\(?\w*\)?)', l):
            pat[(m.group(1), m.group(2), m.group(3), m.group(4))] += 1
        for m in re.finditer(r'(Binary|Unary)\((\w+(?:\(\w+\))?), ([A-Za-z]+(?:\(\w+\))?)', l):
            pat[(m.group(1), m.group(2), m.group(3))] += 1
        for m in re.finditer(r'MulAdd\(([^,]+), ([^,]+)', l): pat[('MulAdd', m.group(1), m.group(2))] += 1
        for m in re.finditer(r'Intrinsic\((\w+)', l): pat[('Intrinsic', m.group(1))] += 1
        if 'Switch' in l: pat[('Switch', l.strip()[:60])] += 1
for k, v in sorted(pat.items(), key=lambda x: (x[0][0], str(x[0]))): print(v, *[x for x in k if x])
