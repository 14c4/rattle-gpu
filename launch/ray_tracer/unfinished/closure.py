#!/usr/bin/env python3
"""Links the checked files that a term reaches into a folder, for `antt-core`.

usage: closure.py BAZEL_BIN OUT_DIR TERM.core.antt [CACHE]

CACHE is what `antt check` left of launch/thread and launch/ray_tracer/thread, for the join. Where both have a module, it has to be the same one.

No `typing` caches: they hold other versions of modules that the verdict has.
"""
import os, re, sys
bin_dir, out, term, *cache = sys.argv[1:]
LIBRARY = ["core", "os", "access", "heap", "global", "alloc", "std"]
folders = [f"library/{c}/{c}.{s}.cache" for c in LIBRARY for s in ("contracts", "theorem")]
folders += [f"gpu/{c}/{c}.{s}.cache" for c in ("optics", "lemmas", "plain_gpu", "ask") for s in ("contracts", "theorem")]
folders += ["gpu/gpu/gpu.contracts.cache", "gpu/gpu/gpu.theorem.cache", "gpu/one_call/one_call.theorem.cache", "gpu/one_call/one_call.verdict.cache"]
folders = [f"{bin_dir}/{folder}" for folder in folders] + cache
where, imports, clash = {}, {}, []  # each module's file and hash, what it imports, and what is there in two versions
for folder in folders:
    for place, _, files in os.walk(folder):
        for file in files:
            if not file.endswith(".oantt"): continue
            path = f"{place}/{file}"
            data = open(path, "rb").read()
            head = data[:data.find(b"--@ interface")]
            name = re.search(rb"--@ module (.*)\n", head)[1].decode()
            content = re.search(rb"--@ content (.*)\n", head)
            if cache and folder == cache[0]:
                if content is None: continue  # AnTT's own notes, no module
                logic = f"{bin_dir}/bazel/checked_linux_logic/{file}"
                if os.path.exists(logic):
                    theirs = re.search(rb"--@ content (.*)\n", open(logic, "rb").read(1 << 16))
                    if theirs[1] != content[1]: clash.append((name, logic, path))
                    continue
            if name in where:
                if where[name][1] != content[1]: clash.append((name, where[name][0], path))
                continue
            where[name] = (path, content[1])
            imports[name] = [x.decode().split(" ")[0] for x in re.findall(rb"--@ (?:import|saw) (.*)\n", head)]
quoted = set(re.findall(r'"([^"]+)"', open(term).read()))
todo = {name.rsplit(".", k)[0] for name in quoted for k in (1, 2, 3)} & set(where)
seen = set()
while todo:
    name = todo.pop()
    if name in seen: continue
    seen.add(name)
    todo |= {x for x in imports[name] if x in where}
os.makedirs(out, exist_ok=True)
for name in seen:
    target = f"{out}/{os.path.basename(where[name][0])}"
    if os.path.lexists(target): os.remove(target)
    os.symlink(os.path.realpath(where[name][0]), target)
print(len(where), "modules,", len(seen), "reached,", sum(os.path.getsize(where[n][0]) for n in seen) // 2**20, "MB; two versions of", len(clash), "of them", [c[0] for c in clash if c[0] in seen or cache][:8])
