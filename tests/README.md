# Tests

`scripts/check.sh` runs all of these but `ci/` and `reproduce/`, in this order. Each script's head has its usage.

| Folder | What it checks |
|---|---|
| `trig/` | `f64::sin_cos` of large angles, which take 128-bit paths that the ray tracer never reaches |
| `kernels/` | The compiler, one feature at a time: the CPU, Rattle's interpreter and the simulated PTX have to agree. Also that kernels that panic or write shared memory trap (`panics.rs`, `writes.rs`), and that rattle-ptx refuses what it can't do (`refused.rs`) |
| `launcher/` | `gpu_run` and `gpu_test.sh`, on a fake CUDA driver |
| `sum_launch/` | The launcher of the sum over several launches, on a fake CUDA driver that finds a launch which begins too early, or a host that writes between two. `scripts/gpu_sum.sh` is its test on a GPU |
| `gpu_model/` | `run.sh` compares the proofs' model of PTX with a GPU, step by step, on random programs. It needs a GPU, so `check.sh` runs `test.py`, which tests `run.sh` on the fake driver |
| `proved/` | rattle-ptx on the MIR that Rattle's verdict covers, for the ray tracer and for [`kernels/`](../kernels/README.md). A wrong kernel gets no verdict |
| `refinement/` | `run.py`: AnTT accepts the proofs that rattle-ptx writes, and refuses changed ones. `survey.py`: which functions of the pixel kernel have a proof. `model.py`: the proofs' model of PTX agrees with the simulator |
| `ci/` | What decides in GitHub Actions: which pushes a pull request's run already covers, that only a pull request that plainly changes nothing but docs goes without the checks, and that its job `check` is green only if all that it needs passed for that commit. Also that `scripts/check.sh` and `scripts/ci/gate.py` are red if any check fails, isn't run or has no result, with stand-ins for all the tools (`stand_in.py`). `.github/workflows/suite.yml` runs it, and it needs only Python, bash and git |
| `reproduce/` | That `scripts/reproduce.sh` is red if a part failed, wasn't run or changed a committed file, with stand-ins for all the parts. `zombies.py`: that it says so where ended processes stay, as in a container without an init |

`scene_dump/` writes the scenes in `golden/`. Its `check.py` makes them again, and the CPU's results for `trig/`, and says whether they are as committed. `scripts/check.sh` doesn't run it.

What each layer can and can't catch is in [docs/DESIGN.md](../docs/DESIGN.md#7-testing-strategy).
