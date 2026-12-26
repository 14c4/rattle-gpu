#!/usr/bin/env python3
"""Compiles kernels from the MIR that a verdict covers, and checks that breaking them loses the verdict.

Proves the small kernels, which are those of kernels/ that SMALL lists, and the ray tracer's pixel kernel in a program
of its own, by way of scripts/prove.py. Then:
  - rattle-ptx compiles them from the verdicts' MIR
  - the pixel kernel's PTX has to equal the given one, which `rattle mir` and no proof led to
  - rattle-ptx writes a proof for each small kernel and for some functions of the pixel kernel, which tests/refinement/run.py checks. The small kernels' PTX is
    assembled and simulated, and has to give the CPU's bytes for 1,024 indices. Both have to be what golden/proved holds for the GPU
    (scripts/gpu_test.sh)
  - with a wrong body or a false clause, neither may get a verdict
  - rattle-ptx has to refuse a crate's unproved MIR in place of a verdict's

usage: run.py PIXEL.ptx OUT_DIR [--update-golden]        (after scripts/make_kernel.sh; about a minute)

Needs scripts/setup.sh's environment, and build/rattle-ptx (or RATTLE_PTX).
"""
import concurrent.futures
import os
import re
import shutil
import subprocess
import sys

root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(root, "tools"))
import ptxsim

upstream = os.path.join(os.environ.get("RATTLE_SRC", os.path.expanduser("~/rattle-gpu-env/rattle/rattle")), "examples", "ray_tracer")
rattle_ptx = os.environ.get("RATTLE_PTX", os.path.join(root, "build", "rattle-ptx"))


