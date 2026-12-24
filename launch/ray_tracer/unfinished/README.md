# The last step, as far as it got

`antt-core` accepts the program's crates without a heap, and that each finds what it imports. It hasn't checked a theorem about the program's runs. [launch/README.md](../../README.md#what-is-left) has the plan.

| File | What it is |
|---|---|
| `bazel/*/BUILD.bazel` | the rules for five crates, for a `gpu/` folder in a copy of upstream. All but the program are `sliced`, so a verdict takes only what is reached |
| `trim.py`, `printed.py` | write `trimmed.core.antt`: the crates without what allocates, and two checks about them |
| `closure.py` | collects the checked files that this term reaches |
| `final.py` | **not accepted, and out of date.** It writes the closing theorem for the verdict's own crates, with the names that they had before `trim.py`. The next step is to write it for the trimmed ones |

They need `scripts/setup.sh`, cargo, 25 GB of disk and 15 GB of memory. **Run nothing else beside step 1:** next to `scripts/check.sh` it ran out of memory, and both lost a process.

## 1. Prove the library and the crates from source (17 minutes with one job)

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
cp -r "$REPO"/launch/ray_tracer/unfinished/bazel/* .
```

```bash
cd "$W/source/rattle"
"$W/bazel" --output_user_root="$W/root" build --jobs=1 --lockfile_mode=off --color=no --curses=no \
  --registry=https://raw.githubusercontent.com/bazelbuild/bazel-central-registry/658867b5b7d938a97b9140f721e7e967d33c9ffc \
  //gpu/one_call
```

After a change in `one_call`, copy that folder and its `BUILD.bazel` again and repeat the last command. It takes a few seconds.

## 2. Build `antt-core` (1 minute)

```bash
cd "$W/source/antt" && cargo build --release --locked --package antt-core
```

## 3. The check (1 minute)

It checks the logic, the 3,775 modules that the term reaches, and the term. For `Final.statics` and `Final.found` it has to say `axioms: none`, and it ends with `passed`.

```bash
cd "$W" && source ~/rattle-gpu-env/env.sh
B=$W/source/rattle/bazel-bin
options=(-j 4 --step-limit 400000000000 --memory-limit 10GiB --arena-nodes 2000000000 --allow-native-ext nat,char,string
  --allow-axioms Prim.Axiom.lem,Prim.Axiom.ac --hashes --show Final.statics --show Final.found)
python3 "$REPO/launch/ray_tracer/unfinished/trim.py" "$B/gpu/one_call/one_call.verdict.cache" > trimmed.core.antt
python3 "$REPO/launch/ray_tracer/unfinished/closure.py" "$B" need trimmed.core.antt
source/antt/target/release/antt-core --kernel new "${options[@]}" "$B/bazel/checked_linux_logic" need trimmed.core.antt | grep -E 'rests on|^passed'
```

With `--wrong ledger` after the first argument of `trim.py`, `antt-core` has to refuse `Final.statics`, and with `--wrong missing` it has to refuse `Final.finds_alloc`. For these, leave out `--show`, since what it names isn't there.
