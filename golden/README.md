# Golden files

Committed reference output. `scripts/check.sh` builds everything here again and compares, and `scripts/gpu_test.sh` runs it
on a GPU without needing Rattle. Don't edit these by hand: `scripts/check.sh --update-golden` accepts a change once all
other checks pass.

| Path | What | Made from |
|---|---|---|
| `pixel.ptx` | The ray tracer's pixel kernel | `kernels/plain_gpu`, by `scripts/make_kernel.sh` |
| `ptxas.log` | What ptxas says of it, with each function's stack | the same |
| `pixel_proofs.txt` | Which of its functions have a proof | `tests/refinement/survey.py` |
| `proved/` | The 45 small kernels with a proof: PTX, and the CPU's results | `kernels/`, by `tests/proved/run.py` |
| `kernels/` | The 54 small kernels that test the compiler: the same | `tests/kernels/main.rs`, by `tests/kernels/run.py` |
| `panics/` | Three kernels whose launch has to fail | `tests/kernels/panics.rs` and `writes.rs`, by the same |
| `filter/` | The image filter | `kernels/filter`, by the same |
| `blur/` | The two kernels of the blur: PTX, and the CPU's results for one picture. `columns` gets the sums that `rows` gave | `kernels/blur`, by its `check.py`, which `check.sh` doesn't run yet |

These aren't compared by `check.sh`, and were made once:

| Path | What | Made by |
|---|---|---|
| `stairs_*.dump` | A scene in memory, and the CPU's pixels | `tests/scene_dump/make_dump.sh` |
| `stairs_320x240_cpu.ppm`, `.png` | The CPU's picture. The filter's input, and the picture in the README, at twice the size | the same scene |
| `mir/` | The pixel kernel's MIR as text, and what it uses (docs/EVIDENCE.md, E1) | `tools/mirdump` and `tools/analysis` |

The first line of each `.ptx` file says that proofs don't cover the whole file. For a kernel with a proof that is out of date (docs/CLAIMS.md, C34), and it stays until the PTX changes for another reason.

A `.dump` has a kernel's memory and the CPU's result for each index. `class Dump` in `tools/ptxsim.py` describes the format.

The folders `proved/`, `kernels/`, `panics/`, `filter/` and `blur/` may hold nothing else: their tests fail on a file that they
didn't make.
