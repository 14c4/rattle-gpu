#!/usr/bin/env python3
"""Writes the join of E69 with a thread of `pixel_kernel` as core text for `antt-core`, to go after what `trim.py` writes (E78).

usage: join.py [--wrong pixel|ask|order|picture|eye] >> trimmed.core.antt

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
  - Final.LaunchPixels: **what the axiom in gpu/src/lib.rt says of `launch_pixels`,** if it gives 0 only when `Promises` allows it. The claim
  - Final.launch_pixels: **that claim, proved**
  - Final.example_given: what `launch_pixels` gets for the example's scene stands for that scene, and the launch below is about its bits
  - Final.example_thread: the same for the thread of `Example.antt` in launch/ray_tracer/thread, with nothing of the driver's part assumed

With --wrong, one of these has to be refused: the claim is about another pixel (Final.runs), the crate of `ask` isn't there (Final.is_ask), two of the scene's statics are
exchanged (Final.scene_statics), the claim about a launch allows it more results than the picture has pixels
(Final.pictures), or the promise is about a scene whose eye and corner are exchanged (Final.launch_pixels).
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
G, GIVEN = '"Rattle-gpu-specs.', f'{P}Given.'
THINGS, NOISE, VIEW, OUT = '("std.List.Defs.List" {0} "Rattle-gpu-types.RawThing")', f'("std.List.Defs.List" {{0}} ("std.List.Defs.List" {{0}} {NAT}))', '"Rattle-gpu-types.RawView"', '("std.List.Defs.List" {0} "Rattle-gpu-types.RawColor")'
SCENE_OF = f'({G}Given.scene_of" things noise view)'
BITS = lambda scene: f'("Final.scene_statics" ({GIVEN}scene_bits" {{1}} {T} {scene}))'
colors = f'("std.List.Defs.map" {{0, 0}} "Rattle-gpu-types.RawColor" {COLOR} (λ c. record {{red = c.red; green = c.green; blue = c.blue}}) out)'
def listed(kind, items):
    text = f'("std.List.Defs.[]")'
    for one in reversed(items): text = f'("std.List.Defs.◌∷◌" {one} {text})'
    return text
whole = lambda n: f'("RattleIntegers.Integer.pos" (\\nat {n}))' if n >= 0 else f'("RattleIntegers.Integer.negsuc" (\\nat {-n - 1}))'
raw_point = lambda x, y, z: f"(record {{x = {whole(x)}; y = {whole(y)}; z = {whole(z)}}})"
raw_gray = "(record {red = \\nat 128; green = \\nat 128; blue = \\nat 128})"
raw_thing = lambda low, high, radius, is_ball, gloss: f"(record {{low = {raw_point(*low)}; high = {raw_point(*high)}; radius = {whole(radius)}; is_ball = {true if is_ball else false}; gloss = \\nat {gloss}; color = {raw_gray}; glow = {raw_gray}}})"
# The arguments of launch/ray_tracer/given.py, which has launcher/pixel_launch.c put them in memory
raw_things = listed(0, [raw_thing((0, 0, 0), (0, 0, 0), 8192, True, 0), raw_thing((100, 0, -1), (200, 10, 3), 0, False, 255)])
raw_noise = listed(0, [listed(0, [f"(\\nat {n})" for n in [*range(1, 16), 65535]])])
raw_view = f"(record {{eye = {raw_point(0, 0, 24576)}; corner = {raw_point(-8192, 8192, -16384)}; right = {raw_point(16384, 0, 0)}; down = {raw_point(0, -16384, 0)}; sun_center = {raw_point(0, 16384, 16384)}; sun_radius = {whole(512)}; width = \\nat 2; height = \\nat 2; sun_color = {raw_gray}; sky = {raw_gray}}})"
print(f"""
"Final.LaunchPixels" : Type 0

"Final.LaunchPixels" = (things : {THINGS}) → (noise : {NOISE}) → (view : {VIEW}) → (out : {OUT}) → (fits : {GIVEN}NumbersFit" {{1}} {T} {SCENE_OF}) → (gave_zero : {J}Promises.MayGiveZero" "Final.code" {BITS(SCENE_OF)} {length('"Rattle-gpu-types.RawThing"', "things")} {length(f'("std.List.Defs.List" {{0}} {NAT})', "noise")} ("Prim.Native.Nat.◌*◌" view.width view.height) {colors}) → {G}Launch.Launched" {T} {SCENE_OF} out

"Final.raw_things" : {THINGS}

"Final.raw_things" = {raw_things}

"Final.raw_noise" : {NOISE}

"Final.raw_noise" = {raw_noise}

