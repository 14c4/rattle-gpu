#!/usr/bin/env python3
"""Checks that the links in README.md and docs/*.md lead somewhere: to a file of the repository, and to a heading that is there.

usage: docs.py [FOLDER]        (default: the repository; a second)

Links to other sites aren't tried, and nothing is said of whether the text is right.
"""
import glob
import os
import re
import sys
import urllib.parse

root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def without_code(text):
    text = re.sub(r"^( *)(```+|~~~+).*?^ *\2 *$", "", text, flags=re.M | re.S)
    return re.sub(r"(`+)(?!`).*?(?<!`)\1(?!`)", "", text)


def anchors(path):
    """What GitHub calls the headings of a file, and the names that it gives itself."""
    with open(path) as file:
        text = file.read()
    found, plain = set(), re.sub(r"^( *)(```+|~~~+).*?^ *\2 *$", "", text, flags=re.M | re.S)
    for heading in re.findall(r"^ {0,3}#{1,6}\s+(.*?)\s*#*\s*$", plain, re.M):
        heading = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", re.sub(r"<[^>]*>", "", heading))
        base = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        name, count = base, 0
        while name in found:
            count += 1
            name = f"{base}-{count}"
        found.add(name)
    return found | set(re.findall(r"""<[^>]+\s(?:id|name)=["']([^"']+)["']""", plain))


def links(text):
    text = without_code(text)
    found = re.findall(r"\]\(\s*<?([^)\s>]+)>?(?:\s+[\"'][^)]*)?\)", text) + re.findall(r"^ {0,3}\[[^\]]+\]:\s*<?(\S+?)>?\s*$", text, re.M)
    found += re.findall(r"""<[^>]*\s(?:href|src)=["']([^"']+)["']""", text)
    return found + [part.split()[0] for some in re.findall(r"""<[^>]*\ssrcset=["']([^"']+)["']""", text) for part in some.split(",")]


def problems(folder):
    wrong, count = [], 0
    for path in [f"{folder}/README.md", *sorted(glob.glob(f"{folder}/docs/*.md"))]:
        with open(path) as file:
            text = file.read()
        for link in links(text):
            if re.match(r"[a-z][a-z0-9+.-]*:|//", link, re.I):
                continue
            count += 1
            place, _, name = urllib.parse.unquote(link).partition("#")
            target = os.path.normpath(os.path.join(os.path.dirname(path), place)) if place else path
            if not os.path.realpath(target).startswith(os.path.realpath(folder) + os.sep) and os.path.realpath(target) != os.path.realpath(folder):
                wrong.append(f"{os.path.relpath(path, folder)}: {link} leads out of the repository")
            elif not os.path.exists(target):
                wrong.append(f"{os.path.relpath(path, folder)}: {link} isn't there")
            elif name and target.endswith(".md") and name.lower() not in anchors(target):
                wrong.append(f"{os.path.relpath(path, folder)}: {link} has no such heading")
    return wrong, count


def main():
    if len(sys.argv) > 2:
        sys.exit(__doc__)
    wrong, count = problems(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else root))
    print("".join(f"  {what}\n" for what in wrong) + f"docs: {count} links, " + (f"{len(wrong)} lead nowhere" if wrong else "all lead somewhere"))
    sys.exit(bool(wrong))


if __name__ == "__main__":
    main()
