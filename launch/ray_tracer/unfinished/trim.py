#!/usr/bin/env python3
"""Writes the program's crates without what allocates, and checks about them, as core text for `antt-core` (E69).

usage: trim.py VERDICT_CACHE [--wrong ledger|missing] > trimmed.core.antt

`alloc` loses its eight functions that allocate and its static LEDGER, `global` goes, and the crate of one_call/proofs/Replacing.antt gives the four
methods of `Global`. Of the crates above, only the lists of what is below them change. Upstream's own checks of each crate, which stand in the
verdict's files, are made again on what is left. Then:
  - Final.statics: the linked code of these crates and the scene's program has five statics, the scene's three and the kernel's two tables
  - Final.found: each crate finds all that it imports, on a host without system calls whose loader adds nothing

With --wrong, one of these has to be refused: LEDGER stays, or the four methods are missing.
"""
import glob, re, sys
from printed import core, printed, spine, text_of
cache, wrong = sys.argv[1], sys.argv[3] if "--wrong" in sys.argv else ""
LEAVE = {"5ad5e602a016ee33": "take", "6ef218df145f4fe0": "allocate", "23086b952cfd5515": "deallocate", "479df6fd9162b164": "allocate_zeroed",
         "82d5ea448739033b": "reallocate", "5e37d2ed51b76909": "take_zeroed", "954e3bfdad485643": "give_back", "eabca9784e0dbeb2": "resize",
         "469d0c3a52f34f31": "LEDGER"}
if wrong == "ledger": del LEAVE["469d0c3a52f34f31"]
left = set()

def is_left(e):
    text = str(e)
    found = {i for i in LEAVE if f"-{i}" in text}
    left.update(found)
    return bool(found) or "Rattle-global-crate" in str(spine(e)[0])

def filtered(e, test):
    if e[0] in ("lam", "let"): return [*e[:-1], filtered(e[-1], test)]
    head, args = spine(e)
    if len(args) == 1: assert "Logic.nil" in str(head), str(head)[:200]; return e
    assert "Logic.cons" in str(head) and len(args) == 3, str(head)[:200]
    rest = filtered(args[2], test)
    return rest if test(args[1]) else [[[head, args[0]], args[1]], rest]

def extended(e, more):
    head, args = spine(e)
    if len(args) == 1: return [[[["def", '"RattleGenerated.Logic.cons"', *head[2:]], args[0]], more], e]
    return [[[head, args[0]], args[1]], extended(args[2], more)]

number = lambda n: "%016x" % int.from_bytes(bytes(int(b, 16) for b in n[2][1:]), "little")

def module(crate):
    files = [f"{cache}/Rattle-{crate}-crate-slice.oantt"] if crate == "alloc" else []
    files += sorted(glob.glob(glob.escape(f"{cache}/Rattle-{crate}-crate-link") + "*.oantt"))
    items = []
    for path in files:
        for sort, name, lv, sign, term in printed(path):
            short = name.split(".")[-1]
            if "crate-slice" in path and short != "code": continue
            if sign == "=":
                if short == "code": term = [term[0], filtered(term[1], is_left)]
                elif short in ("items", "below"): term = filtered(term, is_left)
                elif short == "ids" and crate == "alloc": term = [*term[:2], [term[2][0], filtered(term[2][1], lambda n: number(n) in LEAVE)]]
                elif short == "imports":
                    given = [["def", '"Rattle-one_call-crate-proofs.Replacing.given"', *spine(term[2])[1][0][2:]], "this_target"]
                    head, args = spine(term[2])
                    term = [*term[:2], [[head, args[0]], extended(args[1], given)]]
                elif short == "export_table" and crate == "alloc":
                    own = [["def", '"Rattle-alloc-crate-link.items"', "𝓁"], "this_target"]
                    term = ["lam", "this_target", [["con", '"RattleGenerated.Tables.Table"."RattleGenerated.Tables.leaf"'], [["def", '"RattleGlue.Items.exported_by"', "𝓁"], own]]]
            items.append((sort, name, lv, sign, term))
    return text_of(items)

