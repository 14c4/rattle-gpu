#!/usr/bin/env python3
"""Measures how many of upstream's Rattle programs rattle-ptx compiles correctly (docs/ROADMAP.md, M4).

The programs are all that upstream declares with `program_test` in tests/first_programs, tests/programs and
tests/language. Each becomes a map kernel by one mechanical edit of a copy: its `main` gets another name, and a new
function `gpu_kernel` calls it and returns the exit status that it gives. Nothing else in it changes.

usage: run.py [OUT_DIR] [--only TEXT] [--steps COUNT] [--write]     (default: out/upstream)

--only   takes the programs with TEXT in their path, and never writes results.tsv
--steps  is how many steps the simulator may take for one program (default: 2 million, about 5 seconds)
--write  writes results.tsv, in place of comparing with it

A program passes if rattle-ptx refuses nothing, ptxas accepts the PTX without a warning, and the simulated PTX gives the
status of the CPU, of Rattle's interpreter and of upstream's BUILD file, or traps where they all panic.

Needs scripts/setup.sh's environment, and build/rattle-ptx (scripts/build_rattle_ptx.sh) or RATTLE_PTX.
"""
import builtins
import collections
import concurrent.futures
import glob
import os
import re
import resource
import shutil
import subprocess
import sys
import tempfile
import time
import signal as signals

import causes

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path.insert(0, os.path.join(root, "tools"))
import ptxsim

home = os.environ.get("RATTLE_HOME", os.path.expanduser("~/.rattle"))
source = os.environ.get("RATTLE_SRC", os.path.expanduser("~/rattle-gpu-env/rattle/rattle"))
rattle = os.path.join(home, "bin", "rattle")
rattle_ptx = os.environ.get("RATTLE_PTX", os.path.join(root, "build", "rattle-ptx"))

FOLDERS = ["first_programs", "programs", "language"]
SHIPPED = ["core", "os", "access", "heap", "global", "alloc", "std"]  # with interfaces in ~/.rattle/lib
PANICKED, OVERFLOWED = 132, 133  # tests/defs.bzl: a shell's status for SIGILL and SIGTRAP
STEPS = 2_000_000  # the simulator's limit for one program without --steps, about 5 seconds
SECONDS = 120

Target = collections.namedtuple("Target", "package name given")


# ---------------------------------------------------------------- what upstream declares

class Rules(dict):
    """The names in a BUILD file. All but the rules that matter here do nothing."""
    def __missing__(self, name):
        if hasattr(builtins, name):
            return getattr(builtins, name)
        return lambda *_, **__: None


def read_package(package):
    """The programs and libraries that a package's BUILD.bazel declares."""
    folder = os.path.join(source, package)
    programs, libraries, made = [], {}, {}

    def genrule(name, outs, cmd, **_):
        made.update({out: (outs, cmd) for out in outs})

    def program_test(name, **given):
        programs.append(Target(package, name, given))

    def rattle_library(name, **given):
        libraries[name] = Target(package, name, given)

    def files(include, exclude=(), **_):
        found = {os.path.relpath(p, folder) for i in include for p in glob.glob(f"{folder}/{i}", recursive=True)}
        return sorted(found - set(exclude))

    path = os.path.join(folder, "BUILD.bazel")
    rules = Rules(program_test=program_test, rattle_library=rattle_library, genrule=genrule, glob=files,
                  PANICKED=PANICKED, OVERFLOWED=OVERFLOWED)
    exec(compile(open(path).read(), path, "exec"), rules)
    return programs, libraries, made


def root_file(target, stem):
    given = target.given.get("root")
    for name in [given] if given else [f"src/{stem}.rs", f"src/{stem}.rt"]:
        if os.path.exists(os.path.join(source, target.package, name)):
            return name
    sys.exit(f"run.py: no root for {target.package}:{target.name}")


def all_programs():
    """Each program once: some are declared again, to build the same source with other options."""
    found, seen = [], set()
    for folder in FOLDERS:
        for path in sorted(glob.glob(f"{source}/tests/{folder}/**/BUILD.bazel", recursive=True)):
            for target in read_package(os.path.relpath(os.path.dirname(path), source))[0]:
                file = os.path.join(target.package, root_file(target, "main"))
                if file not in seen:
                    seen.add(file)
                    found.append(target)
    return found


def library(label, package):
    """The library with a label such as //library/std, //tests/a/b:c or :c."""
    where, _, name = label.partition(":")
    where = where.removeprefix("//") or package
    name = name or os.path.basename(where)
    if where == f"library/{name}" and name in SHIPPED:
        return Target(where, name, {})
    return read_package(where)[1][name]


