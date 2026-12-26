#!/usr/bin/env python3
"""Tests that scripts/reproduce.sh says so and runs nothing where nobody takes note of processes that have ended, as in a container without an init (E171).

usage: zombies.py        (under a minute; Linux, bash and git)
"""
import os
import shutil
import subprocess
import sys
import tempfile

root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# Runs a command as the process that gets the orphans below it (PR_SET_CHILD_SUBREAPER). It waits for the command, and for them only if it is told to.
PARENT = """
import ctypes, os, subprocess, sys
ctypes.CDLL(None).prctl(36, 1, 0, 0, 0)
command = subprocess.Popen(sys.argv[2:])
while sys.argv[1] == "waits":
    ended, status = os.wait()
    if ended == command.pid:
        sys.exit(os.waitstatus_to_exitcode(status))
sys.exit(command.wait())
"""
bad = 0
for how, expected in (("waits", 0), ("doesn't", 2)):
    with tempfile.TemporaryDirectory() as place:
        os.makedirs(f"{place}/repository/scripts")
        shutil.copy(f"{root}/scripts/reproduce.sh", f"{place}/repository/scripts")
        with open(f"{place}/repository/scripts/setup.sh", "w") as file:
            file.write("echo it ran > ~/ran\n")
        for words in (["init", "-q"], ["add", "-A"], ["-c", "user.name=test", "-c", "user.email=test@example.com", "commit", "-qm", "a commit"]):
            subprocess.run(["git", *words], cwd=f"{place}/repository", check=True)
        done = subprocess.run([sys.executable, "-c", PARENT, how, f"{place}/repository/scripts/reproduce.sh", f"{place}/work", "setup"], capture_output=True, text=True)
        ran = os.path.exists(f"{place}/work/home/ran")
        ok = done.returncode == expected and ran == (expected == 0) and ("--init" in done.stderr) == (expected == 2)
        bad += not ok
        print(f"  a parent that {how if how == 'waits' else 'does not wait'}: " + ("ok" if ok else f"WRONG\n{done.returncode}\n{done.stdout}{done.stderr}"))
print("zombies: " + ("SOME WRONG" if bad else "all as expected"))
sys.exit(bool(bad))
