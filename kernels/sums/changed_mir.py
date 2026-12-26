#!/usr/bin/env python3
"""Runs the kernels in Rattle's interpreter with one byte of their MIR changed, for docs/EVIDENCE.md, E160.

usage: changed_mir.py PROVED_DIR OUT_DIR        (PROVED_DIR is out/proved, which tests/proved/run.py leaves; about 20 seconds)

The checker of refinement/ accepts some changed MIR with the code as it is. prove_ptx.py lists those changes in SAME_MEANING, since the test's own classifier can't say why they are
right. This asks somebody else: upstream's interpreter, which knows nothing of PTX or of the checker. Both kernels run on slices of ten lengths, for five indices each.
  - each change that is listed has to leave every result as it was, and how the program ends
  - as controls, it runs changes at every fourth byte of the two loops that the checker refuses. Nearly all of them have to show, or this test would say nothing

It is a test, for these inputs. It isn't part of scripts/check.sh. Needs scripts/setup.sh's environment.
"""
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path[:0] = [here, f"{root}/tests/refinement", f"{root}/tools"]
import prove_ptx as proofs
import run as refinement

home = os.environ.get("RATTLE_HOME", os.path.expanduser("~/.rattle"))
# Each crate of the library, with those below it
LIBRARY = {"core": [], "os": ["core"], "access": ["core", "os"], "heap": ["core", "os", "access"], "global": ["core"], "alloc": ["core", "global"],
           "std": ["core", "os", "access", "heap", "global", "alloc"]}
MAIN = """fn main() {
    let mut bytes: Vec<u8> = Vec::new();
    let mut words: Vec<u64> = Vec::new();
    let mut n = 0u64;
    while n < 700 {
        let word = n.wrapping_mul(0x9e3779b97f4a7c15) / 4096;
        bytes.push((word % 256) as u8);
        words.push(word);
        n = n + 1;
    }
    for length in [0usize, 1, 2, 255, 256, 257, 511, 512, 513, 700] {
        let some: &[u8] = &bytes[..length];
        let more: &[u64] = &words[..length];
        for index in [0u32, 1, 2, 3, 4294967295] {
            println!("{} {} {} {}", length, index, sum_bytes(&some, index), sum_words(&more, index));
        }
    }
}
"""


def checksum(data):
    """Upstream's, of compiler/encoding/src/checksum.rt."""
    mask = (1 << 64) - 1

    def mix(state, word):
        both = state ^ word * 0xd6b14c937e25a8f7 & mask
        return (both << 29 & mask | both >> 35) * 0x8f3ad52c69e41b7d & mask

    whole = len(data) // 32 * 32
    lanes = [0x8f3ad52c69e41b7d] * 4
    for block in [data[at:at + 32] for at in range(0, whole, 32)] + [data[whole:].ljust(32, b"\0")]:
        lanes = [mix(lane, int.from_bytes(block[8 * n:8 * n + 8], "little")) for n, lane in enumerate(lanes)]
    state = len(data)
    for lane in lanes:
        state = mix(state, lane)
    return state.to_bytes(8, "little")


def make_mir(name, source, out):
    options = [word for below in (LIBRARY[name] if name in LIBRARY else LIBRARY) for word in ("--interface", f"{home}/lib/{below}.rti", "--codegen-interface", f"{home}/lib/{below}.rtc")]
    subprocess.run([f"{home}/bin/rattle", "mir", "--library-crates", ",".join(LIBRARY), "--crate-name", name, "--output", f"{out}/{name}.rtm", *options, source], check=True)


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    proved, out = (os.path.abspath(path) for path in sys.argv[1:])
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    with open(f"{here}/src/main.rt") as file:
        text = file.read()
    with open(f"{out}/main.rt", "w") as file:
        file.write(text[:text.index("fn main()")] + MAIN)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda name: make_mir(name, f"{refinement.upstream}/library/{name}/src/lib.rt", out), LIBRARY))
    make_mir("sums", f"{out}/main.rt", out)

    # The file is a header, some numbers, the MIR and its checksum. The MIR begins where the checksum is right.
    with open(f"{out}/sums.rtm", "rb") as file:
        data = file.read()
    at = data.index(b"\n") + 1
    at += 8 + int.from_bytes(data[at:at + 8], "little")
    start = next(place for place in range(at, at + 64) if checksum(data[place:-8]) == data[-8:])
    payload = data[start:-8]

    def interpreted(tag, payload):
        """What the program prints, and how it ends."""
        path, end = f"{out}/{tag}.rtm", f"{out}/{tag}.end"
        with open(path, "wb") as file:
            file.write(data[:start] + payload + checksum(payload))
        try:
            done = subprocess.run([f"{home}/bin/rattle", "interpret", "--library-crates", ",".join(LIBRARY), "--crate-name", "sums", "--output", end, path,
                                   *(f"{out}/{name}.rtm" for name in LIBRARY)], capture_output=True, text=True, timeout=6)
        except subprocess.TimeoutExpired:
            return "no end"
        finally:
            os.remove(path)
        return done.stdout, open(end).read() if os.path.exists(end) else done.stderr

    right = interpreted("right", payload)
    if len(right[0].splitlines()) != 50 or right[1].strip() != "returned 0":
        sys.exit(f"the right program: {right}")

    changes = []
    for name in ("sum_bytes", "sum_words"):
        proof = refinement.Proof(proved, name, "sums/sums", name)
        for number, (_, body) in enumerate(proof.mir):
            if payload.count(body) != 1 and number == 0:
                sys.exit(f"{name}: the verdict's MIR isn't what `rattle mir` writes")
        body = proof.mir[0][1]
        listed = {(back, more) for one, function, back, more in proofs.SAME_MEANING if one == name and function == 0}
        for back in range(1, 185):
            for more in (1, 3, 255):
                if (back, more) in listed or back % 4 == 1:
                    changed = body[:-back] + bytes([(body[-back] + more) % 256]) + body[len(body) - back + 1:]
                    changes.append((name, back, more, (back, more) in listed, payload.replace(body, changed)))
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        same = list(pool.map(lambda change: interpreted("_".join(map(str, change[:3])), change[4]) == right, changes))

    bad = 0
    for (name, back, more, is_listed, _), unchanged in zip(changes, same):
        if is_listed:
            bad += not unchanged
            print(f"  {name}, the byte {back} from the end, {more} more: {'the same 50 results and the same end' if unchanged else 'WRONG: it shows'}")
    controls = [unchanged for (*_, is_listed, _), unchanged in zip(changes, same) if not is_listed]
    listed = len(changes) - len(controls)
    print(f"  controls that the checker refuses: {controls.count(False)} of {len(controls)} show")
    bad += listed != sum(one.startswith("sum_") for one, *_ in proofs.SAME_MEANING) or controls.count(False) < 0.9 * len(controls)
    print(f"changed MIR: {listed} listed, " + ("WRONG" if bad else "none shows"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
