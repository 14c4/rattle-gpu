#!/usr/bin/env python3
"""Writes the steps of tools/mir_optimize on a kernel as AnTT data, for the checkers of this folder: each version of each function, as bytes of MIR, and hints.

    record.py IN.mir OUT_DIR KERNEL

IN.mir is what the optimizer gets (cut.py). The versions come from experiments/mir_optimizer/trace.py, which builds the tool again with hooks that print them, and compares its
output with that of the unchanged build/mir-optimize. Nothing here has to be trusted: what is wrong here, AnTT refuses.
"""
import collections
import os
import re
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(os.path.dirname(here)))
sys.dont_write_bytecode = True
sys.path[:0] = [here, f"{root}/experiments/mir_optimizer"]
import cut
import trace as tracing

LOCAL = r"^\s*(?:Assign|Call|Bulk|Vector)\((\d+)|^\s*WithStorage (\d+) |Copy\((\d+)\)"
TYPE = r"(Term\((\d+)\)|Int\(\w+\)|Float\(\w+\)|MaybeNan\(\w+\)|\bUsize\b|\bIsize\b|\bUnit\b|\bBool\b|\bRawPointer\b|\bNonNull\b)"


def locals_in(text):
    """Each mention of a local, in order."""
    return [int(next(filter(None, found))) for found in re.findall(LOCAL, text, re.M)]


def read_in(text):
    return {int(x) for x in re.findall(r"Copy\((\d+)\)", text)}


def assigned_in(text):
    return {int(x) for x in re.findall(r"^\s*Assign\((\d+)|^\s*Call\((\d+)", text, re.M) for x in x if x}


def types_in(text):
    return [whole for whole, _ in re.findall(TYPE, text)]


def calls_in(text):
    """The functions that it calls, once for each call. A call with generic arguments isn't one of a function that the optimizer has done."""
    return re.findall(r"^\s*Call\(\d+, Function\(ItemId \{ hash: (\d+) \}, \[\]\)", text, re.M)


def pairs(olds, news):
    assert len(olds) == len(news), "a step that should only give other names does more"
    return dict(zip(olds, news))


def meanings(text):
    """Each term with the terms that it names written out, so that equal ones are equal text."""
    found = []
    # In a generic function the first terms are its parameters, and the list has only the others. Nothing here is generic, and such a list matches nothing.
    of = lambda number: found[int(number)] if int(number) < len(found) else "?"
    depth, start = 0, 0
    parts = []
    for at, letter in enumerate(text + ","):
        if letter == "," and depth == 0:
            parts.append(text[start:at].strip())
            start = at + 1
        depth += (letter in "([{") - (letter in ")]}")
    for part in filter(None, parts):
        array = re.fullmatch(r"(Array|Simd)\((\d+), (\d+)\)", part)
        fixed = re.fullmatch(r"Fixed(Array|Simd)\((.+), (\d+)\)", part)
        if array:
            # The compiler writes the length as a term too, and the optimizer doesn't.
            part = f"{array[1]}(<{of(array[2])}>, <{of(array[3])}>)"
        elif fixed:
            element = re.fullmatch(r"Term\((\d+)\)", fixed[2])
            part = f"{fixed[1]}(<{of(element[1]) if element else f'Type({fixed[2]})'}>, <Const({fixed[3]})>)"
        else:
            part = re.sub(r"\[([\d, ]*)\]\)$", lambda it: "[" + ", ".join(f"<{of(x)}>" for x in it[1].split(", ") if x) + "])", part)
        found.append(part)
    return found


def same_terms(olds, news):
    return {term: f"generic {news.index(meaning)}" for term, meaning in enumerate(olds) if meaning in news}


def numbers_in(line):
    return numbers(re.findall(r"\d+", line))


class Version:
    def __init__(self, name, text, data, count, plan=None):
        self.name, self.text, self.data, self.count = name, text, data, count
        self.plan = plan  # of a split: the first local after the parts, and each split local with its type, its tag and the locals of each variant's fields. Of a promotion: see `variables_in`


