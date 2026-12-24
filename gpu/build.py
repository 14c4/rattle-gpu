#!/usr/bin/env python3
"""Proves and builds `render_gpu`, the ray tracer that launches its pixel kernel on a GPU.

usage: build.py [OUT_DIR]            (default: out/gpu; about a minute and a half on 4 cores)

Proves upstream's optics, lemmas, scenes and plain with the kernel (kernels/plain_gpu), then `gpu` and `gpu/program`, links
the program with launcher/pixel_launch.c, and gets a verdict. Writes to OUT_DIR:
  render_gpu           the program
  render_gpu.axioms    what the verdict rests on, which has to equal gpu/axioms.txt
Needs scripts/setup.sh's environment.
"""
import concurrent.futures
import os
import shutil
import subprocess
import sys

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path += [f"{root}/scripts", f"{root}/tests/proved"]
from prove import antt_files, home, run, template, without

LIBRARIES = ["core", "os", "access", "heap", "global", "alloc", "std"]
LEM = ["--axiom", "Prim.Axiom.lem"]  # excluded middle, in AnTT itself
BELOW = {"optics": [], "lemmas": ["optics"], "scenes": ["optics"], "plain_gpu": ["optics", "lemmas"],
         "gpu": ["optics", "lemmas", "plain_gpu"],
         "program": ["optics", "lemmas", "scenes", "plain_gpu", "gpu"],
         "harness": ["optics", "lemmas", "plain_gpu", "gpu"]}


def upstreams_crates(folder):
    """Copies upstream's crates, and adds the kernel to `plain`, as `plain_gpu`."""
    os.environ.setdefault("RATTLE_SRC", os.path.expanduser("~/rattle-gpu-env/rattle/rattle"))
    from run import crates
    shutil.rmtree(folder, ignore_errors=True)
    crates(folder)
    shutil.copytree(f"{os.environ['RATTLE_SRC']}/examples/ray_tracer/scenes", f"{folder}/scenes")


def below(name, out, option, suffix):
    return [word for crate in BELOW[name] for word in (option, f"{out}/{crate}.{suffix}")]


def prove(name, crate, out, is_program=False):
    """Checks a crate's proofs, against those of the crates below it."""
    stem = f"{out}/{name}"
    source = f"{crate}/src/{'main' if is_program else 'lib'}.rt"
    axioms = LEM if name in ("gpu", "program") else []
    uses, layouts = below(name, out, "--interface", "rti"), below(name, out, "--codegen-interface", "rtc")
    promises = below(name, out, "--contracts", "contracts")
    # A constant of these scenes is a `Color` of optics, so the proofs need its layout.
    constants = layouts if name == "scenes" else []
    bodies = template("bodies", name, stem)[:-1]
    run("bodies", name, [*bodies, *uses, *layouts, source])
    # The template ends in @EXTRA@, --untracked and @ROOT@.
    theorem = template("theorem", name, stem)[:-3] + constants
    proofs = antt_files("--antt", crate, "proofs")
    if is_program:
        run("theorem", name, [*axioms, *theorem, *uses, *promises, *proofs, "--untracked", source])
        return
    run("interface", name, [*without(bodies, ("--export-output", "--output")), "--output", f"{stem}.rti",
                            "--codegen-output", f"{stem}.rtc", *uses, *layouts, source])
    shared = without(theorem, ("--output",))
    run("contracts", name, [*axioms, *shared, "--output", f"{stem}.contracts", *uses, *promises,
                            *antt_files("--antt", crate, "specs"), "--untracked", source])
    run("theorem", name, [*axioms, *shared, "--output", f"{stem}.untyped", *uses, *promises, "--contracts",
                          f"{stem}.contracts", *proofs, "--untracked", source])
    run("typing", name, [*axioms, *without(shared, ("--interface",)), "--output", f"{stem}.theorem", *promises,
                         f"{stem}.untyped"])


def objects(name, out):
    """Machine code for a program and the crates below it, and its imports as an ELF object."""
    made = []
    for crate in [*BELOW[name], name]:
        exports = [f"{home}/lib/{c}.rtg" for c in LIBRARIES] + [f"{out}/{c}.rtg" for c in BELOW[crate]]
        made.append(f"{out}/{crate}.rto")
        subprocess.run([f"{home}/bin/rattle", "object", "--crate-name", crate, "--library-crates", ",".join(LIBRARIES),
                        "--output", made[-1], f"{out}/{crate}.rtb", *exports], check=True)
    subprocess.run([f"{home}/bin/rattle", "imports", "--crate-name", name, "--output", f"{out}/{name}.imports.o",
                    *made], check=True)
    return made


def image(name, out, launcher):
    subprocess.run(["cc", "-O2", "-Wall", "-Wextra", "-Werror", f"{out}/{name}.imports.o", launcher, "-o",
                    f"{out}/{name}.image", "-ldl", "-lpthread"], check=True)
    return f"{out}/{name}.image"


def main():
    out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else f"{root}/out/gpu")
    os.makedirs(out, exist_ok=True)
    upstreams_crates(f"{out}/crates")
    prove("optics", f"{out}/crates/optics", out)
    with concurrent.futures.ThreadPoolExecutor() as pool:
        scenes = pool.submit(prove, "scenes", f"{out}/crates/scenes", out)
        prove("lemmas", f"{out}/crates/lemmas", out)
        prove("plain_gpu", f"{out}/crates/plain_gpu", out)
        prove("gpu", f"{root}/gpu", out)
        scenes.result()
    prove("program", f"{root}/gpu/program", out, is_program=True)
    objects("program", out)
    linked = image("program", out, f"{root}/launcher/pixel_launch.c")

    verdict = without(template("verdict", "program", f"{out}/program"), ("--output",))
    own = verdict.pop()
    run("verdict", "program", ["--image", linked, "--axiom", "gpu::launch_pixels", *LEM, "--output", f"{out}/render_gpu",
                               *below("program", out, "--bodies", "rtb"), *verdict,
                               *[f"{out}/{crate}.theorem" for crate in BELOW["program"]], own])
    if open(f"{out}/render_gpu.axioms").read() != open(f"{root}/gpu/axioms.txt").read():
        sys.exit(f"the verdict's axioms, {out}/render_gpu.axioms, aren't those of gpu/axioms.txt")
    print(f"wrote {out}/render_gpu, whose verdict rests on the axioms of gpu/axioms.txt")


if __name__ == "__main__":
    main()
