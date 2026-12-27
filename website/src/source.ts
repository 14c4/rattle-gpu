import { weights, limit } from "./math";
import { renderToString } from "katex";
import { findings, terms, route, pages } from "./data";
import {
	repo,
	rev,
	read,
	url,
	reference,
	excerpt,
	samples,
	derived,
	steps,
	remaining,
} from "./snapshot";
export { repo, rev };
const esc = (s: string) =>
	s.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
const link = (path: string, label = path) =>
	'<a href="' + url(path) + '">' + label + "</a>";
const claim = (id: string) => '<a href="' + reference(id) + '">' + id + "</a>";
const record = (id: number) => claim("E" + id);
const M = (s: string) => renderToString(s, { throwOnError: true });
const term = (name: string, label = name.toLowerCase()) =>
	'<button class="term" data-term="' +
	name +
	'">' +
	(["ABI", "Rattle", "AnTT", "MIR", "PTX", "BVH"].includes(name)
		? name
		: label) +
	"</button>";
const select = (items: string[], active = 0) =>
	'<div class="choices">' +
	items
		.map(
			(s, i) =>
				'<button aria-pressed="' + (i === active) + '">' + s + "</button>",
		)
		.join("") +
	"</div>";
const box = (label: string, body: string, caption = "") =>
	'<figure><div class="label">' +
	label +
	"</div>" +
	body +
	(caption ? "<figcaption>" + caption + "</figcaption>" : "") +
	"</figure>";
const file = "golden/proved/double.ptx";
const walk = "docs/WALKTHROUGH.md";
const source = "kernels/double/src/main.rt";
const mir = read("website/fixtures/double.mir.txt").trim().split("\n").slice(4);
if (mir.length !== 5 || !mir[3].includes("Binary(Mul(Strict)"))
	throw Error("Review the MIR fixture");
const ptx = read(file).split("\n").slice(13, 21);
const proof = read(walk).split("body = [")[1].trim().split("\n").slice(0, 8);
if (!ptx[5].includes("mul.lo.u64") || !proof[5].includes("mul_lo"))
	throw Error("Review double");
const tint = (s: string) =>
	esc(s).replace(
		/(\b(?:Assign|Return|Cast|Binary|Load|Copy|Mul|pub|fn|ensures|as|ld[.\w]*|cvt[.\w]*|mul[.\w]*|mov[.\w]*|st[.\w]*|u32|u64)\b)|(%\w+|\b\d+\b)/g,
		(_, a, b) => (a ? "<b>" + a + "</b>" : "<i>" + b + "</i>"),
	);
const program = (lines: string[], ids: number[]) =>
	"<pre>" +
	lines
		.map(
			(s, i) => '<span data-op="' + ids[i] + '">' + tint(s.trim()) + "</span>",
		)
		.join("\n") +
	"</pre>";
const image = (intro = false) =>
	box(
		"Pixel inspector",
		select(["Stairs", "Town"], intro ? 0 : 1) +
			'<div class="inspect"><canvas width="320" height="240" tabindex="0" aria-label="Rendered scene. Use arrow keys to select a pixel."></canvas><div class="lens"><canvas width="135" height="135" aria-hidden="true"></canvas><output></output></div></div>',
		"Point, tap or use the arrow keys. Saved 320 × 240 CPU reference images · " +
			record(119) +
			" · " +
			link("docs/assets/build.py", "Image source"),
	);
