#!/usr/bin/env python3
"""Writes the join of E69 with a thread of `pixel_kernel` as core text for `antt-core`, to go after what `trim.py` writes (E78).

usage: join.py >> trimmed.core.antt

`Joined` of launch/ray_tracer/thread has the theorem for the linker's program with any crates below it. This gives it the real ones:
  - Final.checks: the trimmed crates have the kernel's functions and types as rattle-ptx was given them, and `ask`. All their functions pass the test of their text, and
    their statics are only read. Each is a computation.
  - Final.same_program: the program that `Joined` speaks of is the one that `Final.alone` speaks of
  - Final.runs: what `Final.alone` has of its runs
  - Final.threads: **for every scene that fits, a thread that the driver started and that has ended has left a color that the contract allows**
  - Final.example_thread: the same for the thread of `Example.antt` in launch/ray_tracer/thread, with nothing of the driver's part assumed
"""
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
statics = lambda s: f"""(record {{things = {P}Numbers.things_static" {{1}} {T} {s}.things; noise = {P}Numbers.noise_static" {{1}} {T} {s}.noise; scene = {P}Numbers.scene_static" {{1}} {T} {s}; are_named = record {{0 = {same(chr(92) + "nat 201")}; 1 = record {{0 = {same(chr(92) + "nat 202")}; 1 = {same(chr(92) + "nat 203")}}}}}; are_constant = record {{0 = {same(false)}; 1 = record {{0 = {same(false)}; 1 = {same(false)}}}}}}})"""
allowed = lambda s: f"""(λ index color. "Prim.∥◌∥₁" {{1}} ("Rattle-optics-specs.May.◌∈◌" {{0, 1}} "Rattle-optics-types.Color" {theirs("color")} ("Rattle-optics-specs.Picture.pixel" "Rattle-plain_gpu-specs.Refines.ε" {scene_of(s, "index", theirs("color"))} ("Rattle-plain_gpu-specs.Lines.lines").throws index)))"""
pixels = lambda s: f'("Prim.Native.Nat.◌*◌" ({scene_of(s, "(" + chr(92) + "nat 0)", black)}).width ({scene_of(s, "(" + chr(92) + "nat 0)", black)}).height)'
length = lambda of, what: f'("native.List.length" {{0}} {of} {what})'
few = lambda n: f'("Prim.Native.Nat.◌<◌" {n} ("Prim.Native.Nat.◌^◌" (\\nat 2) (\\nat 31)))'
# What a scene has to meet: the parts of `AreSmall` that are about the scene, and `SceneFits`
given = f"""(s : {SCENE}) → (few_things : {few(length(f'({P}Numbers.ThingBits" {{1}} {T})', "s.things"))}) → (few_noise : {few(length(f'("std.List.Defs.List" {{0}} {NAT})', "s.noise"))}) → (sixteen : {P}Numbers.Sixteen" {{1}} {T} s.noise) → (fits : {P}Loads.SceneFits" {{1}} {T} s)"""
names = "s few_things few_noise sixteen fits"
small = "(record {index = few; red = red; green = green; blue = blue; things = few_things; noise = few_noise; sixteen = sixteen; is_pixel = in_picture})"
alone = lambda part: f'λ index wanted in_picture few red green blue trace run. ("Final.alone" s index {theirs("wanted")} {small} fits).1.{part} trace run'
checks = {"are_functions": f'{J}Joined.what_is" "RattleLanguage.Syntax.Function" {J}Decoded.mir"', "are_types": f'{J}Joined.what_is" "RattleLanguage.Syntax.TypeDefinition" {J}Decoded.types"',
          "is_ask": f'("std.Option.some" {J}Program.ask_mir")', "is_quiet": true, "is_constant": true}
example = f'({P}Example.a_scene" {{1}} {T})'
is_small = f'({P}Example.is_small" {{1}} {T})'
print(f"""
"Final.code" : "std.List.Defs.List" {{0}} {CODE}

"Final.code" = "std.List.Defs.map" {{4, 0}} {CRATE} {CODE} (λ one. "RattleStatements.Linking.Programs.code_of" {{1}} one.contents) "Final.below"

"Final.checks" : {J}Joined.Checks" "Final.code"

"Final.checks" = record {{{"; ".join(f"{name} = {same(side)}" for name, side in checks.items())}}}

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
"Final.example_loads_here" : (wanted : {COLOR}) → "std.Path.◌≡◌" {{0}} ("RattleMemory.Result.Result" "RattleMemory.Memory.Memory") ("RattleMachine.Statics.initial_memory" ("LaunchThread.Stored.asks" ({J}Joined.question" "Final.code" {statics(example)}) (\\nat 3) wanted) {PLACE("placement")}) ("RattleMemory.Result.done" {PLACE("first")})

"Final.example_loads_here" = λ wanted. {same(f'("RattleMemory.Result.done" {PLACE("first")})')}

"Final.example_thread" : (ended : {CPU}) → (runs : "LaunchThread.Stored.RunsTo" {PLACE("globals")} {FILE} {PLACE("start")} ended) → (has_ended : "LaunchThread.Stored.HasEnded" {PLACE("globals")} {FILE} ended) → {allowed(example)} (\\nat 3) {stored}

"Final.example_thread" = {PLACE("this_thread")} {{1}} "Final.code" {statics(example)} {pixels(example)} {allowed(example)} ({same(true)}) "Final.example_loads_here" ("Final.threads" {example} {is_small}.things {is_small}.noise {is_small}.sixteen ({P}Loads.example_fits" {{1}} {T}))
""")
