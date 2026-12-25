#!/usr/bin/env python3
"""Says whether a pull request's own run covers the commit of a push, so that the push needn't be tested too. For .github/workflows/check.yml.

usage: duplicate.py        (in GitHub Actions, with GH_TOKEN; writes `covered=true` or `covered=false` to $GITHUB_OUTPUT)

The answer is yes only if both are there:
  - an open pull request from this branch of this repository, whose last commit is the pushed one
  - a run of pull_request.yml for that commit and branch, which hasn't been cancelled or refused. A pull request with conflicts has none, for example
Anything else is a no, and the push is tested: a push to main, a tag, a run by hand, no answer from GitHub, or one that isn't as expected.
"""
import json
import os
import subprocess
import sys
import time

WORKFLOW = ".github/workflows/pull_request.yml"
# Many pull requests are opened seconds after the push. Their run can take a little longer to be listed.
FOR_PULL, FOR_RUN, EVERY = 20, 60, 5
# How a run can have ended that did test the commit. It may have failed: then the pull request says so.
TESTED = ("success", "failure", "timed_out")


def github(path):
    done = subprocess.run(["gh", "api", path], capture_output=True, text=True, timeout=30)
    if done.returncode:
        raise OSError(done.stderr.strip()[:300])
    return json.loads(done.stdout)


def pulls(ask, repository, branch, commit):
    owner = repository.split("/")[0]
    found = ask(f"repos/{repository}/pulls?state=open&head={owner}:{branch}&per_page=100")
    return [pull["number"] for pull in found if pull["state"] == "open" and pull["head"]["ref"] == branch and pull["head"]["sha"] == commit
            and pull["head"]["repo"]["full_name"] == repository]


def runs(ask, repository, branch, commit):
    found = ask(f"repos/{repository}/actions/runs?event=pull_request&head_sha={commit}&per_page=100")["workflow_runs"]
    return [run["id"] for run in found if run["path"].split("@")[0] == WORKFLOW and run["event"] == "pull_request" and run["head_sha"] == commit
            and run["head_branch"] == branch and run["head_repository"]["full_name"] == repository
            and (run["conclusion"] in TESTED if run["status"] == "completed" else run["conclusion"] is None)]


def covered(event, ref, repository, commit, ask=github, wait=time.sleep):
    """Whether it is, and why."""
    branch = ref.removeprefix("refs/heads/")
    if event != "push" or branch == ref or branch == "main":
        return False, "not a push to a branch other than main"

    def look(what, seconds):
        for left in range(seconds // EVERY, -1, -1):
            found = what(ask, repository, branch, commit)
            if found or not left:
                return found
            wait(EVERY)

    try:
        pull = look(pulls, FOR_PULL)
        if not pull:
            return False, "no open pull request has this commit as its last"
        run = look(runs, FOR_RUN)
        if not run:
            return False, f"pull request #{pull[0]} has no run for this commit"
        return True, f"pull request #{pull[0]} tests this commit in run {run[0]}"
    except Exception as problem:  # whatever it is, the push is tested
        return False, f"GitHub gave no clear answer: {type(problem).__name__}: {problem}"


def main():
    yes, why = covered(*(os.environ.get(name, "") for name in ("GITHUB_EVENT_NAME", "GITHUB_REF", "GITHUB_REPOSITORY", "GITHUB_SHA")))
    said = f"Nothing is tested here: {why}." if yes else f"The suite runs: {why}."
    print(said)
    with open(os.environ["GITHUB_OUTPUT"], "a") as file:
        file.write(f"covered={'true' if yes else 'false'}\n")
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as file:
        file.write(said + "\n")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit(__doc__)
    main()
