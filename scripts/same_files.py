#!/usr/bin/env python3
"""Says whether the files of a folder are those of the last commit, for files that a check has just made again.

usage: same_files.py FOLDER        (in the repository; exits 1 if one differs, is new or is gone)

Of a .gz file what is in it counts. How well it is packed depends on Python's zlib, so if nothing else differs this puts the committed file back.
"""
import gzip
import os
import subprocess
import sys


def git(*words):
    return subprocess.run(["git", *words], check=True, capture_output=True).stdout


def content(name, data):
    return gzip.decompress(data) if name.endswith(".gz") else data


def differences(folder):
    kept = set(git("ls-tree", "-r", "--name-only", "-z", "HEAD", "--", f"{folder}/").decode().split("\0")) - {""}
    here = {os.path.join(place, name) for place, _, names in os.walk(folder) for name in names}
    found = [f"{name} isn't there any more" for name in sorted(kept - here)] + [f"{name} is new" for name in sorted(here - kept)]
    if not kept:
        found.append(f"the last commit has nothing in {folder}")
    for name in sorted(kept & here):
        old = git("show", f"HEAD:{name}")
        with open(name, "rb") as file:
            new = file.read()
        if old == new:
            continue
        try:
            same = content(name, old) == content(name, new)
        except (OSError, EOFError):
            same = False
        if same:
            with open(name, "wb") as file:
                file.write(old)
        else:
            found.append(f"{name} isn't as committed")
    return found


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    found = differences(os.path.normpath(sys.argv[1]))
    print("\n".join(f"  {what}" for what in found) if found else f"{sys.argv[1]} is as committed")
    sys.exit(bool(found))


if __name__ == "__main__":
    main()
