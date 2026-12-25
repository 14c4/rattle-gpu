# M11a: tie the proof to the complete PTX file (design)

The design of M11a, as the project's owner approved it. It is implemented, and what came of it is in [EVIDENCE.md](EVIDENCE.md), E150 to E152, which count where the two differ. "Today" below is before that.

One thing was added: two more wrong files, a comment that ends with a `\` and one with a `/*` in it. Without them no test failed when the theorem allowed any character in a comment.

The proposal was tried in a copy of the repository, outside of it. "Measured" below means there, on this machine: 4 cores, 16 GB of memory.

## 1. The gap today

`RunsKernel` is what is proved of a kernel's file. It says twice that the file has the proved texts with other text around them: `Refines` (`Statement.antt`) for the tables and functions, and `RunsThreads` (`Thread.antt`)
for those and the entry. Both take any list of other texts:

```antt
pub others : List String
pub has_code : ptx_file ≡ written others (texts_of tables parts ++ [ Text.entry entry ])
```

So a proved function between `/*` and `*/` still counts as being in the file.

### What passes today

Each file below was made from a kernel's own `.ptx` file, and given to AnTT with the proof that rattle-ptx wrote for the right file. This was done for `double` and for `entered`, which has a table, and the first two for the pixel kernel too.

| File | AnTT today | ptxas | With the proposal |
|---|---|---|---|
| **a proved function in a `/* */` comment**, one that gives another result in its place | **accepts** | accepts | refuses |
| **the `.entry` in such a comment**, one with a wrong index after it | **accepts**, see below | accepts | refuses |
| the `.entry` in a comment, and no other | accepts, see below | accepts | refuses |
| the whole file in a comment, and then only a header | accepts, see below | accepts | refuses |
| **a function that no proof covers** | **accepts** | accepts | refuses |
| a second `.entry` | accepts, see below | accepts | refuses |
| a table that no proof covers | accepts | accepts | refuses |
| a directive after the end | accepts, see below | accepts | refuses |
| the function's first line in a `//` comment, by a missing line end | accepts | refuses | refuses |
| another header (`.target sm_75, debug`) | accepts | refuses | refuses |
| a prototype of no function | accepts | refuses | refuses |

With the proposal, AnTT refuses each of them in `entry_theorem` and nowhere else.

**"See below": `tests/refinement/run.py` refuses these five today, by accident.** The proof says where to cut the file, and the script makes that cut. It takes everything from the first `.visible .entry` to the end of the file for the entry, so any text after the entry makes
the proof fail. The theorem itself has nothing against them: cut at the end of the entry's own text, all five are accepted. So this is no protection, and stage 2 has to mend the cut. Else the new wrong files would be refused for the wrong reason.

### What refuses such a file today

| Guard | Which files | What it is |
|---|---|---|
| `launcher/pixel_launch.c` compares the file's SHA-256 with `PIXEL_PTX_SHA256` | only the `f64` pixel kernel | a tested check in a trusted launcher. Tried on both changed files: it gives `REFUSED`, on a fake driver |
| `scripts/check.sh` compares what rattle-ptx writes with `golden/`, and `prove_ptx.py` with `gpu/optimized_f32.ptx` | all | a test. It says that rattle-ptx wrote the file, and nothing of what is in it |
| AnTT | none | |

Nothing compares the launcher's hash with the file that is in the proof. `gpu/test.py` compares it with `golden/pixel.ptx`, and `scripts/check.sh` doesn't run that.

## 2. What is in the files

All 47 files, the pixel kernel's, the 45 small ones and the optimized `f32` one, have exactly these pieces, in this order:

| Piece | Today | In the new theorem |
|---|---|---|
| `.version 8.5`, `.target sm_75`, `.address_size 64` | any text | **named by the claim:** `Text.header`, these three lines |
| tables | proved | proved |
| one prototype for each function, `.func … name (…);`, in the order of the functions | any text | **tied to proved text:** `Text.prototype`, the first line of the proved function |
| functions | proved | proved |
| the `.entry` | proved | proved |
| empty lines and `//` comments before, between and after these | any text | **named by the claim:** `Text.are_comments` |

The prototypes aren't in the roadmap's text for M11a. They are declarations and not comments, so the theorem has to account for them.

## 3. The proposal

**Two trusted files change, `Text.antt` and `Thread.antt`.** `Syntax`, `Abi`, `Machine` and `Statement` stay as they are, byte for byte, and so do the trusted files in `launch/`.

### `refinement/src/Text.antt`: four definitions more, and no line changed

