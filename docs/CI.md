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
| Each Saturday, on `main` (`weekly.yml`), and by hand | every check of `check.sh --full` with a toolchain made anew, and [the parts of `scripts/weekly.sh`](#the-weekly-run) | below |
| By hand: `gh workflow run check.yml --ref BRANCH -f group=refinement -f full=true` | one group, both halves of `refinement`, or `all` | that group's checks |

What the groups have besides what they are named for: `model` also has `gpu/test.py`, which proves `render_gpu` and tests its launcher on a fake driver, and the blur's two kernels. `f32` has both `f32` kernels. `refinement-2` has the launch's contract and M10's checks of `walk`.

**`check` is the job to require before a merge.** Only a pull request's run has it, and it is green only if all that the table says has passed for that commit. A newer push cancels the older run of a branch or pull request, and then its `check` is red. Runs of `main` are never cancelled.

## How a pass is decided

1. `check.sh` writes to `out/results/` what came of each check: ok, FAIL, or not run because something that it needs didn't pass. It also writes the commit, whether `--full` was given, how many pixels it simulated, and which proofs `tests/refinement/run.py` says passed. If it is stopped, it writes nothing.
2. The job `gate` collects the files of the groups. `scripts/ci/gate.py` wants a pass for each line of `checks.tsv`, for this commit and in the mode that was asked for, and each proof of `run.py` by its name. A missing file, a check without a result or one that wasn't run is red. So is a job that failed, even if there are results from an earlier attempt.
3. `check` wants the gate's word for this commit, `full` and all groups.

If something isn't clear, more is run: a change that isn't plainly to docs gets every check, and a push is tested unless a run of its own pull request is there (`scripts/ci/changes.py`, `scripts/ci/duplicate.py`).

## The weekly run

It has what is too long, or needs too much disk, for each pull request. `scripts/weekly.sh PART` is the same locally.

| Part | What a pass shows |
|---|---|
| `clean` | every check of `check.sh --full` passes with a toolchain that `setup.sh` has just made, and not one out of the cache |
| `launch` | the checks of `launch/` for M6 that need no `antt-core` |
| `link` | `antt-core` accepts `Final.launch_pixels` again, with the library proved from source, for the files that `accepted.txt` names. So does AnTT's proved kernel, which also refuses seven wrong versions |
| `sums` | the same for `Final.sum` and `Final.launch_sum`, the sum over several launches, and `launch/sums/accepted.txt`. Both of AnTT's kernels refuse two wrong versions |
| `renderers` | as many functions of both `f32` kernels are derived as P18 says, and wrong versions are refused |
| `trees` | rattle-ptx still gives the speed test's PTX, and proofs that AnTT takes for five of its kernels. No contract covers these kernels |
| `programs` | upstream's programs give no wrong result, and `tests/upstream/results.tsv` is current |
| `optimizer` | upstream's proofs about its MIR optimizer pass, and wrong versions of it don't |

**`link` isn't M11b.** The compiler is still the unofficial build that `setup.sh` installs, the machine is GitHub's, and nobody has audited anything. It makes sure that `accepted.txt` is true, which nothing else does: `check.sh` only compares hashes, and anyone can write those.

Nobody waits for this run. If it is red, GitHub tells whoever last changed its schedule. A pull request that changes `weekly.yml` or `weekly.sh` runs it too, beside `check`, which doesn't wait for it.

## What a pass doesn't show

- What [CLAIMS.md](CLAIMS.md) says is trusted stays trusted. No machine here has a GPU, so `scripts/gpu_test.sh` is run by hand.
- In a pull request `antt-core` doesn't check the launch's proof. `gpu/launch.py` only compares the files with those that it accepted (`launch/ray_tracer/unfinished/`), and `launch/sums/accepted.py` does so for the sum's. The weekly run has both checked.
- The machines are GitHub's, and the toolchain comes out of a cache. `setup.sh` compares the Rattle compiler, ptxas and nvdisasm with SHA-256 numbers that are written in it, each time. AnTT, which it builds from upstream's source, the library's proof results and Python come out of the cache as they are.
- The packages of Ubuntu and the Rust that builds AnTT aren't pinned here. Upstream's source names that Rust.
- The parts of the weekly run aren't in a pull request's. The other scripts in `experiments/` are measurements, and nothing runs them by itself.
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