out = "\n".join(module(c) for c in ("alloc", "optics", "plain_gpu", "ask"))
defined = {m for m in re.findall(r'^(?:sealed |symbol )?"([^"]*)"', out, re.M)}
# Only names that are defined here change, so what this leaves out stays upstream's.
short = lambda n: "Trimmed." + re.sub(r"^Rattle-(\w+)-crate-(?:link|slice)(?:\.piece'\d+)?\.", r"\1.", n)
out = re.sub(r'"([^"]*)"', lambda m: f'"{short(m[1])}"' if m[1] in defined else m[0], out)
assert left == {*LEAVE}, {*LEAVE} - left

T = '"RattleSpecs.ThisTarget.targeting" "RattleLanguage.Target.x86_64"'
CRATE = '"RattleStatements.Linking.Staged.StagedCrate" {1}'
fields = lambda prefix: "record {" + "; ".join(f'{f} = "{prefix}{g}" {{1}} ({T})' for f, g in (("contents", "contents"), ("imports", "imports"), ("exports", "export_table"), ("theorem", "theorem"), ("ids", "ids"), ("has_ids", "has_ids"))) + "}"
P = '"Rattle-one_call-crate-proofs.'
crates = [("caller", f'{P}Statics.the_caller" {{1}} ({T})')] + [(c, fields(f"Trimmed.{c}.")) for c in ("ask", "plain_gpu", "optics", "alloc")] \
    + [("refusing", f'{P}Replacing.staged" {{1}} ({T})'), ("core", fields("Rattle-core-crate-link."))]
out += "".join(f'\n"Final.{n}" : {CRATE}\n\n"Final.{n}" = {d}\n' for n, d in crates)
if wrong == "missing": crates = [c for c in crates if c[0] != "refusing"]
listed = f'"RattleGenerated.Logic.nil" {{4}} ({CRATE})'
for n, _ in reversed(crates): listed = f'"RattleGenerated.Logic.cons" {{4}} ({CRATE}) "Final.{n}" ({listed})'
gpu, known = f'({P}Statics.gpu" {{1}} ({T}))', f'({P}Statics.known_gpu" {{1}} ({T}))'
LIST = '"std.List.Defs.List" {4}'
OPTION = '("std.Option.Option" {4} ("RattleDescriptions.Use.Use" {1}))'
NONE = '"RattleDenotation.Program.no_foreign_code"'
checks, found, rest = [], "record {}", f'("RattleGenerated.Logic.nil" {{4}} ({CRATE}))'
for n, _ in reversed(crates):
    side = f'"std.List.Defs.map" {{4, 4}} ("RattleDescriptions.Use.Use" {{1}}) {OPTION} (λ u. "std.Option.some" u) "Final.{n}".imports'
    checks.append(f'"Final.finds_{n}" : "RattleStatements.Linking.Staged.AreExportedBy" {{1}} {gpu} {NONE} {known} {rest} "Final.{n}".imports\n\n'
                  f'"Final.finds_{n}" = "std.Path.refl" {{4}} ({LIST} {OPTION}) ({side})\n\n')
    found = f'record {{0 = "Final.finds_{n}"; 1 = {found}}}'
    rest = f'("RattleGenerated.Logic.cons" {{4}} ({CRATE}) "Final.{n}" {rest})'
N = '("std.List.Defs.List" {0} "Prim.Native.Nat.ℕ")'
STATICS = [201, 202, 203, 16365006328240479391, 15866877614435849560]
numbers = '"std.List.Defs.[]"'
for n in reversed(STATICS): numbers = f'"std.List.Defs.◌∷◌" (\\nat {n}) ({numbers})'
out += f'''
"Final.crates" : "std.List.Defs.List" {{4}} ({CRATE})

"Final.crates" = {listed}

"Final.statics" : Path {N} ({P}Statics.statics_in" {{1}} ({T}) "Final.crates") ({numbers})

"Final.statics" = "std.Path.refl" {{0}} {N} ({numbers})

{"".join(checks)}"Final.found" : "RattleStatements.Linking.Staged.AllImportsFound" {{1}} {gpu} "RattleDenotation.Program.no_foreign_code" {known} "Final.crates"

"Final.found" = {found}
'''

