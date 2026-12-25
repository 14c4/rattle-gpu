"""Files with something else in them than what is proved, for tests/refinement/run.py and kernels/f32_pixel/prove_ptx.py (M11a, docs/EVIDENCE.md, E150).

Each of them has the text of every proved table and function and of the entry, so the statement from before M11a holds of it. `RunsKernel` must not. That can fail
for a reason that says nothing: if the test cuts the file at the wrong places, no theorem holds of any file. So each file here comes with the reason for which it has to be refused, and
`with_reasons` puts that into the proof, for AnTT to check beside it:
  - the statement from before M11a does hold of the file, with a cut that is written there
  - with the cut that `entry_theorem` gets, the file is all of the texts and what is between them, and exactly these pieces between them aren't comments; or
    the header isn't in the file at all
`only_cut` finds, without AnTT and without run.py's cut, that there is no other way to cut the file.
"""
import re

HEADER = ".version 8.5\n.target sm_75\n.address_size 64\n"
# How many lines `// name` or empty lines may stand between two pieces, as `are_comments` of refinement/src/Text.antt has it.
COMMENTS = re.compile(r"(?:(?://[A-Za-z0-9_$ ,\-./:]*)?\n)*")
ONE = {"%rd": ("u64", "1"), "%r": ("u32", "1"), "%fd": ("rn.f64", "0d3FF0000000000000"), "%f": ("rn.f32", "0f3F800000")}


def prototype(text):
    """What rattle-ptx writes of a function before the first body."""
    return text.split("\n", 1)[0] + ";\n"


def pieces(texts, entry):
    """All of a kernel's file but for comments and empty lines, in order, as `all_texts` of refinement/src/Thread.antt. `texts` are its tables and functions."""
    tables, functions = [text for text in texts if text.startswith(".global")], [text for text in texts if text.startswith(".func")]
    assert len(tables) + len(functions) == len(texts)
    return [HEADER, *tables, *map(prototype, functions), *functions, entry]


def between(ptx, texts):
    """What is before, between and after these texts. A file that doesn't have one of them has no theorem, and then it doesn't matter where it is cut."""
    others, end = [], 0
    for text in texts:
        at = max(ptx.find(text, end), end)
        others.append(ptx[end:at])
        end = min(at + len(text), len(ptx))
    return others + [ptx[end:]]


def only_cut(ptx, texts):
    """The one way to cut the file with only comments between these texts, or None. Each text begins with a `.`, where no comment and no empty line can, so what is between two is all the
    comments and empty lines that there are, and there is nothing to choose."""
    others, at = [], 0
    for text in texts:
        assert text.startswith(".")
        end = COMMENTS.match(ptx, at).end()
        if not ptx.startswith(text, end):
            return None
        others.append(ptx[at:end])
        at = end + len(text)
    end = COMMENTS.match(ptx, at).end()
    return [*others, ptx[at:end]] if end == len(ptx) else None


def wrong_result(body):
    """The function with 1 added to the last number that it gives."""
    line, register = re.findall(r"^(    st\.param\.\w+ \[retval(?:\+\d+)?\], (%\w+);\n)", body, re.M)[-1]
    kind, one = ONE[re.match(r"%[a-z]+", register)[0]]
    return body[:body.rindex(line)] + f"    add.{kind} {register}, {register}, {one};\n" + body[body.rindex(line):]


