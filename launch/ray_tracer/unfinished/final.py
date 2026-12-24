#!/usr/bin/env python3
"""UNFINISHED. AnTT hasn't accepted what this writes. launch/README.md, "What is left", says how far it got.

Prints the last step as core text for `antt-core`: the closing theorem of one_call/proofs/Closing.antt, applied to the crates of the verdict of
`one_call`, with their theorems. The crate was called `prog` when this was tried.

usage: final.py > final.core.antt
"""
P0="Program.piece'100000."; P1="Program.piece'100001."
order=[P1+"ask",P1+"plain_gpu",P0+"optics",P0+"alloc"]+[P0+f"one_call-lower{k}" for k in (5,4,3,2,1,0)]+[P0+c for c in ("lemmas","std","heap","global","access","os","core")]
C="Rattle-one_call-crate-proofs.Closing."; N="Rattle-one_call-crate-proofs.Numbers."; L="Rattle-one_call-crate-proofs.Launch."
SC='"RattleStatements.Linking.Staged.StagedCrate" {1}'
table='Υ "RattleLinux.Proofs.@{call_table}"'
below=f'"RattleGenerated.Logic.nil" {{4}} ({SC})'
for c in reversed(order): below=f'"RattleGenerated.Logic.cons" {{4}} ({SC}) ("{c}-crate" {{1}}) ({below})'
found='record {}'
for c in reversed(order): found=f'record {{ 0 = "{c}-imports" {{1}}; 1 = {found} }}'
args='"Final.target" "Final.host" "Final.known" "Final.below"'
tele=f'(s : "{N}SceneBits" {{1}} "Final.target") → (at : "Prim.Native.Nat.ℕ") → (color : "{N}ColorBits" {{1}} "Final.target")'
links=f'{tele} → (small : "{L}AreSmall" {{1}} "Final.target" s at color) → "{C}Links" {{0}} {args} s at color small'
side=lambda n: f'λ i. "{C}{n}" {{0}} {args} s at color small'
print(f'''"Final.target" : "RattleSpecs.ThisTarget.ThisTarget"
"Final.target" = "RattleSpecs.ThisTarget.targeting" "RattleLanguage.Target.x86_64"

"Final.host" : "RattleDescriptions.Use.Host" {{1}}
"Final.host" = "RattleLinuxHost.Host.linux_host" {{1}} (record {{ max_type_depth = \\nat 128 }})

"Final.known" : "RattleStatements.Linking.Programs.KnownHost" {{1}} "Final.host"
"Final.known" = "RattleLinuxHost.Proofs.known_linux" {{1}} (record {{ max_type_depth = \\nat 128 }})

"Final.below" : "std.List.Defs.List" {{4}} ({SC})
"Final.below" = {below}

"Final.found" : "RattleStatements.Linking.Staged.AllImportsFound" {{1}} "Final.host" "RattleDenotation.Program.no_foreign_code" "Final.known" "Final.below"
"Final.found" = {found}

symbol "Final.@{{links}}" ≤ {table}

"Final.links.@unfolding" : [{table}] → {links}
"Final.links.@unfolding" = λ [{table}]. λ s at color small. record {{ code_is = {side("code_side")}; main_is = {side("main_side")}; imports = {side("imports_side")}; apart = λ i. "std.Bool.true"; rules = {side("rules_side")} }}

sealed "Final.links" : Sub ({links}) [Υ "Final.@{{links}}" ↦ "Final.links.@unfolding" *]

"Final.right" : {tele} → "{C}IsRight" {{0}} {args} s at color
"Final.right" = "{C}closing" {{0}} {args} "Final.found" "Final.links"''')
