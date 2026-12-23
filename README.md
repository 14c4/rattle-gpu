# rattle-gpu

Proven [Rattle](https://github.com/anthropics/rattle) kernels on GPUs.

Rattle proves programs correct down to their MIR. rattle-gpu compiles that MIR to NVIDIA PTX, runs it,
and checks the result byte for byte against the CPU. The goal is a shrinking trusted base: today the
compiler from MIR to PTX is trusted, and the roadmap ends with a per-kernel proof that the PTX does what the
proven MIR does.

The first kernel is the pixel function of upstream's verified ray tracer, whose contract places every pixel in
a picture that provably converges to the rendering equation.

Unofficial: not affiliated with or endorsed by Anthropic. Research-grade and unverified at the GPU level.

## Status

At **Level 0** of the trust ladder ([docs/ROADMAP.md](docs/ROADMAP.md)). In short:

- rattle-ptx compiles the ray tracer's whole pixel kernel (88 functions, recursion, 128-bit integer
  arithmetic, enums, statics), and ptxas accepts it for sm_75 (Turing) and sm_89 (Ada).
- In a PTX simulator, every generated function runs, and the results equal the CPU's bytes.
- **It compiles the proved code.** Rattle proves the pixel kernel with no axioms, and the MIR from that proof gives the
  same PTX, byte for byte, as `golden/pixel.ptx`. rattle-ptx itself isn't proved.
- **Forty-five small kernels and all 88 functions of the ray tracer's pixel kernel are proved down to PTX.** rattle-ptx writes a proof with the PTX, and AnTT checks that each does what
  its proved MIR says, for every input, if PTX instructions do what `refinement/src/Machine.antt` says. They have only
  integers up to 64 bits, `u128` with sums, products and shifts, `f64`, structs, loads, constant tables, calls, recursion, `if`s, `switch`es, loops, returns, and structs, enums and arrays in memory of their own. The `.entry` around the pixel kernel has no such proof, and that the stack is large enough is assumed ([refinement/](refinement/README.md)).
- **It runs on a GPU.** On an RTX 4080 SUPER, the ray tracer, the image filter and all 49 small kernels give the CPU's
  bytes, and so do 43 of the 45 that are proved. The other two haven't run on one yet. A kernel that panics and one that writes shared memory both make their launch fail, as they have to.

[docs/CLAIMS.md](docs/CLAIMS.md) is the authoritative list of what is shown, assumed and open.

## Quick start

On Ubuntu 24.04, x86-64 with AVX2. No GPU is needed for development:

```sh
bash scripts/setup.sh           # Rattle (prebuilt), AnTT, Python 3.13, ptxas, upstream source; asks for sudo once
. ~/rattle-gpu-env/env.sh
scripts/check.sh                # build, regenerate, assemble, simulate: prints GREEN or RED
```

On a machine with an NVIDIA GPU, Turing (GTX 16, RTX 20 series) or newer, and a driver for CUDA 12.5 or newer
(no CUDA toolkit needed):

```sh
scripts/gpu_test.sh
```

It runs every small kernel, the image filter and the ray tracer, prints `PASS` or `FAIL` for each, and writes
`out/gpu/report.txt` and the pictures. To run one of them:

```sh
build/gpu_run golden/pixel.ptx pixel golden/stairs_320x240.dump --out gpu.ppm
```

`gpu_run` prints the device, whether HMM is available (otherwise it uses CUDA managed memory), the JIT log
and timings, then `PASS` or the first differing pixels. It takes `--stack BYTES` (16384 by default),
`--block N` and `--managed`.

## Layout

| Path | What |
|---|---|
| `rattle-ptx/src/` | The backend: `main.rs` reads MIR, `emit.rs` writes PTX, `parts.rs` keeps small structs in registers, `proof.rs` writes the proof of a simple kernel, `program.rs` stores items |
| `launcher/gpu_run.c` | Runs a map kernel on the GPU and checks every byte |
| `kernels/plain_gpu/` | The kernel entry added to upstream's `plain` crate, and a program for its verdict |
| `kernels/double/`, `kernels/integers/`, `kernels/structs/`, `kernels/calls/`, `kernels/floats/`, `kernels/numbers/`, `kernels/conversions/`, `kernels/tables/`, `kernels/wide/`, `kernels/branches/`, `kernels/frames/`, `kernels/loops/`, `kernels/enums/`, `kernels/arrays/`, `kernels/recursion/` | Forty-four small kernels with contracts, whose PTX is proved |
| `kernels/filter/` | An image filter in ordinary Rust, the second kernel |
| `refinement/` | The theorem in AnTT behind the proofs that rattle-ptx writes, and the PTX semantics that it assumes |
| `scripts/` | `setup.sh`, `check.sh` (the gate), `gpu_test.sh` (everything on a GPU), `build_rattle_ptx.sh`, `make_kernel.sh`, `prove.py` (a verdict's MIR) |
| `tools/` | `ptxsim.py` (PTX simulator), `coverage.py`, `uniform.py` (loop counters that threads share), `mirdump/` (MIR as text), `analysis/` (call graphs, operations) |
| `tests/` | `trig/` (128-bit paths of `sin_cos`), `kernels/` (small kernels, one for each part of rattle-ptx), `launcher/` (`gpu_run` on a fake driver), `proved/` (kernels from a verdict's MIR), `refinement/` (checks those proofs, that they fail for changed files, and the PTX semantics that they assume), `scene_dump/` (writes scene dumps) |
| `golden/` | Committed reference output: `pixel.ptx`, `ptxas.log`, scene dumps, small kernels, the CPU image, MIR listings |
| `experiments/` | `toy_kernel` (hand-written PTX), `axioms.sh` with `axiom_test` and `scene_by_*` (the launch axiom in a proved build) |
| `docs/` | [DESIGN](docs/DESIGN.md), [ROADMAP](docs/ROADMAP.md), [CLAIMS](docs/CLAIMS.md), [EVIDENCE](docs/EVIDENCE.md) |

## Working with AI agents

The project is developed with heavy AI assistance. [AGENTS.md](AGENTS.md) (also read as `CLAUDE.md`) gives
agents the scope, the loop and the rules for claims. Upstream's `skills/rattle` and `skills/antt` teach them
Rattle and AnTT.

## License

Apache License 2.0. See [LICENSE](LICENSE), and [NOTICE](NOTICE) for what comes from Rattle, rattle-wasm and
rattleup.
