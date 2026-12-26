#!/usr/bin/env python3
"""Checks launch/sums: what one launch of `sum_bytes` or `sum_words` leaves, for any slice (M13).

usage: check.py REFINEMENT_DIR CHAIN_DIR PTX_DIR OUT_DIR

  - REFINEMENT_DIR is out/refinement, which scripts/check.sh leaves
  - CHAIN_DIR is what launch/chain/check.py left
  - PTX_DIR is what kernels/sums/prove_ptx.py left: the proofs that rattle-ptx wrote of the two kernels

There are two halves, since the first needs the compiler, and the second needs the proofs of the PTX. Both have to be accepted, with no axioms:

  - the compiler proves kernels/sums, and in the same step launch/sums/proofs/: what the kernels' contracts say holds of each run of a program that calls one of them once
  - from that, AnTT has what a whole launch leaves, for the PTX of golden/proved

`Slice` is in both, and so is `Mir`, which is made here from the bytes that rattle-ptx was given. So both are about one program. What the first half proves is a premise of the second:
nothing here puts the two together. Changed versions have to be refused, each where the proof needs what was changed. About a minute.
"""
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path[:0] = [f"{root}/launch", f"{root}/tests/refinement", f"{root}/tools"]
import check as launch
import run as refinement

KERNELS = [("sum_bytes", "Bytes"), ("sum_words", "Words")]
# The types that the program for one call has: a slice's, and what it points with.
TYPES = ("12759133523821173070", "1307246264623212651")
MODULES = ["Spec", "Mir", "Slice", "Asking", "Finding", "Launch", "Kernel", "Words", "Example", "Rounds", "Sum", "TwoLaunches", "Promises", "Promised"]
# What the files for `sum_words` have in place of these lines for `sum_bytes`
BOTH = [("sum_bytes", "sum_words"), ("kind = u8\n", "kind = u64\n"), ("plain = u8_is_plain\n", "plain = u64_is_plain\n"), ("size = 1\n", "size = 8\n"),
        ("Asks _ = Unit {0}\n", "Asks xs = total xs < 2 ^ 64\n")]
CALL = BOTH + [("mod Call {𝓁}", "mod CallWords {𝓁}"), ("specs use part\n", "specs use part, total\n"), ("std.Path use ap,", "std.Path use subst⁻¹, ap,"),
               ("(tt, λ _. tt, h.2, (⊑_static, tt))", "(record { lower = subst⁻¹ (λ ys. total ys < 2 ^ 64) (model_is xs small.3) small.4 }, λ _. tt, h.2, (⊑_static, tt))")]
KERNEL = BOTH + [("mod Kernel where", "mod Words where"), ("BytesProof", "WordsProof"), ("BytesFiles", "WordsFiles"), ("          bytes_load D", "          words_load D"),
                 ("xs place. u8s_are_there", "xs place. u64s_are_there")]