def dependencies(target):
    found = [library(label, target.package) for label in target.given.get("deps") or []]
    if target.given.get("uses_core", True) and not any(d.package == "library/core" for d in found):
        found.insert(0, Target("library/core", "core", {}))
    return found


SHIPPED_BELOW = {"core": [], "os": ["core"], "access": ["core", "os"], "heap": ["core", "os", "access"],
                 "global": ["core"], "alloc": ["core", "global"],
                 "std": ["core", "os", "access", "heap", "global", "alloc"]}


def below(target):
    """All the crates below one, dependencies first."""
    order = []

    def visit(crate):
        if crate.name in [c.name for c in order]:
            return
        if crate.package.startswith("library/") and crate.name in SHIPPED:
            for name in SHIPPED_BELOW[crate.name]:
                visit(Target(f"library/{name}", name, {}))
        else:
            for dependency in dependencies(crate):
                visit(dependency)
        order.append(crate)

    for dependency in dependencies(target):
        visit(dependency)
    return order


def is_library(crate):
    return crate.package.startswith("library/")


# ---------------------------------------------------------------- running tools

class Failed(Exception):
    pass


def tool(*command, **options):
    done = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=SECONDS, **options)
    if done.returncode:
        raise Failed(f"{os.path.basename(command[0])} {command[1]}: {(done.stderr or done.stdout).strip()}")
    return done.stdout


def first_line(error):
    """One line for the table, with no path of this machine."""
    lines = str(error).split("\n")
    return re.sub(r"/\S*/", "", lines[0]).strip()[:200]


def crate_words(crate, crates):
    libraries = [c.name for c in crates + [crate] if is_library(c)]
    words = ["--crate-name", crate.name, "--library-crates", ",".join(libraries)]
    for name, value in crate.given.get("crate_env", {}).items():
        words += ["--env", f"{crate.name}/{name}={value}"]
    return words


def interface(crate, out):
    if crate.name in SHIPPED:
        return f"{home}/lib/{crate.name}.rti", f"{home}/lib/{crate.name}.rtc"
    return f"{out}/{crate.name}.rti", f"{out}/{crate.name}.rtc"


def make_mir(crate, file, out):
    """The same step as upstream's _run_source_step."""
    words = crate_words(crate, below(crate))
    for dependency in dependencies(crate):
        words += ["--interface", interface(dependency, out)[0]]
        if crate.given.get("const_eval"):
            words += ["--codegen-interface", interface(dependency, out)[1]]
    tool(rattle, "mir", *words, "--output", f"{out}/{crate.name}.rtm", file)


def make_interface(crate, file, out):
    words = crate_words(crate, below(crate))
    for dependency in dependencies(crate):
        for option, path in zip(("--interface", "--codegen-interface"), interface(dependency, out)):
            words += [option, path]
    tool(rattle, "interface", *words, "--output", f"{out}/{crate.name}.rti", "--codegen-output", f"{out}/{crate.name}.rtc", file)


def make_shipped(out):
    """The standard library's MIR, once for all the programs, as scripts/make_kernel.sh makes it."""
    os.makedirs(out, exist_ok=True)
    for name in SHIPPED:
        words = []
        for lower in SHIPPED_BELOW[name]:
            words += ["--interface", f"{home}/lib/{lower}.rti", "--codegen-interface", f"{home}/lib/{lower}.rtc"]
        tool(rattle, "mir", "--library-crates", ",".join(SHIPPED), "--crate-name", name, "--output", f"{out}/{name}.rtm",
             *words, f"{source}/library/{name}/src/lib.rt")


# ---------------------------------------------------------------- from a program to a kernel

# What the kernel returns: what `main`'s result would make the program exit with (library/std/src/process.rt).
RETURNS = {
    "u8": "upstream_main()",
    "": "{ upstream_main(); 0 }",
    "ExitCode": "unsafe { core::mem::transmute::<std::process::ExitCode, u8>(upstream_main()) }",
    "Result": "match upstream_main() { Ok(_) => 0, Err(_) => 1 }",
    "io::Result<ExitCode>": "match upstream_main() { Ok(code) => unsafe { core::mem::transmute::<std::process::ExitCode, u8>(code) }, Err(_) => 1 }",
}


