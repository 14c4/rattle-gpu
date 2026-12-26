import { entry } from "../src/math.ts";
import test from "node:test";
import assert from "node:assert/strict";
import { stages, prefix, limit, blur } from "../src/math.ts";
test("launch sizes and overflow boundary", () => {
	for (const [n, sizes] of [
		[0, [1]],
		[1, [1]],
		[256, [1]],
		[257, [2, 1]],
		[65536, [256, 1]],
		[65537, [257, 2, 1]],
		[limit, [4294967168, 16777216, 65536, 256, 1]],
	]) {
		const plan = stages(BigInt(n));
		assert.deepEqual(
			plan.map((s) => Number(s.count)),
			sizes,
		);
		assert.ok(
			plan.every((s) => s.threads % 128n === 0n && s.threads < 2n ** 32n),
		);
	}
	assert.throws(() => stages(limit + 1n));
	assert.throws(() => stages(-1n));
});
test("partial sums agree with a direct implementation", () => {
	let sum = 0n;
	for (let i = 0; i < 66000; i++) {
		assert.equal(prefix(BigInt(i)), sum);
		sum += BigInt(i % 256);
	}
});
test("M12 rounding and boundary clamping", () => {
	const { once, twice } = blur([0, 0, 0, 1], 2);
	assert.equal(once[3], 0);
	assert.equal(twice[3], 1);
	for (let w = 1; w <= 8; w++)
		for (let h = 1; h <= 8; h++) {
			const a = Array.from({ length: w * h }, (_, i) => (i * 73 + 39) % 256);
			const weight = [1, 4, 6, 4, 1];
			const expected = a.map((_, i) => {
				let sum = 0;
				for (let j = -2; j <= 2; j++)
					for (let k = -2; k <= 2; k++) {
						const x = Math.max(0, Math.min(w - 1, (i % w) + j)),
							y = Math.max(0, Math.min(h - 1, Math.floor(i / w) + k));
						sum += a[y * w + x] * weight[j + 2] * weight[k + 2];
					}
				return Math.floor((sum + 128) / 256);
			});
			assert.deepEqual(blur(a, w).once, expected);
		}
});

test("entry wrapper distinguishes absent, inactive and active threads", () => {
	for (let count = 1; count <= 256; count++) {
		const threads = Array.from({ length: 256 }, (_, i) => entry(count, i));
		assert.equal(
			threads.filter((t) => t.launched).length,
			128 * Math.ceil(count / 128),
		);
		const active = threads.filter((t) => t.active);
		assert.equal(active.length, count);
		assert.ok(
			active.every(
				(t, i) => t.block * 128 + t.lane === i && t.offset === 8 * i,
			),
		);
		assert.ok(threads.slice(count).every((t) => t.offset === null));
	}
});