# What is wrong, the module, the text in it, what takes its place, and what an error has to be about. First what the compiler has to refuse.
WRONG_CALLS = [
    ("the claim is about the next chunk", "Call", "status ≡ 1 → v ≡ part xs i;", "status ≡ 1 → v ≡ part xs (suc i);", "λ _. equal v (part xs i) same"),
    ("`main` says yes without comparing", "Slice", "(return (constant (Ty.int u8) 0) ⨟ skip)", "(return (constant (Ty.int u8) 1) ⨟ skip)", "Value.int u8 (pos 0)"),
    ("the program has another kernel", "Mir", "sum_bytes-id = 15966177857948931662", "sum_bytes-id = 15966177857948931663", "same_program = refl"),
    ("`len` reads the slice's address", "Slices", "assign 1 (extract (copy 0) 0 1)", "assign 1 (extract (copy 0) 0 0)", "Slices.antt"),
    ("the slice is one element longer than the array", "Slice", "(next_constant (scalar_constant Ty.usize count) no_constants)", "(next_constant (scalar_constant Ty.usize (suc count)) no_constants)", "Call"),
    ("nothing says that all the sums fit in 64 bits", "CallWords", "Asks xs = total xs < 2 ^ 64\n", "Asks xs = total xs < 2 ^ 65\n", "CallWords.antt"),
]
WRONG = [
    ("the claim is about the next chunk", "Kernel", "(launch.results + index * 8) ≡ part xs index)", "(launch.results + index * 8) ≡ part xs (suc index))", "in `leaves`"),
    ("the array's elements are four bytes apart", "Kernel", "(launch.results + index * 8) ≡ part xs index)", "(launch.results + index * 4) ≡ part xs index)", "in `leaves`"),
    ("the kernel's MIR takes a byte for a number of 32 bits", "Mir", "cast (int u8) (int u64)", "cast (int u32) (int u64)", "in `is_mir`"),
    ("the entry calls another function", "Kernel", '"f_sums__sum_bytes_0" sum_bytes-id ≡ true', '"f_core__slice__impl_RefSlice_a_T_3__len_1" sum_bytes-id ≡ true', "in `is_it`"),
    ("the PTX is the other kernel's", "Words", "use WordsFiles as Given'\n", "use BytesFiles as Given'\n", "in `is_it`"),
    ("the slice's place is one byte further on", "Finding", "number_at 8 memory at.context ≡ at.elements", "number_at 8 memory at.context ≡ suc at.elements", "in `has_context`"),
    ("the slice's length is one more", "Finding", "number_at 8 memory (at.context + 8) ≡ length xs", "number_at 8 memory (at.context + 8) ≡ suc (length xs)", "in `has_context`"),
    ("the numbers lie one byte further apart", "Finding", "(place + index * size) ≡ x", "(place + index * suc size) ≡ x", "in `is_ready`"),
    ("the array may lie on the slice's elements", "Launch", "pub leaves_elements : (address : ℕ) → in_range (range at.elements (count * size)) address ≡ true → in_range (range it.results (it.count * 8)) address ≡ false",
     "pub leaves_elements : (address : ℕ) → in_range (range at.elements (count * size)) address ≡ true → in_range (range at.elements (count * size)) address ≡ true", "in `is_ready`"),
    ("the array may lie on the slice's length", "Launch", "pub leaves_context : (address : ℕ) → in_range (range at.context 16) address ≡ true → in_range (range it.results (it.count * 8)) address ≡ false",
     "pub leaves_context : (address : ℕ) → in_range (range at.context 16) address ≡ true → in_range (range at.context 16) address ≡ true", "in `is_ready`"),
    ("the launch's context is another one", "Launch", "pub is_context : it.context ≡ at.context", "pub is_context : it.context ≡ at.elements", "in `is_ready`"),
    ("there may be more results than an index of 32 bits can tell apart", "Launch", "→ it.count < 2 ^ 32\n", "→ it.count < 2 ^ 33\n", "in `is_ready`"),
    ("the slice may be past what upstream's memory has room for", "Slice", "pub elements_are_mapped : (4096 ≤ at.elements) × (at.elements + count * size + 4096 ≤ 2 ^ 47)",
     "pub elements_are_mapped : (4096 ≤ at.elements) × (at.elements + count * size + 4096 ≤ 2 ^ 48)", "in `is_ready`"),
    ("the slice's place in `Example` is where nothing is", "Example", "(in_range (range 8193 1) address) 16 ", "(in_range (range 8193 1) address) 17 ", "in `holds`"),
    # The mathematics of the rounds
    ("two threads sum the same chunk", "Rounds", "parts_from xs from (suc count) = part xs from ∷ parts_from xs (suc from) count", "parts_from xs from (suc count) = part xs from ∷ parts_from xs from count", "in `covers`"),
    ("a chunk leaves out its last element", "Spec", "total (take 256 (drop (index * 256) xs))", "total (take 255 (drop (index * 256) xs))", "in `covers`"),
    ("a chunk begins one element late", "Spec", "total (take 256 (drop (index * 256) xs))", "total (take 256 (drop (suc index * 256) xs))", "in `covers`"),
    ("the last chunk is left out if it isn't full", "Rounds", "chunks n = (n + 255) / 256", "chunks n = n / 256", "in `are_enough`"),
    ("a round may leave as many as there were", "Rounds", "chunks n = (n + 255) / 256", "chunks n = (n + 255) / 256 + 1", "in `gets_smaller`"),
    ("four launches are always enough", "Sum", "→ many < 2 ^ 32 → length rest ≤ 4", "→ many < 2 ^ 32 → length rest ≤ 3", "in `are_few`"),
    ("the bound is one byte higher", "Rounds", "(n ≤ 2 ^ 40 - 2 ^ 15 → threads_for (first_chunks n) < 2 ^ 32)", "(n ≤ 2 ^ 40 - 2 ^ 15 + 1 → threads_for (first_chunks n) < 2 ^ 32)", "in `is_the_bound`"),
    ("a byte may be 256", "Rounds", "Each (λ n. n < 2 ^ 8) xs → total xs ≤ 255 * length xs", "Each (λ n. n ≤ 2 ^ 8) xs → total xs ≤ 255 * length xs", "in `sum_of_bytes`"),
    # All launches together
    ("nothing says that a later launch's sums fit in 64 bits", "Sum", "AreLaidOut place (length xs) (r ∷ rest) → total xs < 2 ^ 64\n", "AreLaidOut place (length xs) (r ∷ rest) → total xs < 2 ^ 65\n", "in `one_more`"),
    ("a launch reads the array that it writes, and not the one before it", "Sum", "(number_at 8 memory r.context ≡ place)", "(number_at 8 memory r.context ≡ r.results)", "in `one_more`"),
    ("a launch reads as many numbers as it has results", "Sum", "(number_at 8 memory (r.context + 8) ≡ many)", "(number_at 8 memory (r.context + 8) ≡ chunks many)", "in `one_more`"),
    ("the launcher forgets how many numbers are left", "Sum", "Words.stage r.grid (launch_of r (chunks many)) ∷ later_stages rest (chunks many)", "Words.stage r.grid (launch_of r (chunks many)) ∷ later_stages rest many", "in `is_there`"),
    ("the first launch is one of the kernel for the later ones", "Sum", "stages first rest many = Bytes.stage", "stages first rest many = Words.stage", "in `each_does`"),
    ("an array may lie on the context of a later launch", "Sum", "address ≡ true → in_range (range results (count * 8)) address ≡ false) × LeavesContexts", "address ≡ true → in_range (range r.context 16) address ≡ true) × LeavesContexts", "in `stay_there`"),
    ("the launcher may stop with two numbers left", "Sum", "AreLaidOut _ many [] = many ≡ 1", "AreLaidOut _ many [] = (1 ≤ many) × (many ≤ 2)", "in `is_there`"),
    ("the result is read from the first array", "Sum", "last_array _ (r ∷ rest) = last_array r.results rest", "last_array place (_ ∷ rest) = last_array place rest", "in `is_there`"),
    ("no bytes need no launch", "Rounds", "first_chunks zero = 1", "first_chunks zero = 0", "in `first_is_never_none`"),
    ("a byte of the 300 is missing", "TwoLaunches", "cond (in_range (range 4096 300) address) 1 (", "cond (in_range (range 4096 299) address) 1 (", "in `has_input`"),
    # What launch_sum may give 0 for
    ("it may give 0 for more bytes than five launches are enough for", "Promises", "length bytes ≤ 2 ^ 40 - 2 ^ 15", "length bytes ≤ 2 ^ 41", "in `at_most_five`"),
    ("it may give the first launch's result", "Promises", "sum ≡ number_at 8 after (last_array first.results rest)", "sum ≡ number_at 8 after first.results", "in `gives_the_sum`"),
    ("it may read the result before the launches have ended", "Promises", "sum ≡ number_at 8 after (last_array first.results rest)", "sum ≡ number_at 8 before (last_array first.results rest)", "in `gives_the_sum`"),
    ("it may have written the bytes somewhere else", "Promises", "has_input : HasInput owned first rest place bytes before", "has_input : HasInput owned first rest first.results bytes before", "in `gives_the_sum`"),
    ("its launches may be those for no bytes", "Promises", "ran : Chain owned (stages first rest (length bytes)) before after", "ran : Chain owned (stages first rest 0) before after", "in `gives_the_sum`"),
]


