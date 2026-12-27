"""Tests of what a pull request gets, for run.py: the shell in the workflows, changes.py on real merges, and docs.py."""
import gzip
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import zipfile

sys.dont_write_bytecode = True
import changes
import docs
import gate
import proofs
import stand_in

COMMIT = "a" * 40
ENDS = ("failure", "cancelled", "skipped", "")
PROOFS = 'CHANGES_TRIED = {"y": 1}\nHEAVY = {*CHANGES_TRIED, "x"}\nPROOFS = [("x", 1)] + [(name, 2) for name in ("y", "z")]\n'
TABLE = "a\tbackend\t-\tone\nb\tf32\ta\ttwo\n"


def script(text):
    """The first script of several lines in a part of a workflow."""
    return re.sub(r"^ {10}", "", text.split("run: |\n")[1], flags=re.M)


def workflows(say, texts):
    suite, push, pull = texts["suite.yml"], texts["check.yml"], texts["pull_request.yml"]
    groups = sorted({group for group, _, _ in gate.table().values()})
    inputs = suite.split("    outputs:\n")[0]
    say("the matrix has the groups of checks.tsv", sorted(re.findall(r'"([\w-]+)"', re.search(r"'all' && '\[(.*?)\]'", suite)[1])) == groups)
    say("the matrix has the two halves of refinement", re.findall(r'"([\w-]+)"', re.search(r"'refinement' && '\[(.*?)\]'", suite)[1]) == gate.TOGETHER["refinement"])
    say("a run by hand can have each group", sorted(re.search(r"options: \[(.*?)\]", push)[1].split(", ")) == sorted(["all", *gate.TOGETHER, *groups]))
    say("a pull request asks for nothing less than all", "uses: ./.github/workflows/suite.yml\n\n" in pull and re.findall(r"with:\n +(.*)", pull) == ["fetch-depth: 2"]
        and inputs.count("        default: all\n") == 1 and inputs.count("        default: true\n") == 1 and "      fresh:" in inputs and inputs.count("        default: false\n") == 1)
    used = [word for text in texts.values() for word in re.findall(r"uses: (\S+)", text)]
    say("each action is named by its commit", used and all(word.startswith("./.github/workflows/") or re.fullmatch(r"actions/[\w/-]+@[0-9a-f]{40}", word) for word in used))
    say("one group's failure doesn't stop the others", "fail-fast: false" in suite)
    last, job = suite.split("\n  gate:\n")[1], pull.split("\n  check:\n")[1]
    say("the gate always runs, after all jobs", last.startswith("    needs: [prepare, checks]\n    if: always()\n"))
    say("only the gate says that the commit passed", suite.count("verified=$GITHUB_SHA") == 1 and "verified=$GITHUB_SHA $MODE $GROUP" in last)
    say("`check` always runs, after all jobs", job.startswith("    needs: [changes, docs, suite]\n    if: always()\n"))
    say("the suite runs unless the answer is a clear `docs`", "    if: ${{ !cancelled() && needs.changes.outputs.kind != 'docs' }}\n    uses: ./.github/workflows/suite.yml" in pull)

    say("no test in the deciding scripts is one that `bash -e` goes on after", not any(re.search(r"^\s*\[ .*(&&|\|\|)", script(part), re.M) for part in (last, job, texts["weekly.yml"].split("\n  all:\n")[1])))

    weekly = texts["weekly.yml"]
    with open(f"{gate.root}/scripts/weekly.sh") as file:
        known = re.findall(r"1(\w+)", re.search(r"^  (1.*)\) ;;$", file.read(), re.M)[1])
    say("the weekly run has every part of weekly.sh", known == re.search(r"part: \[(.*)\]", weekly)[1].split(", ") and len(known) > 1)
    with tempfile.TemporaryDirectory() as place:
        # What is downloaded for the launch's proof is another file than it should be, and git and cp do nothing.
        for tool, text in {"curl": "#!/bin/sh\necho something else > bazel\n", "git": "#!/bin/sh\nmkdir -p source\n", "cp": "#!/bin/sh\n", "bash": '#!/bin/sh\nexec /bin/bash "$@"\n'}.items():
            stand_in.write(f"{place}/bin/{tool}", text)
        with open(f"{gate.root}/scripts/weekly.sh") as file:
            text = re.sub(r"(?s)\npart=\$\{1:-\}.*", "\nif strictly library; then echo WENT ON; else echo STOPPED; fi\n", file.read())
        done = subprocess.run(["bash", "-c", text, f"{place}/scripts/weekly.sh"], cwd=place, capture_output=True, text=True,
                              env={**os.environ, "PATH": f"{place}/bin:{os.environ['PATH']}", "WEEKLY_WORK": f"{place}/work", "HOME": place})
        say("the weekly run stops at a download with another checksum", "bazel: FAILED" in done.stdout and "STOPPED" in done.stdout and not os.path.isdir(f"{place}/work/link/source/rattle/gpu/plain_gpu"))
        with open(f"{gate.root}/scripts/weekly.sh") as file:
            text = re.sub(r"(?s)\npart=\$\{1:-\}.*", "\nif strictly sums_tools; then echo WENT ON; else echo STOPPED; fi\n", file.read())
        done = subprocess.run(["bash", "-c", text, f"{place}/scripts/weekly.sh"], cwd=place, capture_output=True, text=True,
                              env={**os.environ, "PATH": f"{place}/bin:{os.environ['PATH']}", "WEEKLY_WORK": f"{place}/work", "HOME": place})
        say("and so it does for the sum's proof", "bazel: FAILED" in done.stdout and "STOPPED" in done.stdout and "WENT ON" not in done.stdout)
    all_of_it = weekly.split("\n  all:\n")[1]
    say("the weekly run's last job always runs", "    needs: [clean, parts]\n    if: always()\n" in all_of_it)

    def weekly_passes(clean="success", parts="success", verified=f"{COMMIT} full all"):
        given = {"CLEAN": clean, "PARTS": parts, "VERIFIED": verified, "GITHUB_SHA": COMMIT}
        return subprocess.run(["bash", "-e", "-c", script(all_of_it)], env={**os.environ, **given}, capture_output=True).returncode == 0

    say("the weekly run is green if all passed", weekly_passes())
    for end in ENDS:
        say(f"the weekly run is red if a part or check.sh is `{end}`", not weekly_passes(parts=end) and not weekly_passes(clean=end))
    say("the weekly run is red if check.sh ran for another commit, or quick", not weekly_passes(verified="") and not weekly_passes(verified=f"{COMMIT} quick all"))

    def is_green(changed="success", kind="code", docs="skipped", suite="success", verified=f"{COMMIT} full all"):
        given = {"CHANGES": changed, "KIND": kind, "DOCS": docs, "SUITE": suite, "VERIFIED": verified, "GITHUB_SHA": COMMIT, "GITHUB_STEP_SUMMARY": "/dev/null"}
        return subprocess.run(["bash", "-e", "-c", script(job)], env={**os.environ, **given}, capture_output=True).returncode == 0

    say("`check` is green if all checks passed for this commit", is_green())
    say("`check` is green for docs whose links are right", is_green(kind="docs", docs="success", suite="skipped", verified=""))
    for what, given in [
        *((f"the suite is `{end}`", {"suite": end}) for end in ENDS),
        *((f"the suite is `{end}` and has no word for the commit", {"suite": end, "verified": ""}) for end in ("success", *ENDS)),
        *((f"the job that looks at the changes is `{end}`", {"changed": end}) for end in ENDS),
        *((f"only docs change and their job is `{end}`", {"kind": "docs", "docs": end, "suite": "skipped", "verified": ""}) for end in ENDS),
        ("the suite passed for another commit", {"verified": f"{'b' * 40} full all"}),
        ("the suite ran without --full", {"verified": f"{COMMIT} quick all"}),
        ("the suite ran for one group", {"verified": f"{COMMIT} full backend"}),
        ("the suite was skipped and the kind isn't known", {"kind": "", "docs": "success", "suite": "skipped", "verified": ""}),
        ("the suite was skipped for code", {"docs": "success", "suite": "skipped", "verified": ""}),
        ("only docs change and yet the suite failed", {"kind": "docs", "docs": "success", "suite": "failure"}),
    ]:
        say(f"`check` is red if {what}", not is_green(**given))

    def opens(prepared="success", checked="success", judge=0):
        """The gate's own step, with a stand-in for gate.py. It may say that the commit passed only if it passes."""
        with tempfile.TemporaryDirectory() as place:
            stand_in.write(f"{place}/python3", f"#!/bin/sh\nexit {judge}\n")
            given = {"PATH": f"{place}:{os.environ['PATH']}", "PREPARED": prepared, "CHECKED": checked, "MODE": "full", "GROUP": "all", "GITHUB_SHA": COMMIT,
                     "GITHUB_STEP_SUMMARY": "/dev/null", "GITHUB_OUTPUT": f"{place}/output"}
            done = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", script(last)], capture_output=True, env={**os.environ, **given})
            said = ""
            if os.path.exists(f"{place}/output"):
                with open(f"{place}/output") as file:
                    said = file.read()
            assert said == (f"verified={COMMIT} full all\n" if done.returncode == 0 else ""), said
            return done.returncode == 0

    say("the gate's step passes", opens())
    say("the gate's step fails with gate.py", not opens(judge=1))
    for end in ENDS:
        say(f"the gate's step fails if the checks are `{end}`, whatever results there are", not opens(checked=end))
        say(f"the gate's step fails if the preparation is `{end}`", not opens(prepared=end))


