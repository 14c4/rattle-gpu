#!/usr/bin/env python3
"""Asks whether AnTT takes the proof that a tree kernel's PTX does what its optimized MIR says, as kernels/f32_pixel/prove_ptx.py does for the proved kernel.

usage: prove_ptx.py [WIDTH...]        (after build.py; default: 2 4 4_stack32 4_small 4_both, which it takes. 8 is refused. About two minutes)

The kernels are UNPROVEN: no contract covers their MIR. This only shows whether rattle-ptx's proofs can cover such a kernel, with its stack in the frame.
"""
import os
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path[:0] = [f"{root}/tests/refinement", f"{root}/tools"]
import run  # noqa: E402

out = f"{root}/out/bvh_speed/ptx_proofs"
shutil.rmtree(out, ignore_errors=True)
os.makedirs(f"{out}/mir")
run.MOUNTS.update(run.libraries(f"{out}/libraries"))
shutil.copytree(f"{root}/refinement/src", f"{out}/theorem/src")
run.project(f"{out}/theorem", "RattlePtx", dict(run.MOUNTS))
code, report = run.antt(f"{out}/theorem/src", f"{out}/cache")
if not run.accepted(code, report, "RattlePtx"):
    sys.exit(f"the theorem behind the proofs: WRONG\n{report}")
run.MOUNTS["RattlePtx"] = f"{out}/theorem"
refused = 0
for width in sys.argv[1:] or ["2", "4", "4_stack32", "4_small", "4_both"]:
    name = f"tree_{width}"
    shutil.copy(f"{root}/out/bvh_speed/{name}/optimized.mir", f"{out}/mir/{name}.mir")
    subprocess.run([os.environ.get("RATTLE_PTX", f"{root}/build/rattle-ptx"), "--verdict", f"{out}/mir/{name}.mir", "--kernel", "single::pixel_kernel",
                    "--entry", name, "--output", f"{out}/{name}.ptx", "--proof", f"{out}/{name}.antt"], check=True, capture_output=True)
    with open(f"{out}/{name}.ptx") as made, open(f"{here}/gpu/{name}.ptx") as kept:
        if made.read() != kept.read():
            sys.exit(f"gpu/{name}.ptx is another file: run build.py")
    proof = run.Proof(out, name, f"mir/{name}", name)
    code, report = run.antt(f"{proof.lay_out(f'{out}/{name}')}/src", f"{out}/cache")
    good = run.accepted(code, report, "Proof") and "entry_theorem" in proof.text
    refused += not good
    print(f"{name}: " + (f"its proof is accepted, with no axioms: {len(proof.functions)} functions and the entry" if good else "REFUSED: the checker doesn't cover its code"), flush=True)
sys.exit(1 if refused else 0)
