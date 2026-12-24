#!/usr/bin/env python3
"""Shows what rattle-gpu does, in a few seconds, with nothing to install and no GPU.

usage: demo.py             runs PTX of golden/ in the simulator, then breaks one instruction of it
       demo.py --pixel     runs one pixel of the ray tracer too, about a minute
       demo.py --proof     has AnTT check the proof of `double`, and refuse it for the broken PTX. Needs scripts/setup.sh's
                           environment, and what scripts/check.sh leaves in out/proved

Needs Python 3.13 (math.fma). An older one runs the first two parts. Without --proof all of this is testing: a simulator, on a few
inputs. docs/WALKTHROUGH.md follows the same kernel from its source to its proof. Exits 1 if anything isn't as expected.
"""
import concurrent.futures
import math
import os
import re
import shutil
import sys

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(root, "tools"))
import ptxsim

RIGHT, WRONG = "mul.lo.u64 %rd11", "add.u64 %rd11"
FACTOR = 0xFFFFFFFE  # the context in golden/proved/double.dump


def read(path):
    with open(os.path.join(root, path)) as file:
        return file.read()


def broken(ptx):
    """The PTX of `double` with a sum for its product."""
    assert ptx.count(RIGHT) == 1
    return ptx.replace(RIGHT, WRONG)


def simulate(text, entry, dump_path, indices):
    """For each index, the simulated PTX's bytes, the CPU's, and whether they are equal, as gpu_run compares them."""
    machine = ptxsim.Machine(*ptxsim.parse_text(text))
    dump = ptxsim.load_dump(machine, os.path.join(root, dump_path))
    size = ptxsim.element_size(dump.scalars)
    answers = []
    for index in indices:
        got = ptxsim.run_entry(machine, dump, [index], entry)
        want = dump.results[size * index:size * (index + 1)]
        answers.append((got, want, not ptxsim.differences(dump.scalars, want, got)))
    return answers


def double(text):
    """Prints a table for a few indices, and gives how many differ from the CPU."""
    indices = [0, 1, 21, 1023]
    answers = simulate(text, "double", "golden/proved/double.dump", indices)
    print(f"  {'index':>7}  {'simulated PTX':>16}  {'CPU':>16}")
    for index, (got, want, same) in zip(indices, answers):
        got, want = (int.from_bytes(each, "little") for each in (got, want))
        assert want == FACTOR * index
        print(f"  {index:>7}  {got:>16}  {want:>16}  {'equal' if same else 'DIFFERENT'}")
    return sum(not same for _, _, same in answers)


def filtered(indices):
    return sum(same for _, _, same in simulate(read("golden/filter/filter.ptx"), "filter", "golden/filter/filter_64x48.dump", indices))


def in_the_simulator(pixel):
    ptx, bad = read("golden/proved/double.ptx"), 0
    print("1. kernels/double computes context * index. Its PTX, in a simulator, against the CPU:\n")
    bad += double(ptx) != 0
    print(f"\n2. The same PTX with one instruction changed, `{RIGHT}` to `{WRONG}`:\n")
    bad += double(broken(ptx)) != 4
    print("\n   A test finds that because it tried these inputs. The proof rules it out for all of them: docs/WALKTHROUGH.md.\n")
    if not hasattr(math, "fma"):
        print(f"3. Skipped: the image filter needs Python 3.13 (math.fma), and this is {sys.version.split()[0]}.")
        return bad
    pixels = list(range(0, 3072, 48))
    parts = min(os.cpu_count() or 1, 8)
    with concurrent.futures.ProcessPoolExecutor(parts) as pool:
        equal = sum(pool.map(filtered, [pixels[part::parts] for part in range(parts)]))
    print(f"3. An image filter, {len(pixels)} pixels of 3072: {equal} equal the CPU's.")
    bad += equal != len(pixels)
    if pixel:
        print("4. One pixel of the ray tracer, about 30 million instructions. This takes a minute.", flush=True)
        (got, want, same), = simulate(read("golden/pixel.ptx"), "pixel", "golden/stairs_64x48.dump", [0])
        print(f"   simulated {got.hex()}, CPU {want.hex()}: {'equal' if same else 'DIFFERENT'}")
        bad += not same
    return bad


def with_antt():
    """The proof as it is, for the changed file, and changed with the file."""
    proved, out = f"{root}/out/proved", f"{root}/out/demo"
    if not os.path.exists(f"{proved}/double.antt") or not shutil.which("antt"):
        sys.exit("demo: --proof needs scripts/setup.sh's environment, and out/proved from scripts/check.sh")
    sys.path.insert(0, f"{root}/tests/refinement")
    import run
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    run.MOUNTS.update(run.libraries(f"{out}/libraries"))
    shutil.copytree(f"{root}/refinement/src", f"{out}/theorem/src")
    run.project(f"{out}/theorem", "RattlePtx", dict(run.MOUNTS))
    run.MOUNTS["RattlePtx"] = f"{out}/theorem"
    proof = run.Proof(proved, "double", "double/double", "double")
    print("== the proof that rattle-ptx wrote, out/proved/double.antt\n")
    print(proof.text)

    start = proof.text.index("abbrev pub claim_0")
    changed, count = re.subn(r"\bmul_lo\b", "add", proof.text[start:])
    assert count == 1, count
    changed = proof.text[:start] + changed
    ptx = broken(proof.ptx)
    bad = 0
    for name, what, file, text, part in (
            ("right", "the proof, for the .ptx file", None, None, None),
            ("file_changed", f"the same proof, with `{WRONG}` in the .ptx file", ptx, None, "the text"),
            ("both_changed", "the .ptx file and the proof, both with the sum", ptx, changed, "the code")):
        code, report = run.antt(f"{proof.lay_out(f'{out}/{name}', file, None, None, text)}/src", f"{out}/cache")
        print(f"== {what}\n\n{report.replace(out, 'out/demo').strip()[:3000]}\n")
        if part:
            right = code == 1 and run.failed_part(text or proof.text, report) == part
            print(f"-> {'refused, at ' + part if right else 'WRONG: not refused as it should be'}\n")
        else:
            right = run.accepted(code, report, "Proof")
            print(f"-> {'accepted' if right else 'WRONG: refused'}\n")
        bad += not right
    # That the checker says no to the sum is a theorem too, so it is not only that something went wrong.
    code, report = run.antt(f"{proof.lay_out(f'{out}/refused', ptx, None, None, run.refusal(changed))}/src", f"{out}/cache")
    right = run.accepted(code, report, "Proof")
    print(f"-> AnTT {'proves' if right else 'WRONG: does not prove'} that the checker's answer for the sum is `false`")
    return bad + (not right)


def main():
    if set(sys.argv[1:]) - {"--pixel", "--proof"}:
        sys.exit(__doc__)
    bad = with_antt() if "--proof" in sys.argv else in_the_simulator("--pixel" in sys.argv)
    if bad:
        print("\nNot as expected.")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
