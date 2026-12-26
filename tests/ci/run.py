#!/usr/bin/env python3
"""Tests what decides in the CI: which pushes aren't tested because a pull request's run covers them, which pull requests change only docs, when `check` is
green, and that scripts/check.sh and scripts/ci/gate.py are red if any check failed, wasn't run or has no result, or if another mode ran than was asked for.

usage: run.py        (under half a minute; any Python from 3.9 on, bash 5 and git)

No network: GitHub's answers are made up here. .github/workflows/suite.yml runs this first.
"""
import concurrent.futures
import glob
import os
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [f"{root}/scripts/ci", f"{root}/tests/ci"]
import duplicate
import gate
import proofs
import pulls
import stand_in

HOME, COMMIT = "owner/project", "a" * 40
bad = 0


def say(what, ok):
    global bad
    bad += not ok
    print(f"  {what}: " + ("ok" if ok else "WRONG"))


def pull(number=7, **changes):
    return {"number": number, "state": "open", "head": {"ref": "work", "sha": COMMIT, "repo": {"full_name": HOME}, **changes}}


def ran(**changes):
    return {"id": 1, "path": duplicate.WORKFLOW, "event": "pull_request", "head_sha": COMMIT, "head_branch": "work", "head_repository": {"full_name": HOME},
            "status": "in_progress", "conclusion": None, "created_at": "2026-01-01T12:00:02Z", "referenced_workflows": of(7), **changes}


def of(number, path=f"{HOME}/{duplicate.SUITE}"):
    return [{"path": f"{path}@{'c' * 40}", "sha": "c" * 40, "ref": f"refs/pull/{number}/merge"}]


def answer(pulls, runs, event="push", ref="refs/heads/work", this_run="5"):
    """What duplicate.py says if GitHub has these. A list of lists has the answers one after another, the last of them again and again."""
    left = {"pulls": list(pulls), "runs": list(runs)}

    def ask(path):
        if path.endswith("/actions/runs/5"):
            return {"created_at": "2026-01-01T12:00:00Z"}
        kind = "pulls" if "/pulls?" in path else "runs"
        now = left[kind].pop(0) if len(left[kind]) > 1 else left[kind][0]
        if isinstance(now, Exception):
            raise now
        return now if kind == "pulls" else {"workflow_runs": now}

    return duplicate.covered(event, ref, HOME, COMMIT, this_run, ask, lambda seconds: None)[0]