def plan_in(text):
    """The plan of the next split, which the optimizer says before it writes the version."""
    said = re.search(r"^@@ parts (\d+) (.*)$", text, re.M)
    if said is None:
        return None
    parts = []
    for part in filter(None, said[2].split("; ")):
        local, term, tag, fields = re.fullmatch(r"(\d+) Term\((\d+)\) (None|Some\(\d+\))((?: \[[\d, ]*\])*)", part.rstrip("; ")).groups()
        parts.append((int(local), int(term), None if tag == "None" else int(tag[5:-1]), [[int(x) for x in re.findall(r"\d+", variant)] for variant in re.findall(r"\[([\d, ]*)\]", fields)]))
    return int(said[1]), parts


def variables_in(text):
    """The plan of the next promotion: the first local after what it keeps, and each variable with its type and what it is kept in, a local or a list with one for each field. If there is something else, None."""
    said = re.search(r"^@@ parts (\d+) (.*)$", text, re.M)
    if said is None or "stays" in said[2] or "variants" in said[2]:
        return None
    variables = []
    for variable in filter(None, (one.strip() for one in said[2].split(";"))):
        pointer, term, kept = re.fullmatch(r"(\d+) Term\((\d+)\) ([\d\[\] ]+)", variable).groups()
        variables.append((int(pointer), int(term), eval(re.sub(r"(?<=[\d\]]) (?=[\d\[])", ",", kept))))
    # The test wants the locals in order.
    return int(said[1]), sorted(variables, key=lambda it: min(map(int, re.findall(r"\d+", str(it[2]))), default=0))


def written_kept(kept):
    if isinstance(kept, int):
        return f"(in_one {kept})"
    text = "no_more"
    for part in reversed(kept):
        text = f"(then_kept {written_kept(part)} {text})"
    return f"(by_field {text})"


def written_variables(variables, terms):
    """The variables as AnTT has them"""
    return lines([f"({pointer}, ({concrete(terms[term])}, {written_kept(kept)}))" for pointer, term, kept in variables])


def written_plan(parts):
    """The parts as AnTT has them"""
    return lines([f"({local}, record {{ ty = generic {term}; tag = {'none' if tag is None else f'some {tag}'}; fields = {lines([numbers(variant) for variant in variants])} }})"
                  for local, term, tag, variants in parts])


class Story:
    """One function's way through the optimizer."""

    def __init__(self, id, name, given, one):
        self.id, self.name, self.given = id, name, given
        parts = re.split(r"^-- (.+)$", one, flags=re.M)
        self.versions, self.header, self.finished, said = [], None, None, parts[0]
        for step, rest in zip(parts[1::2], parts[2::2]):
            plan, said = plan_in(said) if step == "split" else variables_in(said) if step == "promote" else None, rest
            for line in rest.split("\n"):
                if line.startswith("@@ header "):
                    self.header = numbers_in(line)
            if step == "finish":
                self.finished = "\n".join(line for line in rest.split("\n") if line.startswith("  "))
                continue
            if ":" in step:  # no change
                continue
            text = "\n".join(line for line in rest.split("\n") if line.startswith("  "))
            data, count = numbers_in(re.search(r"^@@ body .+$", rest, re.M)[0]), int(re.search(r"^@@ locals (\d+)$", rest, re.M)[1])
            self.versions.append(Version(step, text, data, count, plan))
        self.terms, self.last_terms = (meanings(re.search(rf"^@@ {what} \[(.*)\]$", one, re.M)[1]) for what in ("terms", "finished"))
        self.first_terms = meanings(re.search(r"^@@ given \[(.*)\]$", given, re.M)[1])
        # What each of the source's terms is here, its generic parameters first
        self.environment = [int(x) for x in re.search(r"^@@ environment \[(.*)\]$", one, re.M)[1].split(", ") if x]
        self.arguments = [self.terms[x] for x in self.environment[:len(self.environment) - len(self.first_terms)]]
        self.given = re.sub(r"^@@.*$", "", given, flags=re.M)
        self.inlined = {}

    def inline(self, done):
        """The functions that it inlines, of those that are done, with what each of their terms is here. A call that is still there afterwards wasn't inlined."""
        for before, version in zip(self.versions, self.versions[1:]):
            if version.name == "inline":
                kept, left = collections.Counter(calls_in(version.text)), calls_in(before.text)
                while left:
                    id = left.pop()
                    if kept[id]:
                        kept[id] -= 1
                    elif id in done:
                        self.inlined[id] = same_terms(done[id].last_terms, self.terms)
                        left += calls_in(done[id].finished)

    def specializing(self):
        """The new names of the source's locals and terms in the first version. The optimizer says what each term is."""
        names, _ = self.renaming(self.given, self.versions[0].text, self.first_terms, self.terms)
        return names, {term: plain_type(self.terms[here]) or f"generic {here}" for term, here in enumerate(self.environment)}

    def body_of(self, text):
        return "\n".join(line for line in text.split("\n") if not re.match(r"  (parameters|result|variables) ", line))

    def renaming(self, old, new, old_terms, new_terms):
        """The names of the locals and terms in a version that only has other names."""
        names = pairs(locals_in(self.body_of(old)), locals_in(self.body_of(new)))
        # The parameters keep their numbers, also those that nothing reads.
        for number in range(len(types_in(re.search(r"^  parameters (.*)$", self.given, re.M)[1]))):
            names.setdefault(number, number)
        return names, same_terms(old_terms, new_terms)


