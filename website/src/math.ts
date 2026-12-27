export const limit = 2n ** 40n - 2n ** 15n;
export function stages(size: bigint) {
	if (size < 0n || size > limit) throw RangeError("Outside M13 design");
	const result = [];
	let inputs = size,
		width = 1n;
	do {
		const count = inputs === 0n ? 1n : (inputs + 255n) / 256n;
		result.push({
			inputs,
			width,
			count,
			threads: ((count + 127n) / 128n) * 128n,
		});
		inputs = count;
		width *= 256n;
	} while (inputs > 1n);
	return result;
}
// byte i = i modulo 256. A complete period sums to 32640.
export function prefix(n: bigint) {
	const r = n % 256n;
	return (n / 256n) * 32640n + (r * (r - 1n)) / 2n;
}
export const weights = [1, 4, 6, 4, 1];
export const dot = (values: number[]) =>
	values.reduce((s, v, i) => s + weights[i] * v, 0);
export function blur(a: number[], w: number) {
	const h = a.length / w;
	function window(data: number[], i: number, vertical = false) {
		const p = vertical ? Math.floor(i / w) : i % w;
		return weights.map(
			(_, j) =>
				data[
					i +
						(Math.max(0, Math.min((vertical ? h : w) - 1, p + j - 2)) - p) *
							(vertical ? w : 1)
				],
		);
	}
	const rows = a.map((_, i) => dot(window(a, i)));
	const column = (i: number) => window(rows, i, true);
	const rounded = (n: number) => Math.floor((n + 8) / 16);
	return {
		rows,
		column,
		window,
		once: rows.map((_, i) => Math.floor((dot(column(i)) + 128) / 256)),
		twice: rows.map((_, i) => rounded(dot(column(i).map(rounded)))),
	};
}

export function entry(count: number, index: number) {
	const block = Math.floor(index / 128);
	const lane = index % 128;
	const active = index < count;
	return {
		block,
		lane,
		active,
		offset: active ? index * 8 : null,
		launched: block < Math.ceil(count / 128),
	};
}

// Illustrative sequential interleaving. Each thread computes one private sum.
// All writes are immediately visible here, even without a barrier.
export const pairs = [
	[2, 3],
	[4, 5],
];
export function schedule(
	mode: "independent" | "barrier" | "unsafe",
	first: boolean,
) {
	const shared = mode !== "independent";
	const slots = [0, 0];
	const local: (number | null)[] = [null, null];
	const state = ["Ready", "Ready"];
	let result: number | null = null;
	function frame(active: number, detail: string) {
		return {
			active,
			detail,
			state: [...state],
			slots: [...slots],
			local: [...local],
			result,
		};
	}
	const frames = [
		frame(
			-1,
			shared
				? "Both shared slots start at zero. T0 will read them once."
				: "Each thread will write its own output. A later launch can add the two.",
		),
	];
	function compute(t: number) {
		const [a, b] = pairs[t];
		local[t] = a + b;
		state[t] = "Computed";
		frames.push(
			frame(t, `T${t} computes ${a} + ${b} = ${local[t]} privately.`),
		);
	}
	function publish(t: number) {
		slots[t] = local[t]!;
		state[t] = !shared || (t === 1 && mode === "unsafe") ? "Done" : "Stored";
		frames.push(
			frame(
				t,
				`T${t} writes ${slots[t]} to ${shared ? "shared slot" : "output"} ${t}.`,
			),
		);
	}
	function arrive(t: number) {
		if (t === 0) {
			state[t] = "Waiting";
			frames.push(
				frame(t, "T0 reaches the barrier. It cannot read until T1 arrives."),
			);
		} else {
			state[0] = "Ready to read";
			state[1] = "Done";
			frames.push(
				frame(
					t,
					"T1 arrives. The barrier releases both threads. T0 can now read both writes.",
				),
			);
		}
	}
	function read() {
		result = slots[0] + slots[1];
		state[0] = "Done";
		frames.push(
			frame(0, `T0 reads ${slots[0]} + ${slots[1]} and saves ${result}.`),
		);
	}
	compute(0);
	if (!first) compute(1);
	publish(0);
	if (first && mode === "unsafe") read();
	if (first && mode === "barrier") arrive(0);
	if (first) compute(1);
	publish(1);
	if (mode === "barrier") {
		if (!first) arrive(0);
		arrive(1);
	}
	if (shared && !(first && mode === "unsafe")) read();
	return frames;
}