def decisions():
    yes = {
        "a pull request with a run under way": ([[pull()]], [[ran()]]),
        "a run that waits": ([[pull()]], [[ran(status="queued")]]),
        "a run that passed": ([[pull()]], [[ran(status="completed", conclusion="success")]]),
        "a run that failed, which the pull request shows": ([[pull()]], [[ran(status="completed", conclusion="failure")]]),
        "a pull request opened seconds after the push": ([[], [], [pull()]], [[ran()]]),
        "a run listed late": ([[pull()]], [[], [], [], [ran()]]),
        "a run listed before GitHub says whose it is": ([[pull()]], [[ran(referenced_workflows=[])], [ran()]]),
        "a run made seconds before the push's": ([[pull()]], [[ran(created_at="2026-01-01T11:59:40Z")]]),
        "a new run beside an old one of the same commit": ([[pull()]], [[ran(id=1, created_at="2026-01-01T09:00:00Z", status="completed", conclusion="cancelled"), ran(id=2)]]),
        "two pull requests of this branch and commit, each with a run": ([[pull(7), pull(8)]], [[ran(id=1), ran(id=2, referenced_workflows=of(8))]]),
        "a run of another pull request beside its own": ([[pull()]], [[ran(id=9, referenced_workflows=of(3)), ran()]]),
    }
    no = {
        "no pull request": ([[]], [[ran()]]),
        "a pull request at another commit": ([[pull(sha="b" * 40)]], [[ran()]]),
        "a pull request from another branch": ([[pull(ref="other")]], [[ran()]]),
        "a pull request from a fork": ([[pull(repo={"full_name": "other/project"})]], [[ran()]]),
        "a pull request whose fork is gone": ([[pull(repo=None)]], [[ran()]]),
        "a closed pull request": ([[{**pull(), "state": "closed"}]], [[ran()]]),
        "a pull request without a run, as with conflicts": ([[pull()]], [[]]),
        "a run of another commit": ([[pull()]], [[ran(head_sha="b" * 40)]]),
        "a run of another branch": ([[pull()]], [[ran(head_branch="other")]]),
        "a run of another workflow": ([[pull()]], [[ran(path=".github/workflows/check.yml")]]),
        "a run of another event": ([[pull()]], [[ran(event="push")]]),
        "GitHub refuses to list pull requests": ([OSError("403")], [[ran()]]),
        "GitHub refuses to list runs": ([[pull()]], [OSError("502")]),
        "an answer that isn't a list": ([{"message": "?"}], [[ran()]]),
        "a run with no status": ([[pull()]], [[{"path": duplicate.WORKFLOW}]]),
        "only a run from before, when the branch was at this commit already": ([[pull()]], [[ran(created_at="2026-01-01T09:00:00Z", status="completed", conclusion="success")]]),
        "a run from before that is still under way": ([[pull()]], [[ran(created_at="2026-01-01T11:50:00Z")]]),
        "a run of a closed pull request with this branch and commit": ([[pull(8)]], [[ran(referenced_workflows=of(7))]]),
        "a run that passed, of a closed pull request": ([[pull(8)]], [[ran(referenced_workflows=of(7), status="completed", conclusion="success")]]),
        "two pull requests of this branch and commit, and a run for one": ([[pull(7), pull(8)]], [[ran()]]),
        "a run whose pull request isn't known, though GitHub lists this one with it": ([[pull()]], [[ran(referenced_workflows=[], pull_requests=[{"number": 7}])]]),
        "a run that called another workflow": ([[pull()]], [[ran(referenced_workflows=of(7, f"{HOME}/.github/workflows/other.yml"))]]),
        "a run that called another repository's suite": ([[pull()]], [[ran(referenced_workflows=of(7, f"other/project/{duplicate.SUITE}"))]]),
        "its last run was cancelled, though one before it passed": ([[pull()]], [[ran(id=1, status="completed", conclusion="success"),
                                                                              ran(id=2, created_at="2026-01-01T12:00:09Z", status="completed", conclusion="cancelled")]]),
        "a pull request that is closed meanwhile": ([[pull()], []], [[ran()]]),
        "a second pull request that is opened meanwhile": ([[pull()], [pull(), pull(8)]], [[ran()]]),
        "a run with no time": ([[pull()]], [[ran(created_at=None)]]),
        **{f"a run that ended as {end}": ([[pull()]], [[ran(status="completed", conclusion=end)]]) for end in ("cancelled", "skipped", "action_required", "startup_failure", "stale", "neutral", None)},
    }
    for what, given in yes.items():
        say(f"not tested again: {what}", answer(*given) is True)
    for what, given in no.items():
        say(f"tested: {what}", answer(*given) is False)
    both = ([[pull()]], [[ran()]])
    say("tested: a push to main", answer(*both, ref="refs/heads/main") is False)
    say("tested: a tag", answer(*both, ref="refs/tags/work") is False)
    say("tested: a run by hand", answer(*both, event="workflow_dispatch") is False)
    say("tested: nothing is known of the push's own run", answer(*both, this_run="") is False)
    say("tested: nothing is known of the event", answer(*both, event="", ref="") is False)


def workflows():
    """Only pull_request.yml may have a job `check`, and that has to be red unless the suite passed for this very commit."""
    texts = {}
    for path in glob.glob(f"{root}/.github/workflows/*.y*ml"):
        with open(path) as file:
            texts[os.path.basename(path)] = file.read()
    named = re.compile(r"""^  ["']?check["']?:|^\s+name:\s*["']?check["']?\s*$""", re.M)
    say("`check` is a job of pull_request.yml alone", [name for name, text in texts.items() if named.search(text)] == ["pull_request.yml"])
    say("no workflow accepts new golden files", not any("--update-golden" in text for text in texts.values()))
    pulls.workflows(say, texts)


