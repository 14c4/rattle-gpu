#!/usr/bin/env python3
"""Compiles kernels from the MIR that a verdict covers, and checks that breaking them loses the verdict.

Proves kernels/double, and the ray tracer's pixel kernel in a program of its own, by way of scripts/prove.py. Then:
  - rattle-ptx compiles both from the verdicts' MIR
  - the pixel kernel's PTX has to equal the given one, which `rattle mir` and no proof led to
  - `double`'s PTX is simulated, and has to give context * index. For 1,024 indices it has to give the CPU's bytes too,
    and with those it has to be what golden/proved holds for the GPU (scripts/gpu_test.sh)
  - with a wrong body or a false clause, neither may get a verdict
  - rattle-ptx has to refuse a crate's unproved MIR in place of a verdict's

usage: run.py PIXEL.ptx OUT_DIR [--update-golden]        (after scripts/make_kernel.sh; about a minute)

Needs scripts/setup.sh's environment, and build/rattle-ptx (or RATTLE_PTX).
"""
import concurrent.futures
import os
import re
import shutil
import struct
import subprocess
import sys

root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(root, "tools"))
import ptxsim

upstream = os.path.join(os.environ.get("RATTLE_SRC", os.path.expanduser("~/rattle-gpu-env/rattle/rattle")), "examples", "ray_tracer")
rattle_ptx = os.environ.get("RATTLE_PTX", os.path.join(root, "build", "rattle-ptx"))


LIBRARIES = ["core", "os", "access", "heap", "global", "alloc", "std"]
# Prints a dump (tools/ptxsim.py, class Dump) of what this machine gives.
DUMP = """fn main() {
    let context: u32 = 0xfffffffe;
    print!("kernel double 1024 u64\\ncontext 10000 4\\n");
    for byte in context.to_le_bytes() {
        print!("{:02x}", byte);
    }
    print!("\\nresults ");
    for index in 0..1024 {
        for byte in double(&context, index).to_le_bytes() {
            print!("{:02x}", byte);
        }
    }
    println!();
}
"""


def on_cpu(folder):
    """The dump of `double`, with another `main`, run on this machine."""
    shutil.copytree(f"{root}/kernels/double", folder)
    path = f"{folder}/src/main.rt"
    text = open(path).read()
    with open(path, "w") as file:
        file.write(text[:text.index("fn main()")] + DUMP)
    home = os.environ.get("RATTLE_HOME", os.path.expanduser("~/.rattle"))
    library = [f"{c}={home}/lib/{c}.rti" for c in LIBRARIES]
    subprocess.run([f"{home}/bin/rattle", "build", "--unproved", "--crate-name", "double", "--output", f"{folder}/cpu",
                    "--library-crates", ",".join(LIBRARIES), *library, "double=src/main.rt,core,std"],
                   cwd=folder, capture_output=True, check=True)
    return subprocess.run([f"{folder}/cpu"], capture_output=True, text=True, check=True).stdout


def edit(path, old, new):
    text = open(path).read()
    assert text.count(old) == 1, (path, old)
    with open(path, "w") as file:
        file.write(text.replace(old, new))


def crates(folder):
    """Copies the ray tracer's crates, and adds the kernel to `plain`, as `plain_gpu`."""
    for name, copy in (("optics", "optics"), ("lemmas", "lemmas"), ("plain", "plain_gpu")):
        shutil.copytree(f"{upstream}/{name}", f"{folder}/{copy}")
    for place, _, names in os.walk(f"{folder}/plain_gpu"):
        for name in names:
            path = os.path.join(place, name)
            text = open(path).read()
            with open(path, "w") as file:
                file.write(re.sub(r"\bRattle\.plain\.", "Rattle.plain_gpu.", text))
    with open(f"{folder}/plain_gpu/src/lib.rt", "a") as file:
        file.write(open(f"{root}/kernels/plain_gpu/pixel_kernel.rt").read())
    return [f"optics={folder}/optics", f"lemmas={folder}/lemmas,optics", f"plain_gpu={folder}/plain_gpu,optics,lemmas",
            f"pixel_program={root}/kernels/plain_gpu/program,optics,lemmas,plain_gpu"]


def prove(out, words):
    env = dict(os.environ, THREADS="1")
    return subprocess.run([sys.executable, f"{root}/scripts/prove.py", out, *words], capture_output=True, text=True, env=env)


