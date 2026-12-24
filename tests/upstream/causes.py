"""Groups what rattle-ptx refuses in a program by cause.

A cause is either a service that a GPU has no version of (the heap, printing, threads, files) or a
construct that rattle-ptx can't compile. The library's own allocator alone has a dozen refused constructs. So the calls
in the PTX are followed from the kernel, and what the library reaches only through a service counts as that service,
once. What the program itself gives a service to call, such as a thread's closure, counts as if the kernel called it.

rattle-ptx says no more than "this intrinsic" or "this rvalue" for some. The function's MIR, as tools/mirdump prints it,
says which.
"""
import collections
import functools
import os
import re
import subprocess

root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
mirdump = os.path.join(root, "out", "mirdump")

ATOMICS, THREADS, SYSTEM = "atomics", "threads and locks", "files, streams and system calls"
DYN, POINTERS, SIMD, LOCALS = "`dyn`", "function pointers", "SIMD", "thread locals"
LIBRARY = {"core", "os", "access", "heap", "global", "alloc", "std", "bump", "arena"}

# The first pattern that matches a function's name decides.
SERVICES = [
    ("the heap", r"(heap|global|bump)::|alloc::alloc::"),
    (LOCALS, r"os::thread_local::"),
    (THREADS, r"std::thread::|std::sync::(?!arc::)|os::(lock|thread)\b"),
    ("printing and formatting", r"(core|std)::fmt::"),
    (SYSTEM, r"os::|std::(fs|net|env|io|process|time|os|signal|rt)::"),
]

INTRINSICS = {
    "AtomicLoad": ATOMICS, "AtomicStore": ATOMICS, "Swap": ATOMICS, "CompareExchange": ATOMICS, "Fetch": ATOMICS,
    "Spawn": THREADS, "Wait": THREADS, "Wake": THREADS, "SystemCall": SYSTEM,
    "MapPages": SYSTEM, "UnmapPages": SYSTEM, "RemapPages": SYSTEM,
    "FunnelShl": "funnel shifts", "FunnelShr": "funnel shifts",
}
RVALUES = {
    "ThreadLocalPointer": LOCALS, "SizeFrom": DYN, "AlignFrom": DYN, "TablePointer": DYN,
    "FunctionPointer": POINTERS, "CFunctionPointer": POINTERS, "IsSame": "comparing types (`Any`)",
}
MESSAGES = [
    ("a static that a thread can write", "statics that a thread can write"),
    ("bulk operations", "bulk copies, fills and comparisons"),
    ("vector operations", SIMD),
    ("a static that points to another static", "statics that point to statics"),
    ("method calls through a table", DYN), ("opening a table", DYN), ("a generic argument read from a table", DYN),
    ("reading a table's constant", DYN), ("a static that holds a table", DYN),
    ("calls through a pointer", POINTERS), ("a static that holds a function", POINTERS),
    ("coroutines", "`async`"),
    ("this 128-bit operation", "128-bit division"),
    ("a trait's constant from a parameter", "a trait's constant from a parameter"),
    ("a repeat larger than this backend unrolls", "large array repeats"),
    ("a switch on a value that is not an integer of 64 bits or fewer", "a `switch` on 128 bits"),
    ("a type has no layout", "a type with no layout"),
    ("no body for", "foreign functions"),
    ("no static item", SYSTEM),  # the arguments and the environment, which the program's start leaves there
    ("this float operation", "float remainders"),
]


@functools.cache
def functions(path):
    """Each function's MIR as text, by name, with its id's hash first. Several can have the same name."""
    text = subprocess.run([mirdump, path], capture_output=True, text=True, check=True).stdout
    found = collections.defaultdict(str)
    for part in re.split(r"(?m)^@id ItemId \{ hash: (?=\d+ \}\n)", text)[1:]:
        found[part.split("\n", 2)[1]] += part
    return found


def construct(function, message, mir):
    """What a refusal is about. Empty if it only follows from another one in the same function."""
    body = "".join(functions(path).get(function, "") for path in mir)
    if message == "a local is out of range":
        return set()  # rattle-ptx gave up on the function's locals, for an alignment
    if message.startswith("a value aligned to more than 16 bytes"):
        return {SIMD if "Vector" in body else "alignments above 16 bytes"}
    if message.startswith("this intrinsic"):
        found = {INTRINSICS[name] for name in re.findall(r"Intrinsic\((\w+)", body) if name in INTRINSICS}
        return found or {"an intrinsic in " + function}
    if message.startswith("this rvalue"):
        found = {cause for name, cause in RVALUES.items() if re.search(rf"\b{name}\(", body)}
        return found or {"an rvalue in " + function}
    for start, cause in MESSAGES:
        if message.startswith(start):
            return {cause}
    return {message}