def convert(text):
    """The program with its `main` renamed and a kernel added, and `main`'s result type."""
    found = list(re.finditer(r"(?m)^fn main\b", text))
    if len(found) != 1:
        raise Failed(f"{len(found)} functions named main at the root")
    at = found[0]
    header = text[at.start():text.index("{", at.end())] if "{" in text[at.end():] else text[at.start():]
    result = re.match(r"fn main(?:<[^>]*>)?\(\)\s*(?:->\s*(.+?))?\s*(?:$|\n|where|ensures|requires)", header, re.S)
    if not result:
        raise Failed("main has a signature that this script doesn't know")
    kind = (result.group(1) or "").strip()
    body = RETURNS.get(kind) or (RETURNS["Result"] if re.match(r"(io::)?Result<\(\),?", kind) else None)
    if body is None:
        raise Failed(f"main returns {kind}")
    text = text[:at.start()] + "fn upstream_main" + text[at.end():]
    # Upstream refuses a call of `main` itself.
    text += f"\n\npub fn gpu_kernel(_context: &u32, _index: u32) -> u8 {{\n    {body}\n}}\n"
    text += "\nfn main() -> u8 {\n    gpu_kernel(&0, 0)\n}\n"
    return text, kind


def prepare(target, out):
    """Copies the package, so that the root's modules and included files stay beside it, and edits the root."""
    copy = os.path.join(out, "source")
    shutil.copytree(os.path.join(source, target.package), copy)
    file = os.path.join(copy, root_file(target, "main"))
    text, kind = convert(open(file).read())
    with open(file, "w") as edited:
        edited.write(text)
    return file, kind


def checks_itself(target, kind):
    """Whether a wrong answer inside the program could show: it returns something, or can panic on its own account."""
    if kind == "u8" or "ExitCode" in kind:
        return True
    for crate in [target] + [c for c in below(target) if not is_library(c)]:
        for path in glob.glob(f"{source}/{crate.package}/**/*.r[st]", recursive=True):
            if re.search(r"\bassert|\bdebug_assert|\bpanic!|\bunreachable!|\.unwrap\(|\.expect\(|\babort\(", open(path).read()):
                return True
    return False


# ---------------------------------------------------------------- the answers

def data_file(target, name, out):
    """A file that the test gives the program or compares with. A genrule makes a few."""
    path = os.path.join(source, target.package, name)
    if os.path.exists(path):
        return path
    outs, command = read_package(target.package)[2][name]
    for each in outs:
        command = command.replace(f"$(location {each})", f"{out}/{each}")
    subprocess.run(["bash", "-c", command], check=True)
    return os.path.join(out, name)


def run_program(command, stdin, stdout, signal, **options):
    """Gives a shell's status. As in upstream's defs.bzl, a program that waits for a signal gets it once it has printed."""
    with subprocess.Popen(command, stdin=stdin, stdout=stdout, stderr=subprocess.DEVNULL, **options) as process:
        try:
            end = time.monotonic() + SECONDS
            while signal and process.poll() is None and not os.path.getsize(stdout.name) and time.monotonic() < end:
                time.sleep(0.01)
            if signal:
                process.send_signal(getattr(signals, "SIG" + signal))
            status = process.wait(SECONDS)
        except subprocess.TimeoutExpired:
            process.kill()
            raise
    return status if status >= 0 else 128 - status


def on_cpu(target, file, out):
    """Runs the converted program on the CPU, as upstream's program_test runs the original. Gives a shell's status."""
    crates = sorted(below(target), key=lambda crate: crate.name not in SHIPPED)  # those already built come first
    # `build` takes the crates' names and options once for all.
    words = ["--library-crates", ",".join(c.name for c in crates if is_library(c))]
    for name, value in target.given.get("crate_env", {}).items():
        words += ["--env", f"{target.name}/{name}={value}"]
    for crate in crates:
        if crate.name in SHIPPED:
            words.append(f"{crate.name}={home}/lib/{crate.name}.rti")
        else:
            path = os.path.join(source, crate.package, root_file(crate, "lib"))
            words.append(",".join([f"{crate.name}={path}"] + [d.name for d in dependencies(crate)]))
    words.append(",".join([f"{target.name}={file}"] + [d.name for d in dependencies(target)]))
    if target.given.get("loopback"):
        raise Failed("it needs a network of its own")  # upstream runs it only when named, too
    tool(rattle, "build", "--unproved", "--crate-name", target.name, "--output", f"{out}/cpu", *words)
    given = target.given
    stack = (8 << 20, resource.getrlimit(resource.RLIMIT_STACK)[1])
    with tempfile.TemporaryDirectory(dir=out) as scratch, open(f"{out}/printed", "wb") as printed, \
            open(data_file(target, given["input"], out) if given.get("input") else os.devnull, "rb") as stdin:
        status = run_program([f"{out}/cpu", *(given.get("arguments") or [scratch])], stdin, printed, given.get("signal"),
                             env={**os.environ, **given.get("variables", {})}, cwd=scratch,
                             preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_STACK, stack))
    if given.get("output"):
        if open(data_file(target, given["output"], out), "rb").read() != open(f"{out}/printed", "rb").read():
            raise Failed("the converted program prints something else than upstream expects")
    return status


