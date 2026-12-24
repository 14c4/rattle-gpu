"""Reads what `antt print` shows of a checked file, and writes it as core text for `antt-core`."""
import os, re, subprocess
TOKEN = re.compile(r'"[^"]*"(?:\."[^"]*")?|[()\[\]]|[^\s()\[\]"]+')

def parse(text):
    stack = [[]]
    for m in TOKEN.finditer(text):
        t = m.group()
        if t in "([": stack.append(["bytes"] if t == "[" else [])
        elif t in ")]": x = stack.pop(); stack[-1].append(x)
        else: stack[-1].append(t)
    assert len(stack) == 1 and len(stack[0]) == 1, len(stack[0])
    return stack[0][0]

def printed(path):
    """The items of a checked file, in order: (sort, name, levels, sign, term)."""
    text = subprocess.run([os.environ.get("ANTT", "antt"), "print", path], capture_output=True, text=True, check=True).stdout
    body = text[text.index("\n--@ body"):]
    body = body[body.index("\n", 1):]
    body = body.split("\n-- ")[0]
    items = []
    for block in re.split(r'\n(?=(?:sealed |symbol |axiom )?")', body):
        block = block.strip().split("\n")[0]
        if not block: continue
        m = re.match(r'(sealed |symbol |axiom |)("[^"]*")(?: \{([^}]*)\})? (:|=|≤) ', block)
        assert m, block[:200]
        items.append((m[1].strip(), m[2].strip('"'), m[3] or "", m[4], parse("(" + block[m.end():] + ")")))
    for k, it in enumerate(items):
        t = it[4]
        items[k] = (*it[:4], t[0] if len(t) == 1 else t)
    return items

def levels(words):
    out, i = [], 0
    while i < len(words):
        one = words[i]; i += 1
        one = one if isinstance(one, str) else "(" + level(one) + ")"
        while i < len(words) and words[i] in ("+", "⊔"):
            nxt = words[i + 1]
            one += f" {words[i]} " + (nxt if isinstance(nxt, str) else "(" + level(nxt) + ")"); i += 2
        out.append(one)
    return " {" + ", ".join(out) + "}" if out else ""

def level(words): return levels(words)[2:-1]

NAME = re.compile(r"^[A-Za-z_0-9𝓁][A-Za-z_0-9'-]*$")
def core(e, atom=False):
    if isinstance(e, str): return {"top": "⊤", "bot": "⊥"}.get(e, e)
    h = e[0]
    par = lambda s: f"({s})" if atom else s
    if h in ("def", "data", "record"): return e[1] + levels(e[2:])
    if h == "con":  # its arguments stand in it, and its parameters are left out
        name = '"' + e[1].split('"."')[1]
        return par(" ".join([name, *(core(a, True) for a in e[2:])])) if e[2:] else name
    if h == "sym": return "Υ " + e[1]
    if h == "lit": return par("\\nat " + str(int.from_bytes(bytes(int(b, 16) for b in e[2][1:]), "little")))
    if h == "lam": return par(f"λ {e[1]}. {core(e[2])}")
    if h == "Pi":
        if isinstance(e[2], list) and e[2][0] == "Prf": return par(f"[{core(e[2][1])}] → {core(e[3])}")
        return par(f"({e[1]} : {core(e[2])}) → {core(e[3])}")
    if h == "let": return par(f"let {e[1]} : {core(e[2])} = {core(e[3])} in {core(e[4])}")
    if h == "lam*": return par(f"λ [{core(e[1])}]. {core(e[2])}")
    if h == ".": return f"({core(e[1])}).{e[2]}"
    if h == "Sg": return "{" + "; ".join(f"{f[0]} : {core(f[1])}" for f in e[1:]) + "}"
    if h == "rec": return "record {" + "; ".join(f"{f[0]} = {core(f[1])}" for f in e[1:]) + "}"
    if h == "Sub": return par(f"Sub {core(e[1], True)} [{core(e[2])} ↦ {core(e[3])}]")
    assert len(e) == 2, str(e)[:300]
    f = core(e[0]) if isinstance(e[0], list) and isinstance(e[0][0], list) else core(e[0], True)
    return par(f"{f} {core(e[1], True)}")

def spine(e):
    args = []
    while isinstance(e, list) and len(e) == 2 and isinstance(e[0], list): args.insert(0, e[1]); e = e[0]
    return e, args

def text_of(items, renamed=lambda name: name):
    out = []
    for sort, name, lv, sign, term in items:
        head = f'{sort + " " if sort else ""}"{name}"' + (f" {{{lv}}}" if lv and sign == ":" else "")
        out.append(f"{head} {sign} {core(term)}")
    return renamed("\n\n".join(out)) + "\n"