def main():
    update = "--update-golden" in sys.argv
    if update:
        sys.argv.remove("--update-golden")
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    given, out = sys.argv[1], os.path.abspath(sys.argv[2])
    if os.path.isdir(f"{out}/crates"):
        shutil.rmtree(f"{out}/crates")
    bad = 0

    def say(what, ok, more=""):
        nonlocal bad
        bad += not ok
        print(f"  {what}: " + ("ok" if ok else f"WRONG\n{more}"), flush=True)

    def compile_verdict(kernel, entry, mir):
        done = subprocess.run([rattle_ptx, "--kernel", kernel, "--entry", entry, "--output", f"{out}/{entry}.ptx",
                               "--verdict", mir], capture_output=True, text=True)
        return done.returncode == 0, done.stdout + done.stderr

    jobs = {"pixel": crates(f"{out}/crates/pixel"), "double": [f"double={root}/kernels/double"]}
    # The same crates, each with one thing wrong.
    jobs["double, wrong body"] = [f"double={out}/crates/double"]
    shutil.copytree(f"{root}/kernels/double", f"{out}/crates/double")
    edit(f"{out}/crates/double/src/main.rt", "index as u64\n", "index as u64 + 1\n")
    jobs["pixel, wrong body"] = crates(f"{out}/crates/body")
    edit(f"{out}/crates/body/plain_gpu/src/picture.rt", "for throw in 0..THROWS", "for throw in 1..THROWS")
    jobs["pixel, false clause"] = crates(f"{out}/crates/clause")
    edit(f"{out}/crates/clause/plain_gpu/src/lib.rt", "scene.now lines.throws at }", "scene.now lines.throws (at + 1) }")

    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        running = {name: pool.submit(prove, f"{out}/{name.replace(', ', '_').replace(' ', '_')}", words) for name, words in jobs.items()}
        done = {name: job.result() for name, job in running.items()}
    for name in ("pixel", "double"):
        report = done[name].stdout + done[name].stderr
        say(f"{name}: a verdict with no axioms", done[name].returncode == 0 and "with no axioms" in report, report)
    for name, crate, goal in (("double, wrong body", "double", "`double` has goals"),
                              ("pixel, wrong body", "plain_gpu", "picture-impl-Tracer-pixel-loop-throw-init"),
                              ("pixel, false clause", "plain_gpu", "`pixel_kernel` has goals")):
        report = done[name].stdout + done[name].stderr
        say(f"{name}: no verdict", done[name].returncode == 1 and f"{crate}: theorem: FAILED" in report and goal in report, report)
    if bad:
        sys.exit(1)

    right, report = compile_verdict("plain_gpu::pixel_kernel", "pixel", f"{out}/pixel/pixel_program.mir")
    say("pixel: rattle-ptx compiles the verdict's MIR", right, report)
    say(f"pixel: its PTX equals {given}", right and open(f"{out}/pixel.ptx").read() == open(given).read())

    right, report = compile_verdict("double::double", "double", f"{out}/double/double.mir")
    say("double: rattle-ptx compiles the verdict's MIR", right, report)
    if right:
        factor, indices = 0xFFFFFFFE, [0, 1, 21, 0x7FFFFFFF, 0xFFFFFFFE]
        machine = ptxsim.Machine(*ptxsim.parse(f"{out}/double.ptx"))
        dump = ptxsim.Dump()
        dump.count, dump.scalars, dump.regions = 0xFFFFFFFF, "u64", [(0x10000, struct.pack("<I", factor))]
        machine.memory.write(*dump.regions[0])
        got = struct.unpack(f"<{len(indices)}Q", ptxsim.run_entry(machine, dump, indices))
        say("double: simulated, it gives context * index", list(got) == [factor * i for i in indices], str(got))

        files = {"double.ptx": open(f"{out}/double.ptx").read(), "double.dump": on_cpu(f"{out}/crates/double_cpu")}
        dump = ptxsim.read_dump(files["double.dump"])
        machine = ptxsim.Machine(*ptxsim.parse(f"{out}/double.ptx"))
        machine.memory.write(*dump.regions[0])
        same = ptxsim.run_entry(machine, dump, range(dump.count)) == dump.results
        say(f"double: simulated, it gives the CPU's bytes for {dump.count} indices", same)
        golden = f"{root}/golden/proved"
        if update and same:
            os.makedirs(golden, exist_ok=True)
            for name, text in files.items():
                with open(f"{golden}/{name}", "w") as file:
                    file.write(text)
        for name, text in files.items():
            path = f"{golden}/{name}"
            say(f"golden/proved/{name} is current", os.path.exists(path) and open(path).read() == text,
                "if intended, --update-golden")

    unproved = f"{os.path.dirname(os.path.abspath(given))}/mir/plain_gpu.rtm"
    right, report = compile_verdict("plain_gpu::pixel_kernel", "unproved", unproved)
    say("unproved MIR in place of a verdict's: refused", not right and "is not what `rattle verdict --mir` writes" in report, report)
    print("proved kernels: " + (f"{bad} problems" if bad else "all as expected"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
