"""Run python3 docs/assets/build.py from any directory. Standard library only."""
import gzip
from pathlib import Path
import re
import struct
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def chunk(kind, data):
    return (struct.pack(">I", len(data)) + kind + data
            + struct.pack(">I", zlib.crc32(kind + data)))


def render(scene):
    # run.sh uses tree_4's CPU references for tree_proved. These are RGB8
    # scanlines in the order written by launcher/gpu_run.c.
    source = ROOT / f"experiments/bvh_speed/gpu/tree_4.{scene}.320x240.pixels.gz"
    key, pixels = gzip.decompress(source.read_bytes()).split()
    rgb = bytes.fromhex(pixels.decode("ascii"))
    assert key == b"pixels" and len(rgb) == 320 * 240 * 3
    rows = b"".join(b"\0" + rgb[i:i+960] for i in range(0, len(rgb), 960))
    header = struct.pack(">IIBBBBB", 320, 240, 8, 2, 0, 0, 0)
    (HERE / f"{scene}.png").write_bytes(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


def measurements():
    evidence = (ROOT / "docs/EVIDENCE.md").read_text(encoding="utf8")
    report = evidence.split("\n## E119.")[1].split("\n## E120.")[0]
    blocks = re.findall(r"^(stairs|town) +(\d+x\d+) +median s.*?\n(.*?)\n\n",
                        report, re.M | re.S)
    assert len(blocks) == 4
    for scene, size, rows in blocks:
        times = {line.split()[0]: line.split()[1:] for line in rows.splitlines()}
        loop, tree = float(times["loop"][0]), float(times["tree_proved"][0])
        ratio = times["tree_proved"][-1]
        assert f"{loop/tree:.2f}" == ratio
        yield scene, size.replace("x", "×"), loop, tree, ratio


SANS = "-apple-system,BlinkMacSystemFont,Segoe UI,Noto Sans,Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,Liberation Mono,monospace"

# Shared semantic palette, light and dark.
COLORS = {
    "flight": ("#282521", "#f6f1e9"), "clay": ("#cd633d", "#ed8962"),
    "ink": ("#20252b", "#f0f4f8"), "muted": ("#57616c", "#a1acb7"),
    "line": ("#cfd7df", "#3d454f"), "soft": ("#f6f8fa", "#212830"),
    # Reserve orange for navigation. Result colors are independent of the brand.
    "brand": ("#b34c27", "#ed8962"), "onPrimary": ("#ffffff", "#282521"),
    "verified": ("#167338", "#56ce7c"),
    "bad": ("#bd2732", "#ff858b"), "open": ("#95540b", "#efb768"),
    "type": ("#075cb6", "#86c8ff"), "name": ("#7340ad", "#cdabff"),
}


def save(name, w, h, title, body):
    for i, theme in enumerate(("light", "dark")):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
               f'viewBox="0 0 {w} {h}" font-family="{SANS}" font-size="14" fill="@ink" '
               f'role="img">\n<title>{title}</title>\n' + "\n".join(body) + "\n</svg>\n")
        for key, colors in COLORS.items():
            svg = svg.replace("@" + key, colors[i])
        (HERE / f"{name}-{theme}.svg").write_text(svg, encoding="utf8", newline="\n")


def text(x, y, value, color="ink", size=14, weight=400, anchor="start", extra=""):
    return (f'<text x="{x}" y="{y}" fill="@{color}" font-size="{size}" '
            f'font-weight="{weight}" text-anchor="{anchor}"{extra}>{value}</text>')


def box(x, y, w, h, fill="none", edge="@line"):
    return (f'<rect x="{x+.5}" y="{y+.5}" width="{w-1}" height="{h-1}" '
            f'rx="6" fill="{fill}" stroke="{edge}"/>')


def rule(d, color="line", width=1):
    return f'<path d="{d}" stroke="@{color}" fill="none" stroke-width="{width}"/>'