class Merge:
    """A repository whose last commit merges a branch, as GitHub makes it for a pull request."""

    def __init__(self, place):
        self.place = place
        self.git("init", "-q", "-b", "main")
        for name, text in {"README.md": "# A\n", "docs/A.md": "one\ntwo\nthree\n", "docs/assets/build.py": "", "src/a.rs": "a\n", changes.TABLE: TABLE, proofs.SOURCE: PROOFS}.items():
            self.write(name, text)
        self.commit("base")
        self.git("checkout", "-q", "-b", "work")

    def git(self, *words):
        return subprocess.run(["git", "-c", "user.name=a", "-c", "user.email=a@example.com", *words], cwd=self.place, check=True, capture_output=True, text=True).stdout.strip()

    def write(self, name, text="new\n"):
        os.makedirs(os.path.dirname(f"{self.place}/{name}"), exist_ok=True)
        with open(f"{self.place}/{name}", "w") as file:
            file.write(text)

    def commit(self, what):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", what)

    def merge(self):
        """Merges the work, after main has moved too. Gives the merge and the head."""
        self.commit("work")
        head = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "main")
        self.write("main/other.rs")
        self.commit("main has moved")
        self.git("merge", "-q", "--no-ff", "--no-edit", "work")
        return self.git("rev-parse", "HEAD"), head


