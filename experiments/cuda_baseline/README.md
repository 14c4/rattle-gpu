# The proved BVH renderer against CUDA

How fast is `kernels/bvh_pixel`, which has a proof of its contract and of its PTX, beside a renderer that someone wrote for CUDA with no wish to prove anything? This is M7's baseline.

**Nothing in this folder is proved.** The CUDA kernels are tested against the proved kernel's pictures, on the CPU and in every timed process on the GPU.

```bash
experiments/cuda_baseline/run.py quick      # does every kernel give the right picture here?
experiments/cuda_baseline/run.py scale      # how the time grows with the picture
experiments/cuda_baseline/run.py final      # the benchmark
```

They need Linux or WSL2, Python 3, gcc and g++, and NVIDIA's driver, R580 or later. They need no CUDA toolkit and no Rattle. Close whatever else uses the GPU.

**What came of it** (E124, E125). On an RTX 4080 SUPER at 1280×720, `tree_proved` takes 3.9 times as long as `cuda_best` on `stairs` and 3.5 to 3.6 times on `town`. Against `cuda_same`, which has its algorithm and gives its bytes, it's 2.9 and 2.7 times. Two runs agree.

## What is compared

| Kernel | What it is |
|---|---|
| `tree_proved` | `kernels/bvh_pixel/gpu/tree_proved.ptx`, as it is |
| `tree_4` | the kernel that it came from, without a proof of its contract (`experiments/bvh_speed`) |
| `cuda_same` | the same algorithm in CUDA C++ (`same.h`): the same memory, the same run-time checks and the same float operations in the same order. Its pictures have the same bytes |
| `cuda_unchecked` | `cuda_same` without the run-time checks: the limit of steps, the lookups that may fail, and the loop for a ray that gave up |
| `cuda_best_strict` | the fastest design of `best.h`, by hand on four boxes to a node, with IEEE flags |
| `cuda_best` | the same design with nvcc's fast flags, the fastest whose pictures pass. **This is the baseline** |
| `cuda_cubql` | the best design that goes down the tree with NVIDIA's [cuBQL](https://github.com/NVIDIA/cuBQL), so that one row has a traversal that isn't from here: two boxes to a node, up to four things in a leaf, and fast flags |

`best.h` takes the same scene, camera, noise, 289 throws, four bounces, boxes with their skin, and rules for where a ray starts and lands. All else is free. The tree has the same splits, by the same builder (`convert.cpp` checks that to the byte), so that no kernel has a better tree.

**How the last three were chosen.** The first tune (E122) chose the walk by hand on four boxes to a node, with 8 by 4 pixels to a warp and fast flags, over eleven others. The best with cuBQL was `cubql2_tiled`, 8% slower than `cuda_same`.

**That wasn't a fair use of cuBQL,** for four reasons that were ours: a block was tested as a leaf's box and again as a thing, a thing was found through a table of numbers, shadow rays took the query for the nearest thing where cuBQL has one that stops at the first, and a node was three loads where the walk by hand loads 16 bytes at a time.
So the second tune (E123) had these designs with cuBQL, on two boxes to a node and on four. cuBQL's headers are unchanged, and all is in what it lets a caller give: the node, the test of a node and what to do at a leaf.

| Tree | What it changes |
|---|---|
| `cubql2`, `cubql4` | nothing: as in the first tune |
| `cubql2lean1`, `2`, `4`, `cubql4lean1`, `4` | things lie in the order of the leaves, with up to 1, 2 or 4 to a leaf. On two boxes also cuBQL's query for shadows, and nodes in two loads of 16 bytes |
| `cubql2early`, `cubql4early` | the same, but the test of a leaf's box is the test of its thing, as in the walk by hand |

`cubql2lean4` was the fastest of them, and the walk by hand was faster. More than four things in a leaf weren't timed. Counted on the CPU, four needs the fewest tests of a box or a thing for a ray, in both scenes.
All have the splits of our builder. cuBQL's own builders, which run on the GPU, aren't tried. `build.py candidates` and then `run.py tune` do it again, and change nothing.

**The ratios between the kernels in the first table are diagnostic.** They describe these six programs. `tree_proved` / `cuda_same` holds rattle-ptx, upstream's optimizer, NVIDIA's front end and the shape that Rattle and the checker of the PTX's proof ask of the source, all at once. No ratio here is the price of a proof or of a compiler.

## How it is timed

