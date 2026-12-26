import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import test from "node:test";
import assert from "node:assert/strict";
import { findings } from "../src/data.ts";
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
