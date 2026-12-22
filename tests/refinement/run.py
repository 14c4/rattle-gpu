#!/usr/bin/env python3
"""Checks the proofs that rattle-ptx writes: that the PTX of some kernels does what their proved MIR says.

`rattle-ptx --proof` writes a file of AnTT for each kernel, and refinement/ has the theorem behind it. refinement/README.md says
what they mean. This script copies each kernel's .ptx file and its MIR into AnTT as literals, in a module of their own.
AnTT itself decodes the MIR, compares the PTX's text and runs the checker. Then:
  - the theorem of refinement/ has to check, with no axioms and no holes
  - each kernel's file has to check, just as rattle-ptx wrote it
  - with its .ptx file or its MIR changed, it has to fail
  - with two registers exchanged that hold no local of MIR, the checker still has to accept it
  - the checker has to refuse the PTX with one instruction changed, for every such change that changes what the function
    gives in tools/ptxsim.py, and MIR with one byte changed, but for bytes that mean nothing here

usage: run.py PROVED_DIR OUT_DIR        (after tests/proved/run.py; 10 s)

Needs scripts/setup.sh's environment.
"""
import concurrent.futures
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path[:0] = [here, f"{root}/tools"]
import ptxsim
from terms import INSTRUCTIONS, function_text, split, written_as

upstream = os.path.abspath(os.environ.get("RATTLE_SRC", os.path.expanduser("~/rattle-gpu-env/rattle/rattle")))
extensions = ["nat", "char", "string"]

# Upstream's crates whose specs say how a file of MIR is decoded, each after those that it uses.
crates = [("core", "library/core"), ("std", "library/std"), ("std_lemmas", "compiler/lemmas/std"), ("base", "compiler/base"),
          ("limits", "compiler/limits"), ("encoding", "compiler/encoding"), ("mir", "compiler/mir")]


def project(folder, name, mounts):
    with open(f"{folder}/antt-project.json", "w") as file:
        json.dump({"name": name, "mounts": mounts, "native-extensions": extensions}, file, indent=1)


def libraries(out):
    """Lays out upstream's libraries, as its bootstrap/recheck/claim.sh does, and returns their mounts."""
    logic = {}
    for top in ("logic", "compiler", "antt/lib"):
        for place, folders, names in os.walk(f"{upstream}/{top}", followlinks=True):
            if "tests" in folders:
                folders.remove("tests")
            if "antt-project.json" in names:
                with open(f"{place}/antt-project.json") as file:
                    logic[json.load(file)["name"]] = place
    mounts = {name: place for name, place in logic.items() if re.fullmatch(r"Rattle[A-Z]\w*|std|native", name)}

    def add(crate, part):
        place = f"{out}/{crate}-{part}"
        key = f"Rattle.{crate}.{part.replace('-', '.')}"
        project(place, f"Rattle-{crate}-{part}", {**mounts, key: "."})
        mounts[key] = place

    def written(crate, part):
        """Types that the compiler makes from a crate's source, which upstream keeps a copy of."""
        path = f"{upstream}/bootstrap/recheck/types/{crate}-{part}.antt"
        if os.path.exists(path):
            os.makedirs(f"{out}/{crate}-{part}/src")
            shutil.copy(path, f"{out}/{crate}-{part}/src/Lib.antt")
            add(crate, part)

    for crate, folder in crates:
        written(crate, "types")
        shutil.copytree(f"{upstream}/{folder}/specs", f"{out}/{crate}-specs/src")
        if os.path.isdir(f"{upstream}/{folder}/lemmas"):
            shutil.copytree(f"{upstream}/{folder}/lemmas", f"{out}/{crate}-specs/src/Lemmas", dirs_exist_ok=True)
        add(crate, "specs")
        written(crate, "crate-declarations")
    # Lemmas about its toy processor, some of which hold of any.
    mounts["RattleFunctionTests"] = f"{upstream}/compiler/backend/refinement/function/tests"
    return mounts