def kind(edit, head=None, merge=None, shallow=False):
    with tempfile.TemporaryDirectory() as place:
        repository = Merge(place)
        edit(repository)
        merged, own = repository.merge()
        if shallow:
            repository.git("clone", "-q", "--depth", "1", f"file://{place}", f"{place}/shallow")
            place = f"{place}/shallow"
        try:
            return "docs" if changes.is_docs(changes.changed(merged if merge is None else merge, own if head is None else head, place)) else "code"
        except (OSError, ValueError):
            return "unknown"


def edited(*names):
    return lambda repository: [repository.write(name) for name in names]


def moved(old, new):
    return lambda repository: repository.git("mv", old, new)


def deleted(repository):
    os.remove(f"{repository.place}/docs/A.md")


def linked(repository):
    deleted(repository)
    os.symlink("../src/a.rs", f"{repository.place}/docs/A.md")


def made_a_program(repository):
    os.chmod(f"{repository.place}/docs/A.md", 0o755)


def flags(table, *names, source=PROOFS):
    """The summary and the warnings, if a pull request makes this of the list of checks and edits these files."""
    with tempfile.TemporaryDirectory() as place:
        repository = Merge(place)
        edited(*names)(repository)
        if table is None:
            os.remove(f"{place}/{changes.TABLE}")
        else:
            repository.write(changes.TABLE, table)
        repository.write(proofs.SOURCE, source)
        merge, head = repository.merge()
        lines, warnings = changes.report(changes.changed(merge, head, place), place)
        return "\n".join(lines), warnings


