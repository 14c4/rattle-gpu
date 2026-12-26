// These figures describe data dependencies, not a trace of a particular launch.
export function flow(labels: string[], active: number) {
	const positions = [
		[55, 44],
		[211, 44],
		[370, 44],
		[370, 139],
		[528, 44],
	];
	return `<svg class="pipeline" viewBox="0 0 584 184" role="img" aria-label="Rattle produces MIR, the backend writes PTX for launch, and a separate check compares MIR to PTX">
 <defs><marker id="tip" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0L8 4L0 8Z" fill="var(--muted)"/></marker></defs>
 <g fill="none" stroke="var(--muted)" stroke-width="1.6" marker-end="url(#tip)">
 <path d="M106 44H156"/><path d="M262 44H315"/><path d="M421 44H473"/>
 <path d="M211 68V129Q211 139 221 139H315"/><path d="M370 68V113"/>
 </g>
 ${positions.map(([x, y], j) => `<g transform="translate(${x} ${y})" class="${j === active ? "selected" : ""}"><rect x="-50" y="-22" width="100" height="44" rx="3"/><text y="6" text-anchor="middle">${labels[j]}</text></g>`).join("")}
 <text x="427" y="145">AnTT checks</text></svg>`;
}
export function chunks(count: bigint, active: bigint, inputs: bigint) {
	const ids =
		count <= 3n
			? Array.from({ length: Number(count) }, (_, i) => BigInt(i))
			: [
					0n,
					active === 0n ? 1n : active === count - 1n ? active - 1n : active,
					count - 1n,
				];
	return `<svg class="chunks" viewBox="0 0 600 147" role="img" aria-label="Selected thread and sample chunks, one output per thread">${ids
		.map((i, k) => {
			const x = 300 + (k - (ids.length - 1) / 2) * 195;
			const size = (i + 1n) * 256n <= inputs ? 256n : inputs - i * 256n;
			return `<g transform="translate(${x} 5)" class="${i === active ? "selected" : ""}">
 <path d="M-73 32L0 66L73 32M0 88V115" fill="none" stroke="currentColor"/>
 <rect x="-77" width="154" height="33"/><text y="22" text-anchor="middle">${size} ${size === 1n ? "input" : "inputs"}</text>
 <rect x="-83" y="57" width="166" height="34" rx="17"/><text y="80" text-anchor="middle">T${i}</text>
 <rect x="-24" y="113" height="24" width="48"/><text y="131" text-anchor="middle">Σ</text>
 ${k > 0 && ids[k - 1] + 1n < i ? '<text x="-98" y="19" text-anchor="middle">…</text>' : ""}</g>`;
		})
		.join("")}</svg>`;
}
