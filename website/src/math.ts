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