def kinds(say):
    say("only links: a doc is edited", kind(edited("docs/A.md")) == "docs")
    say("only links: a doc is added, and README.md edited", kind(edited("docs/B.md", "README.md")) == "docs")
    for what, edit in {
        "a doc and code": edited("docs/A.md", "src/a.rs"), "code": edited("src/a.rs"), "a README elsewhere": edited("src/README.md"), "a picture": edited("docs/assets/a.svg"),
        "a script in docs/": edited("docs/build.py"), "a path that only ends like a doc's": edited("src/docs/A.md"), "a name with a line break": edited("docs/A.md\nx.md"),
        "nothing": edited(), "a doc is deleted": deleted, "a doc is renamed": moved("docs/A.md", "docs/C.md"), "code is renamed to a doc": moved("src/a.rs", "docs/C.md"),
        "a doc becomes a link": linked, "a doc becomes a program": made_a_program, "the workflows": edited(".github/workflows/check.yml"), "AGENTS.md": edited("AGENTS.md"),
    }.items():
        say(f"every check: {what}", kind(edit) == "code")
    for what, given in {"another head than the event's": {"head": "b" * 40}, "another commit than the event's": {"merge": "b" * 40}, "the event has no commits": {"head": "", "merge": ""},
                        "the parents aren't there": {"shallow": True}}.items():
        say(f"every check: {what}", kind(edited("docs/A.md"), **given) == "unknown")

    said, warnings = flags(TABLE)
    say("no flag if the checks stay", not warnings and not said)
    said, warnings = flags("a\tbackend\t-\tone\n")
    say("a removed check is flagged", "**removed:** `b` (f32): two" in said and "1 check is removed or renamed" in warnings[0])
    said, warnings = flags("a\tbackend\t-\tone\nc\tf32\ta\ttwo\n")
    say("a renamed check is flagged", "**renamed:** `b` is now `c`" in said and len(warnings) == 1)
    said, warnings = flags("a\tbackend\t-\tone\nc\tf32\ta\tthree\n")
    say("a check with another name and title counts as removed, and one as added", "**removed:** `b`" in said and "added: `c`" in said and len(warnings) == 1)
    said, warnings = flags("a\tbackend\t-\tone\nb\tmodel\t-\ttwo\nc\tf32\t-\tthree\n")
    say("a moved check and a new one are named", "`b`, group: f32 → model" in said and "`b`, needs: a → nothing" in said and "added: `c`" in said and not warnings)
    for what, table in {"is gone": None, "can't be read": "a backend\n"}.items():
        said, warnings = flags(table)
        say(f"a list of checks that {what} is flagged", "isn't known" in said and len(warnings) == 1)
    said, warnings = flags(TABLE, source=PROOFS.replace('"z"', ''))
    say("a proof that is taken out is flagged", "their names: `z`" in said and "1 proof is removed" in warnings[0])
    said, warnings = flags(TABLE, source=PROOFS.replace('"z"', '"z", "w"'))
    say("a new proof isn't", not warnings)
    for source in ("PROOFS = []\n", "PROOFS = open('x')\n", "PROOFS = (\n", ""):
        said, warnings = flags(TABLE, source=source)
        say(f"a list of proofs that can't be read is flagged: {source.strip() or 'none'}", "Whether proofs were removed isn't known" in said and len(warnings) == 1)
    said, _ = flags(TABLE, "tests/a.py", "scripts/check.sh", "src/b.rs")
    say("files that decide whether it passes are named", "`tests/a.py`" in said and "`scripts/check.sh`" in said and "src/b.rs" not in said)
    said, _ = flags(TABLE, "tests/a\n::warning::b.py")
    say("one with a line break is named in one line", "`tests/a\\n::warning::b.py`" in said)


def files(say):
    """scripts/same_files.py on a folder that a check made again."""
    def fine(edit):
        with tempfile.TemporaryDirectory() as place:
            repository = Merge(place)
            os.makedirs(f"{place}/gpu")
            for name, data in (("a.gz", gzip.compress(b"a world" * 99, 9, mtime=0)), ("b.ptx", b"a kernel")):
                with open(f"{place}/gpu/{name}", "wb") as file:
                    file.write(data)
            repository.commit("files")
            edit(f"{place}/gpu")
            code = subprocess.run([sys.executable, f"{gate.root}/scripts/same_files.py", "gpu"], cwd=place, capture_output=True).returncode
            return code == 0, repository.git("status", "--short")

    def written(name, data):
        def edit(place):
            with open(f"{place}/{name}", "wb") as file:
                file.write(data)
        return edit

    say("made files: the same", fine(lambda place: None) == (True, ""))
    say("made files: the same, packed in another way, and then the committed one is back", fine(written("a.gz", gzip.compress(b"a world" * 99, 1, mtime=5))) == (True, ""))
    for what, edit in {"another content": written("a.gz", gzip.compress(b"a wurld" * 99, 9, mtime=0)), "a .gz file that isn't one": written("a.gz", b"?"), "another text": written("b.ptx", b"a kernel."),
                       "one more": written("c.ptx", b""), "one less": lambda place: os.remove(f"{place}/b.ptx")}.items():
        say(f"made files: {what} is found", fine(edit)[0] is False)


