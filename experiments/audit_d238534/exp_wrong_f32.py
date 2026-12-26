"""If the optimizer had miscompiled the f32 kernel, which check of check.sh would see it?

Stands in for a wrong optimizer: one byte of the optimized MIR is changed so that it is still MIR, and rattle-ptx compiles that. Then prove_ptx.py's own
proof step is asked about the PTX that comes out. The committed-file comparison is what is left out here, since --update or make_gpu_files.py rewrites that file."""
import os
import re
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
root, out = sys.argv[1:3]
sys.path[:0] = [root + "/tests/refinement", root + "/tools"]
import json
import run

sys.path.insert(0, root + '/kernels/sums')
from changed_mir import checksum

run.MOUNTS.update(json.load(open(root + "/out/refinement/theorem/antt-project.json"))["mounts"], RattlePtx=root + "/out/refinement/theorem")
shutil.rmtree(out, ignore_errors=True)
os.makedirs(out + "/mir")
source = root + "/out/f32_pixel/optimized.mir"
data = open(source, "rb").read()
mir = run.Mir(source)
id, body = mir.functions["single::pixel_kernel"]
kept = open(root + "/kernels/f32_pixel/gpu/optimized_f32.ptx").read()
# 289 throws, as a u32 constant in the kernel or what is inlined there: one fewer
places = [m.start() for m in re.finditer(re.escape((289).to_bytes(8, "little")), body)]
print("289 stands at", len(places), "places in pixel_kernel")
for at in places:
    changed = body[:at] + (288).to_bytes(8, "little") + body[at + 8:]
    assert data.count(body) == 1
    new = data.replace(body, changed)
    start = next((n for n in range(0, 64) if checksum(data[n:-8]) == data[-8:]), None)
    print("checksum begins at", start)
    if start is not None:
        new = new[:-8] + checksum(new[start:-8])
    open(out + "/mir/f32.mir", "wb").write(new)
    done = subprocess.run([root + "/build/rattle-ptx", "--verdict", out + "/mir/f32.mir", "--kernel", "single::pixel_kernel", "--entry", "pixel_f32", "--output", out + "/f32.ptx",
                           "--proof", out + "/proof.antt"], capture_output=True, text=True)
    print("rattle-ptx:", done.returncode, (done.stdout + done.stderr).strip()[-200:])
    if done.returncode:
        continue
    ptx = open(out + "/f32.ptx").read()
    print("the PTX differs from the committed one in", sum(a != b for a, b in zip(ptx.splitlines(), kept.splitlines())), "lines")
    if ptx == kept:
        continue
    proof = run.Proof(out, "proof", "mir/f32", "f32")
    code, report = run.antt(proof.lay_out(out + "/right") + "/src", root + "/out/refinement/cache")
    print("AnTT on the proof of the wrong kernel:", "ACCEPTED" if run.accepted(code, report, "Proof") else "refused\n" + report[-800:])
    break