def identity():
    # Flight: the forward swallow and its offset silhouette.
    mark = """<g transform="translate(0 8)" fill="@flight">
<path d="M33 12C68 15 110 28 105 46Q117 42 122 49L127 51C117 51 112 58 105 59C99 53 92 51 86 53C85 46 80 42 76 39C74 30 52 17 33 12Z"/>
<path fill="@clay" d="M3 54C23 59 44 62 54 58C52 45 34 30 9 24C49 27 86 43 82 59C91 54 98 57 102 61L108 63L99 64C90 66 86 73 74 80C57 90 36 96 16 100C34 93 50 84 57 74C43 67 21 76 2 82C17 75 30 69 34 65Q29 61 3 54Z"/>
</g>"""
    save("mark", 128, 128, "rattle-gpu", [mark])
    # Original outlines keep the lockup independent of installed fonts.
    letters = """<g transform="translate(82 18)" fill="@flight" fill-rule="evenodd">
<path d="M0 29V1H8.5V6Q12 0 19 1V9Q9 8 9 17V29Z"/>
<path d="M22 4Q26 0 34 0Q47 0 47 12V29H39V26Q36 30 29 30Q20 30 20 21Q20 11 38.5 12Q39 4 24 10ZM38.5 17Q28 16 28.5 20.5Q29 24 33 23.5Q39 23 38.5 17Z"/>
<path id="t" d="M50 1H55V-6L64-9V1H71V8H64V18Q64 24 71 22V29Q55 33 55 19V8H50Z"/>
<use href="#t" x="24"/>
<path d="M100-10H109V29H100Z"/>
<path d="M141 26Q136 30 129 30Q113 30 113 15Q113 0 128 0Q142 0 142 18H122Q124 27 137 21ZM122 12H134Q133 6.5 128 6.5Q123 6.5 122 12Z"/>
<path d="M146 12H161V18.5H146Z"/>
<path d="M187 1H196V26Q196 42 179 42Q171 42 166 38L169 32Q187 40 187 26V25Q184 29 178 29Q165 29 165 14Q165 0 178 0Q184 0 187 4ZM174 14.5Q174 22 180.5 22Q187 22 187 14.5Q187 7 180.5 7Q174 7 174 14.5Z"/>
<path d="M202 41V1H211V4Q214 0 220 0Q233 0 233 15Q233 30 220 30Q214 30 211 26V41ZM211 15Q211 23 217.5 23Q224 23 224 15Q224 7 217.5 7Q211 7 211 15Z"/>
<path d="M238 1H246V17Q246 23 251 23Q257 23 257 16V1H266V29H257V26Q254 30 248 30Q238 30 238 18Z"/>
</g>"""
    save("logo", 352, 64, "rattle-gpu", [f'<g transform="translate(0 -4) scale(.56)">{mark}</g>', letters])


def navigation():
    buttons = [
        ("start", "Quick start", 121, "M2 3l5 5-5 5m6 0h6"),
        ("walk", "Walkthrough", 140, "M8 4Q5 2 1 3v10q4-1 7 1 3-2 7-1V3q-4-1-7 1v10"),
        ("arch", "Architecture", 137, "M5 1h6v4H5zM1 11h5v4H1zm9 0h5v4h-5zM8 5v3M3.5 11V8h9v3"),
        ("verify", "Verification", 130, "M8 1l6 2v5q0 4-6 7-6-3-6-7V3zM5 8l2 2 4-4"),
        ("road", "Roadmap", 115, "M1 4l5-2 5 2 4-2v11l-4 2-5-2-5 2zM6 2v11m5-9v11"),
    ]
    for name, label, width, path in buttons:
        primary = name == "start"
        bg, border = ("@brand", "@brand") if primary else ("@soft", "@line")
        icon = "@onPrimary" if primary else "@muted"
        save("nav-" + name, width, 36, label, [
            box(0, 1, width, 34, bg, border),
            f'<path transform="translate(12 10)" d="{path}" stroke="{icon}" '
            'stroke-width="1.5" fill="none" stroke-linejoin="round" stroke-linecap="round"/>',
            text(36, 23, label, "onPrimary" if primary else "ink", 14, 600),
        ])


def code_line(x, y, s, size):
    s = s.replace("&", "&amp;").replace(">", "&gt;")
    tokens = {"pub": "bad", "fn": "bad", "ensures": "bad", "as": "bad",
              "double": "name", "u32": "type", "u64": "type", "specs.scaled": "name"}
    s = re.sub(r"\b(?:pub|fn|ensures|as|double|u32|u64|specs\.scaled)\b",
               lambda m: f'<tspan fill="@{tokens[m[0]]}">{m[0]}</tspan>', s)
    return text(x, y, s, size=size, extra=f' font-family="{MONO}" xml:space="preserve"')