def wrong_files(ptx, texts, entry):
    """What is wrong, the file, which pieces between its texts aren't comments (None if its header is another one), and whether ptxas takes it."""
    first = next(text for text in texts if text.startswith(".func"))
    name = re.search(r"(\w+)\(\.param \.b64 p0", first)[1]
    count = len(pieces(texts, entry))
    # The piece before the first function, that before the entry, and that after it.
    function, last, end = count - 1 - sum(text.startswith(".func") for text in texts), count - 1, count
    second = count - 1 - 2 * sum(text.startswith(".func") for text in texts) + 1  # what is after the first prototype

    def edited(old, new):
        assert ptx.count(old) == 1, old
        return ptx.replace(old, new)

    head = prototype(first)
    return [
        ("a proved function in a comment, and another one in its place", edited(first, f"/*\n{first}*/\n{wrong_result(first)}"), {function, function + 1}, True),
        ("the entry in a comment, and another one after it", edited(entry, f"/*\n{entry}*/\n{entry.replace('%tid.x', '%ntid.x')}"), {last, end}, True),
        ("the entry in a comment, and no other", edited(entry, f"/*\n{entry}*/\n"), {last, end}, True),
        ("all of it in a comment", f"/*\n{ptx}*/\n{HEADER}", {0, end}, True),
        ("a function's first line in a comment, for lack of a line's end", edited("\n" + first, " " + first), {function}, False),
        ("a function that no proof covers", edited(entry, f"{first.replace(name, 'f_not_proved')}\n{entry}"), {last}, True),
        ("a second entry", f"{ptx}\n{entry.replace('.entry ', '.entry other_')}", {end}, True),
        ("a table that no proof covers", ptx.replace("\n// ", "\n.global .align 4 .b8 not_proved[4] = {1, 2, 3, 4};\n\n// ", 1), {function}, True),
        ("another header", edited(".target sm_75\n", ".target sm_75, debug\n"), None, False),
        ("a prototype of no function", edited(head, head + head.replace(name, "f_not_proved")), {second}, False),
        ("a table after the end", f"{ptx}.global .align 4 .b8 at_the_end[4];\n", {end}, True),
        # And two whose comments have a character that `are_comments` doesn't allow. ptxas takes both.
        ("a comment that ends with a `\\`", edited("\n" + first, " \\\n" + first), {function}, True),
        ("a comment with a `/*` in it", edited("\n" + first, " /*\n" + first), {function}, True),
    ]


def with_reasons(proof, ptx, texts, entry, wrong, literal):
    """rattle-ptx's proof, with the reason for which the file has no `entry_theorem`. `wrong` is as above, and empty for the right file."""
    names = re.search(r"^    runs_kernel (\w[\w.]* [\w.]+ tables claims) (.*) Given\.others Given\.others_too$", proof, re.M)
    last_import = "from std.Path use refl, ◌≡◌\n"
    assert proof.count(last_import) == 1
    more = """from Prim.Native.String use find, len
from RattlePtx.Entry use all_as, entry_of
from RattlePtx.Proved use texts_as
from RattlePtx.Statement use written
use RattlePtx.Text
from native.Bool use ltb
from std.List use map, ◌++◌
"""
    before = between(ptx, [*texts, entry])
    reasons = f"""
-- The statement from before M11a, which any text may stand between.
before_m11a : Given.ptx ≡ written [ {', '.join(map(literal, before))} ] (texts_as Given.functions tables claims ++ [ Text.entry (entry_of {names[2]}) ])
before_m11a = refl
"""
    if wrong is None:
        reasons += "\nhas_no_header : ltb (len Given.ptx) (find Given.ptx Text.header) ≡ true\nhas_no_header = refl\n"
    else:
        count = len(pieces(texts, entry)) + 1
        reasons += f"""
is_cut_right : Given.ptx ≡ written Given.others_too (all_as {names[1]} {names[2]})
is_cut_right = refl

which_are_comments : map (Text.are_comments 0) Given.others_too ≡ [ {', '.join('false' if k in wrong else 'true' for k in range(count))} ]
which_are_comments = refl
"""
    return proof.replace(last_import, last_import + more) + reasons


def refused_at(proof, report):
    """Which argument of `runs_kernel` AnTT refuses: "the text", or "the comments" if that is right and more than comments is around it."""
    lines = proof.splitlines()
    at = next(n for n, line in enumerate(lines, 1) if line.startswith("entry_theorem =")) + 2
    columns = [found.start() + 1 for found in re.finditer(r"\brefl\b", lines[at - 1])]
    assert lines[at - 1].split()[:4] == ["refl", "refl", "refl", "accepted"], lines[at - 1]
    where = re.search(rf"Lib\.antt:{at}:(\d+): TypeMismatch: in `entry_theorem`", report)
    return {columns[1]: "the text", columns[2]: "the comments"}.get(int(where[1])) if where else None