def read(path):
    with open(path) as file:
        return file.read()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as file:
        file.write(text)


def replaced(text, pairs):
    for old, new in pairs:
        assert old in text, old
        text = text.replace(old, new)
    return text


def changed(files, module, old, new):
    assert files[module].count(old) == 1, (module, old, files[module].count(old))
    return {**files, module: files[module].replace(old, new)}


def of_the_files(ptx, mounts, out):
    """Both proofs that rattle-ptx wrote, under names of their own, and beside no more types than the program for one call has. They are checked again here. Gives what decoding opens."""
    for name, short in KERNELS:
        files, proof = f"{out}/{short}/files", f"{out}/{short}/proof"
        text = read(f"{ptx}/{name}/files/src/Lib.antt")
        listed = re.search(r"^types = \[ (.*) \]$", text, re.M)
        kept = [item for item in re.findall(r"\(\d+, \[[^\]]*\]\)", listed[1]) if item[1:].split(",")[0] in TYPES]
        assert len(kept) == len(TYPES), (name, len(kept))
        write(f"{files}/src/Lib.antt", text.replace(listed[0], f"types = [ {', '.join(kept)} ]"))
        refinement.project(files, f"{short}Files", {place: mounts[place] for place in ("std", "native")})
        text = read(f"{ptx}/{name}/src/Lib.antt")
        write(f"{proof}/src/Lib.antt", text.replace("RattlePtxFiles", f"{short}Files"))
        refinement.project(proof, f"{short}Proof", {**mounts, f"{short}Files": files})
        mounts = {**mounts, f"{short}Files": files}
    start = text.index("unfolding", text.index("pub theorem"))
    return mounts, "".join(re.findall(r"^use Rattle\.mir\.specs\..+\n", text, re.M)), text[start:text.index("theorem =", start)].rstrip()


