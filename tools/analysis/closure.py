# Walks the call graph from a function through dumped MIR (out/mirdump output, *.mir.txt) and lists what it reaches.
# usage: closure.py DIR_OF_MIR_TXT FUNCTION_NAME     (e.g. plain_gpu::pixel_kernel)
import re, sys, glob, collections
d = sys.argv[1]
funcs = {}   # hash -> (name, lines)
names = {}
for f in glob.glob(d + '/*.mir.txt'):
    cur = None
    lines = open(f).read().split('\n')
    i = 0
    while i < len(lines):
        m = re.match(r'@id ItemId \{ hash: (\d+) \}', lines[i])
        if m:
            h = m.group(1); name = lines[i+1]; body = []
            i += 2
            while i < len(lines) and lines[i].startswith('  '):
                body.append(lines[i]); i += 1
            funcs[h] = (name, body); names[h] = name
            continue
        m = re.match(r'declaration (\S+) ItemId \{ hash: (\d+) \}', lines[i])
        if m: names[m.group(2)] = m.group(1)
        i += 1
root = [h for h,(n,_) in funcs.items() if n == sys.argv[2]][0]
seen = {}; order = []; stack = [(root, None)]
missing = collections.Counter(); methods = collections.Counter(); indirect = []
while stack:
    h, parent = stack.pop()
    if h in seen: continue
    seen[h] = parent; order.append(h)
    name, body = funcs[h]
    text = '\n'.join(body)
    for c in re.findall(r'Function\(ItemId \{ hash: (\d+) \}', text):
        if c in funcs: stack.append((c, h))
        else: missing[names.get(c, c)] += 1
    for m in re.findall(r'Method\(([^\n]{0,160})', text):
        methods[(name, m)] += 1
    if 'Indirect' in text: indirect.append(name)
print('reachable functions:', len(order))
for h in order: print('  ', funcs[h][0])
print('\nnot found (no body in these files):'); [print('  ', k, v) for k, v in missing.most_common()]
print('\nmethod calls (through a witness):', sum(methods.values()))
for (n, m), v in list(methods.items())[:40]: print('  ', n, '::', m[:150])
print('\nindirect calls in:', indirect)
# constructs
stmt = collections.Counter(); rv = collections.Counter(); ops = collections.Counter(); intr = collections.Counter(); tys = collections.Counter()
for h in order:
    for l in funcs[h][1]:
        s = l.strip()
        k = re.match(r'([A-Za-z]+)', s)
        if k: stmt[k.group(1)] += 1
        for r in re.findall(r'Assign\(\d+, ([A-Za-z]+)', s): rv[r] += 1
        for o in re.findall(r'(?:Binary|Unary)\(([A-Za-z]+\([A-Za-z]*\)|[A-Za-z]+)', s): ops[o] += 1
        for t in re.findall(r'Intrinsic\(([A-Za-z]+(?:\([^)]*\))?)', s): intr[t] += 1
        for t in re.findall(r'(Float\(\w+\)|Int\(\w+\)|Usize|Isize|Simd|Bool|RawPointer|NonNull)', s): tys[t] += 1
print('\nstatement kinds:', dict(stmt.most_common()))
print('\nrvalue kinds:', dict(rv.most_common()))
print('\noperators:', dict(ops.most_common()))
print('\nintrinsics:', dict(intr.most_common()))
print('\ntypes mentioned:', dict(tys.most_common()))