def halves():
    """proofs.py on run.py's list, on another one, and on logs."""
    with open(f"{root}/{proofs.SOURCE}") as file:
        names, heavy = proofs.lists(file.read())
    parts = proofs.parts(names, heavy)
    say("each proof of run.py is in one part, and both have some", sorted(parts[1] + parts[2]) == sorted(names) and all(parts.values()) and heavy <= set(names))
    needs = {name: needed for name, (_, needed, _) in gate.table().items()}
    say("the proofs whose files other checks read are in the parts that those need", "pixel_kernel" in parts[1] and "refinement-1" in needs["ptx-hash"]
        and "double" in parts[2] and all("refinement-2" in needs[name] for name in ("m10-join", "m10-derived")))
    queue = [sum(proofs.MINUTES.get(name, 0.5) for name in part if name in heavy) for part in parts.values()]
    say("neither part has much more to check one at a time", max(queue) < 1.25 * min(queue))
    more = proofs.parts([*names, "new"], heavy)
    say("a new proof is in one part", sorted(more[1] + more[2]) == sorted([*names, "new"]))
    say("the parts are the same each time", proofs.parts(names, set(sorted(heavy, reverse=True))) == parts)
    log = "  a: the PTX does what its MIR says, by the proof\n  a: no theorem with its MIR changed\n  b: the PTX does what its MIR says\n"
    say("the log names what passed", proofs.passed(f"{log}refinement: 2 proofs, all as expected\n") == ["a", "b"])
    for what, text in {"it says how many problems there are": f"{log}refinement: 1 problems\n", "it has no end": log, "it has fewer proofs than it says": f"{log}refinement: 3 proofs, all as expected\n",
                       "it is empty": ""}.items():
        say(f"nothing passed if {what}", proofs.passed(text) == [])
    for what, line in {"itself": "  a: the PTX does what its MIR says, by the proof: WRONG\n", "another check of it": "  a: no theorem with its MIR changed: WRONG\n"}.items():
        text = (log.replace("  a: the PTX does what its MIR says, by the proof\n", line) if what == "itself" else log + line) + "refinement: 2 proofs, all as expected\n"
        say(f"a proof didn't pass if the log has {what} as wrong", "a" not in proofs.passed(text))


