#!/usr/bin/env python3
"""Says whether a pull request changes only docs, and points out what a reviewer has to see. For .github/workflows/pull_request.yml.

usage: changes.py        (in GitHub Actions, in a checkout of the pull request's merge with depth 2; writes `kind=docs` or `kind=code` to $GITHUB_OUTPUT)

`docs` means that each change adds or edits an ordinary file of DOCS. Anything else is `code`, and gets every check: another file beside them, a file that is
deleted or renamed, a link or another mode, no change at all, or a commit that isn't the merge that it should be.

To the summary it writes which checks of scripts/ci/checks.tsv the pull request takes out, renames, changes or adds, which proofs it takes out, and which files it changes that decide
whether it passes. **That judges nothing:** a pull request can change its own judge, so someone has to look.
"""
import json
import os
import re
import subprocess
import sys

import gate
import proofs

# Files that no check reads. READMEs elsewhere are left out: scripts copy and hash whole folders.
DOCS = re.compile(r"README\.md|docs/[A-Za-z0-9_][A-Za-z0-9_.-]*\.md")
TABLE = "scripts/ci/checks.tsv"
JUDGES = re.compile(r"\.github/.*|scripts/.*|tests/.*|golden/.*|launch/(ray_tracer/unfinished|sums)/accepted\.(txt|py)|tools/ptxsim\.py", re.S)


def git(*words, place="."):
    done = subprocess.run(["git", *words], cwd=place, capture_output=True, text=True)
    if done.returncode:
        raise OSError(done.stderr.strip()[:300])
    return done.stdout


def changed(merge, head, place="."):
    """Each path that the merge changes in the base, with its status and modes. Fails if this isn't the merge of that head."""
    if not merge or not head:
        raise ValueError("the event has no commits")
    this, *parents = git("rev-list", "--parents", "-n", "1", "HEAD", place=place).split()
    if this != merge or len(parents) != 2 or parents[1] != head:
        raise ValueError(f"{this} isn't the merge of {head}")
    words = git("diff", "--raw", "-z", "--no-renames", "--no-abbrev", "HEAD^1", "HEAD", place=place).split("\0")[:-1]
    if len(words) % 2:
        raise ValueError("git's list of changes isn't as expected")
    found = []
    for about, path in zip(words[::2], words[1::2]):
        before, after, _, _, status = about.removeprefix(":").split(" ")
        found.append((path, status, before, after))
    return found


def is_docs(changes):
    return bool(changes) and all(DOCS.fullmatch(path) and (status, before, after) in (("A", "000000", "100644"), ("M", "100644", "100644")) for path, status, before, after in changes)


def shown(what):
    return (", ".join(what) or "nothing") if isinstance(what, list) else what


def differences(before, after):
    """What becomes of the checks from one table to the other: lines for the summary, and how many checks are gone or renamed."""
    gone, new = [name for name in before if name not in after], [name for name in after if name not in before]
    lines, lost = [], len(gone)
    for name in gone:
        heir = next((other for other in new if after[other][2] == before[name][2]), None)
        if heir:
            new.remove(heir)
            lines.append(f"- **renamed:** `{name}` is now `{heir}`")
        else:
            lines.append(f"- **removed:** `{name}` ({before[name][0]}): {before[name][2]}")
    for name in before:
        if name in after:
            for what, old, now in zip(("group", "needs", "says"), before[name], after[name]):
                if old != now:
                    lines.append(f"- changed: `{name}`, {what}: {shown(old)} → {shown(now)}")
    lines += [f"- added: `{name}` ({after[name][0]}): {after[name][2]}" for name in new]
    return lines, lost


def report(changes, place="."):
    """The summary, and what to warn of."""
    lines, warnings = [], []
    try:
        old, now = (gate.parse(git("show", f"{commit}:{TABLE}", place=place).splitlines()) for commit in ("HEAD^1", "HEAD"))
        said, lost = differences(old, now)
        if said:
            lines += ["### This pull request changes the list of checks", "", *said, ""]
        if lost:
            warnings.append(f"{lost} check{'s are' if lost > 1 else ' is'} removed or renamed. See the summary of this job.")
    except (OSError, ValueError) as problem:
        lines += ["### Whether checks were removed isn't known", "", f"{TABLE} can't be compared: {problem}", ""]
        warnings.append(f"{TABLE} can't be compared with the base's, so whether checks were removed isn't known")
    try:
        old, now = (proofs.lists(git("show", f"{commit}:{proofs.SOURCE}", place=place))[0] for commit in ("HEAD^1", "HEAD"))
        gone = [name for name in old if name not in now]
        if gone:
            lines += ["### This pull request takes proofs out", "", f"{proofs.SOURCE} doesn't have these any more, by their names: {', '.join(f'`{name}`' for name in gone)}", ""]
            warnings.append(f"{len(gone)} proof{'s are' if len(gone) > 1 else ' is'} removed or renamed. See the summary of this job.")
    except Exception as problem:  # the text is the pull request's
        lines += ["### Whether proofs were removed isn't known", "", f"{proofs.SOURCE} can't be compared: {type(problem).__name__}", ""]
        warnings.append(f"{proofs.SOURCE} can't be compared with the base's, so whether proofs were removed isn't known")
    judges = [f"- `{json.dumps(path)[1:-1]}`{' (deleted)' if status == 'D' else ''}" for path, status, _, _ in changes if JUDGES.fullmatch(path)]
    if judges:
        some = judges[:40] + ([f"- and {len(judges) - 40} more"] if len(judges) > 40 else [])
        lines += ["### It changes files that decide whether it passes", "", "A green `check` doesn't cover these changes. Someone has to read them.", "", *some, ""]
    return lines, warnings


def main():
    kind, why, lines, warnings = "code", "", [], []
    try:
        changes = changed(os.environ.get("GITHUB_SHA"), os.environ.get("HEAD_SHA"))
        kind = "docs" if is_docs(changes) else "code"
        lines, warnings = report(changes)
    except (OSError, ValueError) as problem:
        why = f" What it changes isn't known: {problem}."
        warnings = ["What this pull request changes isn't known, so whether checks were removed isn't either"]
    said = "Only docs change: their links are checked, and nothing else." if kind == "docs" else f"Every check runs.{why}"
    print("\n".join([said, *lines]))
    print("".join(f"::warning::{what}\n" for what in warnings), end="")
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as file:
        file.write("\n".join([said, "", *lines]) + "\n")
    with open(os.environ["GITHUB_OUTPUT"], "a") as file:
        file.write(f"kind={kind}\n")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit(__doc__)
    main()
