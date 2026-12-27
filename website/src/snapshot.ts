import { execFileSync } from "node:child_process";

// Read both the text and its location from the same immutable checkout.
const git = (...args: string[]) =>
	execFileSync("git", args, {
		cwd: "..",
		encoding: "utf8",
		maxBuffer: 8 * 1024 * 1024,
	});
export const rev = git("rev-parse", "HEAD").trim();
export const repo = "https://github.com/14c4/rattle-gpu";
const files = new Map(
	git("ls-tree", "-rt", rev)
		.trim()
		.split("\n")
		.map((line) => {
			const [info, path] = line.split("\t");
			return [path, info.split(" ")[1]];
		}),
);
export const read = (file: string) => git("show", rev + ":" + file);
export function url(path: string) {
	const [file] = path.split(/[?#]/);
	if (!files.has(file)) throw Error("Missing at " + rev + ": " + file);
	const target = path.replace(".md#L", ".md?plain=1#L");
	return repo + "/" + files.get(file) + "/" + rev + "/" + target;
}
export const evidence = read("docs/EVIDENCE.md").split("\n");
const claims = read("docs/CLAIMS.md").split("\n");
export const references = new Map<string, [string, string]>();
function index(lines: string[], path: string, pattern: RegExp) {
	lines.forEach((line, i) => {
		const match = line.match(pattern);
		if (!match) return;
		const id = match[1];
		if (references.has(id)) throw Error("Duplicate " + id);
		const label = match[2]
			.replace(/\*\*|\x60/g, "")
			.replaceAll("\\|", "|")
			.trim();
		const full = id.startsWith("E")
			? -1
			: lines.findIndex((l) => l.startsWith("### " + id + "."));
		const status = line
			.split(" | ")[2]
			?.replaceAll("**", "")
			.match(/^(open|assumed|shown|proven)\b/i)?.[0];
		references.set(id, [
			id.startsWith("E")
				? "Evidence record · " + label
				: "Claim register" + (status ? " · " + status : "") + " · " + label,
			url(path + "#L" + ((full < 0 ? i : full) + 1)),
		]);
	});
}
index(evidence, "docs/EVIDENCE.md", /^## (E\d+)\. (.*)/);
index(
	claims,
	"docs/CLAIMS.md",
	/^\| \[?([CPRT]\d+)(?:\]\(#[^)]+\))? \| (.*?) \| /,
);
export function reference(id: string) {
	const ref = references.get(id);
	if (!ref) throw Error("Missing " + id);
	return ref[1];
}
export function excerpt(id: number) {
	const start = Number(reference("E" + id).split("#L")[1]);
	const end = evidence.findIndex(
		(line, i) => i >= start && line.startsWith("## "),
	);
	return evidence.slice(start, end < 0 ? undefined : end);
}
const coverage = excerpt(149);
function pairs(key: string) {
	const row = coverage.find((line) => line.startsWith("| **" + key));
	const cells = Array.from(
		(row ?? "").matchAll(/(\d+) of (\d+)/g),
		(m) => m[0],
	);
	if (cells.length !== 2) throw Error("Review E149 " + key);
	return cells;
}
export const steps = pairs("1. Steps"),
	derived = pairs("2. Functions"),
	remaining = pairs("3. Of");
export const samples = excerpt(126).flatMap((line) => {
	const m = line.match(
		/^ {2}(optimized_f32|tree_proved), pixel (\d+) of (stairs|town): ([a-f0-9]{6}), as the CPU \((\d+) steps\)/,
	);
	return m
		? [
				{
					kernel: m[1],
					index: Number(m[2]),
					scene: m[3],
					rgb: m[4],
					steps: Number(m[5]),
				},
			]
		: [];
});
if (samples.length !== 6) throw Error("Review E126");
