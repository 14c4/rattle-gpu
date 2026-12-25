# The link

`antt-core` accepts the program with the crates below it, and the theorem about its runs: `Final.alone` (E69). So does it `Final.threads`, the same for a thread of `pixel.ptx` (E78), `Final.pictures`, for a whole launch (E79), and `Final.launch_pixels`, for the axiom in `gpu/` (E82). It is run by hand, since the library has to be proved from source for it.

| File | What it is |
|---|---|
| `bazel/*/BUILD.bazel` | the rules for six crates, for a `gpu/` folder in a copy of upstream. All but the program are `sliced`, so a verdict takes only what is reached |
| `trim.py`, `printed.py` | write `trimmed.core.antt`: the crates without what allocates, the checks about them, and the theorem |
| `join.py` | writes the join with a thread, to go after that. It needs what `launch/ray_tracer/thread/check.py` left |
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

## 3. The check (1 to 2 minutes)

It checks the logic, the 3,968 modules that the term reaches, and the term. For each that `--show` names it has to say `axioms: none`, but for `Final.launch_pixels`, which names excluded middle, and it ends with `passed`.

```bash
cd "$W" && source ~/rattle-gpu-env/env.sh
B=$W/source/rattle/bazel-bin
options=(-j 4 --step-limit 400000000000 --memory-limit 10GiB --arena-nodes 2000000000 --allow-native-ext nat,char,string
  --allow-axioms Prim.Axiom.lem,Prim.Axiom.ac --hashes --show Final.statics --show Final.alone --show Final.example --show Final.checks --show Final.threads --show Final.example_thread --show Final.pictures --show Final.example_picture --show Final.launch_pixels --show Final.example_given --show Final.example_given_launch)
python3 "$REPO/launch/ray_tracer/unfinished/trim.py" "$B/gpu/one_call/one_call.verdict.cache" > trimmed.core.antt
python3 "$REPO/launch/ray_tracer/unfinished/join.py" >> trimmed.core.antt
for part in launch_thread pixel_thread; do ANTT_CACHE_DIR=$W/thread_cache antt check "$REPO/out/$part/right/src" | tail -1; done
python3 "$REPO/launch/ray_tracer/unfinished/closure.py" "$B" need trimmed.core.antt "$W/thread_cache"
source/antt/target/release/antt-core --kernel new "${options[@]}" "$B/bazel/checked_linux_logic" need trimmed.core.antt | grep -E 'rests on|^passed'
```

`out/launch_thread` and `out/pixel_thread` are the folders that `launch/thread/check.py` and `launch/ray_tracer/thread/check.py` were given. After a change in either, delete `thread_cache` and `need` first.

With `--wrong ledger` after the first argument of `trim.py`, `antt-core` has to refuse `Final.statics`, and with `--wrong missing` it has to refuse `Final.finds_alloc`. With `--wrong pixel`, `ask`, `order`, `picture` or `eye` after `join.py`, it has to refuse `Final.runs`, `Final.is_ask`, `Final.scene_statics`, `Final.pictures` or `Final.launch_pixels`. For these, leave out `--show`, since what it names isn't there.