def gates():
    """gate.py on results that are right, and with one thing wrong."""
    checks, parts = gate.table(), proofs.current()
    groups = list(dict.fromkeys(group for group, _, _ in checks.values()))
    order = list(checks)
    say("each check comes after what it needs, and has a group that check.sh knows", set(groups) == set(stand_in.GROUPS)
        and all(need in order[:order.index(name)] for name in order for need in checks[name][1]))

    def lines(own, commit=COMMIT, end="GREEN", full=1, pixels=None, named=None):
        some = gate.wanted(checks, own)
        names = [name for part in parts if f"refinement-{part}" in some for name in parts[part]] if named is None else named
        pixels = (9 if full else 2) * ("pixels" in some) if pixels is None else pixels
        return [f"commit\t{commit}", f"full\t{full}", f"pixels\t{pixels}", f"proofs\t{' '.join(names)}", f"groups\t{' '.join(own)}", *(f"check\t{name}\tok\t" for name in checks if name in some), f"end\t{end}"]

    def passes(files, asked=("all",), mode="full"):
        with tempfile.TemporaryDirectory() as place:
            for name, text in files.items():
                with open(f"{place}/{name}", "w") as file:
                    file.write("".join(f"{line}\n" for line in text))
            return not gate.judge(place, COMMIT, mode, asked, checks, parts)[0]

    whole, apart = lines(groups), {f"{group}.tsv": lines([group]) for group in groups}
    say("the gate opens for all checks in one file", passes({"all.tsv": whole}))
    say("the gate opens for each group in a file of its own", passes(apart))
    say("the gate opens for one group, if that is asked", passes({"model.tsv": lines(["model"])}, ["model"]))
    say("the gate opens for both halves of refinement, by one name", passes({f"{group}.tsv": lines([group]) for group in gate.TOGETHER["refinement"]}, ["refinement"]))
    say("the gate opens for both halves in one file", passes({"refinement.tsv": lines(gate.TOGETHER["refinement"])}, ["refinement"]))
    say("the gate opens for a quick run, if that is asked", passes({"all.tsv": lines(groups, full=0)}, mode="quick"))
    failed = next(at for at, line in enumerate(whole) if line.startswith("check\tsurvey"))
    for what, files, *asked in [
        ("there are no results", {}),
        ("the file is empty", {"all.tsv": []}),
        ("a result is missing", {"all.tsv": whole[:failed] + whole[failed + 1:]}),
        ("the end is missing", {"all.tsv": whole[:-1]}),
        ("a check failed", {"all.tsv": whole[:failed] + ["check\tsurvey\tFAIL\t"] + whole[failed + 1:]}),
        ("a check wasn't run", {"all.tsv": whole[:failed] + ["check\tsurvey\tnot run\tneeds proved"] + whole[failed + 1:]}),
        ("a result has another word", {"all.tsv": whole[:failed] + ["check\tsurvey\tskipped\t"] + whole[failed + 1:]}),
        ("a check is there twice", {"all.tsv": whole[:failed] + [whole[failed]] + whole[failed:]}),
        ("there is a check that nobody knows", {"all.tsv": whole[:failed] + ["check\tother\tok\t"] + whole[failed:]}),
        ("check.sh was red", {"all.tsv": lines(groups, end="RED")}),
        ("the results are of another commit", {"all.tsv": lines(groups, commit="b" * 40)}),
        ("one of the files is of another commit", {**apart, "f32.tsv": lines(["f32"], commit="b" * 40)}),
        ("a group has results twice", {**apart, "all.tsv": whole}),
        ("one group is there and all are wanted", {"model.tsv": lines(["model"])}),
        ("another group is there than asked", {"model.tsv": lines(["model"])}, ["f32"]),
        ("a full run is asked for, and it was quick", {"all.tsv": lines(groups, full=0)}),
        ("a full run is asked for, and one group was quick", {**apart, "model.tsv": lines(["model"], full=0)}),
        ("a quick run is asked for, and it was full", {"all.tsv": whole}, ("all",), "quick"),
        ("it says that it was full, with the pixels of a quick one", {"all.tsv": lines(groups, pixels=2)}),
        ("it simulated one pixel less", {"all.tsv": lines(groups, pixels=8)}),
        ("a group without pixels says that it had some", {**apart, "model.tsv": lines(["model"], pixels=9)}),
        ("it doesn't say in which mode it ran", {"all.tsv": lines(groups, full="")}),
        ("it has no line for the mode", {"all.tsv": whole[:1] + whole[2:]}),
        ("a proof is missing", {"all.tsv": lines(groups, named=(parts[1] + parts[2])[1:])}),
        ("a proof is missing in one half", {**apart, "refinement-2.tsv": lines(["refinement-2"], named=parts[2][1:])}),
        ("a half has the proofs of the other", {**apart, "refinement-2.tsv": lines(["refinement-2"], named=parts[1])}),
        ("a proof is there twice", {"all.tsv": lines(groups, named=parts[1] + parts[2] + parts[2][:1])}),
        ("there is a proof that nobody knows", {"all.tsv": lines(groups, named=parts[1] + parts[2] + ["other"])}),
        ("a group without proofs has some", {**apart, "model.tsv": lines(["model"], named=parts[1])}),
        ("no proof is named", {"all.tsv": lines(groups, named=[])}),
        ("one half is there and both are wanted", {"refinement-1.tsv": lines(["refinement-1"])}, ["refinement"]),
        ("no group is asked for", {"all.tsv": whole}, ()),
        ("a group is asked that doesn't exist", {"all.tsv": whole}, ["other"]),
        *((f"the group {group} is missing", {name: text for name, text in apart.items() if name != f"{group}.tsv"}) for group in groups),
    ]:
        say(f"the gate stays shut if {what}", not passes(files, *asked))