- **The kernel's time is that between two CUDA events,** before and after it. The time by the CPU's clock, the copies, the driver's compilation and the time from a scene to a picture are reported beside it, each by itself (`bench.c` says what each one is).
- **All is in the GPU's own memory.** `launcher/gpu_run.c`, which gave the earlier times, uses managed memory under WSL2, so its times can hold moves of memory too. The two aren't to be compared.
- **All PTX goes through the driver's compiler,** with the same options and its cache off.
- **A round starts each kernel once, in a new process and in another order.** It runs once to warm up, and then four times. A round's median is one measurement. The report has the median over ten rounds, and an interval of 95% by drawing rounds again. A ratio is taken within each round.
- **Every launch's picture is checked,** timed or not. An exact kernel has to give the bytes of the CPU's picture by the proved kernel's own source, whose SHA-256 is in `gpu/pictures.json`. `cuda_best` has to be within `limits.json`.
- **A benchmark that is too noisy says so.** If the interval of `tree_proved` / `cuda_best` reaches more than 5% to one side, it's inconclusive. Then the whole benchmark runs again, and both reports are kept.
- **`final` refuses to run** if a file here isn't as it was committed, or if `config.json` isn't frozen.

`run.py scale` measures four sizes. How much of the GPU a launch keeps busy isn't known from the number of its threads, so the report has the time for a pixel at each size, and says no more than that.

## Whether a picture is near enough

`cuda_best` rounds otherwise and may take the other of two things that share a face, which upstream's spec leaves open. So its pictures differ a little. Its limits are for each channel and for all three, and they were set before any run on a GPU, from pictures that the CPU made
(`check_cpu.py calibrate`):

| At 320×240, both scenes, the worst channel | Bytes that differ | Mean absolute error | Root mean square | Largest | Mean with its sign |
|---|---|---|---|---|---|
| The farthest of 20 that have to pass: the first three trees, fused operations or not, and 4 units in the last place of error in each division and root | 1.24% | 0.0167 | 0.194 | 13 | 0.0061 |
| **The limit** | **4%** | **0.045** | **0.25** | **26** | **0.02** |
| The nearest of 30 that mustn't: 15 renderers with one thing wrong | 14.5% | 0.145 | 0.380 | 2 | 0.0024 |

In units of 1/255. The first three tell the two groups apart, each by itself, and their limits lie between. The last two don't. A path that takes another's die has a signed mean of 0.00004 over the picture and a mean absolute error of 0.76. They only guard against a few wild pixels and a tint.

A fast division or root of the PTX ISA is off by at most 2 units, so the 4 leave room.

**What a picture can't show.** A thing that casts no shadow changes no byte if nobody sees that shadow. So `check_cpu.py` also follows the rays of the paths through each tree and through a loop over every thing. Both have to find something at the same time, to the bit, and send as many rays as the proved kernel does, to 0.1%.
Passing all this is a test. It doesn't prove that `cuda_best` meets the contract that `tree_proved` has.

## Files

| File | What |
|---|---|
| `world.h`, `same.h`, `best.h`, `kernels.cu` | the kernels, which compile for a GPU and for a CPU |
| `cubql/` | three headers of cuBQL at `02890f880bf2dadbcd91c4950ff4da1998a79c52`, unchanged, and its license, Apache 2.0 |
| `bench.c`, `dump.h` | the launcher: one kernel, one scene, one process |
| `convert.cpp` | the scene and tree as `cuda_best` reads them |
| `run.py`, `config.json`, `limits.json`, `pictures.py` | the steps, what is frozen, and how pictures are compared |
| `check_cpu.py`, `host.cpp`, `rays.cpp` | the checks that need no GPU |
| `test_run.py`, `fake_cuda.c` | a test of the launcher and the statistics, without a GPU |
| `build.py`, `gpu/` | the PTX and the references, and what makes them |

## Building it again

```bash
experiments/cuda_baseline/build.py ptx            # with nvcc 13.0.88, from NVIDIA's packages on PyPI, into ~/rattle-gpu-env/cuda-13.0.88
experiments/cuda_baseline/build.py reference      # after scripts/setup.sh
experiments/cuda_baseline/check_cpu.py
experiments/cuda_baseline/test_run.py
```

**The compiler and the driver.** nvcc 13.0.88 writes PTX 9.0, which [NVIDIA's table](https://docs.nvidia.com/cuda/parallel-thread-execution/index.html) gives to driver R580 and later. `run.py` asks the driver to load each file before it times anything, and stops if it won't.
This nvcc is apart from the ptxas 12.9.86 of `scripts/setup.sh`, which stays the project's.