def stories(path, out, kernel):
    """The kernel's functions, callees first, and what the unchanged tool wrote."""
    tracing.build_traced(out)
    with open(f"{out}/trace.txt", "w") as file:
        subprocess.run([f"{out}/traced", path, f"{out}/out.mir"], check=True, stdout=file, env={**os.environ, "RECORD": "1"})
    subprocess.run([os.environ.get("MIR_OPTIMIZE", f"{root}/build/mir-optimize"), path, f"{out}/usual.mir"], check=True)
    with open(f"{out}/out.mir", "rb") as one, open(f"{out}/usual.mir", "rb") as other:
        if one.read() != other.read():
            sys.exit("the tool with hooks gave another program than build/mir-optimize")
    trace = tracing.Trace(f"{out}/trace.txt", kernel)
    ids = {name: id for id, (name, _) in trace.given.items()}
    # An instance of a generic function has an id that the program doesn't have, and the function's name before a `#`.
    source = lambda id: trace.given[id if id in trace.given else ids[trace.names[id].split("#")[0]]][1]
    found = [Story(id, trace.names[id], source(id), trace.steps[id][-1]) for id in trace.before if id in trace.steps]
    for story in found:
        story.source = story.id if story.id in trace.given else ids[story.name.split("#")[0]]
    with open(f"{out}/trace.txt") as file:
        text = file.read()
    ended = {id: at for at, id in enumerate(re.findall(r"^-- finish\n@id ItemId \{ hash: (\d+) \}", text, re.M))}
    found.sort(key=lambda story: ended[story.id])
    done = {}
    for story in found:
        story.inline(done)
        done[story.id] = story
    return found


def lines(items):
    return "[" + (" " + ", ".join(items) + " " if items else "") + "]"


def numbers(data):
    return lines([str(x) for x in data])


def renames(names, types):
    return ("record { locals = " + lines([f"({x}, {y})" for x, y in sorted(names.items())])
            + "; types = " + lines([f"({old}, {new})" for old, new in sorted(types.items())]) + " }")


def plain_type(meaning):
    """A term that is a plain type. The optimizer writes such a type itself, and not the term."""
    found = re.fullmatch(r"Type\((\w+?)(?:\((\w+)\))?\)", meaning)
    if found is None:
        return None
    name = re.sub(r"(?<!^)(?=[A-Z])", "_", found[1]).lower()
    return f"{name} {found[2].lower()}" if found[2] else name


