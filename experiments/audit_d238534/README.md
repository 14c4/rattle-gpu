# Audit of d238534: notes and experiments

Working notes and throwaway scripts of an audit of `main` at `d238534`. Nothing here is a check, no other file uses it, and no claim rests on it.

`findings.md` has the notes as they were taken. The scripts take a copy of the repository (`ROOT`) in which `tests/proved/run.py` has left `out/proved`. Some need more, as below.

| Script | What it shows | Usage |
|---|---|---|
| `exp_identity.py` | the proof step accepts `integers::half` as the proof of `add` | `ROOT OUT` |
| `exp_wrong_f32.py` | the proof step accepts the `f32` kernel with 288 paths, if the optimized MIR has 288. Needs `out/refinement` and `out/f32_pixel` | `ROOT OUT` |
| `trap/Lib.antt`, `trap.py` | what P14 calls "no thread traps" holds just before a stack check that traps. `trap.py` wants the module at `FOLDER/trap/src/Lib.antt`, and what `exp_identity.py` left at `FOLDER/ident_out` | `FOLDER ROOT` |
| `ident.py`, `ident2.py` | each kernel's proof is about the MIR function of the kernel's name | `ROOT` |
| `dups.py` | no proof lists one function twice | `FOLDER_OF_PROOFS` |
| `region.py`, `region2.py` | where `run.py` takes a function's statements to begin, against where they do | `ROOT`, `ROOT region.py` |
| `run_fixed.py` | writes `run_fixed.py` beside `run.py`, with the right place. Then `triage.py` and `show.py` say what the checker accepts of the bytes that weren't tried | `ROOT region.py` |
| `mut_sum.py` | which faults of `launcher/sum_launch.c` its test finds | `ROOT OUT` |
| `mini.py` | more changed `.ptx` files that have no theorem. Needs `out/refinement` | `FOLDER ROOT` |
| `lost.py` | which lines the merges of 2026-12-26 left out | none |
