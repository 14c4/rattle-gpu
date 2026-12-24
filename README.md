# rattle-gpu

[![check](https://github.com/14c4/rattle-gpu/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/14c4/rattle-gpu/actions/workflows/check.yml)

[Rattle](https://github.com/anthropics/rattle) proves programs correct. rattle-gpu compiles proven Rattle kernels to
NVIDIA PTX, and writes a proof that the PTX does what the Rattle compiler's intermediate code (MIR) says.

<img src="golden/stairs_320x240_cpu.png" width="480" alt="A staircase to an orange door in a dark blue room, with an egg and a golden ball at its foot">

This is upstream's verified ray tracer. An RTX 4080 SUPER draws the picture with the same bytes as the CPU, and AnTT,
Rattle's proof assistant, accepts a proof for each of the 88 functions of the pixel kernel.

Unofficial and research-grade. Not affiliated with or endorsed by Anthropic.

## What is proven, and what isn't

| | |
|---|---|
| **Proven** | The PTX of all 88 functions of the ray tracer's pixel kernel, and of 45 small kernels, does what its MIR says, for every input. AnTT checks this with no axioms, so the compiler that wrote the PTX doesn't have to be trusted for them |
| **Assumed** | PTX instructions do what [`Machine.antt`](refinement/src/Machine.antt) says, and the GPU's stack is large enough |
| **Tested** | On an RTX 4080 SUPER, the ray tracer, an image filter and all the small kernels give the CPU's bytes. The one exception is a NaN, which may have other bits |
| **Not proven yet** | The `.entry` around the pixel kernel, which picks the pixel and stores its color, and the launch. No single theorem joins these proofs to Rattle's proof that the ray tracer is right |

The project measures itself on a [trust ladder](docs/ROADMAP.md#the-trust-ladder) and is officially still at Level 0. The
proofs above are most of Level 2, but the levels build on each other and the launch isn't proven. The `.entry` is next.

[docs/CLAIMS.md](docs/CLAIMS.md) has every claim with its evidence, and is the one to trust if another page disagrees.

## How it works

```
 kernel (.rt) ── Rattle proves it ──► MIR ── rattle-ptx ──┬──► kernel.ptx ──► NVIDIA's driver ──► GPU
                                       │                  └──► proof.antt
                                       │                           │
                                       └───────────────────────────┴──► AnTT: does the PTX do what the MIR says?
```

A kernel is a function `fn(context: &C, index: u32) -> T`. A launch runs it once for each index, and no two threads
write to the same memory. So each thread is an ordinary sequential program, and its proof needs no memory model.

[docs/DESIGN.md](docs/DESIGN.md) explains the compiler, and [refinement/](refinement/README.md) the proofs and the five
files to read before you believe them.

## Quick start

On Ubuntu 24.04, x86-64 with AVX2. No GPU is needed:

```sh
bash scripts/setup.sh           # Rattle, AnTT, Python 3.13, ptxas, upstream's source. Asks for sudo once
. ~/rattle-gpu-env/env.sh
scripts/check.sh                # build, regenerate, assemble, simulate, prove. Prints GREEN or RED
```

The check takes about half an hour on four cores. Most of that is breaking the proofs on purpose, to see that AnTT refuses
them.

On a machine with an NVIDIA GPU, Turing (GTX 16, RTX 20 series) or newer, and a driver for CUDA 12.5 or newer, you need
only a C compiler. No CUDA toolkit, and nothing from `setup.sh`:

```sh
scripts/gpu_test.sh             # every kernel in golden/. Writes out/gpu/report.txt and the pictures
```

To run one kernel by itself:

```sh
build/gpu_run golden/pixel.ptx pixel golden/stairs_320x240.dump --out gpu.ppm
```

It prints the device, the JIT log and timings, then `PASS` or the first differing pixels. The head of
[`launcher/gpu_run.c`](launcher/gpu_run.c) has its options.

## Where things are

| Path | What |
|---|---|
| [`rattle-ptx/`](rattle-ptx/src) | The compiler from MIR to PTX. `emit.rs` writes the PTX and `proof.rs` the proof |
| [`refinement/`](refinement/README.md) | The theorem behind the proofs, the model of PTX, and the checker, in AnTT |
| [`kernels/`](kernels/README.md) | The ray tracer's kernel, the image filter, and the small kernels that have proofs |
| [`launcher/`](launcher/gpu_run.c) | Runs a kernel on the GPU and compares every byte with the CPU's |
| [`scripts/`](scripts) | `setup.sh`, `check.sh` and `gpu_test.sh` from above, and the build steps they share |
| [`tests/`](tests/README.md) | What `check.sh` runs |
| [`tools/`](tools) | The PTX simulator (`ptxsim.py`), and scripts that inspect PTX, machine code and MIR |
| [`golden/`](golden/README.md) | Committed reference output: PTX, the CPU's results, and the list of proved functions |
| [`experiments/`](experiments) | How a proved Rattle program can call the GPU, and hand-written PTX. Not part of the compiler |

| Document | For |
|---|---|
| [docs/CLAIMS.md](docs/CLAIMS.md) | What has been shown, proven and assumed |
| [docs/DESIGN.md](docs/DESIGN.md) | How it works, and why it is built that way |
| [docs/ROADMAP.md](docs/ROADMAP.md) | The trust ladder, the milestones and what comes next |
| [docs/EVIDENCE.md](docs/EVIDENCE.md) | The lab notebook: each experiment, its output and the command that reruns it |

## Contributing

A change is done when `scripts/check.sh` prints GREEN and [docs/CLAIMS.md](docs/CLAIMS.md) says exactly what the evidence
shows. [AGENTS.md](AGENTS.md) has the scope and the working rules. It is written for AI agents, which do much of the work
here, and it holds for people too.

## License

Apache License 2.0. See [LICENSE](LICENSE), and [NOTICE](NOTICE) for what comes from Rattle, rattle-wasm and
rattleup.