def concrete(meaning):
    """A term written out, as `meanings` has it, as a type of `RattleLanguage.Types`. AnTT compares it with what it computes itself."""
    parts, depth, start = [], 0, None
    for at, letter in enumerate(meaning):
        if letter == "<":
            start = at + 1 if depth == 0 else start
            depth += 1
        elif letter == ">":
            depth -= 1
            if depth == 0:
                parts.append(concrete(meaning[start:at]))
    named = re.match(r"(Named|Impl)\(ItemId \{ hash: (\d+) \}", meaning)
    if named:
        arguments = "no_args"
        for part in reversed(parts):
            arguments = f"(next_arg {part} {arguments})"
        return f"({'instance_of' if named[1] == 'Named' else 'witness_of'} {named[2]} {arguments})"
    if meaning.startswith(("Array(", "Simd(")):
        length = re.fullmatch(r"\(a_const (\d+)\)", parts[1])
        return f"({'array_of' if meaning[0] == 'A' else 'simd_of'} {parts[0]} {length[1]})"
    number = re.fullmatch(r"Const\((\d+)\)", meaning)
    if number:
        return f"(a_const {number[1]})"
    whole = re.fullmatch(r"Type\(Int\((\w+)\)\)", meaning)
    if whole:
        return f"(scalar (int {whole[1].lower()}))"
    scalars = {"Usize": "(int u64)", "Isize": "(int i64)", "Bool": "bool", "Unit": "unit", "RawPointer": "raw_pointer", "NonNull": "non_null"}
    plain = re.fullmatch(r"Type\((\w+)\)", meaning)
    if plain and plain[1] in scalars:
        return f"(scalar {scalars[plain[1]]})"
    raise ValueError(f"no type for {meaning}")


def written(story):
    """The story as a term of `Stories.Story`."""
    first = story.versions[0]
    versions, before = [], first
    for version in story.versions[1:]:
        if version.name in ("inline", "sweep"):
            dead = sorted(assigned_in(before.text) - read_in(version.text)) if version.name == "sweep" else []
            step = f"copying {numbers(dead)}"
        elif version.name in ("propagate", "separate"):
            step = "propagating"
        else:
            return None
        versions.append(f"record {{ step = {step}; count = {version.count}; bytes = {version.data} }}")
        before = version
    inlined = [f"({id}, {lines([f'({old}, {new})' for old, new in sorted(types.items())])})" for id, types in story.inlined.items()]
    return f"""record {{
  id = {story.id};
  header = {story.header};
  names = {renames(*story.renaming(story.given, first.text, story.first_terms, story.terms))};
  first_count = {first.count};
  first_bytes = {first.data};
  versions = [
      {("," + chr(10) + "      ").join(versions)}
    ];
  last_names = {renames(*story.renaming(before.text, story.finished, story.terms, story.last_terms))};
  inlined = {lines(inlined)};
}}""".replace("versions = [\n      \n    ]", "versions = []")


def module(given, made, told, name="Given"):
    """The files of MIR before and after the optimizer, and the stories, callees first."""
    def bytes_of(items):
        return lines([f"({id}, {numbers(data)})" for id, data in items.values()])

    wanted = {int(story.id) for story in told}
    pick = lambda items: {name: it for name, it in items.items() if it[0] in wanted}
    return f"""-- Written by record.py: what the optimizer got and gave, as bytes of MIR, and its steps.

mod {name} where
from Derive.Stories use Story, copying, propagating
from Prim.Native.Nat use ℕ
from RattleIeee.Float use binary32, binary64
from RattleLanguage.Syntax use
    bool, float, generic, i128, i16, i32, i64, i8, int, isize, maybe_nan, non_null, raw_pointer, u128, u16, u32, u64, u8, unit, usize
from std.List use List, [], ◌∷◌

-- The functions as the verdict has them
abbrev pub functions : List (ℕ × List ℕ)
functions = {bytes_of(pick(given.functions))}

abbrev pub types : List (ℕ × List ℕ)
types = {bytes_of(given.declarations)}

-- What tools/mir_optimize made of them
abbrev pub optimized : List (ℕ × List ℕ)
optimized = {bytes_of(pick(made.functions))}

abbrev pub stories : List Story
stories = [
    {("," + chr(10) + "    ").join(written(story).replace(chr(10), chr(10) + "    ") for story in told)}
  ]
"""


if __name__ == "__main__":
    path, out = map(os.path.abspath, sys.argv[1:3])
    print(module(cut.File(path), cut.File(f"{out}/usual.mir"), stories(path, out, sys.argv[3])))