def mir(mounts, modules, unfolding, out):
    """`Mir`: the kernels' MIR, as AnTT decodes what rattle-ptx was given. `Kernel` has AnTT check that it is that, and the compiler that it is its own."""
    texts, names = [], set()
    for name, short in KERNELS:
        id = re.search(r"^functions = \[ \((\d+)", read(f"{out}/{short}/files/src/Lib.antt"), re.M)[1]
        folder = f"{out}/{short}/decoding"
        write(f"{folder}/src/Lib.antt", f"mod Decoding where\n{modules}use {short}Files as Given\nfrom RattlePtx.Statement use decode_function\nfrom RattleLanguage.Syntax use Function\n"
              f"from std.Option use Option\n\nits : Option Function\n{unfolding}\nits = decode_function Given.functions {id}\n")
        refinement.project(folder, "Decoding", mounts)
        done = subprocess.run(["antt", "nf", f"{folder}/src/Lib.antt", "its"], capture_output=True, text=True, env={**os.environ, "ANTT_CACHE_DIR": f"{chain}/cache"})
        assert done.returncode == 0 and done.stdout.startswith("std.Option.some "), done.stderr[:3000]
        text = done.stdout.strip().removeprefix("std.Option.some ")
        names.update(re.findall(r"RattleLanguage\.Syntax\.([^\s()\[\]{},;]+)", text))
        texts.append(f"abbrev pub {name}-id : ℕ\n{name}-id = {id}\n\nabbrev pub {name}-mir : Function\n{name}-mir = {re.sub(r'(std|RattleLanguage)[.](List|Option|Bool|Syntax)[.]', '', text)}\n")
    return ("-- Made by check.py: the kernels' MIR, as AnTT decodes what rattle-ptx was given.\n\nmod Mir where\nfrom Prim.Native.Nat use ℕ\n"
            f"from RattleLanguage.Syntax use Function, {', '.join(sorted(names))}\nfrom std.Bool use false, true\nfrom std.List use List, [], ◌∷◌\nfrom std.Option use none, some\n\n" + "\n".join(texts))


def errors_in(report):
    return [line for line in report.splitlines() if re.match(r"\S+\.antt:\d+:\d+: (?!warning|note|DependsOnUnadmitted)", line)]


