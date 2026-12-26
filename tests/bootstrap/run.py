#!/usr/bin/env python3
"""Tests scripts/bootstrap.sh on an upstream whose bootstrap only writes a file. So it shows what the script makes of what comes out, and nothing about the
Rattle compiler.

usage: run.py        (a few seconds; bash, git, curl, gcc, make and any Python from 3.9 on)
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BAZEL = '#!/bin/sh\necho "$@" >> ~/bazel\n'
BOOTSTRAP = "#!/bin/bash\nset -e\nenv > ~/environment\nmkdir -p build\nprintf 'a compiler' > build/rattle\nchmod +x build/rattle\n"
PACK = "#!/bin/bash\nset -e\ncd \"$(dirname \"$0\")/..\"\nbazel test //all\nprintf results > build/checked.tar.gz\n"
bad = 0


def sha256(text):
    return hashlib.sha256(text.encode()).hexdigest()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as file:
        file.write(text)
    os.chmod(path, 0o755)


def git(place, *words):
    return subprocess.run(["git", "-c", "user.name=test", "-c", "user.email=test@example.com", *words], cwd=place, check=True, capture_output=True, text=True).stdout.strip()


class Project:
    """A repository with bootstrap.sh and a setup.sh that has numbers, and an upstream with this bootstrap."""

    def __init__(self, place, bootstrap=BOOTSTRAP, pack=PACK, compiler="a compiler", library="results", bazel=BAZEL):
        self.place, self.work = place, f"{place}/work"
        upstream = f"{place}/upstream"
        write(f"{upstream}/rattle/bootstrap.sh", bootstrap)
        write(f"{upstream}/rattle/bootstrap/pack-checked.sh", pack)
        write(f"{upstream}/antt/Cargo.lock", "")
        write(f"{upstream}/.gitignore", "/rattle/build\n")
        git(upstream, "init", "-q")
        git(upstream, "add", "-A")
        git(upstream, "commit", "-qm", "a commit")
        commit = git(upstream, "rev-parse", "HEAD")
        write(f"{upstream}/later", "a later commit isn't built\n")
        git(upstream, "add", "-A")
        git(upstream, "commit", "-qm", "another")
        # The lines of setup.sh that the numbers are read from, as they are there, with other numbers.
        with open(f"{root}/scripts/setup.sh") as file:
            lines = file.read()
        for name, new in [("3237c1496bb7566637d2bacf51c67d8c984d4e56", commit), ("f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0", sha256(compiler)),
                          ("5e7eba556b6e8ea40790132df99c77328b25a58ea0beb02f2bbf1f9613d0f785", sha256(library)),
                          ("7f775b54bbec487efaf0f49ccda1d2ed02cd34f582edfdd6aeeec76e39ef585c", sha256(BAZEL))]:
            assert name in lines, f"setup.sh doesn't have {name}"
            lines = lines.replace(name, new)
        self.commit = commit
        write(f"{place}/repository/scripts/setup.sh", lines)
        shutil.copy(f"{root}/scripts/bootstrap.sh", f"{place}/repository/scripts/bootstrap.sh")
        write(f"{place}/bazel", bazel)
        # What upstream's bootstrap needs, where the script looks first. This rustup installs nothing.
        write(f"{self.work}/bin/rustup", "#!/bin/sh\necho \"$@\" >> ~/rustup\n")

    def run(self, *words, **more):
        done = subprocess.run([f"{self.place}/repository/scripts/bootstrap.sh", self.work, *words], capture_output=True, text=True,
                              env={**os.environ, "UPSTREAM": f"file://{self.place}/upstream", "BAZEL_URL": f"file://{self.place}/bazel", "NEEDS_MEMORY": "0", **more})
        return done.returncode, done.stdout + done.stderr


def test(what, **project):
    def run(check):
        def say(more, ok, said=""):
            global bad
            bad += not ok
            print(f"  {what}: {more}: " + ("ok" if ok else f"WRONG\n{said}"))
        with tempfile.TemporaryDirectory() as place:
            try:
                check(Project(place, **project), say)
            except Exception as error:
                say("it ran to its end", False, repr(error))
    return run


@test("the numbers of setup.sh come out")
def _(it, say):
    code, said = it.run("library")
    say("the library needs the compiler first", code == 2 and "there is no compiler" in said, said)
    code, said = it.run(SECRET="mine", CARGO_HOME="/elsewhere", JOBS="3")
    say("the compiler passes", code == 0 and "EQUAL" in said and "DIFFERENT" not in said, said)
    say("it is of setup.sh's commit", git(f"{it.work}/source", "rev-parse", "HEAD") == it.commit)
    with open(f"{it.work}/home/environment") as file:
        seen = dict(line.rstrip("\n").split("=", 1) for line in file if "=" in line)
    say("nothing of the caller's environment is there but JOBS", not {"SECRET", "CARGO_HOME"} & set(seen) and seen["JOBS"] == "3" and seen["HOME"] == f"{it.work}/home", seen)
    code, said = it.run()
    say("a second one needs a new folder", code == 2 and "starts from a new folder" in said, said)
    code, said = it.run("library")
    say("the library passes", code == 0 and said.count("EQUAL") == 2, said)
    with open(f"{it.work}/home/bazel") as file:
        say("Bazel gets the registry's file", all(f"--bazelrc={it.work}/bazelrc" in line for line in file))


@test("another compiler comes out", compiler="the right one")
def _(it, say):
    code, said = it.run()
    say("it fails", code == 1 and "DIFFERENT" in said and "EQUAL" not in said, said)


@test("other proof results come out", library="the right ones")
def _(it, say):
    it.run()
    code, said = it.run("library")
    say("it fails", code == 1 and "DIFFERENT" in said, said)


@test("the bootstrap fails after it has written a compiler", bootstrap=BOOTSTRAP + "exit 1\n")
def _(it, say):
    code, said = it.run()
    say("it fails", code == 2 and "the bootstrap failed" in said and "EQUAL" not in said, said)


@test("the bootstrap changes the source", bootstrap=BOOTSTRAP + "echo changed > note.txt\n")
def _(it, say):
    code, said = it.run()
    say("it fails", code == 2 and "it changed upstream's source" in said, said)


@test("the library's proofs fail", pack=PACK + "exit 1\n")
def _(it, say):
    it.run()
    code, said = it.run("library")
    say("it fails", code == 2 and "it failed after" in said, said)


@test("another Bazel is served", bazel=BAZEL + "# changed\n")
def _(it, say):
    it.run()
    code, said = it.run("library")
    say("it isn't run", code == 2 and "Bazel doesn't have the number" in said and not os.path.exists(f"{it.work}/home/bazel"), said)


@test("too little memory")
def _(it, say):
    code, said = it.run(NEEDS_MEMORY="100000")
    say("nothing is built", code == 2 and "GB of memory and swap" in said and not os.path.exists(f"{it.work}/source"), said)


@test("wrong words")
def _(it, say):
    say("another part is refused", it.run("everything")[0] == 2)
    os.remove(f"{it.place}/repository/scripts/setup.sh")
    code, said = it.run()
    say("so is a setup.sh without the numbers", code == 2 and "can't find" in said, said)


print("bootstrap.sh: " + ("all as expected" if not bad else f"{bad} WRONG"))
sys.exit(bad != 0)