class Mir:
    """A verdict's file: upstream's `MirFile`, as rattle-ptx reads it. Gives each item's id and bytes by its name."""

    def __init__(self, path):
        with open(path, "rb") as file:
            self.data = file.read()
        self.at = 0
        self.max_type_depth = self.number(4)
        self.number(8)  # the id of `main`
        self.functions, self.declarations = {}, {}
        for _ in range(self.count()):
            for items in (self.functions, self.declarations):
                for _ in range(self.count()):
                    id = self.number(8)
                    name = self.take(self.count()).decode()
                    items[name] = (id, self.take(self.number(4)))

    def take(self, size):
        assert self.at + size <= len(self.data), "the file of MIR ends early"
        self.at += size
        return self.data[self.at - size:self.at]

    def number(self, size):
        return int.from_bytes(self.take(size), "little")

    def count(self):
        first = self.number(1)
        return first if first < 255 else self.number(4)


def literal(text):
    assert re.fullmatch(r"[ -~\n]*", text), "the PTX isn't plain ASCII"
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def write_files(folder, ptx, body, types):
    """The files, as a module. The PTX comes in three parts, whose middle is the `.func`."""
    found = re.search(r"^\.func [^\n]*\n\{\n.*?^\}\n", ptx, re.M | re.S)
    before, after = ptx[:found.start()], ptx[found.end():]
    listed = ", ".join(f"({id}, [ {', '.join(map(str, data))} ])" for id, data in types)
    os.makedirs(f"{folder}/src")
    with open(f"{folder}/src/Lib.antt", "w") as file:
        file.write(f"""-- Written by tests/refinement/run.py from a .ptx file and a file of MIR.

from Prim.Native.Nat use ℕ
from Prim.Native.String use String
from std.List use List, [], ◌∷◌

abbrev pub ptx : String
ptx = {literal(ptx)}

-- What comes before and after the function in it.
abbrev pub before : String
before = {literal(before)}

abbrev pub after : String
after = {literal(after)}

abbrev pub mir : List ℕ
mir = [ {', '.join(map(str, body))} ]

-- The types that the kernel's crate declares, by their ids.
abbrev pub types : List (ℕ × List ℕ)
types = {f'[ {listed} ]' if types else '[]'}
""")
    project(folder, "RattlePtxFiles", {name: MOUNTS[name] for name in ("std", "native")})


def edited(text, old, new):
    assert text.count(old) == 1, (old, text.count(old))
    return text.replace(old, new)


def antt(folder, cache):
    # The cache starts empty in each run, so that the answer rests on this run alone.
    done = subprocess.run(["antt", "check", folder], capture_output=True, text=True, env=dict(os.environ, ANTT_CACHE_DIR=cache))
    return done.returncode, done.stdout + done.stderr


def accepted(code, report, library):
    summary = re.search(rf"library `{library}`: .*?(\d+) declaration\(s\) admitted, (\d+) not", report)
    return code == 0 and summary is not None and summary[2] == "0" and "axiom" not in report


MOUNTS = {}
# Those that tests/proved/run.py compiles, with their crates.
KERNELS = [("double", "double")] + [(name, "integers") for name in ("add", "shift", "line", "mask", "half")] + [("mirror", "structs")]


class Kernel:
    def __init__(self, proved, name, crate):
        self.name = name
        mir = Mir(f"{proved}/{crate}/{crate}.mir")
        # `Contains` assumes this of the program.
        with open(f"{root}/refinement/src/Statement.antt") as file:
            assert mir.max_type_depth >= int(re.search(r"^depth = (\d+)$", file.read(), re.M)[1])
        self.body = mir.functions[f"{crate}::{name}"][1]
        self.types = [item for key, item in mir.declarations.items() if key.startswith(f"{crate}::")]
        with open(f"{proved}/{name}.ptx") as file:
            self.ptx = file.read()
        with open(f"{proved}/{name}.antt") as file:
            self.proof = file.read()
        # What the proof says of the code, for changing it.
        self.terms = [line.strip().rstrip(",") for line in self.proof.split("  body = [\n")[1].split("  ];")[0].splitlines()]
        self.widths = [int(width) for width in re.findall(r"b(\d+)", re.search(r"parameters = \[ (.*) \];", self.proof)[1])]
        self.result = int(re.search(r"result = b(\d+);", self.proof)[1])
        self.counts = [int(re.search(rf" {kind}_count = (\d+);", self.proof)[1]) for kind in ("r", "rd")]
        self.function = re.search(r'name = "(\w+)";', self.proof)[1]

    def text(self, terms):
        return function_text(self.function, self.result, self.widths, *self.counts, terms)

    def lay_out(self, folder, ptx=None, body=None):
        """A project with this kernel's files and the proof as rattle-ptx wrote it."""
        write_files(f"{folder}/files", ptx or self.ptx, body or self.body, self.types)
        os.makedirs(f"{folder}/src")
        with open(f"{folder}/src/Lib.antt", "w") as file:
            file.write(self.proof)
        project(folder, "Proof", {**MOUNTS, "RattlePtxFiles": f"{folder}/files"})
        return folder


