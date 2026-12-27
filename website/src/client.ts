import { entry, pairs, schedule, weights } from "./math";
import { chunks, flow } from "./figures";
import { pages, terms, route, sitePath } from "./data";
import { blur, dot, prefix, stages, limit } from "./math";
const $ = <T extends HTMLElement = HTMLElement>(
	s: string,
	root: ParentNode = document,
) => root.querySelector<T>(s)!;
const all = (s: string, root: ParentNode = document) =>
	Array.from(root.querySelectorAll<HTMLElement>(s));
const input = (s: string) => $<HTMLInputElement>(s);
const theme = document.documentElement.dataset;
$("#theme").onclick = () => {
	localStorage.theme = theme.theme = theme.theme === "dark" ? "light" : "dark";
};
function menu(open: boolean) {
	$("nav").classList.toggle("open", open);
	if (open) $("nav [aria-current]").focus();
	else if ($("nav").contains(document.activeElement)) $("#menu").focus();
	$("#menu").setAttribute("aria-expanded", String(open));
}
$("#menu").onclick = () => menu(!$("nav").classList.contains("open"));
$("main").onclick = () => menu(false);
const dialog = $<HTMLDialogElement>("dialog");
const query = input("#query");
let sections: string[][] = [];
let loading = false;
const search = () => {
	const q = query.value.toLowerCase().trim();
	const results = [
		...pages.map((p, i) => [p[1], p.slice(2).join(" "), route(i)]),
		...terms.map(([t, d, i]) => [t, d, route(i)]),
		...(q ? sections : []),
	];
	$("#matches").replaceChildren();
	for (const [t, d, url] of results
		.filter(([t, d]) => (t + " " + d).toLowerCase().includes(q))
		.sort(
			(a, b) =>
				Number(b[0].toLowerCase() === q) - Number(a[0].toLowerCase() === q),
		)) {
		const a = document.createElement("a");
		a.href = url;
		const strong = document.createElement("strong");
		strong.textContent = t;
		const start = Math.max(0, d.toLowerCase().indexOf(q) - 60);
		a.append(
			strong,
			(start ? "…" : "") +
				d.slice(start, start + 180) +
				(d.length > start + 180 ? "…" : ""),
		);
		$("#matches").append(a);
	}
	if (!$("#matches").children.length)
		$("#matches").textContent = "No matching definitions or chapters.";
};
function openSearch(value = "") {
	if (!loading && !sections.length) {
		loading = true;
		fetch(sitePath("search.json"))
			.then((r) => r.json())
			.then((index) => {
				sections = index;
				search();
			})
			.catch(() => {
				/* Page and glossary search still work offline. */
			})
			.finally(() => (loading = false));
	}
	query.value = value;
	search();
	dialog.showModal();
	query.focus();
	query.select();
}
query.oninput = search;
query.onkeydown = (e) => {
	if (e.key === "Enter") {
		e.preventDefault();
		$("#matches a")?.click();
	}
};
$("#matches").onclick = (e) => {
	if ((e.target as Element).closest("a")) dialog.close();
};
$("#search").onclick = () => openSearch();
const tooltip = document.createElement("div");
tooltip.id = "term-definition";
tooltip.setAttribute("role", "tooltip");
tooltip.hidden = true;
document.body.append(tooltip);
let activeTerm: HTMLElement | undefined;
function hideDefinition() {
	activeTerm?.removeAttribute("aria-describedby");
	activeTerm = undefined;
	tooltip.hidden = true;
}
for (const el of all(".term")) {
	const definition = terms.find(([name]) => name === el.dataset.term)?.[1];
	if (!definition) continue;
	const show = () => {
		hideDefinition();
		activeTerm = el;
		tooltip.textContent = definition;
		tooltip.hidden = false;
		el.setAttribute("aria-describedby", tooltip.id);
		const rect = el.getBoundingClientRect();
		const left = rect.left + (rect.width - tooltip.offsetWidth) / 2;
		const rightLimit = document.documentElement.clientWidth - tooltip.offsetWidth - 12;
		tooltip.style.left = `${Math.max(12, Math.min(left, rightLimit))}px`;
		const above = rect.top - tooltip.offsetHeight - 8;
		tooltip.style.top = `${above >= $("header").getBoundingClientRect().bottom ? above : rect.bottom + 8}px`;
	};
	el.onmouseenter = el.onfocus = el.onclick = show;
	el.onmouseleave = el.onblur = () => {
		if (activeTerm === el) hideDefinition();
	};
}
window.addEventListener("scroll", hideDefinition);
window.addEventListener("resize", hideDefinition);
document.addEventListener("pointerdown", (e) => {
	if (e.target !== activeTerm) hideDefinition();
});
document.addEventListener("keydown", (e) => {
	if (e.key === "Escape") {
		hideDefinition();
		menu(false);
	}
	if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
		e.preventDefault();
		openSearch();
	}
});
function track() {
	const i = Math.max(
		0,
		all("h2").filter((h) => h.getBoundingClientRect().top < 150).length - 1,
	);
	all('aside a[href^="#"]').forEach((a, j) => {
		a.classList.toggle("current", j === i);
	});
}
track();
window.addEventListener("scroll", track);
function choices(box: HTMLElement, fn: (i: number) => void) {
	const buttons = all("button", box);
	buttons.forEach((b, i) => {
		b.onclick = () => {
			buttons.forEach((x) => {
				x.setAttribute("aria-pressed", String(x === b));
			});
			fn(i);
		};
	});
	fn(
		Math.max(
			0,
			buttons.findIndex((b) => b.getAttribute("aria-pressed") === "true"),
		),
	);
}
const page = document.body.dataset.page;
if ($("#pipeline")) {
	const details = [
		[
			"Rattle",
			"State what the function must return for each index. The contract connects code to a mathematical specification.",
			"kernels/double/src/main.rt",
		],
		[
			"MIR",
			"Rattle lowers the program into typed operations. Its verdict concerns this representation. The backend reads the program and finds reachable functions.",
			"rattle-ptx/src/program.rs",
		],
		[
			"PTX",
			"The emitter maps locals to registers or stack slots. One entry point computes the index and calls the kernel.",
			"rattle-ptx/src/emit.rs",
		],
		[
			"Proof",
			"With --proof the backend proposes an argument about this translation. AnTT checks it against the input MIR and exact output text.",
			"rattle-ptx/src/proof.rs",
		],
		[
			"Launch",
			"The host supplies addresses and a grid. A separate theorem connects completed threads to an output array under memory and driver assumptions.",
			"launch/thread/Model.antt",
		],
	];
	choices($("#pipeline").parentElement!, (i) => {
		const [name, d, f] = details[i];
		$("#pipeline").innerHTML =
			flow(["Rattle", "MIR", "PTX", "Proof", "Launch"], i) +
			"<strong>" +
			name +
			"</strong> " +
			d +
			'<p><a href="' +
			$("#pipeline").dataset.root +
			f +
			'">' +
			f +
			" ↗</a></p>";
	});
}
if (page === "compilation")
	choices($("figure"), (i) => {
		all("[data-op]").forEach((x) => {
			x.classList.toggle("lit", Number(x.dataset.op) === i);
		});
		$("#mapping").textContent = [
			"Read the factor 2 from memory. %rd1 holds its address, %r1 receives 2, and %r0 holds the supplied index 21.",
			"Keep the values 2 and 21, but widen each from 32 to 64 bits so even the largest possible product fits. %rd3 and %rd4 receive them.",
			"Multiply 2 by 21. The MIR writes 42 to local 2. PTX first puts the product in %rd11. The proof must account for that temporary.",
			"Return the same 42 to the caller. PTX copies %rd11 into %rd2 for local 2, then writes it to the return parameter.",
		][i];
	});
