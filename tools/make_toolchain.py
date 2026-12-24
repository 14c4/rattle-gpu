#!/usr/bin/env python3
"""Makes the folder of a Rattle toolchain that rattle-gpu's scripts use, from upstream's own Bazel rules.

usage: make_toolchain.py BAZEL RATTLE_SRC OUT_DIR [BAZEL_OPTION]...

RATTLE_SRC is upstream's rattle/ folder with the compiler as build/rattle and the library's proof results in
build/checked. A program with an empty `main` is built there with those results, which upstream calls trusted: this
proves the program and not the library. Then OUT_DIR gets:
  bin/rattle              the compiler
  lib/CRATE.rti, ...      links to the standard library's compiled crates
  toolchain/root          what the steps of a proof read, at the paths that Bazel gives them
  toolchain/steps/*.args  the options of the program's `bodies`, `theorem` and `verdict` steps, one word a line, with
                          @NAME@, @OUT@, @ROOT@ and @EXTRA@ for the program's own (scripts/prove.py fills them in)
OUT_DIR must not exist yet. It is made under another name first, so an interrupted run leaves none.
"""
import json
import os
import shutil
import subprocess
import sys

LIBRARIES = ["core", "os", "access", "heap", "global", "alloc", "std"]
STEPS = {"RattleBodies": "bodies", "RattleTheorem": "theorem", "RattleVerdict": "verdict"}
PROBE = "rattle_gpu_probe"


def template(step, words, stem, source):
    """A step's options, with placeholders for what belongs to the program."""
    out = []
    for word in words:
        if word == PROBE:
            word = "@NAME@"
        elif word == source:
            word = "@ROOT@"
        elif word.startswith(stem + "."):
            word = "@OUT@" + word[len(stem):]
        if word == "--untracked":
            out.append("@EXTRA@")
        if PROBE in word:
            sys.exit(f"make_toolchain: {step} has an unexpected word: {word}")
        out.append(word)
    ends = {"bodies": ["@ROOT@"], "theorem": ["@EXTRA@", "--untracked", "@ROOT@"], "verdict": ["@OUT@.theorem"]}[step]
    if out[0] != step or out[-len(ends):] != ends:
        sys.exit(f"make_toolchain: {step} isn't laid out as scripts/prove.py expects: {out[0]} ... {out[-3:]}")
    return out


def copy(source, target):
    os.makedirs(os.path.dirname(target), exist_ok=True)
    if os.path.isdir(source):
        shutil.copytree(source, target, symlinks=False, dirs_exist_ok=True)
    else:
        shutil.copyfile(source, target)


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    bazel, source, out, options = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), os.path.abspath(sys.argv[3]), sys.argv[4:]
    if os.path.exists(out):
        sys.exit(f"make_toolchain: {out} exists already")
    probe = f"{source}/{PROBE}"

    def run(command, *words):
        done = subprocess.run([bazel, command, *options, "--define", "checked=take", *words], cwd=source, stdout=subprocess.PIPE, text=True)
        if done.returncode:
            sys.exit(f"make_toolchain: bazel {command} failed")
        return done.stdout

    try:
        os.makedirs(f"{probe}/src", exist_ok=True)
        with open(f"{probe}/BUILD.bazel", "w") as file:
            file.write('load("//bazel:rules.bzl", "rattle_binary")\n\n'
                       f'rattle_binary(\n    name = "{PROBE}",\n    deps = ["//library/std"],\n)\n')
        with open(f"{probe}/src/main.rt", "w") as file:
            file.write("fn main() -> u8 {\n    0\n}\n")

        target = f"//{PROBE}:{PROBE}"
        run("build", target)
        run("build", "--output_groups=code", *[f"//library/{c}" for c in LIBRARIES])
        actions = json.loads(run("aquery", "--output=jsonproto", f'mnemonic("Rattle(Bodies|Theorem|Verdict)", {target})'))["actions"]
        root = run("info", "execution_root").strip()
    finally:
        shutil.rmtree(probe, ignore_errors=True)

    found = {STEPS[action["mnemonic"]]: action["arguments"] for action in actions}
    if len(actions) != 3 or len(found) != 3:
        sys.exit(f"make_toolchain: expected one action of each kind, not {[action['mnemonic'] for action in actions]}")

    made = out + ".partial"
    if os.path.exists(made):
        shutil.rmtree(made)
    os.makedirs(f"{made}/toolchain/steps")
    os.makedirs(f"{made}/lib")
    os.makedirs(f"{made}/bin")
    shutil.copy(f"{source}/build/rattle", f"{made}/bin/rattle")

    # The first word is the compiler, at the top of Bazel's folder of outputs.
    bin_dir = os.path.dirname(found["theorem"][0])
    paths = set()
    for step, (_, *words) in found.items():
        stem = f"{bin_dir}/{PROBE}/{PROBE}"
        with open(f"{made}/toolchain/steps/{step}.args", "w") as file:
            file.write("\n".join(template(step, words, stem, f"{PROBE}/src/main.rt")) + "\n")
        for word in words:
            path = word.partition("=")[2] or word
            if "/" in path and PROBE not in path:
                paths.add(path)
    # The steps also read files beside those that their options name, as a crate's .contracts.below.
    for crate in LIBRARIES:
        folder = f"{bin_dir}/library/{crate}"
        for name in os.listdir(f"{root}/{folder}"):
            if name.startswith(f"{crate}.") and os.path.isfile(f"{root}/{folder}/{name}"):
                paths.add(f"{folder}/{name}")
                extension = name[len(crate) + 1:]
                if extension.startswith("rt") and "." not in extension:
                    os.symlink(f"../toolchain/root/{folder}/{name}", f"{made}/lib/{name}")
    for path in sorted(paths):
        copy(f"{root}/{path}", f"{made}/toolchain/root/{path}")
    os.rename(made, out)
    print(f"made {out} from {len(paths)} of Bazel's files and folders")


if __name__ == "__main__":
    main()