"Final.raw_view" : {VIEW}

"Final.raw_view" = {raw_view}

"Final.example_given" : "std.Path.◌≡◌" {{0}} "Rattle-optics-types.Scene" ({G}Given.scene_of" "Final.raw_things" "Final.raw_noise" "Final.raw_view") ({GIVEN}example" {{1}} {T})

"Final.example_given" = {same(f'({GIVEN}example" {{1}} {T})')}

"Final.example_given_launch" : "LaunchThread.Launching.IsALaunch" {J}Linked.pixel" ({J}Joined.question" "Final.code" {BITS(f'({G}Given.scene_of" "Final.raw_things" "Final.raw_noise" "Final.raw_view")')}) {THIS}

"Final.example_given_launch" = "Final.example_launch"
""")
# The proof. `Final.pictures` speaks of the scene that Rattle reads from the bits, which is the given one.
RAW, OPTICS = '"Rattle-gpu-types.RawColor"', '"Rattle-optics-types.Scene"'
bits_of_scene = f'({GIVEN}scene_bits" {{1}} {T} scene)'
to_bits = f'(λ c. record {{red = c.red; green = c.green; blue = c.blue}})'
may = lambda of: f"""(λ index color. "Prim.∥◌∥₁" {{1}} ("Rattle-optics-specs.May.◌∈◌" {{0, 1}} "Rattle-optics-types.Color" {theirs("color")} ("Rattle-optics-specs.Picture.pixel" "Rattle-plain_gpu-specs.Refines.ε" {of} ("Rattle-plain_gpu-specs.Lines.lines").throws index)))"""
few_of = lambda n: few(n)
raw_count = length('"Rattle-gpu-types.RawThing"', "things")
noise_count = length(f'("std.List.Defs.List" {{0}} {NAT})', "noise")
swapped = "(record {eye = view.corner; corner = view.eye; right = view.right; down = view.down; sun_center = view.sun_center; sun_radius = view.sun_radius; width = view.width; height = view.height; sun_color = view.sun_color; sky = view.sky})"
print(f"""
"Final.draws" : (scene : {OPTICS}) → (of : {OPTICS}) → Type 1

"Final.draws" = λ scene of. {J}Pictures.PictureIsRight" {{1}} "Final.code" {BITS("scene")} ("Prim.Native.Nat.◌*◌" of.width of.height) {may("of")}

"Final.draws_it" : (scene : {OPTICS}) → (fits : {GIVEN}NumbersFit" {{1}} {T} scene) → (few_things : {few(length(f'({P}Numbers.ThingBits" {{1}} {T})', f"{bits_of_scene}.things"))}) → (few_noise : {few(length(f'("std.List.Defs.List" {{0}} {NAT})', "scene.noise"))}) → "Final.draws" scene scene

"Final.draws_it" = λ scene fits few_things few_noise. "std.Path.subst" {{0, 1}} {OPTICS} ("Final.draws" scene) {scene_of(bits_of_scene, "(" + chr(92) + "nat 0)", black)} scene ({GIVEN}reads_the_scene" {{1}} {T} scene fits (\\nat 0) {black}) ("Final.pictures" {bits_of_scene} few_things few_noise fits.noise.0 ({GIVEN}bits_fit" {{1}} {T} scene fits))

"Final.launch_pixels" : "Final.LaunchPixels"

"Final.launch_pixels" = λ things noise view out fits gave_zero. let kept : {{0 : "std.Path.◌≡◌" {{0}} {NAT} ({length(RAW, "out")}) ("Prim.Native.Nat.◌*◌" view.width view.height); 1 : (at : {NAT}) → (c : {RAW}) → "std.Path.◌≡◌" {{0}} ("std.Option.Option" {{0}} {RAW}) ("native.List.get_elem?" {{0}} {RAW} out at) ("std.Option.some" c) → {may(SCENE_OF)[len("(λ index color. "):-1].replace("color.", "c.").replace(" index)", " at)")}}} = {J}Promised.kept" {{1}} "Final.code" {BITS(SCENE_OF)} {raw_count} {noise_count} ("Prim.Native.Nat.◌*◌" view.width view.height) {may(SCENE_OF)} {RAW} {to_bits} out (λ few_things few_noise. "Final.draws_it" {SCENE_OF} fits ({GIVEN}as_many" {{1}} {T} "Rattle-gpu-types.RawThing" {G}Given.thing_of" things few_things) few_noise) gave_zero in "Rattle-gpu-crate-proofs.is_launched" {T} {SCENE_OF.replace("view)", swapped + ")") if wrong == "eye" else SCENE_OF} out kept.0 kept.1
""")
