#!/usr/bin/env python3
"""Writes the join of E69 with a thread of `pixel_kernel` as core text for `antt-core`, to go after what `trim.py` writes (E78).

usage: join.py [--wrong pixel|ask|order|picture] >> trimmed.core.antt

`Joined` of launch/ray_tracer/thread has the theorem for the linker's program with any crates below it. This gives it the real ones:
  - Final.checks: the trimmed crates have the kernel's functions and types as rattle-ptx was given them, and `ask`. All their functions pass the test of their text, and
    their statics are only read. Each is a computation.
  - Final.same_program: the program that `Joined` speaks of is the one that `Final.alone` speaks of
  - Final.runs: what `Final.alone` has of its runs
  - Final.threads: **for every scene that fits, a thread that the driver started and that has ended has left a color that the contract allows**
  - Final.picture: what is claimed of a whole launch, for a scene (`Pictures`)
  - Final.pictures: **that claim, for every scene that fits.** A launch leaves the picture, and no thread traps or touches what another writes
  - Final.example_picture: the same for the launch below, with nothing of the driver's part assumed
  - Final.example_launch: a launch of 128 threads for the four pixels of the example's scene, on the linked program, meets what that claim assumes
  - Final.example_thread: the same for the thread of `Example.antt` in launch/ray_tracer/thread, with nothing of the driver's part assumed

With --wrong, one of these has to be refused: the claim is about another pixel (Final.runs), the crate of `ask` isn't there (Final.is_ask), two of the scene's statics are
exchanged (Final.scene_statics), or the claim about a launch allows it more results than the picture has pixels (Final.pictures).
"""
import sys
wrong = sys.argv[2] if "--wrong" in sys.argv else ""
T = '("RattleSpecs.ThisTarget.targeting" "RattleLanguage.Target.x86_64")'
P, J = '"Rattle-one_call-crate-proofs.', '"PixelThread.'
CRATE, CODE = '("RattleStatements.Linking.Staged.StagedCrate" {1})', '"RattleGuarantees.Crates.CrateCode"'
SCENE, NAT = f'({P}Numbers.SceneBits" {{1}} {T})', '"Prim.Native.Nat.ℕ"'
COLOR = f'{J}Bits.ColorBits"'
gpu, known = f'({P}Statics.gpu" {{1}} {T})', f'({P}Statics.known_gpu" {{1}} {T})'
same = lambda side: f"⟨i⟩ {side}"
true, false = '"std.Bool.true"', '"std.Bool.false"'
# A color of `Bits` as one of `Numbers`, which has the same parts
theirs = lambda color: f"(record {{red = {color}.red; green = {color}.green; blue = {color}.blue}})"
black = "(record {red = \\nat 0; green = \\nat 0; blue = \\nat 0})"
scene_of = lambda s, at, color: f'({P}Launch.its_scene" {{1}} {T} {s} {at} {color})'
STATICS = lambda s: f"""(record {{things = {P}Numbers.things_static" {{1}} {T} {s}.things; noise = {P}Numbers.noise_static" {{1}} {T} {s}.noise; scene = {P}Numbers.scene_static" {{1}} {T} {s}; are_named = record {{0 = {same(chr(92) + "nat 201")}; 1 = {same(chr(92) + "nat 202")}; 2 = {same(chr(92) + "nat 203")}}}; are_constant = record {{0 = {same(false)}; 1 = {same(false)}; 2 = {same(false)}}}}})"""
ALLOWED = lambda s: f"""(λ index color. "Prim.∥◌∥₁" {{1}} ("Rattle-optics-specs.May.◌∈◌" {{0, 1}} "Rattle-optics-types.Color" {theirs("color")} ("Rattle-optics-specs.Picture.pixel" "Rattle-plain_gpu-specs.Refines.ε" {scene_of(s, "index", theirs("color"))} ("Rattle-plain_gpu-specs.Lines.lines").throws {"(" + chr(92) + "nat 0)" if wrong == "pixel" else "index"})))"""
PIXELS = lambda s: f'("Prim.Native.Nat.◌*◌" ({scene_of(s, "(" + chr(92) + "nat 0)", black)}).width ({scene_of(s, "(" + chr(92) + "nat 0)", black)}).height)'
# These three have names in the text: the scene's statics, what the contract allows for an index, and how many pixels the picture has.
statics, allowed, pixels = (lambda s, name=name: f'("Final.{name}" {s})' for name in ("scene_statics", "Allowed", "pixels"))
length = lambda of, what: f'("native.List.length" {{0}} {of} {what})'
few = lambda n: f'("Prim.Native.Nat.◌<◌" {n} ("Prim.Native.Nat.◌^◌" (\\nat 2) (\\nat 31)))'
# What a scene has to meet: the parts of `AreSmall` that are about the scene, and `SceneFits`
given = f"""(s : {SCENE}) → (few_things : {few(length(f'({P}Numbers.ThingBits" {{1}} {T})', "s.things"))}) → (few_noise : {few(length(f'("std.List.Defs.List" {{0}} {NAT})', "s.noise"))}) → (sixteen : {P}Numbers.Sixteen" {{1}} {T} s.noise) → (fits : {P}Loads.SceneFits" {{1}} {T} s)"""
names = "s few_things few_noise sixteen fits"
small = "(record {index = few; red = red; green = green; blue = blue; things = few_things; noise = few_noise; sixteen = sixteen; is_pixel = in_picture})"
alone = lambda part: f'λ index wanted in_picture few red green blue trace run. ("Final.alone" s index {theirs("wanted")} {small} fits).1.{part} trace run'
# Each check's claim, and the side of it that stands here
ALL = '("RattleGuarantees.Crates.all_code" "Final.code")'
FUNCTION, TYPE, OPTION = '"RattleLanguage.Syntax.Function"', '"RattleLanguage.Syntax.TypeDefinition"', '"std.Option.Option" {0}'
BOOL = '"std.Bool.Bool"'
claims = {"are_functions": (f'("std.List.Defs.List" {{0}} ({OPTION} {FUNCTION}))', f'({J}Joined.found_in" {FUNCTION} {ALL}.functions {J}Decoded.mir")'),
          "are_types": (f'("std.List.Defs.List" {{0}} ({OPTION} {TYPE}))', f'({J}Joined.found_in" {TYPE} {ALL}.types {J}Decoded.types")'),
          "is_ask": (f'({OPTION} {FUNCTION})', f'("RattleGuarantees.Crates.with_id" {FUNCTION} {ALL}.functions {J}Program.ask_id")'),
          "is_quiet": (BOOL, f'({J}Joined.all_quiet" {ALL}.functions)'), "is_constant": (BOOL, f'({J}Joined.all_constant" {ALL}.statics)')}
