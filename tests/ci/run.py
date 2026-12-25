#!/usr/bin/env python3
"""Tests what decides in the CI: which pushes aren't tested because a pull request's run covers them, and when `check` is green.

usage: run.py        (a second; any Python from 3.9 on, and bash)

No network: GitHub's answers are made up here. .github/workflows/suite.yml runs this first.
"""
import glob
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True
root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, f"{root}/scripts/ci")
import duplicate

HOME, COMMIT = "owner/project", "a" * 40
bad = 0


def say(what, ok):
    global bad
    bad += not ok
    print(f"  {what}: " + ("ok" if ok else "WRONG"))


def pull(**changes):
    return {"number": 7, "state": "open", "head": {"ref": "work", "sha": COMMIT, "repo": {"full_name": HOME}, **changes}}


def ran(**changes):
    return {"id": 1, "path": duplicate.WORKFLOW, "event": "pull_request", "head_sha": COMMIT, "head_branch": "work", "head_repository": {"full_name": HOME},
            "status": "in_progress", "conclusion": None, **changes}


def answer(pulls, runs, event="push", ref="refs/heads/work"):
    """What duplicate.py says if GitHub has these. A list of lists has the answers one after another, the last of them again and again."""
    left = {"pulls": list(pulls), "runs": list(runs)}

    def ask(path):
        kind = "pulls" if "/pulls?" in path else "runs"
        now = left[kind].pop(0) if len(left[kind]) > 1 else left[kind][0]
        if isinstance(now, Exception):
            raise now
        return now if kind == "pulls" else {"workflow_runs": now}

    return duplicate.covered(event, ref, HOME, COMMIT, ask, lambda seconds: None)[0]


def decisions():
    yes = {
        "a pull request with a run under way": ([[pull()]], [[ran()]]),
        "a run that waits": ([[pull()]], [[ran(status="queued")]]),
        "a run that passed": ([[pull()]], [[ran(status="completed", conclusion="success")]]),
        "a run that failed, which the pull request shows": ([[pull()]], [[ran(status="completed", conclusion="failure")]]),
        "a pull request opened seconds after the push": ([[], [], [pull()]], [[ran()]]),
        "a run listed late": ([[pull()]], [[], [], [], [ran()]]),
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
    job = texts["pull_request.yml"].split("\n  check:\n")[1]
    say("`check` always runs, after the suite", "\n    needs: suite\n    if: always()\n" in "\n" + job)
    script = re.sub(r"^ {10}", "", job.split("run: |\n")[1], flags=re.M)

    def is_green(result, verified):
        return subprocess.run(["bash", "-e", "-c", script], env={**os.environ, "RESULT": result, "VERIFIED": verified, "GITHUB_SHA": COMMIT}, capture_output=True).returncode == 0

    say("`check` is green if the suite passed for this commit", is_green("success", COMMIT))
    for result, verified in [("success", ""), ("success", "b" * 40), ("failure", COMMIT), ("cancelled", COMMIT), ("skipped", COMMIT), ("skipped", ""), ("", "")]:
        say(f"`check` is red if the suite is `{result}` for `{verified[:7]}`", not is_green(result, verified))


decisions()
workflows()
print("the CI's scripts: " + (f"{bad} problems" if bad else "all as expected"))
sys.exit(bool(bad))