LIBRARIES = ["core", "os", "access", "heap", "global", "alloc", "std"]
# Kernels whose PTX gets a proof (tests/refinement): the crate, and for each kernel its result and a context, whose type
# and fields come first. For a slice it is the type and how many elements there are. They are for golden/proved.
SMALL = {
    "double": {"double": ("u64", "u32", ["0xfffffffe_u32"])},
    "integers": {
        "add": ("u64", "u32", ["0xffffffff_u32"]),
        "shift": ("u32", "u32", ["0x89abcdef_u32"]),
        "line": ("u64", "Line { slope, start }", ["0xfffffffd_u32", "0x80000001_u32"]),
        "mask": ("u32", "u32", ["0xfedcba98_u32"]),
        "half": ("u64", "u64", ["0xfffffffffffffc03_u64"]),
    },
    "structs": {"mirror": ("u64", "Size { width, height }", ["0xfffffffd_u32", "0x80000001_u32"])},
    "calls": {"walk": ("u64", "u32", ["0xfffffffb_u32"])},
    # A third and a number whose product with one of `number` has to be rounded.
    "floats": {
        "blend": ("f64", "Point { across, up }", ["0.3333333333333333_f64", "-1.1_f64"]),
        "slope": ("f64", "Point { across, up }", ["0.3333333333333333_f64", "7.3_f64"]),
    },
    "numbers": {
        "narrow": ("s64", "Sizes { far, wide, half, turned, byte, small }",
                   ["0_i64", "0_i32", "0xfffb_u16", "-32765_i16", "0xfd_u8", "-126_i8"]),
        "signed": ("s64", "Sizes { far, wide, half, turned, byte, small }",
                   ["-9223372036854775001_i64", "-2147483000_i32", "0_u16", "0_i16", "0_u8", "0_i8"]),
    },
    "conversions": {
        "rounded": ("u64", "Pair { far, near }", ["0x123456789abcdef_i64", "0.0_f64"]),
        # From fractions in steps of three doublings, past the ends of every range, and then the same with negative numbers.
        "clamped": ("u64", "Pair { far, near }", ["0_i64", "0.4_f64"]),
        "ordered": ("u32", "Pair { far, near }", ["1000_i64", "0.4_f64"]),
    },
    "branches": {"sorted": ("u64", "u64", ["0x9e3779b97f4a7c15_u64"]), "graded": ("u64", "u64", ["0x9e3779b97f4a7c15_u64"]),
                 "limited": ("u64", "u64", ["0x9e3779b97f4a7c15_u64"])},
    "frames": {"kept": ("u64", "u64", ["0x9e3779b97f4a7c15_u64"]), "nested": ("u64", "u64", ["0x9e3779b97f4a7c15_u64"]),
               "copied": ("u64", "u64", ["0x9e3779b97f4a7c15_u64"]), "ignored": ("u64", "u64", ["0x9e3779b97f4a7c15_u64"])},
    "loops": {"divisor": ("u64", "u64", ["0x9e3779b97f4a7c40_u64"]), "halved": ("u64", "u64", ["0x9e3779b97f4a7c15_u64"]),
              "rounds": ("u64", "u64", ["0x9e3779b97f4a7c15_u64"]), "stored": ("u64", "u64", ["0x9e3779b97f4a7c15_u64"]),
              "called": ("u64", "u64", ["0x9e3779b97f4a7c15_u64"])},
    "enums": {name: ("u64", "u64", ["0x9e3779b97f4a7c15_u64"]) for name in ("asked", "enclosed", "picked", "loaded", "moved", "joined")},
    "arrays": {name: ("u64", "u64", ["0x9e3779b97f4a7c15_u64"]) for name in ("filled", "drawn", "sliced", "given")},
    "recursion": {name: ("u64", "u64", ["0x9e3779b97f4a7c15_u64"]) for name in ("folded", "layered", "traded")},
    "wide": {"carried": ("u64", "u64", ["0xfedcba9876543211_u64"]), "added": ("u64", "u64", ["0_u64"]), "shifted": ("u64", "u64", ["0_u64"])},
    "tables": {"looked_up": ("u64", "u32", ["0xfffffffb_u32"]), "entered": ("u64", "u32", ["0x80000001_u32"])},
    # A slice, and how many elements it has: three whole chunks of 256 and one that isn't full, and two and one. Past those a chunk is empty.
    "sums": {"sum_bytes": ("u64", "&[u8]", 1000), "sum_words": ("u64", "&[u64]", 600)},
}
COUNT = 1024
# Functions of the pixel kernel that get one too.
WITHIN = {"is_empty": "core::slice::ends::impl-RefSlice-a-T::is_empty",
          "into_iter": "alloc::vec::impl-IntoIterator-for-a-Vec-T::into_iter",
          "deref": "alloc::vec::impl-DerefSlice-for-Vec-T-A::deref",
          "dot": "plain_gpu::vector::impl-Vec3::dot", "unit": "plain_gpu::vector::impl-Vec3::unit",
          "product": "core::num::elementary::exact::product",
          "split_at": "core::slice::impl-RefSlice-a-T::split_at", "color": "plain_gpu::numbers::color", "point": "plain_gpu::numbers::point",
          "develop": "plain_gpu::numbers::develop", "across": "plain_gpu::numbers::across", "dice_line": "plain_gpu::dice::line",
          "mark": "core::num::elementary::tables::sine::mark", "word": "core::num::elementary::quarter_turns::word",
          "digits": "core::num::elementary::quarter_turns::digits", "part": "core::num::elementary::quarter_turns::part",
          "slab": "plain_gpu::ray::impl-Ray::slab", "nonzero": "plain_gpu::ray::nonzero",
          "to_bits": "core::num::elementary::double::to_bits",
          "max": "core::num::floats::impl-f64::max", "min": "core::num::floats::impl-f64::min",
          "turns_of": "core::num::elementary::quarter_turns::turns_of",
          "reduce": "core::num::elementary::quarter_turns::reduce",
          "split_further": "core::num::elementary::trig::split_further", "sine": "core::num::elementary::trig::sine",
          "chord": "plain_gpu::ray::impl-Ray::chord", "hit": "plain_gpu::ray::impl-Ray::hit",
          "next": "core::slice::iter::impl-Iterator-for-Iter-a-T::next", "dice_shifted": "plain_gpu::dice::shifted",
          "first_hit": "plain_gpu::light::impl-Tracer::first_hit", "sunlight": "plain_gpu::light::impl-Tracer::sunlight",
          "radiance": "plain_gpu::light::impl-Tracer::radiance", "sample": "plain_gpu::picture::impl-Tracer::sample",
          "pixel": "plain_gpu::picture::impl-Tracer::pixel", "pixel_kernel": "plain_gpu::pixel_kernel"}


