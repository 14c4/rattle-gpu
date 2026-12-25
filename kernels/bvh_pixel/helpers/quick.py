#!/usr/bin/env python3
"""A quick check for work on the proof: puts the crates together and has Rattle check the contracts and proofs of `single`, in about 15 seconds.

usage: quick.py [--all] [WIDTH]     prints what isn't proved, each line cut to WIDTH (default 600). The whole report is in out/bvh_pixel/quick.log

--all checks optics, lemmas and lanes first. The first run does it by itself; do it again after a change to `lanes`.
Needs scripts/setup.sh's environment: . ~/rattle-gpu-env/env.sh
"""
import contextlib
import io
import os
import shutil
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
root = os.path.dirname(os.path.dirname(here))
os.environ.setdefault("THREADS", "4")
sys.path.insert(0, f"{root}/experiments/one_lane")
import check as one_lane  # noqa: E402
import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location("bvh_assemble", f"{here}/assemble.py")
bvh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bvh)

work = f"{root}/out/bvh_pixel"
words = sys.argv[1:]
crates = ["optics", "lemmas", "lanes", "single"]
one_lane.BELOW.clear()
one_lane.BELOW.update({"optics": [], "lemmas": ["optics"], "lanes": [], "single": ["optics", "lemmas", "lanes"]})
for name in crates:
    shutil.rmtree(f"{work}/{name}", ignore_errors=True)
os.makedirs(work, exist_ok=True)
if os.path.exists(f"{work}/quick.log"):
    os.remove(f"{work}/quick.log")  # so that an old one isn't taken for this run's
with contextlib.redirect_stdout(io.StringIO()):
    bvh.assemble(work)
if "--all" not in words and os.path.exists(f"{work}/below_checked"):
    crates = ["single"]
width = int(next((word for word in words if word.isdigit()), 600))
for name in crates:
    failed = one_lane.check(work, name)
    print(name, f"FAILED at {failed[0]}" if failed else "ok", flush=True)
    if failed:
        with open(f"{work}/quick.log", "w") as file:
            file.write(failed[1])
        print("\n".join(line[:width] for line in failed[1].split("\n") if not line.strip().startswith("ranges") and "to paste" not in line))
        sys.exit(1)
    if name == "lanes":
        open(f"{work}/below_checked", "w").close()