# ---- Changes to the code

def changes(kernel):
    """The function's instructions with one thing changed, up to its `ret`."""
    end = kernel.terms.index("ret")
    written = {"r": set(), "d": set()}
    for at, term in enumerate(kernel.terms[:end]):
        name, values = split(term)
        kinds = INSTRUCTIONS[name][1].split()

        def with_term(new, at=at):
            return kernel.terms[:at] + new + kernel.terms[at + 1:]

        yield f"without `{written_as(term)}`", with_term([])
        for other, (_, others) in INSTRUCTIONS.items():
            if other != name and others.split() == kinds and kinds:
                yield f"`{other}` for `{name}`", with_term([" ".join([other, *map(str, values)])])
        for k, kind in enumerate(kinds):
            if kind[0] in "co":
                news = [values[k] + 1, values[k] + 4]
            elif kind[0] == "p":
                news = [i for i in range(len(kernel.widths)) if i != values[k]]
            elif kind in "RD":
                news = range(min(3, kernel.counts[kind == "D"]))
            else:
                news = sorted(written["r" if kind == "r" else "d"])
            for new in news:
                if new != values[k]:
                    yield f"operand {k} of `{written_as(term)}` is {new}", with_term(
                        [" ".join([name, *map(str, values[:k] + [new] + values[k + 1:])])])
        for kind, value in zip(kinds, values):
            if kind in "RD":
                written[kind.lower()].add(value)


def renumbered(kernel):
    """The same code with two registers exchanged that hold no local of MIR."""
    end = kernel.terms.index("ret")
    kinds = [INSTRUCTIONS[split(term)[0]][1].split() for term in kernel.terms[:end]]
    places = set(re.findall(r"single \(b(\d+), (\d+)\)", kernel.proof))
    kind, bits = next((kind, bits) for kind, bits in (("R", "32"), ("D", "64"))
                      if any(kind in kinds[at] and kernel.terms[at].startswith("binary") for at in range(end)))
    free = [n for n in range(kernel.counts[kind == "D"]) if (bits, str(n)) not in places]
    one = next(split(term)[1][0] for term, own in zip(kernel.terms, kinds) if term.startswith("binary") and kind in own)
    other = next(n for n in free if n != one)
    assert one in free
    swap = {one: other, other: one}
    terms = []
    for term, own in zip(kernel.terms, kinds):
        name, values = split(term)
        same_width = kind.lower() + kind + ("a" if kind == "D" else "")
        terms.append(" ".join([name, *(str(swap.get(v, v) if k in same_width else v) for k, v in zip(own, values))]))
    assert terms != kernel.terms[:end]
    return terms + kernel.terms[end:]


