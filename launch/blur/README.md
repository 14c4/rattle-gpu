# From the blur's contracts to the runs of their MIR

**A draft, not for merging.** It needs `launch/sums/Slice.antt`, which isn't on `main` yet, so `check.py` doesn't run here. It has no evidence entry and no claim, and `scripts/check.sh` doesn't know it.

For [M12](../../docs/M12_DESIGN.md), the first half of what one launch of `rows` or `columns` leaves. It is what [`launch/double`](../README.md) does for `double`, for any picture.

**If a program that calls one of the two kernels once says yes, the number that it asked about is the one that the kernel's contract gives, and no run of it does anything undefined.** The compiler checks that in the step that proves the kernels, with no axioms.

| File | What it has |
|---|---|
| `Statics.antt` | a picture as two statics in memory that is only read: its elements, and the struct that leads to them, with the width and the height. The two small programs, in MIR |
| `proofs/Host.antt` | what both proofs need: a thread's host, and numbers |
| `proofs/Rows.antt`, `proofs/Columns.antt` | the proof for each kernel: `gives_the_contract` and `never_faults` |
| `check.py` | checks all of this, and that eleven changed versions are refused |

`launch/sums/Slice.antt` has the elements, as M13 needs them. The struct around them is lent to the kernel by upstream's own rule for one in read-only memory, `reads_data`. `columns` gives a struct with one byte, and `gray_out` says what is in it.

**What is assumed:** `Suits` in each file. The elements and the size fit their types, there are as many elements as width × height, fewer than 2^47, and the index is one of them. For `columns`, no sum is above 4,080. The compiler's proof of the kernels is a premise, as for `double`, since a file in `proofs/` can't name it.

**It says nothing of the PTX, of a thread or of a launch.** That is the other half, and needs M13.

```bash
python3.13 launch/blur/check.py out/launch_blur
```
