import { schedule, entry } from "../src/math.ts";
import test from "node:test";
import assert from "node:assert/strict";
import { stages, prefix, limit, blur } from "../src/math.ts";
test("launch sizes and overflow boundary", () => {
	for (const [n, sizes] of [
		[0, [1]],
		[1, [1]],
		[255, [1]],
		[256, [1]],
		[257, [2, 1]],
		[65536, [256, 1]],
		[65537, [257, 2, 1]],
		[16777216, [65536, 256, 1]],
		[16777217, [65537, 257, 2, 1]],
		[4294967296, [16777216, 65536, 256, 1]],
		[4294967297, [16777217, 65537, 257, 2, 1]],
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
test("barrier orders both stores before the read in either schedule", () => {
	for (const first of [true, false]) {
		const safe = schedule("barrier", first);
		assert.ok(safe.some((f) => f.state.includes("Waiting")));
		assert.ok(safe.slice(0, -1).every((f) => f.result === null));
		assert.equal(safe.at(-1).result, 14);
		const unsafe = schedule("unsafe", first);
		assert.equal(unsafe.at(-1).result, first ? 5 : 14);
		assert.deepEqual(unsafe.at(-1).slots, [5, 9]);
		const separate = schedule("independent", first).at(-1);
		assert.equal(separate.result, null);
		assert.deepEqual(separate.slots, [5, 9]);
	}
});
test("sum stays exact at the last partial chunk and at the grid limit", () => {
	for (const n of [0n, 255n, 257n, 65537n, limit - 1n, limit]) {
		for (const { count, width, inputs } of stages(n)) {
			const start = (count - 1n) * 256n;
			assert.ok(start <= inputs && inputs - start <= 256n);
			assert.ok(inputs * width >= n && (inputs - 1n) * width < n);
			assert.ok(prefix(start * width) <= prefix(n));
		}
	}
	assert.equal(prefix(limit), 32640n * 4294967168n);
});
