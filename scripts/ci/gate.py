#!/usr/bin/env python3
"""Says whether every check has passed for a commit, from the results that scripts/check.sh wrote.

usage: gate.py RESULTS_DIR COMMIT full|quick all|GROUP...

It wants a pass for each line of scripts/ci/checks.tsv in these groups, and for what those need, and exits 1 for anything else: no results or half of them,
another commit, another mode than was asked for, as many pixels as the other mode simulates, proofs other than those of tests/refinement/run.py in these parts, a check that failed, wasn't run, isn't there or is there twice,
a group in two files or in none, or a line that it doesn't know.
Prints a table in Markdown. A group may have been run by itself, so there may be several files, and what two groups need is in both.
"""
import os
import sys

import proofs

# How many pixels scripts/check.sh simulates with --full, and without.
PIXELS = {"full": 9, "quick": 2}
# A name for more than one group. `all` is every group.
TOGETHER = {"refinement": [f"refinement-{part}" for part in proofs.PARTS]}

root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def parse(lines):
    """Each check's group, what it needs, and its title, from the lines of a checks.tsv."""
    checks = {}
    for line in lines:
        if line.strip() and not line.startswith("#"):
            name, group, needs, title = line.rstrip("\n").split("\t")
            if name in checks:
                raise ValueError(f"{name} is there twice")
            checks[name] = (group, [] if needs == "-" else needs.split(","), title)
    return checks


def table(path=f"{root}/scripts/ci/checks.tsv"):
    with open(path) as file:
        return parse(file)


def wanted(checks, groups):
    """The checks of these groups and all that they need."""
    found, left = set(), [name for name, (group, _, _) in checks.items() if group in groups]
    while left:
        name = left.pop()
        if name not in found:
            found.add(name)
            left += checks[name][1]
    return found


def problems_of(path, commit, mode, checks, parts):
    """What is wrong with one file, its groups, and what it says of each check."""
    with open(path) as file:
        rows = [line.rstrip("\n").split("\t") for line in file]
    problems, states = [], {}
    if [row[0] for row in rows[:5]] != ["commit", "full", "pixels", "proofs", "groups"] or len(rows) < 6 or rows[-1][0] != "end" or any(len(row) != 2 for row in [*rows[:5], rows[-1]]):
        return ["it isn't whole"], [], {}
    groups = rows[4][1].split()
    if rows[0][1] != commit:
        problems.append(f"it is of commit {rows[0][1] or '(none)'}")
    ran = {"1": "full", "0": "quick"}.get(rows[1][1], "in no known mode")
    if ran != mode:
        problems.append(f"it is {ran}, and {mode} was asked for")
    if rows[-1][1] != "GREEN":
        problems.append(f"it ends with {rows[-1][1]}")
    for row in rows[5:-1]:
        if len(row) != 4 or row[0] != "check":
            problems.append(f"a line that nobody knows: {' '.join(row)}")
        elif row[1] in states:
            problems.append(f"{row[1]} is there twice")
        else:
            states[row[1]] = (row[2], row[3])
            if row[2] != "ok":
                problems.append(f"{row[1]}: {row[2]}{f' ({row[3]})' if row[3] else ''}")
    expected = wanted(checks, groups)
    pixels = str(PIXELS[mode] if "pixels" in expected else 0)
    if rows[2][1] != pixels:
        problems.append(f"{rows[2][1]} pixels were simulated, and {mode} has {pixels}")
    own, named = [name for part, names in parts.items() if f"refinement-{part}" in expected for name in names], rows[3][1].split()
    if sorted(named) != sorted(own):
        problems.append(f"{len(named)} proofs passed, and its groups have {len(own)}: {', '.join(sorted({*named} ^ {*own})) or 'one is there twice'}")
    problems += [f"{name} has no result" for name in checks if name in expected and name not in states]
    problems += [f"{name} isn't a check of {', '.join(groups)}" for name in states if name not in expected]
    return problems, groups, states


def judge(place, commit, mode, groups, checks, parts):
    """What is wrong, and what the results say of each check, by file. `parts` has the proofs of each part (proofs.py)."""
    problems, found, seen = [], {}, []
    if not commit:
        problems.append("no commit is given")
    known = {group for group, _, _ in checks.values()}
    groups = known if list(groups) == ["all"] else {one for group in groups for one in TOGETHER.get(group, [group])}
    if not groups:
        problems.append("no group is given")
    problems += [f"there is no group {group}" for group in sorted(groups - known)]
    for name in sorted(os.listdir(place)) if os.path.isdir(place) else []:
        wrong, own, states = problems_of(f"{place}/{name}", commit, mode, checks, parts)
        problems += [f"{name}: {what}" for what in wrong]
        found[name] = states
        seen += own
    problems += [f"no results of the group {group}" for group in sorted(groups - set(seen))]
    problems += [f"results of the group {group}, which nobody asked for" for group in sorted(set(seen) - groups)]
    problems += [f"the group {group} has results twice" for group in sorted(set(seen)) if seen.count(group) > 1]
    return problems, found


def main():
    if len(sys.argv) < 5 or sys.argv[3] not in PIXELS:
        sys.exit(__doc__)
    checks = table()
    problems, found = judge(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:], checks, proofs.current())
    print(f"### Checks: {' '.join(sys.argv[4:])}, {sys.argv[3]}\n\n| Check | Result |\n|---|---|")
    for name in checks:
        said = {" ".join(filter(None, (state, f"({why})" if why else ""))) for states in found.values() for own, (state, why) in states.items() if own == name}
        if said:
            print(f"| {checks[name][2]} | {', '.join(sorted(said))} |")
    print("\n" + (f"Every check of {' '.join(sys.argv[4:])} has passed, {sys.argv[3]}, for {sys.argv[2]}." if not problems else "**Not passed:**\n\n" + "\n".join(f"- {what}" for what in problems)))
    sys.exit(bool(problems))


if __name__ == "__main__":
    main()