def main():
    global chain
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    refined, chain, ptx, out = (os.path.abspath(path) for path in sys.argv[1:])
    shutil.rmtree(out, ignore_errors=True)
    mounts = json.loads(read(f"{refined}/double/antt-project.json"))["mounts"]
    mounts = {name: place for name, place in mounts.items() if name != "RattlePtxFiles"}
    its_mounts, modules, unfolding = of_the_files(ptx, mounts, out)
    made = mir(its_mounts, modules, unfolding, out)
    fine = True

    def tell(what, right, said):
        nonlocal fine
        fine = fine and right
        print(f"  {what}: " + ("ok" if right else f"WRONG\n{said[:4000]}"), flush=True)

    # What the compiler has to accept
    slice_ = read(f"{here}/Slice.antt")
    calls = {"Mir": made, "Slice": slice_, "Slices": read(f"{here}/proofs/Slices.antt"), "Call": read(f"{here}/proofs/Call.antt")}
    calls["CallWords"] = replaced(calls["Call"], CALL)

    def called(name, files):
        folder = f"{out}/{name}"
        for part in ("src", "specs", "proofs"):
            shutil.copytree(f"{root}/kernels/sums/{part}", f"{folder}/{part}")
        for module, text in files.items():
            write(f"{folder}/proofs/{module}.antt", text)
        head = "mod proofs ⦃this_target : ThisTarget⦄ where\n"
        text = read(f"{folder}/proofs/Lib.antt")
        assert head in text
        write(f"{folder}/proofs/Lib.antt", text.replace(head, head + "\n" + "".join(f"pub mod {module}\n" for module in files)))
        return launch.theorem(folder, "sums")

    said = called("calls", calls)
    tell("the kernels' contracts hold of each run of a program that calls one of them once", not said, said)
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        for (what, *_, about), said in zip(WRONG_CALLS, pool.map(lambda k: called(f"wrong_call_{k}", changed(calls, *WRONG_CALLS[k][1:4])), range(len(WRONG_CALLS)))):
            tell(f"refused, {what}", about in said and said.startswith("error") and not any(other in said.split("\n")[0] for other in ("is not in scope", "has no `", "not found")), said)

    # What a launch leaves
    spec = "mod Spec where\n" + read(f"{root}/kernels/sums/specs/Lib.antt")
    files = {"Spec": spec, "Mir": made, "Slice": slice_, **{module: read(f"{here}/{module}.antt") for module in ("Asking", "Finding", "Launch", "Kernel", "Example", "Rounds", "Sum", "TwoLaunches", "Promises", "Promised")}}
    files["Words"] = replaced(files["Kernel"], KERNEL)
    # `unfolding decoding` stands for all that opens a file of MIR.
    files = {module: text.replace("use decoding\n", modules).replace("unfolding decoding", unfolding) for module, text in files.items()}
    its_mounts = {**its_mounts, "LaunchThread": f"{chain}/thread", "LaunchChain": f"{chain}/right", **{f"{short}Proof": f"{out}/{short}/proof" for _, short in KERNELS}}
    # Neither of these two may bring a file of PTX, since there are two here.
    for name in ("LaunchThread", "LaunchChain"):
        shutil.copytree(f"{its_mounts[name]}/src", f"{out}/{name}/src")
        own = {other: place for other, place in its_mounts.items() if other not in (name, "LaunchChain") and not other.startswith(("Bytes", "Words"))}
        refinement.project(f"{out}/{name}", name, {**own, "RattlePtxFiles": f"{refined}/double/files"})

    def left(name, files):
        folder = f"{out}/{name}"
        for module in MODULES:
            write(f"{folder}/src/{module}.antt", files[module])
        write(f"{folder}/src/Lib.antt", "mod Sums where\n\n" + "".join(f"pub mod {module}\n" for module in MODULES))
        refinement.project(folder, "Sums", its_mounts)
        return refinement.antt(f"{folder}/src", f"{chain}/cache")

    for name, short in KERNELS:
        code, report = refinement.antt(f"{out}/{short}/proof/src", f"{chain}/cache")
        tell(f"rattle-ptx's proof of {name}, beside the program's types", refinement.accepted(code, report, f"{short}Proof"), report)
    code, report = left("right", files)
    tell("a launch over any slice leaves the sum of each chunk, for both kernels, and all launches together the sum of all bytes", refinement.accepted(code, report, "Sums"), report)
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        for (what, *_, about), (code, report) in zip(WRONG, pool.map(lambda k: left(f"wrong_{k}", changed(files, *WRONG[k][1:4])), range(len(WRONG)))):
            errors = errors_in(report)
            right = code == 1 and any(about in line for line in errors) and not any(": Scope: " in line or ": Parse: " in line for line in errors)
            tell(f"refused, {what}", right, "\n".join(line[:400] for line in errors) or report)
    # A changed version whose module is accepted by itself stays in the cache in the right one's place. link.py takes the modules from there, so they are put back.
    code, report = left("right", files)
    tell("the right version is accepted again after them", refinement.accepted(code, report, "Sums"), report)
    print("ALL PASS" if fine else "FAILED")
    sys.exit(not fine)


if __name__ == "__main__":
    main()
