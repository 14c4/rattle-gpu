#!/usr/bin/env python3
"""Compiles the kernels of main.rs with rattle-ptx and compares four answers for every index:
the CPU's (Rattle's x86 backend), Rattle's interpreter's, the simulated PTX's, and, by way of
golden/kernels, a GPU's (launcher/gpu_run). Checks too that panics.rs traps where the CPU panics, and that
refused.rs is refused.

usage: run.py [OUT_DIR] [--update-golden]     (default: out/regen, after scripts/make_kernel.sh)

Bytes have to be equal, except that any NaN equals any other: MIR lets arithmetic give any NaN, and
x86's differs from NVIDIA's. Needs RATTLE_HOME, ptxas and Python 3.13.
"""
import concurrent.futures
import os
import re
import struct
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path.insert(0, os.path.join(root, "tools"))
import ptxsim

LIBRARIES = ["core", "os", "access", "heap", "global", "alloc", "std"]
home = os.environ.get("RATTLE_HOME", os.path.expanduser("~/.rattle"))
rattle = os.path.join(home, "bin", "rattle")
rattle_ptx = os.environ.get("RATTLE_PTX", os.path.join(root, "build", "rattle-ptx"))


def run(*command, **options):
    done = subprocess.run(command, capture_output=True, text=True, **options)
    if done.returncode:
        sys.exit(f"run.py: {os.path.basename(command[0])} {command[1]} failed:\n{done.stdout}{done.stderr}")
    return done.stdout


def make_mir(crate, source, out):
    # The path as given ends up in statics, for panics' locations, so it has to be the same everywhere.
    interfaces = []
    for c in LIBRARIES:
        interfaces += ["--interface", f"{home}/lib/{c}.rti", "--codegen-interface", f"{home}/lib/{c}.rtc"]
    run(rattle, "mir", "--library-crates", ",".join(LIBRARIES), "--crate-name", crate,
        "--output", f"{out}/mir/{crate}.rtm", *interfaces, source, cwd=here)
    return [f"{out}/mir/{c}.rtm" for c in [crate] + LIBRARIES]


def compile_kernel(crate, name, mir, ptx):
    return subprocess.run([rattle_ptx, "--kernel", f"{crate}::{name}", "--entry", name, "--output", ptx, *mir],
                          capture_output=True, text=True)


def compare(name, scalars, want, got, who):
    differing = ptxsim.differences(scalars, want, got)
    size = ptxsim.element_size(scalars)
    for at, scalar, w, g in differing[:5]:
        print(f"  {name}[{at // size}] {scalar} at byte {at % size}: {who} {g.hex()}, cpu {w.hex()}")
    return len(differing)


def simulate(ptx, dump):
    functions, statics = ptxsim.parse(ptx)
    machine = ptxsim.Machine(functions, statics)
    loaded = ptxsim.load_dump(machine, dump)
    return ptxsim.run_entry(machine, loaded, range(loaded.count))


def assemble(name, ptx, out):
    for arch in ("sm_75", "sm_89"):
        done = subprocess.run(["ptxas", f"-arch={arch}", ptx, "-o", f"{out}/{name}.cubin"], capture_output=True, text=True)
        if done.returncode or done.stdout or done.stderr:
            return f"ptxas for {arch}: {done.stdout}{done.stderr}"
    return ""


def one(name, dump, expected, interpreted, mir, out):
    """Compiles, assembles and simulates a kernel. Gives how many scalars or steps were wrong."""
    ptx, path = f"{out}/{name}.ptx", f"{out}/{name}.dump"
    with open(path, "w") as file:
        file.write(dump)
    done = compile_kernel("kernels", name, mir, ptx)
    if done.returncode:
        print(f"  {name}: rattle-ptx: {done.stdout}{done.stderr}")
        return 1
    problem = assemble(name, ptx, out)
    if problem:
        print(f"  {name}: {problem}")
        return 1
    bad = compare(name, expected.scalars, expected.results, interpreted.results, "interpreter")
    try:
        bad += compare(name, expected.scalars, expected.results, simulate(ptx, path), "simulated")
    except ptxsim.Trap as trap:
        print(f"  {name}: simulated: {trap}")
        bad += 1
    print(f"  {name}: {expected.count} indices of {expected.scalars}, " + (f"{bad} WRONG" if bad else "all equal"))
    return bad