def dump_slice(name, result, element, count):
    """The same for a kernel whose context is a slice: its place and its length, which lead to the elements. Those are below 2 ** 52, so that the sum of all fits in 64 bits."""
    return f"""    {{
        let mut elements: Vec<{element}> = Vec::new();
        for n in 0..{count}_u64 {{
            elements.push((n.wrapping_mul(0x9e3779b97f4a7c15) / 4096) as {element});
        }}
        let context: &[{element}] = &elements;
        print!("kernel {name} {COUNT} {result}\\ncontext 10000 16\\n");
        for word in [0x20000_u64, {count}] {{
            for byte in word.to_le_bytes() {{
                print!("{{:02x}}", byte);
            }}
        }}
        print!("\\npointers 1 0\\nelements 20000 {count * int(element[1:]) // 8}\\n");
        for one in context {{
            for byte in one.to_le_bytes() {{
                print!("{{:02x}}", byte);
            }}
        }}
        print!("\\nresults ");
        for index in 0..{COUNT} {{
            for byte in {name}(&context, index).to_le_bytes() {{
                print!("{{:02x}}", byte);
            }}
        }}
        println!();
    }}
"""


def dump_program(kernels):
    """A `main` that prints a dump (tools/ptxsim.py, class Dump) of what this machine gives for each kernel."""
    text = "fn main() {\n"
    for name, (result, kind, fields) in kernels.items():
        if kind.startswith("&["):
            text += dump_slice(name, result, kind[2:-1], fields)
            continue
        names = kind[kind.index("{") + 1:-1].split(",") if "{" in kind else ["context"]
        size = sum(int(re.search(r"\d+$", field)[0]) // 8 for field in fields)
        text += "    {\n"
        for field, value in zip(names, fields):
            text += f"        let {field.strip()} = {value};\n"
        text += f'        print!("kernel {name} {COUNT} {result}\\ncontext 10000 {size}\\n");\n'
        for field in names:
            text += f'        for byte in {field.strip()}.to_le_bytes() {{\n            print!("{{:02x}}", byte);\n        }}\n'
        if "{" in kind:
            text += f"        let context = {kind};\n"
        text += f"""        print!("\\nresults ");
        for index in 0..{COUNT} {{
            for byte in {name}(&context, index){'.to_bits()' if result == 'f64' else ''}.to_le_bytes() {{
                print!("{{:02x}}", byte);
            }}
        }}
        println!();
    }}
"""
    return text + "}\n"


def on_cpu(crate, folder):
    """Each kernel's dump, from this machine: the crate with another `main`."""
    shutil.copytree(f"{root}/kernels/{crate}", folder)
    path = f"{folder}/src/main.rt"
    text = open(path).read()
    with open(path, "w") as file:
        file.write(text[:text.index("fn main()")] + dump_program(SMALL[crate]))
    home = os.environ.get("RATTLE_HOME", os.path.expanduser("~/.rattle"))
    library = [f"{c}={home}/lib/{c}.rti" for c in LIBRARIES]
    built = subprocess.run([f"{home}/bin/rattle", "build", "--unproved", "--crate-name", crate, "--output", f"{folder}/cpu",
                            "--library-crates", ",".join(LIBRARIES), *library, f"{crate}=src/main.rt,core,std"],
                           cwd=folder, capture_output=True, text=True)
    if built.returncode:
        sys.exit(built.stdout + built.stderr)
    said = subprocess.run([f"{folder}/cpu"], capture_output=True, text=True, check=True).stdout
    return {part.split(" ", 2)[1]: part for part in re.split(r"(?m)^(?=kernel )", said) if part}


def edit(path, old, new):
    text = open(path).read()
    assert text.count(old) == 1, (path, old)
    with open(path, "w") as file:
        file.write(text.replace(old, new))


def crates(folder):
    """Copies the ray tracer's crates, and adds the kernel to `plain`, as `plain_gpu`."""
    for name, copy in (("optics", "optics"), ("lemmas", "lemmas"), ("plain", "plain_gpu")):
        shutil.copytree(f"{upstream}/{name}", f"{folder}/{copy}")
    for place, _, names in os.walk(f"{folder}/plain_gpu"):
        for name in names:
            path = os.path.join(place, name)
            text = open(path).read()
            with open(path, "w") as file:
                file.write(re.sub(r"\bRattle\.plain\.", "Rattle.plain_gpu.", text))
    with open(f"{folder}/plain_gpu/src/lib.rt", "a") as file:
        file.write(open(f"{root}/kernels/plain_gpu/pixel_kernel.rt").read())
    return [f"optics={folder}/optics", f"lemmas={folder}/lemmas,optics", f"plain_gpu={folder}/plain_gpu,optics,lemmas",
            f"pixel_program={root}/kernels/plain_gpu/program,optics,lemmas,plain_gpu"]


def prove(out, words):
    env = dict(os.environ, THREADS="1")
    return subprocess.run([sys.executable, f"{root}/scripts/prove.py", out, *words], capture_output=True, text=True, env=env)


def main():
    update = "--update-golden" in sys.argv
    if update:
        sys.argv.remove("--update-golden")
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    given, out = sys.argv[1], os.path.abspath(sys.argv[2])
    if os.path.isdir(f"{out}/crates"):
        shutil.rmtree(f"{out}/crates")
    bad = 0

    def say(what, ok, more=""):
        nonlocal bad
        bad += not ok
        print(f"  {what}: " + ("ok" if ok else f"WRONG\n{more}"), flush=True)

    def compile_verdict(kernel, entry, mir, proof=None, of=None):
        done = subprocess.run([rattle_ptx, "--kernel", kernel, "--entry", entry, "--output", f"{out}/{entry}.ptx",
                               *(["--proof", f"{out}/{proof}.antt"] if proof else []), *(["--proof-of", of] if of else []),
                               "--verdict", mir],
                              capture_output=True, text=True)
        return done.returncode == 0, done.stdout + done.stderr

    jobs = {"pixel": crates(f"{out}/crates/pixel"), "double": [f"double={root}/kernels/double"],
            "integers": [f"integers={root}/kernels/integers"], "structs": [f"structs={root}/kernels/structs"],
            "calls": [f"calls={root}/kernels/calls"], "floats": [f"floats={root}/kernels/floats"],
            "numbers": [f"numbers={root}/kernels/numbers"], "conversions": [f"conversions={root}/kernels/conversions"],
            "tables": [f"tables={root}/kernels/tables"], "wide": [f"wide={root}/kernels/wide"],
            "branches": [f"branches={root}/kernels/branches"], "frames": [f"frames={root}/kernels/frames"],
            "loops": [f"loops={root}/kernels/loops"], "enums": [f"enums={root}/kernels/enums"],
            "arrays": [f"arrays={root}/kernels/arrays"], "recursion": [f"recursion={root}/kernels/recursion"], "sums": [f"sums={root}/kernels/sums"]}
    # The same crates, each with one thing wrong.
    jobs["double, wrong body"] = [f"double={out}/crates/double"]
    shutil.copytree(f"{root}/kernels/double", f"{out}/crates/double")
    edit(f"{out}/crates/double/src/main.rt", "index as u64\n", "index as u64 + 1\n")
    jobs["pixel, wrong body"] = crates(f"{out}/crates/body")
    edit(f"{out}/crates/body/plain_gpu/src/picture.rt", "for throw in 0..THROWS", "for throw in 1..THROWS")
    jobs["pixel, false clause"] = crates(f"{out}/crates/clause")
    edit(f"{out}/crates/clause/plain_gpu/src/lib.rt", "scene.now lines.throws at }", "scene.now lines.throws (at + 1) }")

    # One with an instruction that no proof covers.
    jobs["counted"] = [f"counted={out}/crates/counted"]
    shutil.copytree(f"{root}/kernels/arrays", f"{out}/crates/counted")
    with open(f"{out}/crates/counted/src/main.rt", "w") as file:
        file.write("pub fn counted(context: &u32, index: u32) -> u32 {\n    (*context ^ index).count_ones()\n}\n\nfn main() -> u8 {\n    0\n}\n")

    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        running = {name: pool.submit(prove, f"{out}/{name.replace(', ', '_').replace(' ', '_')}", words) for name, words in jobs.items()}
        done = {name: job.result() for name, job in running.items()}
    for name in ("pixel", "counted", *SMALL):
        report = done[name].stdout + done[name].stderr
        say(f"{name}: a verdict with no axioms", done[name].returncode == 0 and "with no axioms" in report, report)
    for name, crate, goal in (("double, wrong body", "double", "`double` has goals"),
                              ("pixel, wrong body", "plain_gpu", "picture-impl-Tracer-pixel-loop-throw-init"),
                              ("pixel, false clause", "plain_gpu", "`pixel_kernel` has goals")):
        report = done[name].stdout + done[name].stderr
        say(f"{name}: no verdict", done[name].returncode == 1 and f"{crate}: theorem: FAILED" in report and goal in report, report)
    if bad:
        sys.exit(1)

    right, report = compile_verdict("plain_gpu::pixel_kernel", "pixel", f"{out}/pixel/pixel_program.mir")
    say("pixel: rattle-ptx compiles the verdict's MIR", right, report)
    say(f"pixel: its PTX equals {given}", right and open(f"{out}/pixel.ptx").read() == open(given).read())

    # A kernel that is too much for a proof is refused one, and gets its PTX all the same.
    _, report = compile_verdict("counted::counted", "counted", f"{out}/counted/counted.mir", proof="counted")
    say("counted: no proof, since it counts bits", "no proof of " in report and os.path.exists(f"{out}/counted.ptx"), report)

    # Functions that it calls, and all that they call.
    for name, path in WITHIN.items():
        right, report = compile_verdict("plain_gpu::pixel_kernel", "pixel", f"{out}/pixel/pixel_program.mir", proof=name, of=path)
        say(f"{name}, of the pixel kernel: rattle-ptx writes a proof", right, report)

    files = {}
    for crate, kernels in SMALL.items():
        dumps = on_cpu(crate, f"{out}/crates/{crate}_cpu")
        for name in kernels:
            right, report = compile_verdict(f"{crate}::{name}", name, f"{out}/{crate}/{crate}.mir", proof=name)
            say(f"{name}: rattle-ptx compiles the verdict's MIR, and writes a proof", right, report)
            if not right:
                continue
            files[f"{name}.ptx"], files[f"{name}.dump"] = open(f"{out}/{name}.ptx").read(), dumps[name]
            assembled = [subprocess.run(["ptxas", f"-arch={arch}", f"{out}/{name}.ptx", "-o", f"{out}/{name}.cubin"],
                                        capture_output=True, text=True) for arch in ("sm_75", "sm_89")]
            report = "".join(done.stdout + done.stderr for done in assembled)
            say(f"{name}: ptxas accepts it with no warnings", not any(done.returncode for done in assembled) and not report, report)
            machine = ptxsim.Machine(*ptxsim.parse(f"{out}/{name}.ptx"))
            dump = ptxsim.read_dump(dumps[name])
            for region in dump.regions:
                machine.memory.write(*region)
            same = ptxsim.run_entry(machine, dump, range(dump.count)) == dump.results
            say(f"{name}: simulated, it gives the CPU's bytes for {dump.count} indices", same)
            if name == "double":
                dump.count, large = 0xFFFFFFFF, [0x7FFFFFFF, 0xFFFFFFFE]
                got = ptxsim.run_entry(machine, dump, large)
                want = b"".join((0xFFFFFFFE * i).to_bytes(8, "little") for i in large)
                say("double: simulated, it gives context * index for large ones", got == want, got.hex())
    golden = f"{root}/golden/proved"
    os.makedirs(golden, exist_ok=True)
    if update and not bad:
        for name in set(os.listdir(golden)) - files.keys():
            os.remove(f"{golden}/{name}")
        for name, text in files.items():
            with open(f"{golden}/{name}", "w") as file:
                file.write(text)
    current = {name: open(f"{golden}/{name}").read() for name in os.listdir(golden)}
    differing = sorted(name for name in files.keys() | current.keys() if files.get(name) != current.get(name))
    say("golden/proved is current", not differing, f"{', '.join(differing)}; if intended, --update-golden")

    unproved = f"{os.path.dirname(os.path.abspath(given))}/mir/plain_gpu.rtm"
    right, report = compile_verdict("plain_gpu::pixel_kernel", "unproved", unproved)
    say("unproved MIR in place of a verdict's: refused", not right and "is not what `rattle verdict --mir` writes" in report, report)
    print("proved kernels: " + (f"{bad} problems" if bad else "all as expected"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