const observations = box(
	"Recorded pixels · 64 × 48",
	select(["Stairs 558", "Stairs 2285", "Stairs 1700", "Town 1700"]) +
		'<div id="samples">' +
		["stairs558", "stairs2285", "stairs1700", "town1700"]
			.map((key, i) => {
				const rows = samples.filter((s) => s.scene + s.index === key);
				const { index, rgb } = rows[0];
				if (rows.some((r) => r.rgb !== rgb))
					throw Error("Review pixel colors in E126");
				return `<div ${i ? "hidden" : ""}><small>Pixel (${index % 64}, ${Math.floor(index / 64)}) · RGB #${rgb}</small>${rows.map((r) => `<div class="sample"><code>${r.kernel}</code> ${r.steps.toLocaleString("en-US")} steps</div>`).join("")}</div>`;
			})
			.join("") +
		"</div>",
	"PTX simulator instructions for a whole pixel at 289 paths. Each color matched the CPU. These runs use a smaller grid than the image above. " +
		record(126) +
		" · " +
		link("tests/f32_pixels/run.py", "Method"),
);
const paths = ["Source", "MIR", "PTX", "Proof", "Launch"];
const pipeline = box(
	"Compilation and verification",
	select(paths) +
		'<output id="pipeline" data-root="' +
		repo +
		"/blob/" +
		rev +
		'/"></output>',
	"Select a stage to follow one kernel. " +
		link("docs/DESIGN.md", "Design notes"),
);
const matrix = (path: string) =>
	read(path)
		.split("\n")
		.filter((l) => /^\| (\*\*|[0-3] \|)/.test(l))
		.map((l) =>
			l
				.split("|")
				.slice(1, -1)
				.map((s) =>
					esc(s.trim().replaceAll("**", "")).replace(
						/`([^`]+)`/g,
						"<code>$1</code>",
					),
				),
		);
const trust = matrix("docs/TRUST.md");
const nodes: [string, string, string, string][] = [
	[
		"Contract",
		"What the contract asks for",
		"gpu/specs",
		"A weak requirement can permit the wrong picture.",
	],
	[
		"Rattle",
		"Rattle's verdict",
		"scripts/prove.py",
		"The linked pixel proofs recheck the terms behind P13–P15 independently of the verdict.",
	],
	[
		"MIR",
		"The file of MIR",
		"tools/mirdump",
		"Swapping files could disconnect the contract from the compiled program.",
	],
	[
		"Optimizer",
		"The optimizer",
		"tools/mir_optimize",
		"A bad rewrite could change an f32 result before translation.",
	],
	[
		"PTX generation",
		"rattle-ptx",
		"rattle-ptx/src/emit.rs",
		"An unsupported translation may write the wrong instruction.",
	],
	[
		"Generated proof",
		"rattle-ptx",
		"rattle-ptx/src/proof.rs",
		"The emitted witness may give the wrong register. The checker must catch this.",
	],
	[
		"AnTT",
		"AnTT's main kernel",
		"docs/TRUST.md#the-logic",
		"An unsound core could accept a false statement.",
	],
	[
		"PTX semantics",
		"PTX's semantics",
		"refinement/src/Machine.antt",
		"The model could disagree with the device about an instruction.",
	],
	[
		"Launch model",
		"A launch",
		"launch/thread/Model.antt",
		"Aliasing outputs could let threads interfere.",
	],
	[
		"Host launcher",
		"The launcher",
		"launcher/pixel_launch.c",
		"A wrong argument address can change what every thread reads.",
	],
	[
		"Stack",
		"The stack:",
		"golden/pixel.ptx",
		"A failed address check can trap before a store.",
	],
	[
		"Several launches",
		"Several launches",
		"launch/chain/Chain.antt",
		"A later launch could read stale partial sums.",
	],
	[
		"Sum launcher",
		"The launcher of the sum",
		"launcher/sum_launch.c",
		"Reading the wrong buffer could discard part of the sum.",
	],
	[
		"Assembler",
		"CUDA's host API",
		"scripts/check.sh",
		"ptxas could translate a loop incorrectly.",
	],
	[
		"Driver",
		"CUDA's host API",
		"launcher/gpu_run.c",
		"The driver may compile different machine code or start the wrong grid.",
	],
	[
		"Physical GPU",
		"CUDA's host API",
		"tests/gpu_model",
		"An instruction could behave differently on another architecture.",
	],
];
const dependencies: Record<string, string> = {
	Contract: "Meaning of the returned picture",
	Rattle: "Contract claims that rely on a compiler verdict",
	MIR: "Agreement between the proved input and the translation",
	Optimizer:
		"Transferring the original f32 contracts to the optimized programs",
	"PTX generation":
		"Unchecked translations rely on the emitter. Checked ones rely on the theorem and identity check",
	"Generated proof": "Acceptance of a translation requires a valid witness",
	AnTT: "Validity of the checked deductions",
	"PTX semantics": "Applying any PTX theorem to hardware",
	"Launch model": "From individual calls to a grid of pixels (P14)",
	"Host launcher": "From a successful return to the picture (P15)",
	"Sum launcher": "From a successful return to the sum (P22)",
	"Several launches": "The final sum across grids (P19–P22)",
	Stack: "Execution without a trap (C30, C33)",
};
const diagram = box(
	"Dependencies of the results",
	nodes
		.map(
			([name], i) =>
				([0, 4, 8, 13].includes(i)
					? "<small>" +
						(
							{
								0: "01 · Specification and input",
								4: "02 · Translation and checking",
								8: "03 · Execution conditions",
								13: "04 · NVIDIA toolchain and hardware",
							} as Record<number, string>
						)[i] +
						"</small>"
					: "") +
				'<button aria-pressed="' +
				(i === 0) +
				'">' +
				name +
				"</button>",
		)
		.join("") +
		nodes
			.map(([name, i, f, why], j) => {
				const row = trust.find(([label]) => label.startsWith(i));
				if (!row) throw Error("Missing trust entry: " + i);
				const [subject, p, t, a] =
					row.length === 3 ? [row[0], "–", row[1], row[2]] : row;
				if (!a) throw Error("Review TRUST table " + i);
				return (
					"<section " +
					(j ? "hidden" : "") +
					"><small>What depends on this</small><strong>" +
					(dependencies[name] ?? "Physical execution of the loaded program") +
					"</strong><p>" +
					subject +
					"</p><dl><dt>Proved</dt><dd>" +
					p +
					"</dd><dt>Tested</dt><dd>" +
					t +
					"</dd><dt>Assumed</dt><dd>" +
					a +
					"</dd></dl>" +
					why +
					"<p>" +
					link(f) +
					"</p></section>"
				);
			})
			.join(""),
	"Renderer and reduction assumptions. The optimizer applies to the f32 paths. A dash means no entry in " +
		link("docs/TRUST.md") +
		". See " +
		claim("P15") +
		" and " +
		record(81) +
		".",
);
const timing = excerpt(119)
	.filter((s) => /^ {2}(loop|tree_proved) +\d/.test(s))
	.slice(0, 8)
	.map((s) => s.trim().split(/ +/)[1]);
if (
	timing.join() !==
	"0.01294,0.01560,0.03930,0.03917,8.65491,0.11578,16.29582,0.48845"
)
	throw Error("Review E119");
const chart = box(
	"Median seconds per render",
	select(["Stairs", "Town"], 1) +
		'<div id="chart" data-times="' +
		timing.join() +
		'"></div>',
	"Each pair shares a linear scale. RTX 4080 SUPER · driver 621.47 · 289 paths per pixel · five rounds, one start and four runs per kernel in each. " +
		record(119) +
		" · " +
		link("experiments/bvh_speed/README.md", "Protocol"),
);
const code = (s: string) => '<pre class="shell">' + esc(s) + "</pre>";
const table = (rows: string[][]) =>
	"<table>" +
	rows
		.map(
			(row, i) =>
				"<tr>" +
				row
					.map((value, j) => {
						if (row.length === 3 && i === 0)
							return '<th scope="col">' + value + "</th>";
						return j === 0
							? '<th scope="row">' + value + "</th>"
							: "<td>" + value + "</td>";
					})
					.join("") +
				"</tr>",
		)
		.join("") +
	"</table>";
const cooperation = box(
	"Teaching model · sum 2 + 3 + 4 + 5",
	`<div id="mode">${select(["Independent", "Barrier", "No barrier"], 1)}</div>
	<div id="order"><small>Execution order</small>${select(["T0 runs first", "Interleaved"])}</div>
	<div id="threads"></div>
	<output id="event"></output>
	<div class="controls"><button id="advance">Next step</button><button id="restart">Reset</button><span id="progress"></span></div>`,
	"One action at a time, with immediately visible writes. This browser model illustrates a research question. It omits PTX’s weaker memory behavior. No proof checker, PTX simulator or GPU runs here.",
);
const results: typeof findings = [
	{
		category: "Proofs",
		title: "From one pixel to a grid",
		body: `AnTT checks all 88 original f64 functions (${claim("C24")}) and the entry (${claim("C34")}). A completed launch under the model leaves a permitted color at each pixel. The weekly run checked the linked theorem, including the conditional host result. ${claim("P14")} · ${claim("P15")}`,
		record: 153,
	},
	{
		category: "Proofs",
		title: "How far optimization is checked",
		body: `The f32 loop has ${steps[0]} steps checked and ${derived[0]} functions derived with their inlined dependencies. For the tree the counts are ${steps[1]} and ${derived[1]}. Among functions remaining after optimization the counts are ${remaining[0]} and ${remaining[1]}. Neither root is covered. ${claim("P18")} requires matching functions and types, x86-64 layout and nesting depth of at least 32.`,
		record: 149,
	},
	{
		category: "Proofs",
		title: "One sum across up to five launches",
		body: `The combined check joined both kernel proofs to the sum with no axioms and rejected swapped proofs. The host theorem still assumes that a successful return means the launcher kept its promise, including completion of each launch. ${claim("P21")} · ${claim("P22")} · ${record(164)}`,
		record: 165,
	},
	{
		category: "Tests",
		title: "All 81 sums matched the CPU",
		body: "One RTX 4080 SUPER with driver 621.47, from the empty slice to 4,294,967,297 bytes. The largest case needed five launches. The run used an archive whose relevant files matched b12e613. It did not exercise the maximum permitted length.",
		record: 166,
	},
	{
		category: "Tests",
		title: "One fewer path per pixel",
		body: `The simulator matched the CPU for three pixels per optimized f32 kernel. A change from 289 to 288 paths passed PTX validation against the altered MIR. Pixel 558 on stairs caught it, while 2285 missed it. Neither f64 trigonometric fallback ran in the sample. ${claim("C48")}`,
		record: 126,
	},
	{
		category: "Tests",
		title: "Which kernel did the proof cover?",
		body: "A valid translation of half could be labeled add. The new identity check rejected that substitution and accepted the expected name and MIR identifier for each covered entry.",
		record: 190,
	},
	{
		category: "Proofs",
		title: "The two blur kernels",
		body: `Both complete files have single-thread proofs. The list theorem establishes the rounded filter. The handoff between launches remains open. ${claim("C46")} · ${claim("C47")} · ${record(180)}`,
		record: 181,
	},
	...findings.map((f) => ({
		...f,
		body: f.body.replace(/\b[CPRT]\d+\b/g, claim),
	})),
];
const here = (i: number) =>
	'<a href="' + route(i) + '">' + pages[i][1] + " →</a>";
const input = (label: string, v: number) =>
	"<label>" + label + ' <input inputmode="numeric" value="' + v + '"></label>';
export const articles: [string, string][][] = [
	[
		[
			"A program for each pixel",
			`A ray tracer builds a picture by following light paths through a scene. This one assigns a pixel to each ${term("Thread")}. Each active thread runs the same function, called a ${term("Kernel")}, with the same scene and a different index. Select a pixel to find its index and color.${image(true)}`,
		],
		[
			"What gets checked",
			`In ${term("Rattle")}, a programmer can state a ${term("Contract")} for a function, such as “return the product of these inputs.” For a proved function, Rattle establishes that promise about its intermediate program, called ${term("MIR")}. This repository supplies the backend that translates MIR to ${term("PTX")}, the instructions NVIDIA tools accept.${pipeline}For supported kernels, the backend also writes a proposed proof that the instructions behave as the MIR allows. ${term("AnTT")}, a separate proof assistant, checks the argument. Checking one input program and its translation this way is called ${term("Translation validation")}. A new translation needs a fresh check. ${claim("C12")}`,
		],
		[
			"What a promise covers",
			`A picture can look right even when a few pixels are wrong. An arithmetic mistake can be harder still to see. If a compiler substitutes addition for multiplication, a test with two and two still gives four. Try <a href="${route(2)}">changing the inputs</a> to see when the error shows up.
<p>A test can expose one wrong answer. A ${term("Formal proof")} must cover every input allowed by its premises. For the original ray tracer, AnTT checks all 88 function instances and the entry that calls them (${claim("C24")}, ${claim("C34")}). The launch theorem gives a permitted color for each pixel when the modeled launch finishes. The launcher, driver and physical GPU still have to behave as assumed. ${claim("P13")} · ${claim("P14")} · ${here(6)}</p>`,
		],
		[
			"Reading paths",
			table([
				["Follow a single operation", here(1)],
				["Explore a verified program", here(3)],
				["Inspect the implementation", here(8)],
				["Run the checks locally", here(10)],
			]),
		],
	],
	[
		[
			"One operation, four views",
			`Follow <code>double</code> with factor 2 and index 21. Read each highlighted line as one part of the calculation 2 × 21 = 42. The function accepts any unsigned 32-bit factor. Its contract uses mathematical multiplication, so a wrapped answer would violate it. ${link("kernels/double/specs/Lib.antt", "Definition of scaled")}
 ${box("double · operation explorer", select(["Read", "Widen", "Multiply", "Return"], 2) + "<small>Rattle · source and contract</small><pre>" + tint(read(source).split("\n").slice(3, 7).join("\n")).replace("specs.scaled", '<span data-op="2">specs.scaled</span>').replace("result", '<span data-op="3">result</span>') + '\n    <span data-op="3"><span data-op="0">*context</span> <span data-op="1">as u64</span> <span data-op="2">*</span> <span data-op="0">index</span> <span data-op="1">as u64</span></span>\n}</pre><small>MIR · operations</small>' + program(mir, [0, 1, 1, 2, 3]) + '<output id="mapping"></output><small>PTX · function excerpt</small>' + program(ptx, [0, 0, 0, 1, 1, 2, 3, 3]) + "<small>AnTT · corresponding body terms</small>" + program(proof, [0, 0, 0, 1, 1, 2, 3, 3]), link(source, "Source") + " · " + link("tools/mirdump", "MIR dumper") + " · " + link(file, "PTX") + " · " + link(walk, "Proof and places"))}`,
		],
		[
			"Reading the four views",
			`Start at the multiplication. Rattle’s <code>&amp;u32</code> means the function receives a reference to a 32-bit unsigned number. The first star in the expression reads that number from memory. The second star combines it with the index. The two symbols look alike but describe different operations.
<p>These are the values for the call in ${link(source, "main")}. The compiler chooses the register names.</p>
${table([
	["MIR value", "PTX register", "Meaning in this call"],
	["Local 5", "%r1", "2, read through the context pointer"],
	["Local 3", "%rd3", "2, widened to 64 bits"],
	["Local 4", "%rd4", "21, widened to 64 bits"],
	["Local 2", "%rd2", "42, copied from temporary %rd11"],
])}
Read <code>mul.lo.u64 %rd11, %rd3, %rd4</code> from the destination outward. The first register receives the result. The other two supply the inputs. <code>lo</code> selects the low half of a product and <code>u64</code> specifies unsigned 64-bit operands. ${link(file, "Inspect the full function")}`,
		],
		[
			"Why widen first",
			`The largest possible product is ${M("(2^{32}-1)^2 < 2^{64}")}. Both operands are converted before multiplication. The low 64 bits therefore contain the entire answer. A 32-bit multiply followed by conversion would already have lost the high bits.`,
		],
		[
			"From registers to a theorem",
			`In the dumped MIR, <code>Assign(2, …)</code> writes local 2. The numbers inside <code>Copy</code> name input locals. The dump comes from a local run of <code>rattle mir</code> with upstream 3237c1496. The PTX and proof excerpts come from the committed example. The proof provides <code>places</code>, a correspondence between MIR locals and PTX storage. The checker must establish that instructions keep the values related across each operation. The source proof establishes the contract for MIR. Refinement transfers that result to a modeled PTX call. ${claim("P7")} · ${claim("P9")} · ${link("refinement/src/Checker.antt")}`,
		],
	],
	[
		[
			"Change an instruction",
			`Both lines initially return four. Try index 21 to expose the error. The first line multiplies the inputs. Its replacement adds them. The browser uses exact integer arithmetic for the two unsigned 32-bit inputs.${box("Live arithmetic", input("Context", 2) + input("Index", 2) + '<div id="mutation"></div>', "Original and deliberately altered PTX · " + link(walk))}`,
		],
		[
			"Why one test can miss it",
			`With two and two, both programs return four. With the same factor and index 21, the correct program returns 42 and the altered one returns 23. A single disagreement disproves the claim that the programs always agree.
<p>There is a precise way to describe the blind spot. For these unsigned inputs neither operation overflows 64 bits. Rearranging ${M("xy=x+y")} gives ${M("(x-1)(y-1)=1")}. The factors must both be one or both be minus one. Only (2, 2) and (0, 0) conceal the mistake. This is a calculation about this particular edit. A different edit could escape many more tests.</p>`,
		],
		[
			"What AnTT rejected",
			`Running a program produces an answer. Testing compares it to an expectation on chosen inputs. Checking a proof instead asks whether every step follows from stated premises. The answer below comes from the recorded run at a4e8fdb. No proof checker runs in this page.${box("Recorded AnTT outcomes", select(["Original", "Edit PTX", "Edit both"]) + '<output id="verdict"></output>', record(60) + " · " + link("tools/demo.py"))}`,
		],
		[
			"Reading the rejection messages",
			`The word <code>TypeMismatch</code> tells us that a proposed proof establishes a different statement from the one required. The declaration name identifies the gap.
<details><summary>Only the PTX changed · theorem</summary>${code(read(walk).split("\n").slice(102, 104).join("\n"))}The proof describes the text printed from its instruction terms. The checker expected that text to be the supplied file. The first edit breaks this identity.</details>
<details><summary>Both changed · failure in accepted</summary>${code(read(walk).split("\n").slice(110, 113).join("\n"))}The file and the proof now describe the same sum. But the MIR still demands a product. The proposed equality needs the checker to answer true. AnTT can even establish that the answer here is false.</details>
${link(walk, "Original diagnostics")} · ${record(60)}`,
		],
		[
			"Scope of the proof",
			`AnTT compares the printed term to the file, decodes the MIR, then checks refinement. The theorem quantifies over allowed inputs to this translation. This lets us check the output without relying on the backend to generate the right instruction. Proving the compiler correct would require an argument for every supported translation it can produce. ${claim("C12")} Even a valid proof relies on the model of the hardware. In the ${link(walk, "walkthrough")}, 65 result-changing instruction mutations and 132 changed MIR bytes were refused. Routing the product through a different free register was accepted. The checker cares about what the program computes.`,
		],
	],
	[
		[
			"The image grid",
			`The host asks for 76,800 outputs. Thread ${M("i")} owns the pixel in column ${M("i \\bmod 320")} and row ${M("\\lfloor i/320\\rfloor")}. Each pixel combines 289 sampled paths. The magnifier reads the saved RGB bytes. Block and position follow the ${link("launcher/gpu_run.c", "benchmark launcher")} with 128 threads per block.${image()}The images come from the CPU reference for <code>tree_4</code>, also used to check <code>tree_proved</code>. A pixel’s color cannot tell us which boxes a ray visited. The simulator did record how many instructions it took to compute selected pixels. Compare the loop and the tree at the same index on stairs.${observations}`,
		],
		[
			"Rays and bounding boxes",
			`A camera ray starts at the eye and travels through the image plane. The closest positive intersection determines the first surface. A bounding volume hierarchy (${term("BVH")}) groups objects into boxes. If a ray misses a box, it misses everything inside it.${box("Illustration · two groups of objects", '<svg id="rays" viewBox="0 0 560 228" aria-label="Ray and candidate boxes"></svg><label>Ray slope × 100 <input type="range" min="-55" max="55" value="-20"></label><output></output>', "Simplified 2D intersection calculation. These circles illustrate pruning, not a recorded path.")}The loop checks all 27 objects in stairs or 6,251 in town. Traversing the tree costs extra work on a small scene. With tied distances, traversal order can also change which surface wins. ${link("experiments/bvh_speed/README.md", "Scene and timing protocol")}`,
		],
		[
			"What if the tree is wrong?",
			`An enclosing box is useful only if it really contains all the objects the search will skip. A box that is too small could hide the nearest hit. The renderer therefore treats a newly built tree as a proposal. It checks that the object links are present, that links lead back through earlier nodes and that parent boxes enclose the child boxes. A rejected proposal sends the ray through the ordinary loop.
<p>During traversal the proof keeps track of where a possible hit could still be hiding. It must be in a pending node, on the stack, or among the unexamined entries of the current node. Once that set is empty, no closer candidate remains. A full 64-entry stack or a visit count of ${M("2^{20}")} triggers a restart with the exhaustive loop.</p>
<p>This explains why a correctness theorem can coexist with a disappointing benchmark. A renderer that always rejected its trees could still return an allowed picture. The fact that these two scenes actually use their trees comes from tests. ${link("kernels/bvh_pixel/README.md", "Implementation notes")} · ${link("kernels/bvh_pixel/proofs/Sealed.antt", "Enclosure proof")} · ${link("kernels/bvh_pixel/proofs/Walk.antt", "Traversal proof")}</p>`,
		],
		[
			"Three implementations",
			table([
				["Renderer", "Checked PTX functions", "Remaining link"],
				[
					"Original f64",
					"88 · " + claim("C24"),
					"Conditional launch · " + claim("P15"),
				],
				["Optimized f32", "5 · " + claim("C36"), "Optimization and launch"],
				["f32 with BVH", "6 · " + claim("C38"), "Optimization and launch"],
			]) +
				`The f32 versions use single precision with a contract allowing 3/100,000 slack (${claim("C35")}, ${claim("C37")}). The smaller counts reflect optimization, including replacing calls with copies of their bodies. A function proof covers calls. The whole file also needs an entry point, declarations and exact text. A launch adds conditions on memory layout and the obligation that different threads write different pixels. ${here(6)}`,
		],
		[
			"Cost of traversal",
			chart +
				"On town at 320 × 240, the tree took 0.48845 seconds versus 16.29582 for the loop. On stairs the loop wins at 64 × 48 and the two are nearly tied at 320 × 240. Each image matched its CPU reference. The comparison tree_4 lacks a contract proof. In a separate benchmark at 1280 × 720, tree_proved took 3.5–3.9 times the CUDA baseline time. " +
				claim("C39") +
				" · " +
				here(7),
		],
	],
	[
		[
			"From bytes to buffers",
			`A ${term("Reduction")} combines many values into one. The first launch reads bytes. Each later launch reads unsigned 64-bit partial sums. Set a length and step through the buffers. The illustrated bytes repeat 0 through 255. The browser sums whole cycles at once, using exact integers. Each output buffer feeds the next launch.${box("How the buffers shrink", input("Input bytes", 65537) + select(["Empty", "256", "257", "65,537", "Maximum"], 3) + '<div id="steps"></div><label>Active thread <input value="0" inputmode="numeric"></label><output id="chunk"></output>', "Each pair of bars shows input above output. Length scales with log₂(count + 1). Select a launch to inspect its threads. Browser calculation from " + link("kernels/sums/src/main.rt", "the kernels") + " and " + link("docs/M13_DESIGN.md", "the launch design") + ".")}`,
		],
		[
			"One owner for each input",
			`Thread ${M("i")} begins at ${M("256i")} and stops before ${M("\\min(256i+256,n)")}. Every position belongs to the quotient obtained by dividing it by 256 and discarding the remainder. Adjacent ranges meet without overlapping. The last may be short. The empty slice gets one empty chunk with sum zero.${code(
				read("kernels/sums/src/main.rt")
					.split("let length")[1]
					.split("    sum\n")[0]
					.replace(/^ = all.len\(\);/, "let length = all.len();"),
			)}`,
		],
		[
			"Following a short last chunk",
			`Choose 257 bytes. Thread 0 adds 0 through 255 to get 32,640. Thread 1 sees just one more byte, zero. The second launch therefore reads two words and returns 32,640. Now choose 258 bytes by typing the length. The second chunk gains a one. That single extra byte changes the final answer without changing the number of threads.
<p>The example also shows why counting contributions matters. Omitting a final zero would escape the first test. Partitioning by position protects every input, regardless of its value. In ${record(160)}, the deliberately broken kernels include one that returns zero for a short chunk. Rattle rejects it at the result obligation.</p>
<p>For a general length, summing the disjoint parts in any grouping preserves the total. This is the ${term("Invariant")} that <code>keeps_total</code> carries from launch to launch. ${record(163)} · ${link("kernels/sums/specs/Lib.antt", "Definitions of part and total")}</p>`,
		],
		[
			"Bounds and termination",
			`One chunk of bytes contributes at most 65,280. The later kernel requires the total of its input to be below ${M("2^{64}")}. Because all terms are nonnegative, every partial sum fits if the total fits. A partition preserves that total. The grid sets a tighter limit than arithmetic. Whole blocks of 128 must stay below ${M("2^{32}")} threads. Multiplying the largest multiple by 256 gives ${M("2^{40}-2^{15}")} bytes.<p>Above one element, rounding the length divided by 256 upward strictly decreases it. AnTT proves that at most five launches suffice, including for the maximum of ${limit.toLocaleString("en-US")} bytes. Even 255 times that length is below ${M("2^{48}")}. ${claim("P21")} Counting launches does not establish that the device finishes one.</p>`,
		],
		[
			"Why each result gets fresh storage",
			`The ${link("launcher/sum_launch.c", "sum launcher")} gives every launch a separate output buffer. With 65,537 input bytes the three outputs hold 257, 2 and 1 words. At eight bytes each, that is 2,080 bytes in all, before descriptors and alignment. Later stages account for only 24 bytes.
<p>Separate allocations simplify the argument about memory. A thread can read its input slice without another thread overwriting those inputs with new partial sums. The host can set up all the pointers and lengths in advance. It still has to guarantee that the next launch sees the finished writes of the preceding one. ${link("docs/M13_DESIGN.md#memory-for-the-arrays", "Storage analysis")}</p>`,
		],
		[
			"What the combined proof establishes",
			`<span id="what-remains-to-prove"></span>Rattle proves that each kernel returns its chunk’s sum (${claim("C40")}). The PTX proofs cover the files and their entries (${claim("C20")}, ${claim("C34")}). For a completed launch, ${claim("P20")} shows that all the chunk sums occupy their own slots and the rest of shared memory is unchanged. ${record(162)}
<p>The general rule ${claim("P19")} connects those launches. Under the ${link("launch/chain/Chain.antt", "chain model")}, launches finish in order, program memory stays intact and visible between them, and stacks stay separate. The proof establishes that each next kernel finds the array it needs. Since a round preserves the total and the last array contains one word, that word is the sum. ${claim("P21")} · ${record(163)}</p>
<p>In a manual run, <code>antt-core</code> checked <code>Final.sum</code> together with both kernel proofs, with no axioms. It rejected the proofs when swapped. The ${link("launch/sums/README.md#run-it", "combined check")} is separate from the regular suite. ${record(164)}</p>
<p>${claim("P22")} adds a condition on the C launcher. A zero status must mean the ${link("launch/sums/Promises.antt", "host promise")} held, including correct initial data, buffers and completed launches. The launcher checks length, file hashes, address range, alignment and stack limit, and waits after each launch. A fake driver exercised failures and changed launchers. The C code and driver remain trusted. ${record(165)}</p>
<p>The simulator matched 15 CPU sums through 65,537 bytes (${record(160)}). On one RTX 4080 SUPER with driver 621.47, all 81 slices matched, including a five-launch case of ${M("2^{32}+1")} bytes. That run stopped well below the proof’s length bound. ${record(166)}</p>`,
		],
	],
	[
		[
			"A separable filter",
			`Each axis uses weights 1, 4, 6, 4, 1. Compare the left input with a processing stage on the right. Move the divider, then choose a pixel to inspect all five rows. The example uses a grayscale crop of stairs, with RGB channels averaged to make the input.${box("Explore the two passes", select(["Rows", "Columns", "Final"], 2) + '<canvas id="blur" width="96" height="60" tabindex="0" aria-label="Select a pixel, or move with the arrow keys"></canvas><label>Original share <input type="range" value="45"></label><output></output>', "The display scales intermediate sums to grayscale. Each input is paired with its horizontal weight. The last column shows the exact row sum and the vertical weight applied to it. " + link("kernels/blur/src/main.rt", "Kernel source"))}`,
		],
		[
			"The intermediate array",
			`At an edge the nearest pixel repeats. Each row contributes at most ${M("16 \\cdot 255=4080")}. The first kernel stores these sums as u32 values. Applying the same weights down a column gives a numerator up to 65,280. Adding 128 and dividing by 256 with integer truncation rounds to the nearest byte, with ties up.`,
		],
		[
			"Where the 25 weights come from",
			`Each horizontal weight is multiplied by the vertical weight of its row. For example, the center receives a factor of 6 in both directions, so it contributes 36 times as much as a corner. The following grid gives the numerator weights before division.
${box("Outer product · total weight 256", '<div class="weights">' + weights.flatMap((y) => weights.map((x) => '<span style="--amount:' + Math.round(x * y * 1.5) + '%">' + x * y + "</span>")).join("") + "</div>", "A corner contributes 1/256. At the image edge several cells can refer to the same source pixel.")}
A direct implementation reads 25 contributions per output. With two passes, neighboring outputs reuse row sums. That reduces the filter to five horizontal and five vertical contributions per pixel across the image, at the cost of writing and reading an intermediate array. ${link("kernels/blur/specs/Lib.antt", "Filter definition")}`,
		],
		[
			"A one-unit difference",
			`In the proof’s two-by-two example only the bottom-right pixel is one. At that pixel the clamped weights on the right add to 11. The same happens below. Rounding the horizontal 11/16 to one before the second pass changes the answer.${box(
				"Rounding.it_differs",
				select(["Round once", "Round twice"]) + '<output id="round"></output>',
				link(
					"kernels/blur/proofs/Rounding.antt#L" +
						(read("kernels/blur/proofs/Rounding.antt")
							.split("\n")
							.findIndex((l) => l.startsWith("pub it_differs ")) +
							1),
					"Counterexample",
				),
			)}`,
		],
		[
			"What composes",
			`AnTT establishes that row results satisfy the column bound and that the two list operations give the 5 × 5 weighted average. Rounding twice can change a result by at most one. Rattle proves both kernel contracts without overflow. AnTT accounts for each complete PTX file for one thread. To apply ${claim("P19")}, it remains to prove what each launch writes, that the second sees the first array with its dimensions intact, and that the joined proof covers the final bytes. Simulation matched the reference on 32 pictures and selected pixels of four larger ones. No GPU run is recorded. ${link("docs/M12_DESIGN.md#what-is-left-to-prove", "Launch obligations")} · ${claim("C45")} · ${claim("C46")} · ${claim("C47")} · ${record(180)} · ${record(181)} · ${link("kernels/blur/proofs/Passes.antt")}`,
		],
	],
	[
		[
			"Dependencies",
			`A theorem states exactly what follows from its premises. A proof supplies the deductions. The checker verifies those deductions, but cannot tell whether the statement captures the intended picture or whether a GPU implements the formal rules. The parts we rely on form the ${term("Trusted computing base")}. Select one to see which guarantee depends on it.${diagram}`,
		],
		[
			"A file can contain the right code and run something else",
			`An earlier theorem could find the expected function text even when it was inside a block comment. Another function outside the comment could be the one a GPU actually ran. The proof said something true about a piece of text, but that property was too weak.
<p>The strengthened theorem accounts for the complete file in order. It checks the header, tables, prototypes, functions and entry. The gaps between pieces have a restricted grammar for empty lines and line comments. Those gaps cannot start a block comment or conceal a second entry. ${record(150)} · ${record(151)} · ${link("refinement/src/Text.antt", "Comment rules")}</p>
<p>Even a complete file can carry the wrong name. A proof for <code>half</code> once passed under the name <code>add</code>. Now ${link("tests/refinement/whose.py", "the identity check")} asks AnTT to connect the entry name and the called function’s MIR identifier to the requested kernel. We still trust the script to request the right identifier. ${record(190)}</p><p>A different question remains at load time. The f64 and sum launchers compare file hashes with expected values. Correct comparison and unchanged memory between that check and loading are assumptions about the running system. ${link("launcher/pixel_launch.c", "Host code")}</p>`,
		],
		[
			"The trust ladder",
			`The ${link("docs/ROADMAP.md", "roadmap")} places the original pixel kernel at <strong>Level 1</strong>. Several parts of Level 2 have proofs. The project still treats the PTX model and its correspondence to a GPU as a serious boundary.${table([["Level", "Proven", "Trusted"], ...matrix("docs/ROADMAP.md").slice(0, 4)])}`,
		],
		[
			"A conditional launch",
			`For the original renderer, ${claim("P14")} covers completed launches with a valid scene and driver setup. Threads may interleave in any modeled order. No thread touches another’s writes. Ruling out traps requires aligned, separate frames, room for every call and successful stack checks. In ${link("golden/pixel.ptx", "pixel.ptx")} each of the two <code>isspacep.local</code> checks is followed by a trap if it fails. If the stack runs out the theorem gives no guarantee. ${claim("C30")} · ${claim("C33")}
<p>${claim("P15")} needs the launcher and driver to ensure <code>MayGiveZero</code> on success. Either there are no pixels, or the launch covered all pixels on the supplied scene and the host copied the output. This establishes the result promised to the caller in ${claim("P4")}. The C call’s safety is still trusted. A driver can also miscompile valid PTX, as in ${claim("T7")}.</p>
<p>Both AnTT kernels accepted the eleven linked statements. The second refused seven wrong joins. They share a reader and integer library. The authors’ soundness result for its rules is unpublished and applies to the axiom-free picture theorem, while the host theorem uses excluded middle. Even with zero axioms, definitions, checker implementation and artifact selection matter. ${claim("R3")} · ${record(172)} · ${link("docs/TRUST.md", "Full inventory")}</p>`,
		],
	],
	[
		[
			"Evidence index",
			select(["All", "Tests", "Proofs", "Timing"]) +
				results
					.map(
						(f) =>
							'<section data-category="' +
							f.category +
							'"><small>' +
							f.category +
							" / " +
							record(f.record) +
							"</small><h3>" +
							f.title +
							"</h3>" +
							f.body +
							"</section>",
					)
					.join(""),
		],
		[
			"How to read a passing comparison",
			`The reference answer depends on the experiment. A simulator comparison asks whether an executable interpretation of PTX agrees with a CPU implementation. A model comparison asks whether a formal instruction rule and an independently executed program agree. A mutation experiment asks whether a checker can distinguish a carefully changed artifact.
<p>In the hardware suite, the usual comparison is byte for byte. The comparator accepts one floating-point NaN in place of another. Different NaN payloads can therefore pass. These tests say nothing about inputs that were never supplied. ${link("launcher/gpu_run.c", "Comparator")} · ${link("docs/CLAIMS.md#c9-the-gpu-runs", "Hardware record")}</p>`,
		],
		[
			"A real compiler discrepancy",
			`An odd integer squared is odd. In ${claim("T7")}, the optimized driver returned zero for the low bit of <code>(x | 1) * (x | 1)</code> on one RTX 4080 SUPER. Disabling optimization restored one. Agreement for 314 random programs in ${record(81)} cannot rule out this separate failure. ${record(102)}`,
		],
		[
			"Loop versus tree",
			chart +
				"The CUDA comparison uses a different launcher. On town at 320 × 240 the same tree_proved PTX took 488 ms with the original launcher and 147 ms with the benchmark launcher. They used different memory allocation methods. The cause was not isolated, so the CUDA ratios cannot be applied to these medians. " +
				record(124) +
				" · " +
				claim("C39") +
				" · " +
				link("docs/EVIDENCE.md", "All records"),
		],
	],
	[
		[
			"Implementation map",
			`Follow the files or the arguments about them. On the original path the backend reads the verdict’s MIR directly. On the f32 path an optimizer rewrites that input first. The checker needs the exact intermediate files on both sides of each step.` +
				box(
					"Two views of the renderer",
					select(["Compilation", "Proof"]) + '<div id="architecture"></div>',
					"Arrows follow the artifacts or the obligations needed for a result. The f32 gaps are open research questions.",
				) +
				table([
					["MIR input and reachability", link("rattle-ptx/src/program.rs")],
					["Scalar placement", link("rattle-ptx/src/parts.rs")],
					["Instruction lowering", link("rattle-ptx/src/emit.rs")],
					["Generated terms", link("rattle-ptx/src/proof.rs")],
					["Formal processor", link("refinement/src/Machine.antt")],
					["Thread model", link("launch/thread/Model.antt")],
				]),
		],
		[
			"Values, calls and frames",
			`After generic types are specialized, each function instance gets a PTX function. Small scalars occupy 32-bit registers. Signed values must be sign-extended again after wrapping. Pointers and 64-bit integers use 64 bits. Small structures split into registers. Larger arrays and enums use fixed offsets in a thread-local frame.<p>The ${term("ABI")} sends narrow arguments across calls at 32 bits or wider. Aggregates cross as parameter byte arrays. Generic pointers can address a frame or global memory. The model admits arbitrarily nested calls. A real launch needs enough stack space, separate aligned frames and successful address checks. ${link("docs/DESIGN.md", "Design §§4–5")} · ${link("refinement/src/Abi.antt")}</p>`,
		],
		[
			"From a block to an address",
			`The function body knows nothing about the grid. A separate wrapper, <code>.entry</code>, reads three hardware identifiers. Multiply the block number by the block size and add the thread’s position within its block. The result selects the output slot.
${box("double · entry arithmetic", '<label>Output count <input id="count" type="range" min="1" max="256" value="131"></label><label>Thread index <input id="lane" type="range" min="0" max="255" value="130"></label><output id="entry"></output>', "Illustration with 128 threads per block. Addresses are byte offsets relative to the output base. " + claim("C34"))}
${code(read(file).split("\n").slice(35, 43).join("\n"))}
In the ${link(file, "generated entry")}, <code>%r5</code> holds the index. If it reaches the count, the branch skips the call and store. Otherwise the last multiply-add above computes the address of an eight-byte result. Distinct active indices yield disjoint writes provided the calculation fits and the allocation is valid. The proof also needs the output region to be separate from the shared input.`,
		],
		[
			"Refinement and text",
			`The proof generator records the instruction terms, local placements and tables. AnTT checks the certificate against the decoded MIR and printed PTX. In the formal processor an undefined operation has no permitted run, so the proof must exclude it. Function-level reasoning alone cannot exclude extra text elsewhere in the file. The ${link("refinement/README.md#the-whole-file", "whole-file theorem")} accounts for the surrounding program too.`,
		],
		[
			"How calls fit together",
			`Imagine proving a caller that needs a result from another function. Inlining every callee would repeat work and make recursive calls especially awkward. The checker instead establishes that the arguments and machine state meet the callee’s entry conditions. It then continues under the return relation for that callee.
<p>The composition theorem joins these local arguments. In the PTX model, returning restores the caller’s registers and parameters. This permits a proof of a recursive function without unrolling it to a fixed depth. On hardware a finite stack must still accommodate the actual call depth. ${link("docs/DESIGN.md#81-the-approach", "Function composition")} · ${link("refinement/README.md", "Refinement details")}</p>`,
		],
		[
			"Optimization and composition",
			`For optimized code there are two distinct relations to compose. First, the optimized MIR must follow from the verdict’s MIR. Then the PTX must refine that optimized input. ${claim("P16")} gives a conditional bridge. The small program <code>walk</code> has a derivation (${claim("P17")}). The bridge requires a program that gives bytes, has no system calls and has a uniquely satisfied contract. The renderer derivations cover ${derived[0]} original functions for the loop and ${derived[1]} for the tree. Neither includes the root (${claim("P18")}, ${record(149)}).<p>The entry computes block × block size + lane and skips indices outside the count. A thread proof connects a returned value to its output address. A launch proof must also show that arbitrary interleavings preserve those values. Connecting separate launches additionally requires a preserved memory state between grids. ${link("launch/README.md", "Launch derivation")} · ${here(4)}</p>`,
		],
	],
	[
		[
			"Sharing a partial sum",
			`In the <a href="${route(4)}">parallel reduction</a>, a new launch combines the results from several chunks. Imagine two threads in one block, each with two inputs for this example. Could they finish in one launch by writing to ${term("Shared memory")} and letting one thread read both sums?
<p>Try the ${term("Barrier")} first. Watch what happens when thread 0 (T0) gets ahead. Then remove the barrier and compare the two execution orders. The four inputs should add to 14.</p>${cooperation}
The current map kernel takes a read-only context and an index and returns one value. A cooperative contract would have to describe a group’s work, including who writes each slot and when the group may read it. The roadmap leaves the decision to start this work until after the blur. The first question is how to express cooperation in Rattle and its MIR. ${link("docs/ROADMAP.md#m14-shared-memory-and-barriers", "Shared memory proposal")}`,
		],
		[
			"Waiting and finishing",
			`<p>Functional correctness here means returning the sum of all four inputs. Freedom from a ${term("Data race")} requires showing that conflicting accesses are ordered or protected, even in a run that happens to give 14. The barrier provides that ${term("Synchronization")}. As in <a href="${route(2)}">the multiplication example</a>, one successful test can hide the bug.</p><p>A barrier can leave readers stuck if a required writer skips it. Freedom from ${term("Deadlock")} means that while work remains, some thread can proceed. That alone cannot tell us whether a particular ready thread will ever get a turn. A termination proof would bound the work between barriers and the number of barriers, then state exactly what ${term("Scheduling fairness")} it needs. Today’s ${link("launch/thread/Model.antt", "launch model")} reasons about independent threads.</p>`,
		],
		[
			"When two writers share a counter",
			`Suppose two threads both read 7 from a histogram bin. Each adds one and writes 8. One contribution disappears. With a suitable ${term("Atomic operation")}, each increment reads and updates the bin as one action. The two increments take the count to 9.
<p>A proof would need the right ${term("Memory scope")} to cover both writers and ${term("Memory ordering")} rules to justify what a reader sees after the launch. PTX can allow observations beyond the simple interleavings above. The ${link("docs/ROADMAP.md#m15-atomics", "proposed histogram")} has fixed bins and bounded inputs to prevent overflow. The goal covers only the operations and scopes it needs. The backend currently refuses atomics (${claim("C11")}).</p>`,
		],
		[
			"Connecting the remaining proofs",
			`Even for independent threads, the end of one theorem must match the start of the next. The f32 contract concerns the original MIR. The PTX proof begins after optimization. Development branches extend the optimizer checks and automate the combined sum proof. Neither change is in the revision documented here. Completing the ${link("docs/ROADMAP.md#m10-the-optimized-kernel-from-the-verdict-to-the-launch", "derivation")} would still leave the layout of the scene, tree and tables, the launch and the host’s promise to load the checked file. For the ${link("docs/M12_DESIGN.md#what-is-left-to-prove", "blur")}, the missing link is showing how the first launch leaves exactly the array the second consumes. The ${link("docs/M13_DESIGN.md", "sum")} supplies a working example of that argument.
<p>At 1280 × 720 the tree took 2.7–2.9 times as long as the same algorithm in CUDA C++ on the two measured scenes (${claim("C39")}). Can a faster layout or rewrite preserve the relationships the checker needs? If cooperative proofs become practical, prefix sums and tiled image filters would be useful further experiments. The present measurements give no prediction of their speed.</p>`,
		],
	],
	[
		[
			"Simulate saved PTX",
			`The figures run in the browser. For the first local experiment use Python 3.13 with <code>math.fma</code>. No GPU, compiler or third-party modules are required. On Windows you can substitute <code>py -3.13</code> for <code>python3.13</code>. ${code("python3.13 tools/demo.py")}Expect four matching products, four differences after mutation and 64 matching filter pixels. The ${term("Simulator")} interprets PTX, so it cannot detect a later driver miscompilation. ${link("tools/ptxsim.py")}
${table([
	["To reproduce", "What you need", "Instructions"],
	[
		"One rendered pixel",
		"Python 3.13",
		'<a href="#reading-the-demo-output">Extended demo</a>',
	],
	[
		"Proof checks",
		"Ubuntu and the toolchain",
		'<a href="#install-and-compile">Setup</a>',
	],
	[
		"Linked theorems",
		"Additional disk and memory",
		'<a href="#check-the-proofs">Separate checks</a>',
	],
	[
		"Hardware comparisons",
		"NVIDIA driver and GPU",
		'<a href="#test-a-physical-gpu">GPU scripts</a>',
	],
])}`,
		],
		[
			"Reading the demo output",
			`The first table pairs each simulated answer with a saved CPU answer. The demo uses the factor 4,294,967,294. Multiplying that by 21 gives 90,194,313,174, which would not fit in a 32-bit result. The second table should report four differences. Here those differences mean the test detected the intentional change.
<p>The final line samples 64 of 3,072 image pixels. This example uses the separate floating-point filter, distinct from the integer two-pass blur. If the line says skipped, check the Python version and its support for <code>math.fma</code>. ${link("tools/demo.py", "Demo code")}</p>
For a longer simulator run, include one pixel of the ray tracer. It simulates index 0 of the 64 × 48 stairs scene and compares the color with the saved CPU answer. Allow about a minute.${code("python3.13 tools/demo.py --pixel")}`,
		],
		[
			"Install and compile",
			`For fresh translations and proofs without a GPU, use Ubuntu 24.04 x86-64 with AVX2, 16 GB RAM and 30 GB free. Setup uses sudo for packages and downloads about 2 GB including an unofficial SHA-256-pinned compiler. The compiler and cached library proofs are pinned by hash. An independent build from upstream source remains a separate check. ${record(63)} · ${link("docs/TRUST.md#what-builds-and-checks", "Build assumptions")} ${code("bash scripts/setup.sh\n. ~/rattle-gpu-env/env.sh\nscripts/build_rattle_ptx.sh\nscripts/make_kernel.sh")}The last two commands build the backend and regenerate the pixel kernel under <code>out/regen</code>. The second assembles it if ptxas is available. ${link("scripts/make_kernel.sh")}`,
		],
		[
			"Check the proofs",
			`With the environment sourced, choose the full suite for backend work. Allow about an hour on four cores and 21 GB for output. The demo then exercises the actual AnTT rejection cases. ${code("scripts/check.sh --full\npython3.13 tools/demo.py --proof")}The example requires <code>out/proved</code> from the suite. A green suite checks the recorded pixel launch acceptance against current files.<p>To rebuild the library proofs and recheck the pixel launch with both AnTT kernels, allow 25 GB of disk and 15 GB of memory. Use a fresh weekly work directory. ${link("scripts/weekly.sh", "Weekly checks")}</p> ${code("scripts/weekly.sh link")}The combined sum proof needs its own ${link("launch/sums/README.md#run-it", "four steps")} after the suite, with 15 GB of memory and 20 GB of disk (${record(164)}, ${record(165)}).<p>For a separate clone of the last commit with setup, full checks, CPU references and link, reserve 52 GB and use a fresh work directory. Use <code>--init</code> in Docker. In the recorded container run, Bazel shutdown stalled. The authors completed the link manually. Check <code>report.md</code> for failed or skipped steps. ${claim("R1")} · ${claim("R2")}</p> ${code('scripts/reproduce.sh "$HOME/rattle-reproduction"')}${link("scripts/reproduce.sh", "Resource estimates")} · ${record(171)}`,
		],
		[
			"Test a physical GPU",
			`Use Linux or WSL2 with a C compiler, a Turing or newer NVIDIA GPU and a driver supporting CUDA 12.5 or later. These commands use committed PTX without the CUDA toolkit. The ${link("experiments/bvh_speed/run.sh", "second script")} times two trees and a loop, including the experimental tree_4.${code('scripts/gpu_test.sh\nNAMES="loop tree_4 tree_proved" experiments/bvh_speed/run.sh')}For the reduction, the default runs 80 cases. Add <code>--large</code> for the five-launch case, requiring 4.2 GB of GPU memory and 8.4 GB of host memory. ${code("scripts/gpu_sum.sh --large")}A pass establishes agreement for these cases on your system. ${record(166)} · ${link("README.md", "Repository instructions")}`,
		],
	],
	[
		[
			"Terms and examples",
			'<label>Filter terms <input type="search" id="filter"></label>' +
				terms
					.map(
						([t, d, i]) =>
							'<section data-word="' +
							t +
							'"><h3>' +
							t +
							"</h3>" +
							d +
							"<p>" +
							here(i) +
							"</p></section>",
					)
					.join("") +
				'<p id="empty" hidden>No terms match.</p>',
		],
	],
];
