#!/usr/bin/env python3
"""Checks the contract of `launch_pixels` (M6, step 5): rattle-ptx writes what it says of each color, which is the kernel's own `ensures` by name.

usage: launch.py PROVED_DIR OUT_DIR [--write]     (PROVED_DIR is out/proved, which tests/proved/run.py leaves; about 20 seconds)

  - gpu/specs/Launch.antt is what rattle-ptx writes for the proved kernel. With --write it is written again.
  - The proofs of gpu/ pass against that kernel's contract. If the contract speaks of each pixel's neighbor, so does the axiom, and they don't.
  - `antt-core` has accepted `Final.launch_pixels` for the files that are here: launch/ray_tracer/unfinished/accepted.py.
"""
import concurrent.futures
import os
import shutil
import subprocess
import sys

import build

root = build.root
sys.path += [f"{root}/launch/ray_tracer/unfinished"]
import accepted

KERNEL, OWN = "plain_gpu::pixel_kernel", f"{root}/gpu/specs/Launch.antt"
CLAUSE = "ensures { result ∈ spec.pixel ε scene.now lines.throws at }"
bad = 0


def say(what, ok, more=""):
    global bad
    bad += not ok
    print(f"  {what}: " + ("ok" if ok else f"WRONG\n{more[:3000]}"), flush=True)


def with_crates(proved, folder, names):
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    for file in os.listdir(f"{proved}/pixel"):
        if file.split(".")[0] in names and os.path.isfile(f"{proved}/pixel/{file}"):
            os.symlink(f"{proved}/pixel/{file}", f"{folder}/{file}")


def prove(name, crate, folder):
    done = subprocess.run([sys.executable, "-c", f"import build; build.prove('{name}', '{crate}', '{folder}')"], cwd=f"{root}/gpu", capture_output=True, text=True)
    return done.returncode, done.stdout + done.stderr


def right(proved, out):
    with_crates(proved, f"{out}/right", ("optics", "lemmas", "plain_gpu"))
    return prove("gpu", f"{root}/gpu", f"{out}/right")


def neighbor(proved, out):
    """gpu/ with a kernel whose contract is about another pixel. The kernel's own proof fails then, but its contract is there, and gpu/ sees no more."""
    folder = f"{out}/neighbor"
    with_crates(proved, folder, ("optics", "lemmas"))
    build.upstreams_crates(f"{folder}/crates")
    path = f"{folder}/crates/plain_gpu/src/lib.rt"
    with open(path) as file:
        front, own = file.read().split("pub fn pixel_kernel")
    assert own.count(CLAUSE) == 1
    with open(path, "w") as file:
        file.write(front + "pub fn pixel_kernel" + own.replace(CLAUSE, CLAUSE.replace("throws at", "throws (at + 1)")))
    prove("plain_gpu", f"{folder}/crates/plain_gpu", folder)
    return prove("gpu", f"{root}/gpu", folder)


def main():
    words = [word for word in sys.argv[1:] if word != "--write"]
    if len(words) != 2:
        sys.exit(__doc__)
    proved, out = (os.path.abspath(word) for word in words)
    os.makedirs(out, exist_ok=True)
    written = f"{out}/Launch.antt"
    done = subprocess.run([f"{root}/build/rattle-ptx", "--kernel", KERNEL, "--entry", "pixel", "--output", f"{out}/pixel.ptx", "--launch", f"gpu={written}",
                           "--verdict", f"{proved}/pixel/pixel_program.mir"], capture_output=True, text=True)
    if done.returncode == 0 and "--write" in sys.argv:
        shutil.copy(written, OWN)
    say("gpu/specs/Launch.antt is what rattle-ptx writes", done.returncode == 0 and open(written).read() == open(OWN).read(), done.stderr or "it differs: gpu/launch.py --write")
    with concurrent.futures.ThreadPoolExecutor() as pool:
        one, other = pool.submit(right, proved, out), pool.submit(neighbor, proved, out)
        code, report = one.result()
        say("the proofs of gpu/ pass against the kernel's own contract", code == 0, report)
        code, report = other.result()
        say("with a kernel whose contract is about each pixel's neighbor, they don't", code == 1 and "gpu: contracts: ok" in report and "gpu: theorem: FAILED" in report
            and "`(i + 1)`" in report, report)
    changed = accepted.changed(proved)
    say("antt-core has accepted the proof of that contract for these files", not changed, "changed since: " + ", ".join(changed)
        + "\nRun launch/ray_tracer/unfinished/link.sh, which checks it again and records it.")
    print("the contract of launch_pixels: " + (f"{bad} problems" if bad else "all as expected"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