# ---- The closing theorem, for any scene, index and color. Each check has a side of Closing.antt, which antt-core compares with the other.
C, L, V = f'{P}Closing.', f'{P}Launch.', f'{P}Numbers.'
below = f'"RattleGenerated.Logic.nil" {{4}} ({CRATE})'
for n, _ in reversed(crates[1:]): below = f'"RattleGenerated.Logic.cons" {{4}} ({CRATE}) "Final.{n}" ({below})'
given = f'({T}) {gpu} {known} "Final.below"'
scene = f'(s : {V}SceneBits" {{1}} ({T})) → (at : "Prim.Native.Nat.ℕ") → (color : {V}ColorBits" {{1}} ({T}))'
small = f'(small : {L}AreSmall" {{1}} ({T}) s at color)'
links = {"code_is": ("CodeIs", "code_side"), "main_is": ("MainIs", "main_side"), "imports": ("ImportsAre", "imports_side"),
         "apart": ("AllApart", None), "rules": ("RulesAre", "rules_side")}
out += f'''
"Final.below" : "std.List.Defs.List" {{4}} ({CRATE})

"Final.below" = {below}

"Final.below_found" : "RattleStatements.Linking.Staged.AllImportsFound" {{1}} {gpu} {NONE} {known} "Final.below"

"Final.below_found" = "Final.found".1
'''
for name in ("imports", "main_is", "apart", "rules", "code_is"):
    claim, side = links[name]
    term = f'{C}{side}" {{0}} {given} s at color small' if side else '"std.Bool.true"'
    out += f'''
"Final.{name}" : {scene} → {small} → {C}{claim}" {{0}} {given} s at color small

"Final.{name}" = λ s at color small. ⟨i⟩ {term}
'''
fields_of = "; ".join(f'{name} = "Final.{name}" s at color small' for name in links)
out += f'''
"Final.right" : {scene} → {C}IsRight" {{0}} {given} s at color

"Final.right" = {C}closing" {{0}} {given} "Final.below_found" (λ s at color small. record {{{fields_of}}})
'''

# ---- Loading, for the scene of Example.antt: the three computations that `loads_if` leaves.
X = f'{P}Example.'
example = f'({X}a_scene" {{0}} ({T})) (\\nat 3) ({X}gray" {{0}} ({T}))'
out += f'''
"Final.example_loads" : {C}Loads" {{0}} {given} {example}

"Final.example_loads" = {X}loads_if" {{0}} {given} {example} (⟨i⟩ "std.Bool.true") (⟨i⟩ "std.Bool.true") (λ more placement. ⟨i⟩ "std.Bool.true")
'''
# ---- Loading, for any scene that fits: what Loads.antt leaves to compute. Then all of it, and for the scene of Example.antt with nothing assumed.
D = f'{P}Loads.'
true = '⟨i⟩ "std.Bool.true"'
out += f'''
"Final.linked" : {scene} → {D}Linked" {{1}} ({T}) "Final.below" s at color

"Final.linked" = λ s at color. record {{fields = ⟨i⟩ {D}right_fields" {{0}} ({T}); thing = {true}; scene = {true}; ids = {true}; few = {true}; small = {true}; values = λ more placement. {true}}}

"Final.alone" : {D}IsRightAlone" {{1}} ({T}) "Final.below"

"Final.alone" = {D}alone" {{0}} ({T}) "Final.below" "Final.right" "Final.linked"

"Final.example" : {{0 : {C}Starts" {{0}} {given} {example} (record {{}}); 1 : {C}Shows" {{0}} {given} {example} (record {{}})}}

"Final.example" = "Final.alone" {example} ({X}is_small" {{0}} ({T})) ({D}example_fits" {{0}} ({T}))
'''
sys.stdout.write(out)
