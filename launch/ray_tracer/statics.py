#!/usr/bin/env python3
"""Lists the statics of three programs that call the ray tracer's kernel, from their verdicts (E69).

usage: statics.py PROVED_DIR OUT_DIR        (PROVED_DIR is out/proved/pixel, which scripts/check.sh leaves; under a minute)

  - statics/default.rt, which owns a scene, with the default heap
  - the same with the allocator of `one_call`, which has no state and refuses each request
  - `one_call`, which is only lent a scene, where the verdict takes only what it reaches of each crate below it (`--sliced`)

Each gets a verdict, which refuses holes and axioms. The compiler doesn't prove statics/list.rs, which reads the verdicts.
This ends with ALL PASS if the statics are those named here. They are more than a GPU has. unfinished/trim.py makes a program without the two
that are too many.
"""
import concurrent.futures
import os
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
import check
from prove import antt_files, home, template, without

source = os.environ.get("RATTLE_SRC", os.path.expanduser("~/rattle-gpu-env/rattle/rattle"))
LIBRARY = ["core", "os", "access", "heap", "global", "alloc", "std"]
CRATES = [*check.BELOW, "ask"]
TABLES = {"core::num::elementary::quarter_turns::TWO_OVER_PI::promoted-0", "core::num::elementary::tables::sine::SINES::promoted-0"}
LEDGER = "alloc::alloc::LEDGER"
HEAP = {f"heap::{name}" for name in (
    "alloc::HEAPS", "hints::MARKS", "hints::IS_MARKED", "hints::TURN", "hints::START", "hints::FILLED", "shared::SHARED",
    "slots::WAITING", "alloc::kept::KEPT", "alloc::lent::FIRST", "alloc::lent::SECOND", "alloc::lent::LAST_SIZE")}


def lister(out):
    """Builds statics/list.rs against the compiler's own crates."""
    c = f"{source}/compiler"
    crates = [("std_lemmas", "lemmas/std", ""), ("goal_lemmas", "lemmas/goals", ",std_lemmas"), ("limits", "limits", ",goal_lemmas"),
              ("stack", "base/stack", ",goal_lemmas,limits"), ("base", "base", ",goal_lemmas,std_lemmas,limits"),
              ("encoding", "encoding", ",base,goal_lemmas,std_lemmas,limits"),
              ("mir", "mir", ",base,stack,encoding,goal_lemmas,std_lemmas,limits"), ("file_header", "cli/header", ",goal_lemmas")]
    done = subprocess.run(
        [f"{home}/bin/rattle", "build", "--unproved", "--crate-name", "list_statics", "--output", f"{out}/list_statics",
         "--library-crates", ",".join(LIBRARY), *[f"{name}={home}/lib/{name}.rti" for name in LIBRARY],
         *[f"{name}={c}/{place}/src/lib.rt,core,std{below}" for name, place, below in crates],
         f"list_statics={check.here}/statics/list.rs,core,std,base,encoding,mir,limits,file_header"],
        cwd=source, capture_output=True, text=True)
    if done.returncode:
        sys.exit(done.stdout + done.stderr)


def given(name, option, out, end, below=CRATES):
    return [word for d in below for word in (option, f"{out}/{d}.{end}")]


def sliced(proved, out, name):
    """A crate's theorem with its items one by one, so that a verdict can take some of them."""
    folder = f"{check.here}/ask" if name == "ask" else f"{os.path.dirname(proved)}/crates/pixel/{name}"
    stem, below = f"{out}/{name}", CRATES[:CRATES.index(name)]
    words = without(template("theorem", name, stem)[:-3], ("--output",))
    check.run("theorem", name, ["--sliced", *words, "--output", f"{stem}.sliced", *given(name, "--interface", out, "rti", below),
                                *given(name, "--contracts", out, "contracts", below), "--contracts", f"{stem}.contracts",
                                *antt_files("--antt", folder, "proofs"), "--untracked", f"{folder}/src/lib.rt"])


