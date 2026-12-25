#!/usr/bin/env python3
"""Checks that the pixel kernel's .ptx file is one and the same in its proof, in golden/ and in the launcher, by its SHA-256 (M11a).

usage: ptx_hash.py PROOF_FILES        (the project `RattlePtxFiles` of the proof, as out/refinement/pixel_kernel/files; about five seconds)

  - in the proof: `ptx` of that module, which `entry_theorem` is about. AnTT gives it here, so this is the text that AnTT has, however the module writes it.
  - in golden/pixel.ptx
  - in launcher/pixel_launch.c: PIXEL_PTX_SHA256. The launcher loads no file with another one, and gives the driver the bytes that it hashed.
Then it has to find each of the three with one byte changed.

**This is a test of a trusted launcher, and not a proof.** No theorem says what pixel_launch.c does.
"""
import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def in_proof(files):
    done = subprocess.run(["antt", "nf", "--whole", "--no-cache", f"{files}/src/Lib.antt", "ptx"], capture_output=True, text=True)
    if done.returncode:
        sys.exit(f"AnTT gives no `ptx` of {files}: {done.stderr[:2000]}")
    return json.loads(done.stdout).encode()


def in_launcher(text):
    found = re.findall(r'^#define PIXEL_PTX_SHA256 "([0-9a-f]{64})"$', text, re.M)
    assert len(found) == 1, "launcher/pixel_launch.c has no PIXEL_PTX_SHA256, or two"
    return found[0]


def are_one(proof, golden, launcher):
    return digest(proof) == digest(golden) == in_launcher(launcher)


def another_proof(files, place, folder):
    """The proof's files, with the character changed that is this far into the text, or the next one that stands for itself."""
    shutil.copytree(files, folder)
    path = f"{folder}/src/Lib.antt"
    with open(path) as file:
        text = file.read()
    start = text.index('\nptx = "') + len('\nptx = "')
    at = start + round(place * (text.index('"\n', start) - 1 - start))
    while not text[at].isalnum() or text[at - 1] == "\\":
        at -= 1
    with open(path, "w") as file:
        file.write(text[:at] + ("x" if text[at] != "x" else "y") + text[at + 1:])
    return in_proof(folder)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    files = os.path.abspath(sys.argv[1])
    with open(f"{root}/golden/pixel.ptx", "rb") as file:
        golden = file.read()
    with open(f"{root}/launcher/pixel_launch.c") as file:
        launcher = file.read()
    proof = in_proof(files)
    fine = are_one(proof, golden, launcher)
    print("  the .ptx file of the proof, golden/pixel.ptx and the launcher have one SHA-256: " + (f"ok, {digest(proof)}" if fine else
          f"WRONG\n    proof    {digest(proof)}\n    golden   {digest(golden)}\n    launcher {in_launcher(launcher)}"))
    if not fine:
        sys.exit(1)

    places = [0.01, 0.2, 0.4, 0.6, 0.8, 1]
    with tempfile.TemporaryDirectory() as out, concurrent.futures.ThreadPoolExecutor(3) as pool:
        others = list(pool.map(lambda k: another_proof(files, places[k], f"{out}/{k}"), range(len(places))))
    assert all(len(other) == len(proof) and sum(a != b for a, b in zip(other, proof)) == 1 for other in others)
    missed = sum(are_one(other, golden, launcher) for other in others)
    ends = [0, len(golden) // 3, len(golden) // 2, len(golden) - 1]
    missed += sum(are_one(proof, golden[:at] + bytes([golden[at] ^ 1]) + golden[at + 1:], launcher) for at in ends)
    known = in_launcher(launcher)
    missed += sum(are_one(proof, golden, launcher.replace(known, known[:at] + ("0" if known[at] != "0" else "1") + known[at + 1:])) for at in (0, 31, 63))
    count = len(others) + len(ends) + 3
    print(f"  with one byte changed in the proof's file, in golden/ or in the launcher: " + (f"found, {count} of {count}" if not missed else f"WRONG: {missed} of {count} not found"))
    sys.exit(bool(missed))


if __name__ == "__main__":
    main()