def interpreted(target, mir, out):
    subprocess.run([rattle, "interpret", "--max-interpreted-steps", "1000000000", *crate_words(target, below(target)),
                    "--output", f"{out}/interpreted", *mir], capture_output=True, timeout=SECONDS)
    outcome = open(f"{out}/interpreted").readline().strip()
    if outcome.startswith("aborted"):
        return "panic"
    return int(outcome.removeprefix("returned "))


def simulated(ptx, limit):
    """The kernel's answer, how many steps it took, and how many of the file's functions ran."""
    machine = ptxsim.Machine(*ptxsim.parse(ptx))
    machine.limit = limit
    dump = ptxsim.read_dump("kernel gpu_kernel 1 u8\ncontext 10000 4\n00000000\nresults 00\n")
    machine.memory.write(*dump.regions[0])
    ran, original = set(), machine.run

    def run(name, args):
        ran.add(name)
        return original(name, args)

    machine.run = run
    try:
        answer = ptxsim.run_entry(machine, dump, [0])[0]
    except ptxsim.Trap as trap:
        # A `trap` that rattle-ptx wrote is a panic. Any other is the simulator's complaint about the PTX.
        answer = "panic" if str(trap).startswith("trap in ") else str(trap)
    return answer, machine.steps, len(ran), len(machine.functions)


def measure(target, out, shipped, limit):
    """One line of the table: the outcome, and what is behind it."""
    label = target.package.removeprefix("tests/")
    if os.path.basename(label) != target.name:
        label += ":" + target.name
    target = target._replace(name=re.sub(r"\W", "_", target.name))
    folder = os.path.join(out, "programs", re.sub(r"\W", "_", label))
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    want = target.given.get("status", 0)
    want = "panic" if want in (PANICKED, OVERFLOWED) else want
    started = time.monotonic()
    row = dict(program=label, outcome="", detail="", refusals=[], note="")

    def ends(outcome, detail=""):
        row.update(outcome=outcome, detail=detail, seconds=time.monotonic() - started)
        return row

    try:
        file, kind = prepare(target, folder)
        for crate in below(target):
            if crate.name not in SHIPPED:
                path = os.path.join(source, crate.package, root_file(crate, "lib"))
                make_interface(crate, path, folder)
                make_mir(crate, path, folder)
        make_mir(target, file, folder)
    except Failed as error:
        return ends("not converted", first_line(error))

    # The converted program has to do on the CPU what upstream expects of the original.
    try:
        cpu = on_cpu(target, file, folder)
        cpu = "panic" if cpu in (PANICKED, OVERFLOWED) else cpu
        if cpu != want:
            row["note"] = f"the CPU gives {cpu}, and upstream expects {want}"
    except (Failed, subprocess.TimeoutExpired) as error:
        cpu = None
        row["note"] = "no answer from the CPU: " + first_line(error)

    mir = [f"{folder}/{target.name}.rtm"]
    mir += [f"{shipped if c.name in SHIPPED else folder}/{c.name}.rtm" for c in reversed(below(target))]
    ptx = f"{folder}/kernel.ptx"
    try:
        done = subprocess.run([rattle_ptx, "--kernel", f"{target.name}::gpu_kernel", "--entry", "gpu_kernel", "--output", ptx, *mir],
                              capture_output=True, text=True, errors="replace", timeout=SECONDS)
    except subprocess.TimeoutExpired:
        return ends("rattle-ptx failed", "no end after two minutes")
    row["refusals"] = re.findall(r"(?m)^  unsupported: (.*)$", done.stderr)
    if row["refusals"]:
        row["causes"], row["constructs"] = causes.of(row["refusals"], mir, ptx)
        return ends("refused")
    if done.returncode:
        return ends("rattle-ptx failed", first_line(done.stderr.strip() or f"status {done.returncode}"))
    for arch in ("sm_75", "sm_89"):
        done = subprocess.run(["ptxas", f"-arch={arch}", ptx, "-o", f"{folder}/kernel.cubin"], capture_output=True, text=True)
        if done.returncode or done.stdout or done.stderr:
            return ends("ptxas", f"{arch}: " + first_line(done.stderr or done.stdout))
    if cpu is None:
        return ends("no reference", row["note"])
    answers = {"upstream": want, "cpu": cpu, "interpreter": interpreted(target, mir, folder)}
    answers["simulated"], steps, ran, functions = simulated(ptx, limit)
    text = ", ".join(f"{who} {answer}" for who, answer in answers.items())
    text += f"; {steps} steps, {ran} of {functions} functions ran"
    if str(answers["simulated"]).startswith("too many steps"):
        return ends("not finished", text)
    if answers["simulated"] != cpu:
        return ends("WRONG", text)
    if len(set(answers.values())) != 1:
        return ends("no reference", text)
    return ends("pass" if checks_itself(target, kind) else "weak pass", text)