def results(kernel, terms, inputs):
    """What the simulator gives for each input, or why it stops."""
    machine = ptxsim.Machine({kernel.function: parse_function(kernel.text(terms))}, {})
    given = []
    for memory, arguments in inputs:
        machine.memory = ptxsim.Memory()
        machine.memory.write(AT, memory)
        try:
            given.append(bytes(machine.run(kernel.function, [n.to_bytes(width // 8, "little") for n, width in zip(arguments, kernel.widths)])))
        except ptxsim.Trap:
            given.append(None)
        except KeyError as key:  # an address in a register that nobody has written
            assert key.args[0].startswith("%"), key
            given.append(None)
    return given


def parse_function(text):
    with tempfile.NamedTemporaryFile("w", suffix=".ptx") as file:
        file.write(text)
        file.flush()
        (function,) = ptxsim.parse(file.name)[0].values()
    return function


AT = 0x10000


def decoder_names():
    """All of upstream's decoder of MIR that AnTT has to be told to look into. rattle-ptx names what a proof needs, and
    changed MIR can have anything."""
    names = []
    for module in ("Parser", "Shape", "Shapes", "Grammar", "Sound", "Nesting"):
        with open(f"{upstream}/compiler/mir/specs/Internal/{module}.antt") as file:
            names += [f"{module}.{name}" for name in re.findall(r"^\s*unfoldable pub ([^\s:]+)", file.read(), re.M)]
    return "unfolding bodies Bodies.body_of " + " ".join(names)


def claims(kernel, rng):
    """AnTT that says that the checker refuses what is wrong: each changed code that gives something else in the simulator,
    and MIR with any byte of the function's body changed. Gives that, and the counts of both and of changes to the code that
    make no difference."""
    inputs = [(rng.randbytes(64), [AT, rng.getrandbits(rng.choice([3, 8, 32]))]) for _ in range(12)]
    right = results(kernel, kernel.terms, inputs)
    assert None not in right
    every = list(changes(kernel))
    wrong = {what: terms for what, terms in every if results(kernel, terms, inputs) != right}
    # A changed type in the function's header can leave the theorem true: a value of another type than its local's is
    # undefined in MIR. So this changes only the statements, which come last, after their count and size.
    size = next(n for n in range(len(kernel.body)) if kernel.body[-n - 4:-n or None][:4] == n.to_bytes(4, "little"))
    bodies = [kernel.body[:at] + bytes([(kernel.body[at] + more) % 256]) + kernel.body[at + 1:]
              for at in range(len(kernel.body) - size - 5, len(kernel.body)) for more in (1, 3, 255)]
    changed = ",\n    ".join(f"[ {', '.join(map(str, body))} ]" for body in bodies)
    moved = renumbered(kernel)
    assert results(kernel, moved, inputs) == right
    codes = "".join(f"\n    -- {what}\n    record code {{ body = [ {', '.join(terms)} ] }}," for what, terms in wrong.items())
    unfolding = kernel.proof[kernel.proof.index("unfolding "):kernel.proof.index("\ntheorem = ")]
    uses = "\n".join(line for line in kernel.proof.splitlines() if line.startswith("use Rattle.mir."))
    return f"""-- Written by tests/refinement/run.py: the checker refuses these changed versions of `{kernel.name}`.

{uses}
from Prim.Native.Nat use ℕ
from Proof use code, places
from RattlePtx.Checker use accepts
from RattlePtx.Proved use accepts_decoded
from RattlePtx.Statement use decode, decode_types
from RattlePtx.Syntax use
    Function, add_u64, and_b32, b32, b64, binary, cvt_u64_u32, div_u64, ld, ld_param, mov, mov_constant, mul_lo_u64,
    rem_u32, ret, shr_u32, st_param, trap, xor_b32
use RattlePtxFiles as Given
from std.Bool use Bool, false, true
from std.List use List, [], map, ◌∷◌
from std.Option use none, some
from std.Path use refl, ◌≡◌

codes : List Function
codes = [{codes.rstrip(',')}
  ]

refuses_code : elim (decode Given.mir) [
  | some mir ↦ map (λ changed. accepts (decode_types Given.types) mir changed places) codes
  | none ↦ []
]
    ≡ [ {', '.join(['false'] * len(wrong))} ]
{unfolding.replace('unfolding ', 'unfolding codes ', 1)}
refuses_code = refl

-- The proof is about what the code does, so it doesn't mind which registers hold what is in between.
accepts_renumbered : accepts_decoded (decode Given.mir) (decode_types Given.types)
      (record code {{ body = [ {', '.join(moved)} ] }}) places
    ≡ true
{unfolding}
accepts_renumbered = refl

bodies : List (List ℕ)
bodies = [
    {changed}
  ]

refuses_mir : map (λ changed. accepts_decoded (decode changed) (decode_types Given.types) code places) bodies
    ≡ [ {', '.join(['false'] * len(bodies))} ]
{decoder_names()}
refuses_mir = refl
""", len(wrong), len(every) - len(wrong), len(bodies)


def check(kernel, out, cache):
    """Every check of one kernel. Gives lines to print, and how many are wrong."""
    said, bad = [], 0

    def say(what, ok, report=""):
        nonlocal bad
        bad += not ok
        said.append(f"  {kernel.name}: {what}" + ("" if ok else f": WRONG\n{report}"))

    assert kernel.text(kernel.terms) in kernel.ptx
    folder = kernel.lay_out(f"{out}/{kernel.name}")
    code, report = antt(f"{folder}/src", cache)
    say("the PTX does what its MIR says, by the proof that rattle-ptx wrote", accepted(code, report, "Proof"), report)

    # A changed file with the proof as it is.
    comma = kernel.ptx.index(", ", kernel.ptx.index("cvt.", kernel.ptx.index("ld.u")) if "cvt." in kernel.ptx.split("st.param")[0] else kernel.ptx.index("mov.", kernel.ptx.index("ld.u")))
    digit = next(at for at in range(comma, len(kernel.ptx)) if kernel.ptx[at].isdigit())
    other_ptx = kernel.ptx[:digit] + str((int(kernel.ptx[digit]) + 1) % 10) + kernel.ptx[digit + 1:]
    other_mir = kernel.body[:-1] + bytes([kernel.body[-1] + 1])
    for name, ptx, body in (("its .ptx file", other_ptx, None), ("its MIR", None, other_mir)):
        place = kernel.lay_out(f"{out}/{kernel.name}_{'mir' if body else 'ptx'}_changed", ptx, body)
        code, report = antt(f"{place}/src", cache)
        say(f"no theorem with {name} changed", code == 1 and "TypeMismatch: in `theorem`" in report, report)

    text, codes, same, bodies = claims(kernel, random.Random(6))
    os.makedirs(f"{folder}/refused/src")
    with open(f"{folder}/refused/src/Lib.antt", "w") as file:
        file.write(text)
    project(f"{folder}/refused", "Refused", {**MOUNTS, "RattlePtxFiles": f"{folder}/files", "Proof": folder})
    code, report = antt(f"{folder}/refused/src", cache)
    say(f"refused: {codes} changed instructions ({same} more give the same results) and {bodies} changed bytes of MIR. "
        "Accepted: other registers for what is in between",
        # Copies of a struct leave the same number in several registers, so exchanging those changes nothing.
        accepted(code, report, "Refused") and codes > 20 and same <= max(3, codes // 4), report)
    return said, bad


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    proved, out = (os.path.abspath(path) for path in sys.argv[1:])
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    MOUNTS.update(libraries(f"{out}/libraries"))
    cache = f"{out}/cache"

    shutil.copytree(f"{root}/refinement/src", f"{out}/theorem/src")
    project(f"{out}/theorem", "RattlePtx", dict(MOUNTS))
    code, report = antt(f"{out}/theorem/src", cache)
    if not accepted(code, report, "RattlePtx"):
        sys.exit(f"  the theorem behind the proofs: WRONG\n{report}")
    count = re.search(r"library `RattlePtx`: .*?(\d+) declaration", report)[1]
    print(f"  the theorem behind the proofs: {count} declarations, no axioms, no holes")
    MOUNTS["RattlePtx"] = f"{out}/theorem"

    kernels = [Kernel(proved, name, crate) for name, crate in KERNELS]
    bad = 0
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        for said, wrong in pool.map(lambda kernel: check(kernel, out, cache), kernels):
            print("\n".join(said), flush=True)
            bad += wrong
    print("refinement: " + (f"{bad} problems" if bad else f"{len(kernels)} kernels, all as expected"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
