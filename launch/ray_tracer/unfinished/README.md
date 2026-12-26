# The link

`antt-core` accepts the program with the crates below it, and the theorem about its runs: `Final.alone` (E69). So does it `Final.threads`, the same for a thread of `pixel.ptx` (E78), `Final.pictures`, for a whole launch (E79), and `Final.launch_pixels`, for the axiom in `gpu/` (E82). `link.sh` runs it, by hand or by way of `scripts/weekly.sh link`, since the library has to be proved from source for it.

| File | What it is |
|---|---|
| `bazel/*/BUILD.bazel` | the rules for six crates, for a `gpu/` folder in a copy of upstream. All but the program are `sliced`, so a verdict takes only what is reached |
| `trim.py`, `printed.py` | write `trimmed.core.antt`: the crates without what allocates, the checks about them, and the theorem |
| `join.py` | writes the join with a thread, to go after that. It needs what `launch/ray_tracer/thread/check.py` left |
| `link.sh`, `accepted.py`, `accepted.txt` | step 3 below, and the files that `antt-core` accepted, by their hashes |
| `closure.py` | collects the checked files that this term reaches |

They need `scripts/setup.sh`, cargo, 25 GB of disk and 15 GB of memory. **Run nothing else beside step 1:** next to `scripts/check.sh` it ran out of memory, and both lost a process.

## 1. Prove the library and the crates from source (8 to 17 minutes with one job)

The toolchain that `setup.sh` installs has the library's statements without their proofs, and `antt-core` needs both. So this builds without `--define checked=take`.

```bash
export REPO=$PWD W=$HOME/m6-link
mkdir -p "$W" && git clone -q ~/rattle-gpu-env/rattle "$W/source" && mkdir -p "$W/source/rattle/build" "$W/source/rattle/gpu"
cp ~/.rattle/bin/rattle "$W/source/rattle/build/rattle"
curl -fsSL -o "$W/bazel" https://github.com/bazelbuild/bazel/releases/download/9.3.1/bazel-9.3.1-linux-x86_64
echo "7f775b54bbec487efaf0f49ccda1d2ed02cd34f582edfdd6aeeec76e39ef585c  $W/bazel" | sha256sum --check && chmod +x "$W/bazel"
```

```bash
cd "$W/source/rattle/gpu"
cp -rL ../examples/ray_tracer/plain plain_gpu && cp -rL ../examples/ray_tracer/optics ../examples/ray_tracer/lemmas .
cat "$REPO/kernels/plain_gpu/pixel_kernel.rt" >> plain_gpu/src/lib.rt
grep -rl "Rattle\.plain\." plain_gpu | xargs sed -i 's/\bRattle\.plain\./Rattle.plain_gpu./g'
cp -r "$REPO/launch/ray_tracer/ask" "$REPO/launch/ray_tracer/one_call" .
mkdir gpu && cp -r "$REPO"/gpu/{src,specs,proofs} gpu/
cp -r "$REPO"/launch/ray_tracer/unfinished/bazel/* .
```

```bash
cd "$W/source/rattle"
"$W/bazel" --output_user_root="$W/root" build --jobs=1 --lockfile_mode=off --color=no --curses=no \
  --registry=https://raw.githubusercontent.com/bazelbuild/bazel-central-registry/658867b5b7d938a97b9140f721e7e967d33c9ffc \
  //gpu/gpu //gpu/one_call
```

After a change in `one_call`, copy that folder and its `BUILD.bazel` again and repeat the last command. It takes a few seconds.

## 2. Build `antt-core` (1 minute)

```bash
cd "$W/source/antt" && cargo build --release --locked --package antt-core
```

## 3. The check (three minutes)

```bash
"$REPO/launch/ray_tracer/unfinished/link.sh" "$W"
```

It runs the checks of `launch/thread` and `launch/ray_tracer/thread`, builds the crates of this repository again, and has `antt-core` check the logic, the 3,970 modules that the term reaches, and the term. For each theorem that it lists it wants no axioms, but for `Final.launch_pixels`, which rests on excluded middle.
It needs `out/refinement` and `out/proved`, which `scripts/check.sh` leaves. **If all of it is accepted, it records the files in `accepted.txt`,** and `scripts/check.sh` fails if one of them has changed since. Everything it makes is in `out/link`.

## 4. The other kernel (two minutes)

`link.sh` has AnTT's main kernel check all of this. `proved_kernel.sh` gives the same files to the one that AnTT's authors have proved sound, and wants the same statements and axioms (E172). It records nothing.

```bash
"$REPO/launch/ray_tracer/unfinished/proved_kernel.sh" "$W"
```

## Wrong versions

`antt-core` has to refuse each. `proved_kernel.sh "$W" --wrong` tries all of them with the proved kernel. With the main one they were tried by hand:

| | Refused at |
|---|---|
| `trim.py ... --wrong ledger` | `Final.statics` |
| `trim.py ... --wrong missing` | `Final.finds_alloc` |
| `join.py --wrong pixel` | `Final.runs` |
| `join.py --wrong ask` | `Final.is_ask` |
| `join.py --wrong order` | `Final.scene_statics` |
| `join.py --wrong picture` | `Final.pictures` |
| `join.py --wrong eye` | `Final.launch_pixels` |

Leave out `--show` for these, since what it names isn't there.
