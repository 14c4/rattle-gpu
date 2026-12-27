import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import test from "node:test";
import assert from "node:assert/strict";
import { pages, terms, findings } from "../src/data.ts";
const read = (path) => readFileSync("../" + path, "utf8");
test("bundled assets match docs", () => {
	for (const name of [
		"stairs.png",
		"town.png",
		"mark-light.svg",
		"mark-dark.svg",
	]) {
		assert.ok(
			readFileSync("public/" + name).equals(
				readFileSync("../docs/assets/" + name),
			),
			name,
		);
	}
});
test("evidence records exist exactly once", () => {
	const lines = read("docs/EVIDENCE.md").split("\n");
	for (const { record } of findings)
		assert.equal(
			lines.filter((l) => l.startsWith("## E" + record + ".")).length,
			1,
		);
});
test("review changed evidence before publishing", () => {
	for (const line of readFileSync("sources.sha256", "utf8")
		.trim()
		.split("\n")) {
		const [digest, file] = line.split("  ");
		assert.equal(
			createHash("sha256").update(readFileSync(file)).digest("hex"),
			digest,
			file + " changed. Review the article and regenerate sources.sha256.",
		);
	}
});

test("article and control palette contrast", () => {
	const css = readFileSync("src/style.css", "utf8");
	const luminance = (hex) => {
		const [r, g, b] = hex
			.match(/../g)
			.map((v) => Number.parseInt(v, 16) / 255)
			.map((x) => (x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4));
		return 0.2126 * r + 0.7152 * g + 0.0722 * b;
	};
	for (const block of css.split("}").slice(0, 2)) {
		const palette = Object.fromEntries(
			Array.from(block.matchAll(/--(\w+):\s*#([a-f0-9]{6})/g), (m) => [
				m[1],
				luminance(m[2]),
			]),
		);
		for (const fg of ["fg", "text", "accent", "muted", "alt"])
			for (const bg of ["bg", "surface"]) {
				const a = palette[fg],
					b = palette[bg];
				assert.ok(
					(Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05) >= 4.5,
					fg + " on " + bg,
				);
			}
	}
});
import {
	references,
	reference,
	url,
	rev,
	derived,
	samples,
} from "../src/snapshot.ts";
test("stable routes and contextual destinations", () => {
	assert.deepEqual(
		pages.map((p) => p[0]),
		[
			"",
			"compilation",
			"validation",
			"ray-tracer",
			"reductions",
			"blur",
			"trust",
			"results",
			"architecture",
			"future-work",
			"reproduce",
			"glossary",
		],
	);
	for (const [term, , i] of terms) assert.ok(pages[i], term);
	assert.equal(new Set(terms.map(([t]) => t)).size, terms.length);
});
test("references resolve to the correct records in the checkout", () => {
	const e = read("docs/EVIDENCE.md").split("\n");
	const c = read("docs/CLAIMS.md").split("\n");
	const ids = [
		...e.flatMap((l) => l.match(/^## (E\d+)\./)?.[1] ?? []),
		...c.flatMap((l) => l.match(/^\| \[?([CPRT]\d+)\b/)?.[1] ?? []),
	];
	assert.deepEqual([...references.keys()], ids);
	for (const id of ids) {
		const [, path, line] = reference(id).match(
			/\/docs\/(CLAIMS|EVIDENCE)\.md\?plain=1#L(\d+)$/,
		);
		assert.ok(reference(id).includes("/blob/" + rev + "/"));
		if (id.startsWith("E")) {
			assert.equal(path, "EVIDENCE");
			assert.ok(e[line - 1].startsWith("## " + id + "."));
		} else {
			assert.equal(path, "CLAIMS");
			assert.equal(c[line - 1].match(/[CPRT]\d+/)[0], id);
			if (c.some((l) => l.startsWith("### " + id + ".")))
				assert.ok(c[line - 1].startsWith("### " + id + "."));
		}
	}
	assert.throws(() => reference("E999999"));
	assert.throws(() => reference("P999999"));
	assert.throws(() => url("docs/missing.md"));
});
test("coverage in the evidence agrees with the claim register", () => {
	const claims = read("docs/CLAIMS.md");
	const p18 = claims.split("\n").find((l) => l.startsWith("| P18 |"));
	for (const pair of derived)
		assert.ok(p18.includes(pair.replace("of ", "of the ")));
	assert.equal(read("golden/pixel_proofs.txt").match(/^proved\t/gm).length, 88);
	for (const k of ["optimized_f32", "tree_proved"])
		assert.equal(samples.filter((s) => s.kernel === k).length, 3);
});