def example(phone):
    source = (ROOT / "kernels/double/src/main.rt").read_text(encoding="utf8")
    lines = source[source.index("#[total]"):].split("\n\n")[0].splitlines()
    ptx = (ROOT / "golden/proved/double.ptx").read_text()
    instruction = next(s.strip() for s in ptx.splitlines() if "mul.lo.u64" in s)
    assert instruction == "mul.lo.u64 %rd11, %rd3, %rd4;"
    if phone:
        lines[1:3] = [lines[1].replace(", index", ",\n    index"),
                      lines[2].replace(" specs.", "\n        specs.")]
        lines = "\n".join(lines).splitlines()
    w, h = (372, 250) if phone else (466, 212)
    items = [box(0, 0, w, h), rule(f"M1 40.5H{w-1}"), text(16, 26, "Rattle", weight=600),
             text(w-16, 26, "kernels/double/src/main.rt", "muted", 14, anchor="end")]
    for i, line in enumerate(lines):
        items.append(code_line(16, 67+i*23, line, 14.5 if phone else 13.6))
    x, top, width = (0, 264, w) if phone else (484, 0, 354)
    for i, (label, color, status, symbol) in enumerate([
            ("Generated PTX", "verified", "AnTT accepts", "M-4 0l3 3 5-6"),
            ("Altered PTX", "bad", "AnTT refuses", "M-3-3l6 6m0-6-6 6")]):
        y = top + i*112
        op, args = instruction.split(" ", 1)
        if i:
            op = "add.u64"
        items.extend([box(x, y, width, 100), text(x+16, y+27, label, weight=600),
                      text(x+width-16, y+27, status, color, 14, 600, "end"),
                      f'<g transform="translate({x+width-116} {y+22})" stroke="@{color}" '
                      f'stroke-width="1.6" fill="none"><circle r="7.5"/><path d="{symbol}"/></g>',
                      rule(f"M{x+1} {y+41.5}h{width-2}"),
                      f'<rect x="{x+11}" y="{y+57}" width="{len(op)*8.5+8}" height="25" '
                      f'rx="3" fill="@{color}" opacity=".11"/>',
                      text(x+15, y+75, f'<tspan fill="@{color}" font-weight="600">{op}</tspan><tspan dx="13">{args}</tspan>',
                           size=15, extra=f' font-family="{MONO}"')])
    save("example" + ("-mobile" if phone else ""), 372 if phone else 838, top+212,
         "AnTT accepts multiplication for double and refuses addition", items)


def arrow(d, direction="right", color="muted"):
    head = {"right": "m-5-5 5 5-5 5", "down": "m-5-5 5 5 5-5",
            "left": "m5-5-5 5 5 5"}[direction]
    return rule(d + head, color, 1.7)


def center(x, y, label, color="ink", size=17, weight=600):
    return text(x, y, label, color, size, weight, "middle")


def architecture(phone):
    # Both branches join before the MIR is sent to the backend and checker.
    if phone:
        items = [
            box(0, 0, 372, 60),
            center(186, 24, "Rattle"),
            center(186, 46, "Contract proven over MIR", "muted", 16, 400),
            rule("M186 60v12H84v13M186 72H288v13", "muted", 1.6),
            center(84, 106, "f64 · direct"),
            center(288, 106, "Both f32 · optimizer", size=16),
            center(288, 127, "Derivation proven", "muted", 15, 400),
            rule("M84 116V144H288V134", "muted", 1.6),
            arrow("M186 144V178", "down"),
            box(78, 182, 216, 76),
            center(186, 207, "rattle-ptx"),
            rule("M79 219.5H293M186 220V257"),
            center(132, 244, "Proof", size=16),
            center(240, 244, "PTX", size=16),
            arrow("M186 158H13V335H33", "right", "verified"),
            text(23, 219, "Input", "verified", 16),
            text(23, 239, "MIR", "verified", 16),
            arrow("M132 258V294", "down", "verified"),
            arrow("M240 258V294", "down", "verified"),
            arrow("M240 273H359V427H339", "left"),
            text(306, 266, "PTX", "muted", 15),
            box(37, 298, 298, 74, edge="@verified"),
            center(186, 326, "AnTT", "verified", 20),
            center(186, 351, "Checks the proof against MIR and PTX", size=15, weight=400),
            box(37, 393, 298, 68),
            center(186, 420, "NVIDIA driver and GPU"),
            center(186, 445, "Trusted compilation and execution", "muted", 15, 400),
        ]
    else:
        items = [
            box(0, 26, 178, 78),
            center(89, 56, "Rattle", size=18),
            center(89, 82, "MIR contract proven", "muted", 16, 400),
            rule("M178 65H187Q196 65 196 56V35Q196 25 206 25H238"
                 "M187 65Q196 65 196 74V91Q196 101 206 101H213"
                 "M349 25H381Q391 25 391 35V55Q391 65 401 65"
                 "M375 101H381Q391 101 391 91V75Q391 65 401 65", "muted", 1.6),
            center(294, 31, "f64 · direct"),
            center(294, 95, "Both f32 · optimizer", size=16),
            center(294, 117, "Derivation proven", "muted", 16, 400),
            arrow("M401 65H417V41H449"),
            box(453, 17, 385, 96),
            center(645, 47, "rattle-ptx", size=18),
            rule("M454 64.5H837M645 65V112"),
            center(549, 95, "Generated proof"),
            center(741, 95, "Generated PTX"),
            arrow("M417 65V164", "down", "verified"),
            text(405, 145, "Input MIR", "verified", 16, anchor="end"),
            arrow("M513 113V164", "down", "verified"),
            arrow("M688 113V139H586V164", "down", "verified"),
            arrow("M765 113V164", "down"),
            box(0, 168, 609, 80, edge="@verified"),
            center(304, 200, "AnTT", "verified", 21),
            center(304, 226, "Checks the proof that the PTX implements the input MIR", size=17, weight=400),
            box(632, 168, 206, 80),
            center(735, 195, "NVIDIA driver and GPU", size=16),
            center(735, 217, "Trusted compilation", "muted", 15, 400),
            center(735, 237, "and execution", "muted", 15, 400),
        ]
    save("architecture" + ("-mobile" if phone else ""), 372 if phone else 838,
         461 if phone else 248, "Compilation, independent verification and execution", items)