def panics(name, mir, out):
    """Compares where a kernel of panics.rs traps with where the CPU panics. Gives how many were wrong."""
    ptx = f"{out}/{name}.panics.ptx"
    done = compile_kernel("panics", name, mir, ptx)
    if done.returncode:
        print(f"  {name}: rattle-ptx: {done.stdout}{done.stderr}")
        return 1
    problem = assemble(name, ptx, out)
    if problem:
        print(f"  {name}: {problem}")
        return 1
    functions, statics = ptxsim.parse(ptx)
    dump = ptxsim.read_dump(f"kernel {name} 8 u32\ncontext 10000 4\n05000000\nresults {'00' * 32}\n")
    said = []
    for index in range(8):
        cpu = subprocess.run([f"{out}/panics", name, str(index)], capture_output=True, text=True)
        want = "panic" if cpu.returncode and "panicked" in cpu.stderr else cpu.stdout.strip()
        machine = ptxsim.Machine(functions, statics)
        machine.memory.write(*dump.regions[0])
        try:
            got = str(int.from_bytes(ptxsim.run_entry(machine, dump, [index]), "little"))
        except ptxsim.Trap as trap:
            got = "panic" if str(trap).startswith("trap in ") else str(trap)
        said.append((want, got))
    bad = sum(want != got for want, got in said)
    if len({want == "panic" for want, _ in said}) != 2:
        print(f"  {name}: the CPU has to panic for some of 8 indices and not for others")
        bad += 1
    count = sum(want == "panic" for want, _ in said)
    print(f"  {name}: panics for {count} of 8 indices, " + (f"WRONG: (cpu, simulated) {said}" if bad else "as the CPU does"))
    return bad


def split(text):
    """Each kernel's name and dump, from what main printed."""
    return {part.split(" ", 2)[1]: part for part in re.split(r"(?m)^(?=kernel )", text) if part}


def main():
    arguments = [a for a in sys.argv[1:] if a != "--update-golden"]
    update = len(arguments) + 1 < len(sys.argv)
    regen = os.path.abspath(arguments[0]) if arguments else os.path.join(root, "out", "regen")
    out = os.path.join(regen, "kernels")
    golden = os.path.join(root, "golden", "kernels")
    os.makedirs(out, exist_ok=True)

    library = [f"{c}={home}/lib/{c}.rti" for c in LIBRARIES]
    run(rattle, "build", "--unproved", "--crate-name", "kernels", "--output", f"{out}/cpu",
        "--library-crates", ",".join(LIBRARIES), *library, "kernels=main.rs,core,std", cwd=here)
    mir = make_mir("kernels", "main.rs", regen)
    cpu = split(run(f"{out}/cpu"))
    interpreted = split(run(rattle, "interpret", "--library-crates", ",".join(LIBRARIES),
                            "--crate-name", "kernels", "--output", f"{out}/interpreted", *mir))
    if cpu.keys() != interpreted.keys():
        sys.exit("run.py: the CPU and the interpreter ran different kernels")

    bad = 0
    with concurrent.futures.ProcessPoolExecutor(os.cpu_count()) as pool:
        jobs = [pool.submit(one, name, dump, ptxsim.read_dump(dump), ptxsim.read_dump(interpreted[name]), mir, out)
                for name, dump in cpu.items()]
        mir = make_mir("panics", "panics.rs", regen)
        run(rattle, "build", "--unproved", "--crate-name", "panics", "--output", f"{out}/panics",
            "--library-crates", ",".join(LIBRARIES), *library, "panics=panics.rs,core,std", cwd=here)
        names = re.findall(r"(?m)^pub fn (\w+)", open(os.path.join(here, "panics.rs")).read())
        jobs += [pool.submit(panics, name, mir, out) for name in names]
        bad += sum(job.result() for job in jobs)

    mir = make_mir("refused", "refused.rs", regen)
    for reason, name in re.findall(r"// refused: (.*)\npub fn (\w+)", open(os.path.join(here, "refused.rs")).read()):
        done = compile_kernel("refused", name, mir, f"{out}/{name}.refused.ptx")
        right = done.returncode == 1 and reason in done.stdout + done.stderr
        print(f"  {name}: " + ("refused" if right else f"NOT REFUSED for '{reason}': {done.stdout}{done.stderr}"))
        bad += not right

    names = {f"{name}.{kind}" for name in cpu for kind in ("ptx", "dump")}
    if update and not bad:
        os.makedirs(golden, exist_ok=True)
        for file in set(os.listdir(golden)) - names:
            os.remove(os.path.join(golden, file))
        for file in names:
            with open(f"{out}/{file}") as new, open(f"{golden}/{file}", "w") as old:
                old.write(new.read())
    held = set(os.listdir(golden)) if os.path.isdir(golden) else set()
    for file in sorted(names ^ held):
        print(f"  golden/kernels/{file}: only on one side; if intended, --update-golden")
        bad += 1
    for file in sorted(names & held):
        if open(f"{out}/{file}").read() != open(f"{golden}/{file}").read():
            print(f"  golden/kernels/{file} differs; if intended, --update-golden")
            bad += 1
    print(f"kernels: {len(cpu)}, " + ("all equal" if bad == 0 else f"{bad} problems"))
    sys.exit(1 if bad or not cpu else 0)


if __name__ == "__main__":
    main()
