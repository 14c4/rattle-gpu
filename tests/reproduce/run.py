#!/usr/bin/env python3
"""Tests scripts/reproduce.sh in small repositories whose scripts do nothing but pass, or fail if they are told to. So it shows what reproduce.sh makes of
their answers, and nothing about the project's results.

usage: run.py        (a few seconds; bash, git and any Python from 3.9 on)
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# Each says in ~/ran that it ran, with what it sees of the environment.
STEP = """#!/usr/bin/env bash
echo "NAME $*" >> ~/ran
env > ~/environment
"""
SCRIPTS = {"scripts/setup.sh": STEP + "mkdir -p ~/rattle-gpu-env ~/bin\nln -sf \"$(command -v python3)\" ~/bin/python3.13\necho 'export PATH=~/bin:$PATH READY=1' > ~/rattle-gpu-env/env.sh\n",
           "scripts/check.sh": STEP + '[ "$READY" = 1 ]\n', "scripts/weekly.sh": STEP + '[ "$READY" = 1 ]\n',
           "tests/scene_dump/check.py": "import os\nopen(os.path.expanduser('~/ran'), 'a').write('cpu\\n')\n", "golden.txt": "as committed\n"}
bad = 0


def say(what, ok, more=""):
    global bad
    bad += not ok
    print(f"  {what}: " + ("ok" if ok else f"WRONG\n{more}"))


def git(place, *words):
    return subprocess.run(["git", "-c", "user.name=test", "-c", "user.email=test@example.com", *words], cwd=place, check=True, capture_output=True, text=True).stdout.strip()


class Project:
    """A repository with reproduce.sh and stand-ins, and a folder to work in."""

    def __init__(self, place):
        self.home, self.work, self.tools = f"{place}/repository", f"{place}/work", f"{place}/tools"
        for path, text in SCRIPTS.items():
            self.write(path, text.replace("NAME", os.path.basename(path)))
        shutil.copy(f"{root}/scripts/reproduce.sh", f"{self.home}/scripts/reproduce.sh")
        git(self.home, "init", "-q")
        self.commit()
        self.disk(1000)

    def write(self, path, text):
        os.makedirs(os.path.dirname(f"{self.home}/{path}"), exist_ok=True)
        with open(f"{self.home}/{path}", "w") as file:
            file.write(text)
        os.chmod(f"{self.home}/{path}", 0o755)

    def commit(self):
        git(self.home, "add", "-A")
        git(self.home, "commit", "-qm", "a commit")

    def disk(self, gigabytes):
        """What `df` says from now on."""
        os.makedirs(self.tools, exist_ok=True)
        with open(f"{self.tools}/df", "w") as file:
            file.write(f'#!/usr/bin/env bash\necho Avail\ncase "$*" in *-BG*) echo {gigabytes}G ;; *) echo {gigabytes * 1024}M ;; esac\n')
        os.chmod(f"{self.tools}/df", 0o755)

    def run(self, *parts, **more):
        done = subprocess.run([f"{self.home}/scripts/reproduce.sh", self.work, *parts], capture_output=True, text=True,
                              env={**os.environ, "PATH": f"{self.tools}:{os.environ['PATH']}", **more})
        return done.returncode, done.stdout + done.stderr

    def ran(self):
        try:
            with open(f"{self.work}/home/ran") as file:
                return [line.split()[0] for line in file]
        except FileNotFoundError:
            return []

    def report(self):
        with open(f"{self.work}/report.md") as file:
            return dict(re.findall(r"^\| (\w+) \| (ok|FAIL|not run) \|", file.read(), re.M))


def test(what):
    """Runs a function on a project of its own."""
    def run(check):
        with tempfile.TemporaryDirectory() as place:
            try:
                check(Project(place), lambda more, ok, said="": say(f"{what}: {more}", ok, said))
            except Exception as error:
                say(f"{what}: it ran to its end", False, repr(error))
    return run


@test("all pass")
def _(it, say):
    code, said = it.run(SECRET="mine", CARGO_HOME="/elsewhere", RATTLE_HOME="/elsewhere", HTTPS_PROXY="http://proxy")
    say("it passes", code == 0 and "ALL PASSED: setup check cpu link" in said, said)
    say("the four parts ran, in order", it.ran() == ["setup.sh", "check.sh", "cpu", "weekly.sh"], it.ran())
    say("the report has them", it.report() == dict.fromkeys(["setup", "check", "cpu", "link"], "ok"), it.report())
    with open(f"{it.work}/home/environment") as file:
        seen = dict(line.rstrip("\n").split("=", 1) for line in file if "=" in line)
    say("nothing of the caller's environment is there but the proxy", not {"SECRET", "CARGO_HOME", "RATTLE_HOME"} & set(seen) and seen["HTTPS_PROXY"] == "http://proxy", seen)
    say("HOME is in the folder", seen["HOME"] == f"{it.work}/home", seen["HOME"])
    code, said = it.run("all")
    say("a second run does only what is left", code == 0 and it.ran() == ["setup.sh", "check.sh", "cpu", "weekly.sh", *["weekly.sh"] * 5], it.ran())


@test("a part fails")
def _(it, say):
    it.write("scripts/check.sh", "exit 1\n")
    it.commit()
    code, said = it.run()
    say("so does the whole", code == 1 and "NOT ALL PASSED" in said, said)
    say("the others ran", it.report() == {"setup": "ok", "check": "FAIL", "cpu": "ok", "link": "ok"}, it.report())
    say("another part by itself can pass", it.run("cpu")[0] == 0)
    say("and the one that failed is tried again", it.run("check")[0] == 1)


@test("the setup fails")
def _(it, say):
    it.write("scripts/setup.sh", "exit 1\n")
    it.commit()
    code, said = it.run()
    say("nothing else is run", code == 1 and it.ran() == [] and it.report() == {"setup": "FAIL", "check": "not run", "cpu": "not run", "link": "not run"}, said)
    say("a part without its setup is red", it.run("link")[0] == 1)


@test("a part passes and changes a committed file")
def _(it, say):
    it.write("scripts/check.sh", "echo changed > golden.txt\n")
    it.commit()
    code, said = it.run("setup", "check")
    say("it is red", code == 1 and it.report()["check"] == "FAIL" and "it changed committed files" in said, said)


@test("a part passes and commits a change")
def _(it, say):
    it.write("scripts/check.sh", "echo changed > golden.txt\ngit -c user.name=x -c user.email=x@example.com commit -qam changed\n")
    it.commit()
    code, said = it.run("setup", "check")
    say("it is red", code == 1 and "another commit" in said, said)


@test("too little disk")
def _(it, say):
    it.disk(20)
    code, said = it.run()
    say("the part that needs more is red and doesn't run", code == 1 and it.report() == {"setup": "ok", "check": "ok", "cpu": "ok", "link": "FAIL"} and "weekly.sh" not in it.ran(), said)


@test("what is in the way")
def _(it, say):
    it.write("golden.txt", "not committed\n")
    code, said = it.run("setup")
    with open(f"{it.work}/rattle-gpu/golden.txt") as file:
        say("a change that isn't committed is left out, and it says so", code == 0 and file.read() == "as committed\n" and "aren't committed" in said, said)
    it.commit()
    say("a folder of another commit is refused", it.run("setup")[0] == 2)
    os.makedirs(f"{it.work}2")
    with open(f"{it.work}2/file", "w"):
        pass
    it.work += "2"
    code, said = it.run("setup")
    say("so is a folder with other files", code == 2 and os.listdir(it.work) == ["file"], said)
    say("an unknown part is refused", it.run("everything")[0] == 2)


print("reproduce.sh, with stand-ins: " + ("SOME WRONG" if bad else "all as expected"))
sys.exit(bool(bad))
