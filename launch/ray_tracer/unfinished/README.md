# The last step, as far as it got

Nothing here is accepted by AnTT yet. [launch/README.md](../../README.md#what-is-left) has the plan, and why the one attempt failed.

| File | What it is |
|---|---|
| `bazel/*/BUILD.bazel` | the rules for four crates, for a `gpu/` folder in a copy of upstream |
| `final.py` | writes `final.core.antt`, the closing theorem applied to the verdict's crates |
| `closure.py` | collects the checked files that this term reaches |

The commands below are those that ran, with two differences: the paths are variables, and `one_call` was called `prog` in Bazel. Nobody has run them under the name `one_call`. They need `scripts/setup.sh`, cargo, 25 GB of disk and 15 GB of memory.

## 1. Prove the library and the crates from source (12 minutes on 4 cores)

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
cp -rL ../examples/ray_tracer/plain plain_gpu
cat "$REPO/kernels/plain_gpu/pixel_kernel.rt" >> plain_gpu/src/lib.rt
grep -rl "Rattle\.plain\." plain_gpu | xargs sed -i 's/\bRattle\.plain\./Rattle.plain_gpu./g'
cp -r "$REPO/kernels/plain_gpu/program" pixel_program
cp -r "$REPO/launch/ray_tracer/ask" "$REPO/launch/ray_tracer/one_call" .
cp -r "$REPO"/launch/ray_tracer/unfinished/bazel/* .
```

```bash
cd "$W/source/rattle"
"$W/bazel" --output_user_root="$W/root" build --keep_going --lockfile_mode=off --color=no --curses=no \
  --registry=https://raw.githubusercontent.com/bazelbuild/bazel-central-registry/658867b5b7d938a97b9140f721e7e967d33c9ffc \
  //gpu/pixel_program //gpu/one_call
```

After a change in `one_call/proofs`, copy that folder again and repeat the last command. It takes a few seconds.

## 2. Build `antt-core` (1 minute)

```bash
cd "$W/source/antt" && cargo build --release --locked --package antt-core
```

## 3. The run that passed (9.5 minutes)

It checks the logic and every crate's proofs, with the verdict of `pixel_program`. It doesn't have `ask` or `one_call`. The library's `typing` caches aren't among its inputs. It ends with `passed`.

```bash
cd "$W"
B=$W/source/rattle/bazel-bin
options=(-j 4 --step-limit 400000000000 --memory-limit 10GiB --arena-nodes 2000000000 --allow-native-ext nat,char,string
  --allow-axioms Prim.Axiom.lem,Prim.Axiom.ac)
caches=()
for c in core os access heap global alloc std; do
  for s in contracts theorem; do caches+=("$B/library/$c/$c.$s.cache"); done
done
for c in examples/ray_tracer/optics examples/ray_tracer/lemmas gpu/plain_gpu; do
  for s in contracts theorem typing; do caches+=("$B/$c/${c##*/}.$s.cache"); done
done
source/antt/target/release/antt-core "${options[@]}" "$B/bazel/checked_linux_logic" "${caches[@]}" \
  "$B/gpu/pixel_program/pixel_program.theorem.cache" "$B/gpu/pixel_program/pixel_program.verdict.cache"
```

## 4. The attempt that was refused (after 1 minute)

```bash
python3 "$REPO/launch/ray_tracer/unfinished/final.py" > final.core.antt
python3 "$REPO/launch/ray_tracer/unfinished/closure.py" "$B" need Program Rattle-one_call-crate-proofs.Closing
source/antt/target/release/antt-core --kernel new "${options[@]}" "$B/bazel/checked_linux_logic" need final.core.antt
```

To try next: in `closure.py`, leave `typing` out for the seven library crates. Before that, `alloc`'s `LEDGER` has to go: see finding 2 in [launch/README.md](../../README.md#what-is-left).
