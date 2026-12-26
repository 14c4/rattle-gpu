#!/usr/bin/env python3
"""Says whether a pull request's own run covers the commit of a push, so that the push needn't be tested too. For .github/workflows/check.yml.

usage: duplicate.py        (in GitHub Actions, with GH_TOKEN; writes `covered=true` or `covered=false` to $GITHUB_OUTPUT)

The answer is yes only if both are there:
  - an open pull request from this branch of this repository, whose last commit is the pushed one
  - for each such pull request, a run of pull_request.yml that is its own, that began with this push or later, and that hasn't been cancelled or refused.
    The last one counts. A pull request with conflicts has none, for example
Whose run it is, GitHub says in `referenced_workflows`: suite.yml, as the run called it, at refs/pull/NUMBER/merge. A run's `pull_requests` won't do. It has
the pull requests that are open now with that branch, whichever of them the run was for, and nothing once they are closed.
Anything else is a no, and the push is tested: a push to main, a tag, a run by hand, no answer from GitHub, or one that isn't as expected.
"""
import datetime
import json
import os
import subprocess
import sys
import time

WORKFLOW, SUITE = ".github/workflows/pull_request.yml", ".github/workflows/suite.yml"
# Many pull requests are opened seconds after the push. Their run can take a little longer to be listed.
FOR_PULL, FOR_RUN, EVERY = 20, 60, 5
# A push and its pull request's run are listed in either order, seconds apart. A run from longer before the push is of an earlier time at this commit, and
# may have tested another merge.
EARLIER = 30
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
    return [run for run in found if run["path"].split("@")[0] == WORKFLOW and run["event"] == "pull_request" and run["head_sha"] == commit
            and run["head_branch"] == branch and run["head_repository"]["full_name"] == repository]


def when(run):
    return datetime.datetime.fromisoformat(run["created_at"].replace("Z", "+00:00"))


def is_of(run, repository, pull):
    """Whether the run is this pull request's."""
    return any(used["path"].split("@")[0] == f"{repository}/{SUITE}" and used["ref"] == f"refs/pull/{pull}/merge" for used in run["referenced_workflows"])


def own_run(found, repository, pull, since):
    """The last run of this pull request, if it is recent enough and tests the commit, or did."""
    own = [run for run in found if is_of(run, repository, pull) and when(run) >= since - datetime.timedelta(seconds=EARLIER)]
    last = max(own, key=lambda run: (when(run), run["id"]), default=None)
    return last and (last["conclusion"] in TESTED if last["status"] == "completed" else last["conclusion"] is None) and last["id"]


def covered(event, ref, repository, commit, this_run, ask=github, wait=time.sleep):
    """Whether it is, and why."""
    branch = ref.removeprefix("refs/heads/")
    if event != "push" or branch == ref or branch == "main":
        return False, "not a push to a branch other than main"

    def look(what, seconds):
        for left in range(seconds // EVERY, -1, -1):
            found = what()
            if found or not left:
                return found
            wait(EVERY)

    try:
        # When this push's own run was made, also if it is run again.
        since = when(ask(f"repos/{repository}/actions/runs/{int(this_run)}"))
        opened = look(lambda: pulls(ask, repository, branch, commit), FOR_PULL)
        if not opened:
            return False, "no open pull request has this commit as its last"

        def own_runs():
            found = runs(ask, repository, branch, commit)
            own = {pull: own_run(found, repository, pull, since) for pull in opened}
            return own if all(own.values()) else None

        own = look(own_runs, FOR_RUN)
        if not own:
            return False, f"no run for this commit is there for each of the open pull requests {', '.join(f'#{pull}' for pull in opened)}"
        if sorted(pulls(ask, repository, branch, commit)) != sorted(opened):
            return False, "the open pull requests have changed meanwhile"
        return True, " and ".join(f"pull request #{pull} tests this commit in run {run}" for pull, run in own.items())
    except Exception as problem:  # whatever it is, the push is tested
        return False, f"GitHub gave no clear answer: {type(problem).__name__}: {problem}"


def main():
    yes, why = covered(*(os.environ.get(name, "") for name in ("GITHUB_EVENT_NAME", "GITHUB_REF", "GITHUB_REPOSITORY", "GITHUB_SHA", "GITHUB_RUN_ID")))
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