checks = {"are_functions": f'{J}Joined.what_is" "RattleLanguage.Syntax.Function" {J}Decoded.mir"', "are_types": f'{J}Joined.what_is" "RattleLanguage.Syntax.TypeDefinition" {J}Decoded.types"',
          "is_ask": f'("std.Option.some" {J}Program.ask_mir")', "is_quiet": true, "is_constant": true}
example = f'({P}Example.a_scene" {{1}} {T})'
is_small = f'({P}Example.is_small" {{1}} {T})'
each_check = "".join(f'"Final.{name}" : "std.Path.◌≡◌" {{0}} {claims[name][0]} {claims[name][1]} ({side})\n\n"Final.{name}" = {same("(" + side + ")")}\n\n' for name, side in checks.items())
if wrong == "order":
    kept = STATICS
    STATICS = lambda s: kept(s).replace("Numbers.things_static", "Numbers.OTHER").replace("Numbers.noise_static", "Numbers.things_static").replace("Numbers.OTHER", "Numbers.noise_static").replace(f"{s}.things;", f"{s}.OTHER;").replace(f"{s}.noise;", f"{s}.things;").replace(f"{s}.OTHER;", f"{s}.noise;")
without_ask = '"std.List.Defs.[]"'
for name in ("core", "refusing", "alloc", "optics", "plain_gpu"):
    without_ask = f'("std.List.Defs.◌∷◌" "Final.{name}" {without_ask})'