if (page === "validation") {
	const update = () => {
		const a = input("main input").value,
			b = input("main label:nth-of-type(2) input").value;
		$("#mutation").innerHTML = [a, b].every(
			(v) => /^\d{1,10}$/.test(v) && Number(v) < 2 ** 32,
		)
			? "<pre>mul.lo.u64 %rd11, %rd3, %rd4;  → " +
				BigInt(a) * BigInt(b) +
				"\nadd.u64    %rd11, %rd3, %rd4;  → " +
				(BigInt(a) + BigInt(b)) +
				"</pre>" +
				(BigInt(a) * BigInt(b) === BigInt(a) + BigInt(b)
					? "The test misses the change."
					: "This input distinguishes the programs.")
			: "Use whole numbers from 0 to 4294967295.";
	};
	$("main").oninput = update;
	update();
	choices(
		$(".choices"),
		(i) =>
			($("#verdict").textContent = [
				"Accepted · Four declarations, no holes. Both the file and refinement checks passed.",
				"Refused · The proof still prints multiplication. Its text no longer matches the PTX.",
				"Refused · The texts now agree on addition. The checker cannot establish the required product, so accepts_claims fails to reduce to true.",
			][i]),
	);
}
const fmt = (n: bigint) => n.toLocaleString("en-US");
if (page === "reductions") {
	const size = input("main input"),
		thread = input("main label:nth-of-type(2) input");
	let index = 0;
	function draw() {
		const steps = $("#steps"),
			out = $("#chunk");
		if (!/^\d{1,13}$/.test(size.value) || BigInt(size.value) > limit) {
			steps.textContent = "Enter 0 through " + fmt(limit) + " bytes.";
			out.textContent = "";
			return;
		}
		const n = BigInt(size.value),
			plan = stages(n);
		const { width, count, inputs, threads } = plan[index];
		steps.innerHTML = plan
			.map(
				({ inputs, count }, j) =>
					'<button aria-pressed="' +
					(index === j) +
					'">' +
					(j + 1) +
					" · sum_" +
					(j ? "words" : "bytes") +
					"<b>" +
					fmt(inputs) +
					" → " +
					fmt(count) +
					`</b><span class="buffer" aria-hidden="true"><i style="width:${(100 * Math.log2(Number(inputs) + 1)) / Math.log2(Number(n || 1n) + 1)}%"></i><i style="width:${(100 * Math.log2(Number(count) + 1)) / Math.log2(Number(n || 1n) + 1)}%"></i></span></button>`,
			)
			.join("");
		all("button", steps).forEach((b, j) => {
			b.onclick = () => {
				index = j;
				thread.value = "0";
				draw();
				all("button", steps)[j].focus();
			};
		});
		if (!/^\d{1,10}$/.test(thread.value) || BigInt(thread.value) >= count) {
			out.textContent = "Choose thread 0 through " + fmt(count - 1n);
			return;
		}
		const i = BigInt(thread.value),
			start = i * 256n,
			end = start + 256n < inputs ? start + 256n : inputs;
		const part = (p: bigint) => prefix(p * width > n ? n : p * width);
		const sample = Array.from({ length: Number(end - start) }, (_, k) =>
			fmt(part(start + BigInt(k + 1)) - part(start + BigInt(k))),
		);
		const view =
			sample.length > 8
				? [...sample.slice(0, 5), "…", ...sample.slice(-2)]
				: sample;
		out.innerHTML =
			"<small>Buffer total " +
			fmt(prefix(n)) +
			" · Launch " +
			(index + 1) +
			" / " +
			plan.length +
			" · " +
			fmt(threads / 128n) +
			" blocks × 128 threads</small>" +
			fmt(count) +
			" active · " +
			fmt(threads - count) +
			" outside the count" +
			chunks(count, i, inputs) +
			'<div class="flow"><span>' +
			(view.join("  ") || "∅") +
			"</span>↓ Thread " +
			fmt(i) +
			" · [" +
			fmt(start) +
			", " +
			fmt(end) +
			") · " +
			fmt(end - start) +
			" of 256<span>Buffer " +
			(index + 1) +
			" [" +
			fmt(i) +
			"] = " +
			fmt(part(end) - part(start)) +
			"</span></div>Final sum <b>" +
			fmt(prefix(n)) +
			"</b>";
	}
	function reset() {
		thread.value = "0";
		index = 0;
		draw();
	}
	choices($(".choices"), (i) => {
		size.value = String([0, 256, 257, 65537, limit][i]);
		reset();
	});
	size.oninput = () => {
		all(".choices button").forEach((x) => {
			x.setAttribute("aria-pressed", "false");
		});
		reset();
	};
	thread.oninput = draw;
}
function point(
	c: HTMLCanvasElement,
	x: number,
	y: number,
	fn: (x: number, y: number) => void,
) {
	function move(a: number, b: number) {
		x = Math.max(0, Math.min(c.width - 1, a));
		y = Math.max(0, Math.min(c.height - 1, b));
		fn(x, y);
	}
	c.onpointermove = c.onpointerdown = (e) => {
		const r = c.getBoundingClientRect();
		move(
			Math.floor(((e.clientX - r.left) * c.width) / r.width),
			Math.floor(((e.clientY - r.top) * c.height) / r.height),
		);
	};
	c.onkeydown = (e) => {
		if (!e.key.startsWith("Arrow")) return;
		e.preventDefault();
		move(
			x + Number(e.key === "ArrowRight") - Number(e.key === "ArrowLeft"),
			y + Number(e.key === "ArrowDown") - Number(e.key === "ArrowUp"),
		);
	};
	move(x, y);
	return () => move(x, y);
}
function mark(ctx: CanvasRenderingContext2D, x: number, y: number, w: number) {
	ctx.strokeStyle = "#151515";
	ctx.lineWidth = w > 2 ? 3 : 1;
	ctx.strokeRect(x - w / 2, y - w / 2, w, w);
	ctx.strokeStyle = "white";
	ctx.lineWidth = w > 2 ? 1 : 0.35;
	ctx.strokeRect(x - w / 2, y - w / 2, w, w);
}
if ($(".inspect")) {
	const c = $<HTMLCanvasElement>("canvas"),
		ctx = c.getContext("2d")!,
		lens = $<HTMLCanvasElement>(".lens canvas").getContext("2d")!;
	const img = new Image();
	img.onload = () =>
		point(c, 190, 112, (x, y) => {
			ctx.drawImage(img, 0, 0);
			const [r, g, b] = ctx.getImageData(x, y, 1, 1).data;
			lens.imageSmoothingEnabled = false;
			lens.clearRect(0, 0, 135, 135);
			lens.drawImage(img, x - 7, y - 7, 15, 15, 0, 0, 135, 135);
			mark(lens, 67.5, 67.5, 9);
			mark(ctx, x + 0.5, y + 0.5, 11);
			$(".lens output").innerHTML =
				"<small>Pixel (x, y)</small>" +
				x +
				", " +
				y +
				"<small>Thread index</small>" +
				(320 * y + x) +
				(page === "ray-tracer"
					? `<small>Block · position</small>${Math.floor((320 * y + x) / 128)} · ${(320 * y + x) % 128}`
					: "") +
				'<small>RGB</small><span style="background:rgb(' +
				[r, g, b] +
				')"></span>' +
				[r, g, b].join(" ");
		});
	choices($(".choices"), (i) => {
		img.src = i ? sitePath("town.png") : sitePath("stairs.png");
	});
}
if (page === "ray-tracer") {
	choices(
		$("#samples").parentElement!.querySelector<HTMLElement>(".choices")!,
		(i) => {
			all("#samples > div").forEach((el, j) => {
				el.hidden = i !== j;
			});
		},
	);
	const angle = input("main input");
	angle.oninput = () => {
		const m = Number(angle.value) / 100;
		const boxes = [-62, 62];
		let visited = 0;
		let first = Infinity,
			hit = -1;
		const shapes = boxes
			.map((y, i) => {
				const visit =
					Math.min(170 * m, 460 * m) <= y + 42 &&
					Math.max(170 * m, 460 * m) >= y - 42;
				if (visit) visited++;
				return (
					'<g transform="translate(40 114)" stroke="' +
					(visit ? "var(--accent)" : "var(--muted)") +
					'" fill="none"><rect x="170" y="' +
					(y - 42) +
					'" width="290" height="84" stroke-dasharray="5 4"/>' +
					[212, 308, 405]
						.map((x, j) => {
							const cy = y + (j - 1) * 12,
								r = 23,
								d = (1 + m * m) * r * r - (m * x - cy) ** 2,
								t = (x + m * cy - Math.sqrt(d)) / (1 + m * m);
							if (visit && t < first) {
								first = t;
								hit = 3 * i + j;
							}
							return (
								'<circle cx="' +
								x +
								'" cy="' +
								cy +
								'" r="' +
								r +
								'" fill="var(--line)"/>'
							);
						})
						.join("") +
					"</g>"
				);
			})
			.join("");
		const end = Math.min(first, 510, 112 / Math.abs(m));
		$("#rays").innerHTML =
			shapes +
			'<path d="M40 114l' +
			end +
			" " +
			m * end +
			'" stroke="var(--accent)" stroke-width="2"/><circle cx="40" cy="114" r="6" fill="currentColor"/><circle cx="' +
			(40 + end) +
			'" cy="' +
			(114 + m * end) +
			'" r="5" fill="var(--accent)"/>';
		$("#rays").parentElement!.querySelector("output")!.textContent =
			(hit < 0
				? "No surface hit."
				: "First hit in the " + (hit < 3 ? "upper" : "lower") + " group.") +
			` ${visited} of 2 boxes crossed. Test ${visited * 3} of 6 circles. Skip gray boxes.`;
	};
	angle.dispatchEvent(new Event("input"));
}
if (page === "blur") {
	const test = blur([0, 0, 0, 1], 2);
	choices(
		$("#round").parentElement!,
		(i) =>
			($("#round").textContent = i
				? "(11 + 8) ÷ 16 → 1, then (11 × 1 + 8) ÷ 16 → " + test.twice[3]
				: "(11 × 11 + 128) ÷ 256 → " + test.once[3]),
	);
	const img = new Image();
	img.onload = () => {
		const c = $<HTMLCanvasElement>("#blur"),
			ctx = c.getContext("2d")!,
			slider = input("main input");
		ctx.drawImage(img, -155, -130);
		const frame = ctx.getImageData(0, 0, 96, 60),
			a = Array.from({ length: 5760 }, (_, i) =>
				Math.round(
					(frame.data[i * 4] + frame.data[i * 4 + 1] + frame.data[i * 4 + 2]) /
						3,
				),
			);
		const data = blur(a, 96);
		let stage = 2;
		const draw = point(c, 51, 32, (x, y) => {
			const i = y * 96 + x,
				split = Number(slider.value) * 0.96;
			a.forEach((v, k) => {
				const shade =
					k % 96 < split
						? v
						: stage === 0
							? data.rows[k] / 16
							: stage === 1
								? dot(data.column(k)) / 256
								: data.once[k];
				frame.data.fill(shade, k * 4, k * 4 + 3);
			});
			ctx.putImageData(frame, 0, 0);
			ctx.fillStyle = "#ff813e";
			ctx.fillRect(split, 0, 0.5, 60);
			mark(ctx, x + 0.5, y + 0.5, 1.5);
			const col = data.column(i);
			$("main output").innerHTML =
				"<small>Pixel (" +
				x +
				", " +
				y +
				") · row weights → sum × column weight</small>" +
				'<div class="window">' +
				col
					.map(
						(sum, j) =>
							data
								.window(a, 96 * Math.max(0, Math.min(59, y + j - 2)) + x)
								.map((v, k) => {
									const weight = weights[k];
									return `<span style="--amount:${weight * 5}%">${v}<i>×${weight}</i></span>`;
								})
								.join("") + `<b>${sum}<i>×${weights[j]}</i></b>`,
					)
					.join("") +
				"</div>Column · " +
				col.map((v, j) => weights[j] + "×" + v).join(" + ") +
				" = " +
				dot(col) +
				"<br>Final · floor((" +
				dot(col) +
				" + 128) / 256) = <b>" +
				data.once[i] +
				"</b>";
		});
		slider.oninput = draw;
		choices($(".choices"), (i) => {
			stage = i;
			draw();
		});
	};
	img.src = sitePath("stairs.png");
}
if (page === "trust")
	choices($("figure"), (i) =>
		all("figure section").forEach((s, j) => {
			s.hidden = i !== j;
		}),
	);