# Columns follow CLAIMS.md C9, C24, C34–C38 and P14–P15.
# Keep the README image alternative in sync when updating a result.
MATRIX = [
    ("Source contract", "Proven", "Proven", "Proven"),
    ("Optimizer derivation", "Unused", "Proven", "Proven"),
    ("PTX functions verified", "88 of 88", "5 of 5", "6 of 6"),
    ("PTX entry", "Proven", "Proven", "Proven"),
    ("Complete PTX file", "Proven", "Proven", "Proven"),
    ("Launch correctness", "Conditional", "Open", "Open"),
    ("GPU tests", "stairs", "stairs", "stairs, town"),
]


def verification(phone):
    width = 372 if phone else 838
    positions = (154, 247, 334) if phone else (351, 556, 758)
    labels = ("Original f64", "f32 loop", "f32 BVH")
    colors = {"Unused": "muted", "Open": "open", "Conditional": "name"}
    items = [text(2, 24, "Stage", "muted", 16, 600)]
    for x, label in zip(positions, labels):
        items.append(center(x, 24, label, size=15 if phone else 17))
    y = 40
    for label, *values in MATRIX:
        items.append(rule(f"M0 {y+.5}H{width}"))
        if phone and label == "PTX functions verified":
            lines = ["PTX functions", "verified"]
        else:
            lines = label.split(" ", 1) if phone and " " in label else [label]
        height = 58 if phone else 44
        mid = y + height//2 + 5
        for i, line in enumerate(lines):
            items.append(text(2, mid + 19*i - 9*(len(lines)-1), line, size=15 if phone else 17, weight=500))
        for x, value in zip(positions, values):
            color = "type" if label == "GPU tests" else colors.get(value, "verified")
            cells = value.split(", ") if phone else [value]
            for i, cell in enumerate(cells):
                baseline = mid + 19*i - 9*(len(cells)-1)
                items.append(center(x, baseline, cell, color, 15 if phone else 17,
                                    400 if color in ("type", "muted") else 600))
        y += height
    items.append(rule(f"M0 {y+.5}H{width}"))
    save("verification" + ("-mobile" if phone else ""), width, y+2,
         "Renderer verification and GPU test scenes", items)



def benchmark(phone):
    width = 372 if phone else 838
    items = [text(2, 21, "RTX 4080 SUPER", size=17, weight=600),
             text(width-2, 21, "Median time in seconds", "muted", 15 if phone else 16, anchor="end")]
    columns = [2, 170, 272, 370] if phone else [2, 175, 440, 610, 836]
    headings = (["Pixels"] if phone else ["Scene", "Resolution"]) + ["Loop", "BVH", "Loop / BVH"]
    for i, (x, title) in enumerate(zip(columns, headings)):
        items.append(text(x, 61, title, "muted", 15 if phone else 16, 600,
                          "end" if i >= len(columns)-3 else "start"))
    for i, (scene, size, loop, tree, ratio) in enumerate(measurements()):
        y = 76 + i*41
        if phone:
            y += 36 * (1+i//2)
            if i % 2 == 0:
                items.extend([rule(f"M0 {y-35.5}h372"), text(2, y-11, scene, size=16, weight=600)])
        else:
            items.append(text(2, y+26, scene, size=16 if phone else 17, weight=600))
        items.extend([rule(f"M0 {y+.5}h{width}"), text(columns[-4], y+26, size, size=16 if phone else 17)])
        color = "verified" if float(ratio) > 1 else "bad" if float(ratio) < 1 else "ink"
        for x, v in zip(columns[-3:], [f"{loop:.5f}", f"{tree:.5f}", ratio+"×"]):
            last = x == columns[-1]
            items.append(text(x, y+26, v, color if last else "ink", 16 if phone else 17, 600 if last else 400,
                              "end", ' style="font-variant-numeric:tabular-nums"'))
    items.append(rule(f"M0 {y+41.5}h{width}"))
    save("benchmark" + ("-mobile" if phone else ""), width, y+43,
         "E119. Median times and speed relative to the loop baseline", items)


if __name__ == "__main__":
    identity()
    navigation()
    for phone in (False, True):
        example(phone)
        architecture(phone)
        verification(phone)
        benchmark(phone)
    for scene in ("stairs", "town"):
        render(scene)