# ---------------------------------------------------------------- the report

ORDER = ["pass", "weak pass", "WRONG", "refused", "ptxas", "rattle-ptx failed", "not finished", "no reference", "not converted"]


def table(rows):
    lines = ["program\toutcome\trefused for\tdetail"]
    for row in rows:
        detail = "; ".join(filter(None, [row["detail"], row["note"] if row["note"] not in row["detail"] else ""]))
        lines.append("\t".join([row["program"], row["outcome"], "; ".join(row.get("causes", [])), detail]))
    return "\n".join(lines) + "\n"


def summary(rows):
    print("\noutcome            " + "".join(f"{folder:>16}" for folder in FOLDERS) + f"{'all':>8}")
    for outcome in ORDER:
        counts = [sum(r["outcome"] == outcome and r["program"].startswith(folder + "/") for r in rows) for folder in FOLDERS]
        print(f"{outcome:19}" + "".join(f"{count:16}" for count in counts) + f"{sum(counts):8}")
    print(f"{'all':19}" + "".join(f"{sum(r['program'].startswith(f + '/') for r in rows):16}" for f in FOLDERS) + f"{len(rows):8}")
    causes.summary([r for r in rows if r["outcome"] == "refused"])


def main():
    arguments = sys.argv[1:]
    only = arguments.pop(arguments.index("--only") + 1) if "--only" in arguments else ""
    limit = int(arguments.pop(arguments.index("--steps") + 1)) if "--steps" in arguments else STEPS
    options = {a for a in arguments if a.startswith("--")}
    given = [a for a in arguments if not a.startswith("--")]
    if options - {"--only", "--steps", "--write"} or len(given) > 1:
        sys.exit(__doc__)
    out = os.path.abspath(given[0]) if given else os.path.join(root, "out", "upstream")
    shipped = os.path.join(out, "library")
    make_shipped(shipped)
    subprocess.run([os.path.join(root, "tools", "mirdump", "build.sh")], check=True, capture_output=True)
    programs = [p for p in all_programs() if only in f"{p.package}:{p.name}"]
    rows = []
    with concurrent.futures.ProcessPoolExecutor(os.cpu_count()) as pool:
        for row in pool.map(measure, programs, [out] * len(programs), [shipped] * len(programs), [limit] * len(programs)):
            rows.append(row)
            if row["outcome"] == "WRONG":
                print(f"WRONG: {row['program']}: {row['detail']}", flush=True)
    summary(rows)
    found = table(rows)
    with open(os.path.join(out, "results.tsv"), "w") as file:
        file.write(found)
    with open(os.path.join(out, "seconds.txt"), "w") as file:
        file.writelines(f"{row['seconds']:.1f}\t{row['program']}\n" for row in sorted(rows, key=lambda r: -r["seconds"]))
    with open(os.path.join(out, "refusals.txt"), "w") as file:
        for row in rows:
            file.writelines(f"{row['program']}\t{refusal}\n" for refusal in row["refusals"])
    committed = os.path.join(here, "results.tsv")
    if only:
        return
    if "--write" in options:
        with open(committed, "w") as file:
            file.write(found)
    elif not os.path.exists(committed) or open(committed).read() != found:
        sys.exit(f"\nresults.tsv differs from {out}/results.tsv")
    if any(row["outcome"] == "WRONG" for row in rows):
        sys.exit(1)


if __name__ == "__main__":
    main()