if (page === "results")
	choices($(".choices"), (i) =>
		all("[data-category]").forEach((s) => {
			s.hidden =
				i > 0 && s.dataset.category !== ["", "Tests", "Proofs", "Timing"][i];
		}),
	);
if ($("#chart")) {
	const chart = $("#chart"),
		times = chart.dataset.times!.split(",");
	choices(
		chart.parentElement!,
		(i) =>
			(chart.innerHTML = [0, 2]
				.map((k) => {
					const pair = times.slice(i * 4 + k, i * 4 + k + 2);
					return (
						"<small>" +
						(k ? "320 × 240" : "64 × 48") +
						"</small>" +
						pair
							.map(
								(t, j) =>
									'<div class="bar">' +
									(j ? "BVH" : "Loop") +
									'<div><span style="width:' +
									(100 * Number(t)) / Math.max(...pair.map(Number)) +
									'%"></span></div>' +
									t +
									"</div>",
							)
							.join("")
					);
				})
				.join("")),
	);
}
if ($("#filter"))
	input("#filter").oninput = () => {
		all("[data-word]").forEach((s) => {
			s.hidden = !s
				.textContent!.toLowerCase()
				.includes(input("#filter").value.toLowerCase());
		});
		$("#empty").hidden = !!$("[data-word]:not([hidden])");
	};