```antt
-- ## The rest of a file

-- What a function's text begins with, by itself. rattle-ptx writes these before the first function, since a call may come before the function
-- that it calls. It says nothing that the function doesn't.
abbrev pub prototype : Function → String
prototype f =
    ".func " ++ given f.result ++ name f.name ++ "(" ++ parameters 0 f.parameters ++ ");\n"

-- The version of PTX, the oldest GPU that it is for, and that an address has 64 bits.
abbrev pub header : String
header = ".version 8.5\n.target sm_75\n.address_size 64\n"

-- What a comment may have in it: what a name may, spaces, and `,`, `-`, `.`, `/` and `:`. So no other kind of comment can begin in one, no line goes on
-- in the next, and the file has no character that ends it early.
abbrev pub is_in_comment : Char → Bool
is_in_comment c =
    is_in_name c || eqb (code c) 32 || leb 44 (code c) && leb (code c) 47 || eqb (code c) 58

-- Whether a text is nothing but empty lines and lines that begin with `//`, up to the end of its last line. The number is how many slashes the line has
-- so far, with 2 for a comment.
abbrev pub are_comments : (slashes : ℕ) → String → Bool
are_comments zero String.[] = true
are_comments (suc _) String.[] = false
are_comments zero (String.◌∷◌ first rest) =
    cond (eqb (code first) 10) (are_comments 0 rest) (eqb (code first) 47 && are_comments 1 rest)
are_comments (suc zero) (String.◌∷◌ first rest) = eqb (code first) 47 && are_comments 2 rest
are_comments (suc (suc _)) (String.◌∷◌ first rest) =
    cond (eqb (code first) 10) (are_comments 0 rest) (is_in_comment first && are_comments 2 rest)
```

**Why comments have so few characters.** The comments of our files need no others, and these leave out:

- `*`, so no `/*` can begin anywhere in the file. The proved texts have no `/` at all;
- `\` and `?`, so no line goes on in the next. The ISA lets the C preprocessor run over a file (4.1), and that joins lines at a `\`;
- `#` and `"`;
- a zero byte, which would end the text early for the driver, a carriage return, and all that isn't ASCII.

A comment has to end with its line. Else `// name` with no line end would hide the first line of the function after it.

### `refinement/src/Thread.antt`: one field changed and one added in `RunsThreads`, and two definitions

```diff
-from RattleLanguage.Options use bind
+from RattleLanguage.Options use all, bind
+abbrev pub prototypes_of : List Part → List String
+prototypes_of [] = []
+prototypes_of (first ∷ rest) = Text.prototype first.code ∷ prototypes_of rest
+
+-- All that is in a kernel's file, but for comments and empty lines: the header, the tables, a prototype of each function, the functions, and the entry.
+abbrev pub all_texts : List Table → List Part → Function → List String
+all_texts tables parts entry =
+    Text.header ∷ texts_of tables []
+    ++ prototypes_of parts
+    ++ texts_of [] parts
+    ++ [ Text.entry entry ]
+
--- The file has this entry, after its functions, and each thread that the driver starts at it does the above. Of the array it asks that it is aligned for a
--- result, and that its end is an address.
+-- The file is these tables and functions and this entry, with nothing else but its header, prototypes, comments and empty lines. Each thread that
+-- the driver starts at the entry does the above. Of the array it asks that it is aligned for a result, and that its end is an address.
+  -- What stands before, between and after these texts.
-  pub has_code : ptx_file ≡ written others (texts_of tables parts ++ [ Text.entry entry ])
+  pub has_code : ptx_file ≡ written others (all_texts tables parts entry)
+  pub has_no_more : all (Text.are_comments 0) others ≡ true
```

`RunsKernel` has `RunsThreads` in it, so each kernel's `entry_theorem` then covers its whole file. A second `.entry`, another function, another table, another header or anything after the end has no place in it.

### Why not in `Refines`

34 of the 80 proofs that `tests/refinement/run.py` checks are of single functions of the pixel kernel, such as `dot`, and `golden/pixel_proofs.txt` counts all 88. For each of those the file has other functions around it, so there
"with other text around them" is right. `Refines` keeps its meaning, "these functions are in the file", and `RunsKernel` says "and this is all of it". The README will say which is which. A kernel whose entry has no proof
gets no claim about its whole file either. All 47 kernels here have one.

### What it still won't say

- **That ptxas reads the file so:** that it takes comments as white space, and that a prototype adds nothing. The ISA says the first (4.2). ptxas refuses a prototype that differs from its function, and two functions with one name. Both of these were tried.
- **That the launcher loads this file.** That is the hash, section 5.

## 4. What else changes, and isn't trusted

| File | Change |
|---|---|
| `refinement/src/Entry.antt`, `Proved.antt` | the lemma from the claims' texts to the whole file's. `runs_kernel` and `is_named` take one more proof, a `refl` |
| `rattle-ptx/src/proof.rs` | writes that `refl`, in two lines. The PTX stays the same: measured, all 45 small files and `pixel.ptx` equal `golden/`, byte for byte |
| `launch/thread/Example.antt` | says of `double`'s file that it is these texts, so it gets the header and the prototype |
| `tests/refinement/run.py` | cuts the file at the header and the prototypes too, and at the end of the entry's own text. This script is trusted for copying the file into AnTT, and that part doesn't change. A wrong cut only makes a proof fail |
| `tests/refinement/run.py`, `kernels/f32_pixel/prove_ptx.py` | the wrong files of section 6 |
| `scripts/check.sh`, `launch/ray_tracer/unfinished/link.sh` | run the check of section 5 |
| `refinement/README.md`, `docs/CLAIMS.md`, `docs/EVIDENCE.md`, `docs/WALKTHROUGH.md`, `golden/README.md`, `launch/README.md` | what is claimed, from E150 on |

**`golden/pixel.ptx` doesn't change.** One consequence: the first line of each file says "Proofs cover functions, not the whole file: see docs/CLAIMS.md". That will be out of date, and correcting it would change every golden file and the hash.
I would leave it and say so in CLAIMS.md. It can change with the next intended change of the PTX.

## 5. The check of the hash

A new script, `gpu/ptx_hash.py`, compares three SHA-256: of the PTX in the proof, of `golden/pixel.ptx`, and `PIXEL_PTX_SHA256` in `launcher/pixel_launch.c`.

- **The proof's file** is the string `ptx` in the module that `entry_theorem` is about. The script asks AnTT for it (`antt nf`) and doesn't read the literal itself, so a mistake in how `run.py` writes the literal shows too.
- **It runs twice:** in `scripts/check.sh` on the proof that was just checked there, and in `link.sh` on the copy that `antt-core` gets, before that is recorded.
- **Tried** on the pixel kernel's proof: the three hashes are the same, it takes a second, and with one byte changed in the proof's file, at four places, or in the golden file, they differ.
- **It tests itself:** with one byte changed in the proof's file, in `golden/pixel.ptx` or in the launcher, at the first, the last and some other places, it has to fail each time.

It is a tested check in a trusted launcher, and not a proof, and the docs will say so. The launcher hashes the same bytes in memory that it gives the driver. `launcher/pixel_launch.c` doesn't change. The final `f32` kernel's launcher gets the same in M10b.

## 6. Files that have to be refused

For each of the 45 small kernels, for the pixel kernel and for the optimized `f32` kernel, with the proof as it is:

1. a proved function in a `/* */` comment, with another one in its place;
2. the `.entry` in such a comment, with another one after it;
3. a function that no proof covers;
4. the first line of a proved function in a `//` comment, by a missing line end;
5. a second `.entry`, a table that no proof covers, another header, a prototype of no function, and a directive after the end.