def service(function):
    return next((name for name, pattern in SERVICES if re.match(pattern, function)), None)


def call_graph(ptx, mir):
    """The PTX functions' names in the source, and whom each calls. rattle-ptx writes the file even if it refuses something.

    A refused statement's call is missing from the PTX, though rattle-ptx has compiled what it calls. The MIR has it.
    """
    names, calls = {}, {}
    for part in re.split(r"(?m)^(?=// \S+.*\n\.func)", open(ptx).read())[1:]:
        source, rest = part.split("\n", 1)
        name = re.search(r"\b(f_\w+)", rest).group(1)
        names[name] = source.removeprefix("// ")
        calls[name] = set(re.findall(r"\bcall (?:\(\w+\), )?(\w+)", rest)) - {name}
    called = set().union(*calls.values())
    for name, source in names.items():
        if name in called or source.endswith("::gpu_kernel"):
            continue
        ids = {h for path in mir for h in re.findall(r"(?m)^(\d+) \}$", functions(path).get(source, ""))}
        for caller, caller_source in names.items():
            body = "".join(functions(path).get(caller_source, "") for path in mir)
            if caller != name and any(f"Function(ItemId {{ hash: {h} }}" in body for h in ids):
                calls[caller].add(name)
    return names, calls


def of(refusals, mir, ptx):
    """The causes of a program's refusals, and the constructs behind them, whoever reaches them."""
    names, calls = call_graph(ptx, mir)
    kernel = next(name for name, source in names.items() if source.endswith("::gpu_kernel"))
    without, waiting = set(), [kernel]  # what the program needs beside the services
    entered = collections.defaultdict(set)  # what the library reaches through each service
    while waiting:
        name = waiting.pop()
        if name in without or name not in names:
            continue
        used = service(names[name])
        if not used:
            without.add(name)
            waiting.extend(calls[name])
            continue
        inside = [name]
        while inside:
            name = inside.pop()
            if name in entered[used] or name not in names:
                continue
            if names[name].split("::")[0] in LIBRARY:
                entered[used].add(name)
                inside.extend(calls[name])
            else:
                waiting.append(name)
    refused = collections.defaultdict(set)
    for refusal in set(refusals):
        function, _, message = refusal.partition(": ")
        refused[function] |= construct(function, message, mir)
    causes = set()
    for name in without:
        causes |= refused.get(names[name], set())
    reached = {names[name] for name in without}
    for used, inside in entered.items():
        if any(refused.get(names[name]) for name in inside):
            causes.add(used)
        reached |= {names[name] for name in inside}
    if unknown := refused.keys() - reached:
        raise AssertionError(f"nothing calls {unknown}")
    return sorted(causes), sorted(set().union(*refused.values()))


def summary(rows):
    """Prints how many programs each cause blocks, and how many it blocks alone."""
    print(f"\n{'cause':44}{'programs':>9}{'alone':>7}")
    anywhere = collections.Counter(cause for row in rows for cause in row["causes"])
    alone = collections.Counter(row["causes"][0] for row in rows if len(row["causes"]) == 1)
    for cause, count in sorted(anywhere.items(), key=lambda item: (-alone[item[0]], -item[1], item[0])):
        print(f"{cause:44}{count:9}{alone[cause]:7}")
    print("\nThe programs that are free once the first causes are gone, each time with the one that frees the most:")
    gone, freed = set(), 0
    while freed < len(rows):
        best = max(sorted(anywhere.keys() - gone), key=lambda c: (sum(set(r["causes"]) <= gone | {c} for r in rows), anywhere[c]))
        gone.add(best)
        freed = sum(set(row["causes"]) <= gone for row in rows)
        print(f"  {best:44}{freed:5}")
    print("\nThe commonest sets of causes:")
    for causes, count in collections.Counter(tuple(row["causes"]) for row in rows).most_common(20):
        print(f"{count:5}  {', '.join(causes)}")
    print("\nThe constructs behind them, the services' own included:")
    for cause, count in collections.Counter(c for row in rows for c in row["constructs"]).most_common():
        print(f"{count:5}  {cause}")