def statics(out, label, folder, ending):
    """Proves the program in this folder as `one_call`, links it with the crates below, and lists its statics."""
    name, stem, root = "one_call", f"{out}/{label}/one_call", f"{folder}/src/main.rt"
    os.makedirs(f"{out}/{label}", exist_ok=True)
    check.run("bodies", name, [*template("bodies", name, stem)[:-1], *given(name, "--interface", out, "rti"),
                               *given(name, "--codegen-interface", out, "rtc"), root])
    check.run("theorem", name, [*template("theorem", name, stem)[:-3], *given(name, "--interface", out, "rti"),
                                *given(name, "--contracts", out, "contracts"), *antt_files("--antt", folder, "proofs"),
                                *antt_files("--spec", folder, "specs"), "--untracked", root])
    words = without(template("verdict", name, stem), ("--output",))
    own = words.pop()
    check.run("verdict", name, ["--mir", "--output", f"{stem}.mir", *given(name, "--bodies", out, "rtb"), *words,
                                *[f"{out}/{d}.{ending}" for d in CRATES], own])
    if os.path.exists(f"{stem}.mir.axioms"):
        sys.exit(f"{label} rests on axioms")
    listed = subprocess.run([f"{out}/list_statics", f"{stem}.mir"], capture_output=True, text=True, check=True).stdout
    return [line.split() for line in listed.splitlines()]


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    proved, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    for name in os.listdir(proved):
        if name.split(".")[0] in check.BELOW and os.path.isfile(f"{proved}/{name}"):
            os.symlink(f"{proved}/{name}", f"{out}/{name}")

    # The two programs that own a scene.
    with open(f"{check.here}/one_call/src/main.rt") as file:
        text = file.read()
    allocator = text[text.index("use core::alloc"):text.index("use optics::")]
    with open(f"{check.here}/statics/default.rt") as file:
        owner = file.read()
    header = "from RattleGenerated.Prelude use ThisTarget\nmod proofs {𝓁} ⦃this_target : ThisTarget⦄ where\n\npub from Rattle.core.specs.Lemmas.Auto use auto as default_tactic\n"
    refusing = "pub mod Refusing\npub from Rattle.one_call.crate.proofs.Refusing {𝓁} use\n    " + ", ".join(
        f"impl-Allocator-for-Refuses-{name}-by_hand" for name in ("allocate", "allocate_zeroed", "deallocate", "reallocate")) + "\n"
    for label, source_text, proofs in (("default", owner, header), ("refusing", owner.replace("use optics::", allocator + "use optics::"), header + refusing)):
        for part in ("src", "proofs"):
            os.makedirs(f"{out}/crates/{label}/{part}")
        with open(f"{out}/crates/{label}/src/main.rt", "w") as file:
            file.write(source_text)
        with open(f"{out}/crates/{label}/proofs/Lib.antt", "w") as file:
            file.write(proofs)
    shutil.copytree(f"{check.here}/one_call/specs", f"{out}/crates/refusing/specs")
    shutil.copy(f"{check.here}/one_call/proofs/Refusing.antt", f"{out}/crates/refusing/proofs/Refusing.antt")

    lister(out)
    check.crate(out, "ask", check.BELOW, True)
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda name: sliced(proved, out, name), CRATES))

    fine = True
    for label, folder, ending, right in (
        ("default", f"{out}/crates/default", "theorem", TABLES | HEAP | {LEDGER, "one_call::__default_allocator::HEAP"}),
        ("refusing", f"{out}/crates/refusing", "theorem", TABLES | {LEDGER, "one_call::HEAP"}),
        ("lent", f"{check.here}/one_call", "sliced", TABLES | {LEDGER, "one_call::HEAP"}),
    ):
        found = statics(out, label, folder, ending)
        own = [name for kind, name, _ in found if kind == "static"]
        as_named = len(own) == len(right) and set(own) == right
        fine = fine and as_named
        print(f"{label}: {len(own)} statics besides the scene's" + ("" if as_named else ", which isn't what this file names"))
        for kind, name, access in found:
            print(f"    {kind} {name}, {access}")
    print("ALL PASS" if fine else "FAILED")
    sys.exit(not fine)


if __name__ == "__main__":
    main()
