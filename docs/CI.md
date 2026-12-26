# The CI

GitHub Actions runs `scripts/check.sh`, one group of checks on each machine: `backend`, `refinement-1`, `refinement-2`, `model` and `f32`. The script and `scripts/ci/checks.tsv`, its list of checks, are what counts. The workflows only say when to run which group.

## What runs when

| Event | What runs | What a pass shows |
|---|---|---|
| A pull request | all groups with `--full`, and the two demos | every check of `checks.tsv`, for the commit that merging would give |
| A pull request that only adds or edits `README.md` or `docs/*.md` | the links in them (`scripts/ci/docs.py`) | that they lead somewhere. **No kernel, proof or test was looked at** |
| A push to `main`, whatever it changes, or of a tag | all groups with `--full`, and the demos | every check, for that commit |
| A push to another branch, without a pull request | the `backend` group without `--full` | that rattle-ptx builds, gives the PTX in `golden/`, and agrees with the CPU on small kernels and two pixels. **No proof was checked** |
| The same with an open pull request | nothing, if the pull request's own run for that commit is there | nothing. `check` of the pull request counts |
| By hand: `gh workflow run check.yml --ref BRANCH -f group=refinement -f full=true` | one group, both halves of `refinement`, or `all` | that group's checks |

What the groups have besides what they are named for: `model` also has `gpu/test.py`, which proves `render_gpu` and tests its launcher on a fake driver. `f32` has both `f32` kernels. `refinement-2` has the launch's contract and M10's checks of `walk`.

**`check` is the job to require before a merge.** Only a pull request's run has it, and it is green only if all that the table says has passed for that commit. A newer push cancels the older run of a branch or pull request, and then its `check` is red. Runs of `main` are never cancelled.

## How a pass is decided

1. `check.sh` writes to `out/results/` what came of each check: ok, FAIL, or not run because something that it needs didn't pass. It also writes the commit, whether `--full` was given, how many pixels it simulated, and which proofs `tests/refinement/run.py` says passed. If it is stopped, it writes nothing.
2. The job `gate` collects the files of the groups. `scripts/ci/gate.py` wants a pass for each line of `checks.tsv`, for this commit and in the mode that was asked for, and each proof of `run.py` by its name. A missing file, a check without a result or one that wasn't run is red. So is a job that failed, even if there are results from an earlier attempt.
3. `check` wants the gate's word for this commit, `full` and all groups.

If something isn't clear, more is run: a change that isn't plainly to docs gets every check, and a push is tested unless a run of its own pull request is there (`scripts/ci/changes.py`, `scripts/ci/duplicate.py`).

## What a pass doesn't show

- What [CLAIMS.md](CLAIMS.md) says is trusted stays trusted. No machine here has a GPU, so `scripts/gpu_test.sh` is run by hand.
- `antt-core` doesn't check the launch's proof here. `gpu/launch.py` only compares the files with those that it accepted (`launch/ray_tracer/unfinished/`).
- The machines are GitHub's, and the toolchain comes out of a cache. `setup.sh` compares the compiler with its SHA-256, but not the rest.
- These have checks of their own that aren't part of `check.sh`: the rest of `launch/`, `launch/optimized/derive/coverage.py`, which counts how far the checkers for M10 get with the renderers, and `experiments/`. `tests/upstream` is a measurement.
- M10's two checks are about `walk` of `kernels/calls` alone. They say nothing of a launch of the `f32` kernels.
- **A pull request can change its own judge:** the workflows, `check.sh`, the tests, `golden/`, and the list of checks. Nothing here can rule that out. The job `what it changes` names such files in its summary, and each check or proof that is removed or renamed. Someone has to read those changes.

## When it is red

The summary of the run has a table with every check. The logs are in the artifacts `check-output-GROUP-ATTEMPT`, for 14 days. To see it locally, after `scripts/setup.sh`:

```bash
. ~/rattle-gpu-env/env.sh
scripts/check.sh --full --group refinement        # or backend, model, f32, or a half: refinement-1, refinement-2
```

`python3 tests/ci/run.py` tests the scripts of the CI themselves, in seconds and without the toolchain.

## The two halves of refinement

`scripts/ci/proofs.py` puts each proof of `tests/refinement/run.py` in one of two parts, by `run.py`'s own list, so a new proof is always in one. Its estimates of how long each takes only decide where a proof goes. Each half makes `out/proved` again, checks the theorem behind the proofs from an empty cache, and gives `run.py` the names of its part. `--group refinement`, and `check.sh` without a group, run all of them in one go.

If one half takes much longer than the other, change `MINUTES` there. The summary of each run has the time of each proof.

## Adding a check

Add a line to `scripts/ci/checks.tsv` and the command to `scripts/check.sh`, by way of its function `check`. A line without a command is red, as a check that wasn't run. `tests/ci/stand_in.py` needs to know the step by its command. A new group also goes in the `matrix` of `suite.yml`, the choices of `check.yml` and the options of `check.sh`, which `tests/ci/run.py` compares.