if (page === "future-work") {
	let mode: Parameters<typeof schedule>[0] = "barrier",
		first = true,
		step = 0;
	const next = $<HTMLButtonElement>("#advance");
	function draw() {
		const frames = schedule(mode, first);
		const { local, slots, state, active, detail, result } = frames[step];
		const last = step === frames.length - 1;
		const shared = mode !== "independent";
		const barrier =
			state[0] === "Waiting"
				? "1 of 2 waiting"
				: state[1] === "Done"
					? "both released"
					: "0 of 2 waiting";
		const gate =
			mode === "barrier"
				? `Barrier · ${barrier}`
				: shared
					? "No barrier"
					: "Separate outputs";
		$("#threads").innerHTML = `<div class="lanes">${pairs
			.map(
				(values, t) => `
			<div class="lane ${active === t ? "active" : ""}" data-state="${state[t]}">
				<strong>T${t}</strong> ${state[t]}
				<div>${values.join(" + ")} = ${local[t] ?? "?"}</div>
				<small>${shared ? "Shared slot" : "Output"} ${t}</small>
				<b>${!shared && state[t] !== "Done" ? "—" : slots[t]}</b>
			</div>`,
			)
			.join("")}</div>
			<div class="gate">${gate}${shared ? " · Saved sum " + (result ?? "—") : ""}</div>`;
		const outcome = !shared
			? "A later launch can now add 5 + 9 = 14."
			: result !== 14
				? "Too late. T0 already saved 5. The sum should be 14."
				: mode === "unsafe"
					? "Correct by chance. Try “T0 runs first”."
					: "Both writes preceded the read. The sum is 14.";
		$("#event").textContent = detail + (last ? " " + outcome : "");
		$("#progress").textContent = `Step ${step} of ${frames.length - 1}`;
		next.textContent = last ? "Replay" : "Next step";
		next.onclick = () => {
			step = last ? 0 : step + 1;
			draw();
		};
	}
	function reset() {
		step = 0;
		draw();
	}
	$("#restart").onclick = reset;
	choices($("#mode"), (i) => {
		mode = (["independent", "barrier", "unsafe"] as const)[i];
		reset();
	});
	choices($("#order"), (i) => {
		first = i === 0;
		reset();
	});
}
if (page === "architecture") {
	choices($("#architecture").parentElement!, (i) => {
		const rows = i
			? [
					["Contract", "Rattle proves a property of the original MIR."],
					[
						"Derivation",
						"For f32, the original and optimized MIR still need a complete connection.",
					],
					[
						"Refinement",
						"AnTT checks the emitted proof against the backend input and complete PTX file.",
					],
					[
						"Launch",
						"For f64, a thread result and disjoint writes give a picture under the launch model.",
					],
					[
						"Host",
						"The result reaches the caller if success implies the launcher kept its promise.",
					],
				]
			: [
					[
						"Source",
						"Rattle lowers the function and its contract to MIR and proof obligations.",
					],
					[
						"MIR",
						"The verdict supplies the original program. The f64 backend reads it directly.",
					],
					[
						"f32 only",
						"The optimizer writes new MIR for the loop and tree renderers.",
					],
					[
						"PTX",
						"rattle-ptx emits instructions, an entry and a separate proof candidate.",
					],
					[
						"Device",
						"The driver compiles PTX to machine code. The GPU executes it. Both are trusted.",
					],
				];
		$("#architecture").innerHTML =
			`<ol class="path">${rows.map(([a, b]) => `<li><strong>${a}</strong><span>${b}</span></li>`).join("")}</ol>`;
	});
	const count = input("#count"),
		lane = input("#lane");
	function renderEntry() {
		const n = Number(count.value),
			i = Number(lane.value);
		const thread = entry(n, i);
		const grid = [0, 1]
			.map((block) => {
				const width = Math.max(0, Math.min(128, n - block * 128));
				return `<div>Block ${block} · ${width === 0 ? "absent" : width + " active"}<div class="threads" style="--active:${(width / 128) * 100}%">${block === thread.block ? `<i style="left:${((thread.lane + 0.5) / 128) * 100}%"></i>` : ""}</div></div>`;
			})
			.join("");
		const result = thread.active
			? `Store 8 bytes at offset ${thread.offset}.`
			: thread.launched
				? "This thread branches to the end without writing."
				: "This block is outside the grid. No thread starts here.";
		$("#entry").innerHTML =
			`<strong>${n} outputs · index ${i}</strong><div class="grid">${grid}</div><code>${thread.block} × 128 + ${thread.lane} = ${i}</code><p>${result}</p>`;
	}
	count.oninput = lane.oninput = renderEntry;
	renderEntry();
}