Each has to fail in `entry_theorem` and only there, so that it is refused for this reason. The pixel kernel's whole proof takes AnTT 5 seconds from a cache with the theorem, so its wrong files get the whole proof too.

## 7. What it costs

| Step | Time | Disk and memory | |
|---|---|---|---|
| The theorem of `refinement/` | 9 s, as today. 1,891 declarations, 10 more than now | | measured, accepted with no axioms and no holes |
| The pixel kernel's proof | 5 s, as today | 0.6 GB of memory, as today | measured, accepted |
| The 45 small kernels' proofs | 13 s in all | | measured, all accepted |
| The optimized `f32` kernel's proof | within `prove_ptx.py`'s time | | measured, accepted. Its wrong versions weren't tried to the end |
| `launch/thread/check.py` | half a minute | | measured: it passes, with its 67 wrong versions |
| The new wrong files | 2 to 4 minutes | | estimated |
| `scripts/check.sh --full` | 30 to 40 minutes | 8 GB in `out/` | from its own text |
| The library from source, once | 8 to 17 minutes | 25 GB of disk, 15 GB of memory | from `unfinished/README.md` |
| `antt-core` and `link.sh` | 1 and 3 to 5 minutes | up to 12 GB of memory | from the same |

**This machine should be able to make the launch's proof:** it has 46 GB of disk free and 16 GB of memory. That wasn't tried. If it runs out, M11a isn't done and I'll say so.

**Not tried yet:** `launch/ray_tracer/thread`, `antt-core` on the new theorem, `prove_ptx.py`'s wrong versions, and wrong files for the `f32` kernel.

## 8. What has to be proved again

`Text.antt` is below everything in `refinement/`, so all that rests on it is checked again from nothing. No proof but `Entry.antt`'s and `Example.antt`'s has to be written anew.

- the theorem of `refinement/`, with its examples;
- the 80 proofs of `run.py`, and `survey.py`'s 88;
- the optimized `f32` kernel;
- `launch/thread` and `launch/ray_tracer/thread`, with their 67 and 26 wrong versions;
- the launch's proof in `antt-core`, by `link.sh`. `accepted.txt` lists `refinement/src/*` and rattle-ptx's proof by hash, so `scripts/check.sh` is red until that has passed.

Rattle's own proofs of the contracts don't rest on `refinement/`. The library still has to be proved from source on this machine once, since it has no copy of that.

## 9. What I need from you

1. The change of `Text.antt` and `Thread.antt` as in section 3.
2. That the outdated first line of the `.ptx` files stays, as section 4 says.