print(f"""
"Final.scene_statics" : {SCENE} → {J}Linked.SceneStatics"

"Final.scene_statics" = λ s. {STATICS("s")}

"Final.Allowed" : {SCENE} → {NAT} → {COLOR} → Type 1

"Final.Allowed" = λ s. {ALLOWED("s")}

"Final.pixels" : {SCENE} → {NAT}

"Final.pixels" = λ s. {PIXELS("s")}

"Final.code" : "std.List.Defs.List" {{0}} {CODE}

"Final.code" = "std.List.Defs.map" {{4, 0}} {CRATE} {CODE} (λ one. "RattleStatements.Linking.Programs.code_of" {{1}} one.contents) {without_ask if wrong == "ask" else '"Final.below"'}

{each_check}"Final.checks" : {J}Joined.Checks" "Final.code"

"Final.checks" = record {{{"; ".join(f'{name} = "Final.{name}"' for name in checks)}}}

"Final.same_program" : (s : {SCENE}) → (index : {NAT}) → (wanted : {COLOR}) → "std.Path.◌≡◌" {{0}} "RattleDenotation.Program.Program" ({J}Joined.program_of" "Final.code" {statics("s")} index wanted) ({P}Closing.the_program" {{0}} {T} {gpu} {known} "Final.below" s index {theirs("wanted")})

"Final.same_program" = λ s index wanted. {same(f'({J}Joined.program_of" "Final.code" {statics("s")} index wanted)')}

"Final.runs" : {given} → {J}Joined.RunsAreRight" {{1}} "Final.code" {statics("s")} {pixels("s")} {allowed("s")}

"Final.runs" = λ {names}. record {{gives = {alone(0)}; never_faults = {alone(1)}}}

"Final.threads" : {given} → {J}Joined.ThreadsAreRight" {{1}} "Final.code" {statics("s")} {pixels("s")} {allowed("s")}

"Final.threads" = λ {names}. {J}Joined.threads_are_right" {{1}} "Final.code" {statics("s")} {pixels("s")} {allowed("s")} "Final.checks" ("Final.runs" {names})
""")
PLACE = lambda name: f'{J}Example.{name}"'
CPU = '("RattleFunction.Processor.Cpu" "RattlePtx.Machine.Registers")'
FILE = f'("RattlePtx.Thread.with_entry" ({J}Linked.pixel").parts ({J}Linked.pixel").entry)'
stored = f'({J}Stores.color_at" ended.bytes (\\nat {3145728 + 9}))'
print(f"""
"Final.example_loads_here" : (wanted : {COLOR}) → "std.Path.◌≡◌" {{0}} ("RattleMemory.Result.Result" "RattleMemory.Memory.Memory") ("RattleMachine.Statics.initial_memory" ("LaunchThread.Stored.asks" ({J}Joined.question" "Final.code" {statics(example)}) (\\nat 3) wanted) {PLACE("placement")}) ("RattleMemory.Result.done" {PLACE("memory")})

"Final.example_loads_here" = λ wanted. {same(f'("RattleMemory.Result.done" {PLACE("memory")})')}

"Final.example_thread" : (ended : {CPU}) → (runs : "LaunchThread.Stored.RunsTo" {PLACE("globals")} {FILE} {PLACE("start")} ended) → (has_ended : "LaunchThread.Stored.HasEnded" {PLACE("globals")} {FILE} ended) → {allowed(example)} (\\nat 3) {stored}

"Final.example_thread" = {PLACE("this_thread")} {{1}} "Final.code" {statics(example)} {pixels(example)} {allowed(example)} ({same(true)}) "Final.example_loads_here" ("Final.threads" {example} {is_small}.things {is_small}.noise {is_small}.sixteen ({P}Loads.example_fits" {{1}} {T}))
""")
THIS = f'{PLACE("placement")} {PLACE("memory")} {J}PictureExample.grid" {PLACE("launch")} {J}PictureExample.before"'
LOADED = f'("RattleMemory.Result.done" {PLACE("memory")})'
print(f"""
"Final.picture" : {SCENE} → Type 1

"Final.picture" = λ s. {J}Pictures.PictureIsRight" {{1}} "Final.code" ("Final.scene_statics" s) {'("Prim.Native.Nat.◌+◌" ("Final.pixels" s) (' + chr(92) + 'nat 1))' if wrong == "picture" else '("Final.pixels" s)'} ("Final.Allowed" s)

"Final.pictures" : {given} → "Final.picture" s

"Final.pictures" = λ {names}. {J}Painted.picture_is_right" {{1}} "Final.code" ("Final.scene_statics" s) ("Final.pixels" s) ("Final.Allowed" s) "Final.checks" ("Final.runs" {names})

"Final.picture_loads" : (index : {NAT}) → (wanted : {COLOR}) → "std.Path.◌≡◌" {{0}} ("RattleMemory.Result.Result" "RattleMemory.Memory.Memory") ("RattleMachine.Statics.initial_memory" ("LaunchThread.Stored.asks" ({J}Joined.question" "Final.code" {statics(example)}) index wanted) {PLACE("placement")}) {LOADED}

"Final.picture_loads" = λ index wanted. {same(LOADED)}

"Final.example_launch" : "LaunchThread.Launching.IsALaunch" {J}Linked.pixel" ({J}Joined.question" "Final.code" {statics(example)}) {PLACE("placement")} {PLACE("memory")} {J}PictureExample.grid" {PLACE("launch")} {J}PictureExample.before"

"Final.example_launch" = {J}PictureExample.is_a_launch" "Final.code" {statics(example)} "Final.picture_loads"

"Final.example_picture" : {{0 : {J}Pictures.GivesThePicture" {{1}} "Final.code" {statics(example)} {pixels(example)} {allowed(example)} {THIS}; 1 : {J}Pictures.GoesWell" {{1}} "Final.code" {statics(example)} {pixels(example)} {allowed(example)} {THIS}}}

"Final.example_picture" = {J}PictureExample.this_picture" {{1}} "Final.code" {statics(example)} "Final.picture_loads" {pixels(example)} {allowed(example)} ({same(true)}) ("Final.pictures" {example} {is_small}.things {is_small}.noise {is_small}.sixteen ({P}Loads.example_fits" {{1}} {T}))
""")
