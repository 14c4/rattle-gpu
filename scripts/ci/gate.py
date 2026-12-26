#!/usr/bin/env python3
"""Says whether every check has passed for a commit, from the results that scripts/check.sh wrote.

usage: gate.py RESULTS_DIR COMMIT [GROUP...]        (default: every group)

It wants a pass for each line of scripts/ci/checks.tsv in these groups, and for what those need, and exits 1 for anything else: no results or half of them,
another commit, a check that failed, wasn't run, isn't there or is there twice, a group in two files or in none, or a line that it doesn't know.
Prints a table in Markdown. A group may have been run by itself, so there may be several files, and what two groups need is in both.
"""
import os
import sys

root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def table(path=f"{root}/scripts/ci/checks.tsv"):
    """Each check's group, what it needs, and its title."""
    checks = {}
    with open(path) as file:
        for line in file:
            if line.strip() and not line.startswith("#"):
                name, group, needs, title = line.rstrip("\n").split("\t")
                if name in checks:
                    raise ValueError(f"{name} is there twice")
                checks[name] = (group, [] if needs == "-" else needs.split(","), title)
    return checks


def wanted(checks, groups):
    """The checks of these groups and all that they need."""
    found, left = set(), [name for name, (group, _, _) in checks.items() if group in groups]
    while left:
        name = left.pop()
        if name not in found:
            found.add(name)
            left += checks[name][1]
    return found


def problems_of(path, commit, checks):
    """What is wrong with one file, its groups, and what it says of each check."""
    with open(path) as file:
        rows = [line.rstrip("\n").split("\t") for line in file]
    problems, states = [], {}
    if [row[0] for row in rows[:3]] != ["commit", "full", "groups"] or len(rows) < 4 or rows[-1][0] != "end" or any(len(row) != 2 for row in [*rows[:3], rows[-1]]):
        return ["it isn't whole"], [], {}
    groups = rows[2][1].split()
    if rows[0][1] != commit:
        problems.append(f"it is of commit {rows[0][1] or '(none)'}")
    if rows[-1][1] != "GREEN":
        problems.append(f"it ends with {rows[-1][1]}")
    for row in rows[3:-1]:
        if len(row) != 4 or row[0] != "check":
            problems.append(f"a line that nobody knows: {' '.join(row)}")
        elif row[1] in states:
            problems.append(f"{row[1]} is there twice")
        else:
            states[row[1]] = (row[2], row[3])
            if row[2] != "ok":
                problems.append(f"{row[1]}: {row[2]}{f' ({row[3]})' if row[3] else ''}")
    expected = wanted(checks, groups)
    problems += [f"{name} has no result" for name in checks if name in expected and name not in states]
    problems += [f"{name} isn't a check of {', '.join(groups)}" for name in states if name not in expected]
    return problems, groups, states


def judge(place, commit, groups, checks):
    """What is wrong, and what the results say of each check, by file."""
    problems, found, seen = [], {}, []
    if not commit:
        problems.append("no commit is given")
    known = {group for group, _, _ in checks.values()}
    groups = set(groups) or known
    problems += [f"there is no group {group}" for group in sorted(groups - known)]
    for name in sorted(os.listdir(place)) if os.path.isdir(place) else []:
        wrong, own, states = problems_of(f"{place}/{name}", commit, checks)
        problems += [f"{name}: {what}" for what in wrong]
        found[name] = states
        seen += own
    problems += [f"no results of the group {group}" for group in sorted(groups - set(seen))]
    problems += [f"results of the group {group}, which nobody asked for" for group in sorted(set(seen) - groups)]
    problems += [f"the group {group} has results twice" for group in sorted(set(seen)) if seen.count(group) > 1]
    return problems, found


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    checks = table()
    problems, found = judge(sys.argv[1], sys.argv[2], sys.argv[3:], checks)
    print("### Checks\n\n| Check | Result |\n|---|---|")
    for name in checks:
        said = {" ".join(filter(None, (state, f"({why})" if why else ""))) for states in found.values() for own, (state, why) in states.items() if own == name}
        if said:
            print(f"| {checks[name][2]} | {', '.join(sorted(said))} |")
    print("\n" + ("Every check has passed." if not problems else "**Not passed:**\n\n" + "\n".join(f"- {what}" for what in problems)))
    sys.exit(bool(problems))


if __name__ == "__main__":
    main()