def downloads(say):
    """from_wheel of scripts/setup.sh, with a stand-in for curl: only the very file that is named gets installed."""
    with open(f"{gate.root}/scripts/setup.sh") as file:
        text = file.read()
    functions = "\n".join(re.search(rf"^{name}\(\) (?:{{.*?^}}$|{{[^\n]*}}$)", text, re.M | re.S)[0] for name in ("die", "fetch", "from_wheel"))

    def installed(tool=b"a tool", wheel_sum=None, tool_sum=None, before=None):
        with tempfile.TemporaryDirectory() as place:
            with zipfile.ZipFile(f"{place}/served", "w") as wheel:
                wheel.writestr("bin/tool", tool)
            with open(f"{place}/served", "rb") as file:
                real = hashlib.sha256(file.read()).hexdigest()
            stand_in.write(f"{place}/bin/curl", f'#!/bin/bash\necho asked >> {place}/asked\nwhile [ "$1" != -o ]; do shift; done\ncp {place}/served "$2"\n')
            if before is not None:
                stand_in.write(f"{place}/tool", before)
            done = subprocess.run(["bash", "-euo", "pipefail", "-c", f"{functions}\nfrom_wheel {place}/tool {tool_sum or hashlib.sha256(b'a tool').hexdigest()} a.whl {wheel_sum or real} bin/tool"],
                                  capture_output=True, env={**os.environ, "PATH": f"{place}/bin:{os.environ['PATH']}"})
            there = None
            if os.path.exists(f"{place}/tool"):
                with open(f"{place}/tool", "rb") as file:
                    there = file.read()
            return done.returncode == 0, there, os.path.exists(f"{place}/asked")

    retry = re.search(r"^downloading\(\) {.*?^}$", text, re.M | re.S)[0]

    def tries(says, passes_at):
        """Whether a command that fails with this message until its Nth run passes, and how often it ran."""
        with tempfile.TemporaryDirectory() as place:
            stand_in.write(f"{place}/it", f"#!/bin/bash\necho >> {place}/runs\n[ $(wc -l < {place}/runs) = {passes_at} ] || {{ echo '{says}' >&2; exit 1; }}\n")
            code = subprocess.run(["bash", "-euo", "pipefail", "-c", f"{retry}\ndownloading {place}/log {place}/it || exit 1"], capture_output=True, env={**os.environ, "PAUSE": "0"}).returncode
            with open(f"{place}/runs") as file:
                return code == 0, len(file.readlines())

    say("setup.sh tries again if a server is busy", tries("GET returned 503 Backend.max_conn reached", 2) == (True, 2))
    say("setup.sh gives up after three times", tries("GET returned 503 Backend.max_conn reached", 9) == (False, 3))
    say("setup.sh doesn't try again for another failure", tries("ERROR: a rule is wrong", 2) == (False, 1))
    say("setup.sh doesn't try again for a file that isn't there", tries("GET returned 404 Not Found", 2) == (False, 1))
    say("setup.sh installs a tool", installed() == (True, b"a tool", True))
    say("setup.sh leaves the right tool as it is, and downloads nothing", installed(before="a tool") == (True, b"a tool", False))
    say("setup.sh replaces another tool in its place", installed(before="another") == (True, b"a tool", True))
    say("setup.sh stops at another wheel", installed(wheel_sum="0" * 64) == (False, None, True))
    say("setup.sh stops at another tool in the wheel", installed(tool=b"another") == (False, None, True))
    say("setup.sh asks nobody else for a checksum", "pypi.org/pypi" not in text and "digests" not in text)


def headings(say):
    other = "# Other\n\n## E1. The `first` one, *again* (M1)\n\n## Twice\n\n## Twice\n\n```\n# not a heading\n```\n"
    with tempfile.TemporaryDirectory() as place:
        os.makedirs(f"{place}/docs/assets")
        for name, text in (("docs/assets/a.svg", ""), ("docs/B.md", other)):
            with open(f"{place}/{name}", "w") as file:
                file.write(text)

        def wrong(text):
            with open(f"{place}/README.md", "w") as file:
                file.write(text + "\n")
            return len(docs.problems(place)[0])

        say("links that are right", wrong("# Top\n[a](docs/B.md) [b](docs/B.md#e1-the-first-one-again-m1) [c](#top) [d](docs/B.md#twice-1) [e](https://example.com/x#y) [f](docs/assets)\n"
                                          '<img src="docs/assets/a.svg"> `[g](nowhere)`\n\n```\n[h](nowhere)\n```\n\n[i]: docs/B.md') == 0)
        for what, text in {"a file": "[a](docs/C.md)", "a heading": "[a](docs/B.md#e2)", "a heading in code": "[a](docs/B.md#not-a-heading)", "a heading of its own": "[a](#nowhere)",
                           "a third of two": "[a](docs/B.md#twice-2)", "a picture": '<img src="docs/assets/b.svg">', "a place outside": "[a](../../etc/passwd)", "a reference": "[a]: docs/C.md",
                           "one of a set of pictures": '<source srcset="docs/assets/a.svg 1x, docs/assets/b.svg 2x">'}.items():
            say(f"a link that leads nowhere: {what}", wrong(text) == 1)