def script():
    """scripts/check.sh with stand-ins for all that it runs (stand_in.py), and one step after another that fails."""
    checks = gate.table()

    def expected(broken, some):
        """A check that fails is FAIL, and so is none but those that need it, which aren't run. Without rattle-ptx and the pixel kernel check.sh stops."""
        states = {}
        for name in checks:
            if name in some:
                blocked = any(states.get(need) != "ok" for need in checks[name][1]) or any(states.get(first, "ok") != "ok" for first in ("build", "pixel-kernel"))
                states[name] = "not run" if blocked else "FAIL" if name == broken or name.startswith("refinement-") and broken.startswith("refinement") else "ok"
        return states

    jobs = [((), ""), (("--full",), ""), (("--full",), "a late pixel"), *((("--full", "--group", group), "") for group in stand_in.GROUPS)] + [((), broken) for broken in checks]
    for group in stand_in.GROUPS:
        jobs += [(("--group", group), broken) for broken in ["", *(name for name in checks if name in gate.wanted(checks, [group]))]]
    jobs += [(("--group", "refinement"), broken) for broken in ("", "proved", "refinement", "survey")]
    jobs += [((*words, "--group", group) if group else words, "a proof is left out") for words, group in (((), "refinement-1"), ((), "refinement-2"))]
    jobs += [(("--group", "model", "--group", "f32"), broken) for broken in ("", "model", "f32-kernel")]
    with stand_in.Copies() as copies, concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        def attempt(job):
            words, broken = job
            asked = [word for word in words if word in stand_in.GROUPS or word in gate.TOGETHER]
            some = gate.wanted(checks, [one for word in asked for one in gate.TOGETHER.get(word, [word])] or stand_in.GROUPS)
            with copies.one() as copy:
                code, _ = copy.check(words, broken)
                states, passes = copy.states(), copy.gate(asked, "full" if "--full" in words else "quick")
            # One run of run.py is for both halves, if both are asked for.
            broken = "pixels" if broken == "a late pixel" else "refinement" if broken == "a proof is left out" else broken
            fine = states == expected(broken, some) and (code == 0) == passes == (not broken) and code in (0, 1)
            return f"check.sh {' '.join(words)}: " + (f"red, with its checks right, if `{broken}` fails" if broken else "green"), fine

        for what, fine in pool.map(attempt, jobs):
            say(what, fine)
        for words, mode in (((), "full"), (("--full",), "quick"), (("--group", "model"), "full")):
            with copies.one() as copy:
                copy.check(words, "")
                say(f"the gate asks for {mode}, and check.sh {' '.join(words)} isn't that", not copy.gate([word for word in words if word in stand_in.GROUPS], mode))
        with copies.one() as copy:
            copy.check((), "")
            say("no results are left if check.sh is stopped", copy.stopped() and not copy.gate([]))
        for words in (("--group",), ("--group", "other"), ("--other",), ("--update-golden", "--group", "model")):
            with copies.one() as copy:
                say(f"check.sh refuses {' '.join(words)}", copy.check(words, "")[0] == 2 and not copy.gate([]))
        with copies.one() as copy:
            say("check.sh refuses --update-golden in the CI", copy.check(("--update-golden",), "", GITHUB_ACTIONS="true")[0] == 2)
        # Only golden/pixel.ptx is check.sh's own to write, and only if all else passes.
        for broken, taken in (("golden-pixel", True), *((f"golden-pixel {name}", False) for name in ("small-kernels", "pixels", "refinement-2", "tree-ptx"))):
            with copies.one() as copy:
                code, _ = copy.check(("--update-golden",), broken)
                say(f"--update-golden {'takes a changed pixel.ptx if all else passes' if taken else f'leaves golden/ alone if `{broken.split()[1]}` fails'}",
                    (code == 0) == taken == copy.has_new_golden() and ("survey" in copy.ran()) == (broken.split()[-1] != "refinement-2"))


decisions()
workflows()
pulls.kinds(say)
pulls.headings(say)
pulls.files(say)
pulls.downloads(say)
halves()
gates()
script()
print("the CI's scripts: " + (f"{bad} problems" if bad else "all as expected"))
sys.exit(bool(bad))
