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
				const [subject, p, tested, a] =
					row.length === 3 ? [row[0], "–", row[1], row[2]] : row;
				if (!a) throw Error("Review TRUST table " + i);
				// The follow-up audit extended the fake-driver cases in PR #65.
				const t = name === "Sum launcher" ? "The fake driver exercises 80 slices, 24 failures, five out-of-bounds driver responses and 19 altered launchers. The hardware comparison covers 81 slices." : tested;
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
			`A digital image is a rectangular array of colors. In the images below, each color occupies three bytes, one each for red, green and blue. A ray tracer computes those values from a description of a scene. It follows paths from a viewing position into the scene to estimate how much light reaches each part of the image.
<p>The calculation for one pixel can read the same scene as every other calculation without reading their answers. This independence makes the work suitable for a graphics processing unit (GPU), a processor that can keep many executions of the same program in progress at once. Each execution is called a ${term("Thread")}. The function applied to the different pixel indices is the ${term("Kernel")}.</p>
<p>The inspector pairs a position in the image with the number used to assign its work. Moving one pixel to the right increases the index by one. Moving down a row increases it by 320, the width of the image. The colors come from saved reference images. Selecting a pixel reads its stored bytes.</p>${image(true)}
A 320 × 240 image requires 76,800 such results. A correct calculation can still end up in the wrong place if the code assigning indices skips a position or two threads write to the same address. The project therefore treats the computation of a color and the assembly of the image as separate verification problems.`,
		],
		[
			"What gets checked",
			`A source program describes computations in terms of functions, variables and types. A processor executes instructions that move values between storage locations, perform arithmetic and decide which instruction to run next. A compiler translates between these descriptions. Even a small change in how it represents a number can alter the result.
<p>${term("Rattle")} supplies the language and the part of the compiler that translates source into a mid-level intermediate representation, or ${term("MIR")}. The programmer can give a function a ${term("Contract")}. This specifies the conditions under which the function may be called and the properties its result must satisfy. Rattle’s verification concerns the resulting MIR. A proof about that representation applies to the program as the compiler understood it.</p>
<p>This repository supplies <code>rattle-ptx</code>, the backend that reads MIR and writes NVIDIA’s Parallel Thread Execution instructions (${term("PTX")}). PTX is a virtual instruction set. NVIDIA software still translates it to machine code for the particular device. The host program running on the CPU supplies data and requests a group of threads, an operation called a launch.</p>
<p>In the diagram, the upper path follows the program toward execution. The branch below it shows where the input and output of the backend meet again for checking. Selecting a stage identifies a file involved in that step.</p>${pipeline}For supported kernels, the backend also writes a proposed proof that the instructions behave as the MIR allows. ${term("AnTT")}, the proof assistant supplied with the upstream project, checks the argument against formal rules for both languages. This repository supplies the PTX model, the translation proofs and the reasoning that connects individual threads to a launch. Checking one input program and its translation this way is called ${term("Translation validation")}. A new translation needs a fresh check. ${claim("C12")}`,
		],
		[
			"What a promise covers",
			`A picture can look right even when a few pixels are wrong. An arithmetic mistake can be harder still to see. If a compiler substitutes addition for multiplication, a test with two and two still gives four. Try <a href="${route(2)}">changing the inputs</a> to see when the error shows up.
<p>A test compares an observed answer with an expected one. Its conclusion concerns the particular data and execution used. A test of every pixel in one image still fixes the camera, geometry and lighting. It leaves open how the same code behaves when those inputs change.</p>
<p>Formal verification makes the range of the claim explicit. For example, a multiplication contract can allow any two unsigned 32-bit numbers. The proof can use the bounds on those numbers to show that every product fits in 64 bits, without running through every pair. The deductions that justify the bound form part of a ${term("Formal proof")}. For the original ray tracer, AnTT checks all 88 function instances and the entry that calls them (${claim("C24")}, ${claim("C34")}). The image contract permits a set of colors because the computation approximates numerical quantities. A comparison with a CPU image asks a different, more specific question about the observed bytes.</p><p>The launch theorem gives a permitted color for each pixel when the modeled launch finishes. The launcher, driver and physical GPU still have to behave as assumed. ${claim("P13")} · ${claim("P14")} · ${here(6)}</p>`,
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
			`A function declaration names the inputs, their types and the type of the result. A type determines both the values an input can represent and how operations interpret its bits. In <code>double</code>, the two inputs are a reference to a factor in memory and a numerical index. Despite the name, only the example call fixes the factor at two.
<p>The source expresses the calculation in one line. The compiler separates it into operations with explicit inputs and destinations. This process is called lowering. A common intermediate representation allows the same source analysis to serve different processors. A backend then chooses instructions and storage suitable for its target.</p>
<p>The four views follow the call with factor 2 and index 21. Selecting an operation highlights the corresponding source expression, its MIR assignments, the PTX instructions and the data describing those instructions to AnTT. Several lines can implement a single operation.</p> The function accepts any unsigned 32-bit factor. Its contract uses mathematical multiplication, so a wrapped answer would violate it. ${link("kernels/double/specs/Lib.antt", "Definition of scaled")}
 ${box("double · operation explorer", select(["Read", "Widen", "Multiply", "Return"], 2) + "<small>Rattle · source and contract</small><pre>" + tint(read(source).split("\n").slice(3, 7).join("\n")).replace("specs.scaled", '<span data-op="2">specs.scaled</span>').replace("result", '<span data-op="3">result</span>') + '\n    <span data-op="3"><span data-op="0">*context</span> <span data-op="1">as u64</span> <span data-op="2">*</span> <span data-op="0">index</span> <span data-op="1">as u64</span></span>\n}</pre><small>MIR · operations</small>' + program(mir, [0, 1, 1, 2, 3]) + '<output id="mapping"></output><small>PTX · function excerpt</small>' + program(ptx, [0, 0, 0, 1, 1, 2, 3, 3]) + "<small>AnTT · corresponding body terms</small>" + program(proof, [0, 0, 0, 1, 1, 2, 3, 3]), link(source, "Source") + " · " + link("tools/mirdump", "MIR dumper") + " · " + link(file, "PTX") + " · " + link(walk, "Proof and places"))}`,
		],
		[
			"Reading the four views",
			`Start at the multiplication. Rattle’s <code>&amp;u32</code> means the function receives a reference to a 32-bit unsigned number. The first star in the expression reads that number from memory. The second star combines it with the index. The two symbols look alike but describe different operations.
<p>The two <code>ld.param</code> instructions fetch the arguments passed by the caller. The first puts an address into <code>%rd1</code>. The second puts the index directly into <code>%r0</code>. In <code>ld.u32 %r1, [%rd1]</code>, brackets direct a further read from the address. This is how the factor 2 reaches <code>%r1</code>. A register here is a named temporary in PTX. NVIDIA’s compiler later decides how to store its value on the device.</p>
<p>MIR names temporary values by local numbers. In <code>Assign(5, Load(…))</code>, local 5 receives the value read through the pointer in local 0. The numbers in <code>Copy(5)</code> and <code>Copy(1)</code> identify the factor and index. They are names for stored values, so the multiplication does not involve the literal numbers 5 and 1.</p>
<p>Each <code>Cast</code> produces a wider representation. The matching <code>cvt.u64.u32</code> instructions read unsigned 32-bit values and produce unsigned 64-bit values. The two results remain available separately because the multiply needs both at once.</p>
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
			`<p>An unsigned integer with ${M("b")} bits has ${M("2^b")} bit patterns. Counting from zero leaves ${M("2^b-1")} as the largest value. Widening an unsigned number fills the new high bits with zeros, preserving its mathematical value.</p>
<p>For example, 65,536 is ${M("2^{16}")}. Squaring it gives ${M("2^{32}")}, just beyond the range of a 32-bit unsigned result. Keeping only the low 32 bits would leave zero. Converting that zero to a wider type cannot recover the lost bit.</p>
<p>Here each input is at most ${M("2^{32}-1")}. Multiplication of nonnegative numbers increases or preserves the result as either input grows. The largest possible product is ${M("(2^{32}-1)^2 < 2^{64}")}. Both operands are converted before multiplication. The low 64 bits therefore contain the entire answer. The temporary <code>%rd11</code> holds it until <code>mov.b64</code> copies it to <code>%rd2</code>. The store to <code>retval</code> makes the value available to the caller, implementing <code>Return(Copy(2))</code>.</p>`,
		],
		[
			"From registers to a theorem",
			`This example has a single path from the first assignment to the return. More generally, control flow determines which operation follows the current one. A conditional selects a path and a loop can return to an earlier operation. A translation must preserve these decisions as well as each numerical result.
<p>Optimization can remove redundant assignments or replace a call with the body of the function. Even without that extra stage, instruction selection introduces temporaries such as <code>%rd11</code> that have no separate source variable. Comparing the spelling or number of operations cannot establish equivalence.</p> The dump comes from a local run of <code>rattle mir</code> with upstream 3237c1496. The PTX and proof excerpts come from the committed example. The proof provides <code>places</code>, a correspondence between MIR locals and PTX storage. The checker must establish that instructions keep the values related across each operation. The source proof establishes the contract for MIR. Refinement transfers that result to a modeled PTX call. ${claim("P7")} · ${claim("P9")} · ${link("refinement/src/Checker.antt")}`,
		],
	],
	[
		[
			"Change an instruction",
			`The contract of <code>double</code> specifies a mathematical product. Its preconditions describe a valid call, including a readable factor and values within the declared types. Its postcondition relates the returned number to those inputs. Every call meeting the preconditions must meet that postcondition when it returns.
<p>Replacing the multiply with an addition leaves two valid instruction sequences. Both can read the same registers and return a 64-bit result. Their operational behavior, meaning the sequence of changes to the machine state, differs at the instruction that writes the temporary.</p>Both lines initially return four. Try index 21 to expose the error. The first line multiplies the inputs. Its replacement adds them. The browser uses exact integer arithmetic for the two unsigned 32-bit inputs.${box("Live arithmetic", input("Context", 2) + input("Index", 2) + '<div id="mutation"></div>', "Original and deliberately altered PTX · " + link(walk))}`,
		],
		[
			"Why one test can miss it",
			`With two and two, both programs return four. With the same factor and index 21, the correct program returns 42 and the altered one returns 23. A single disagreement disproves the claim that the programs always agree.
<p>Let ${M("x")} denote the factor and ${M("y")} the index. A test misses the substitution precisely when ${M("xy=x+y")}. The preceding chapter bounded the product. Even the largest sum, twice the largest 32-bit input, also fits in 64 bits. Ordinary integer algebra therefore describes both instructions throughout this domain.</p>
<p>Subtracting both inputs from each side gives ${M("xy-x-y=0")}. Adding one on each side gives ${M("xy-x-y+1=1")}. Grouping the left side as ${M("x(y-1)-(y-1)")} exposes the common factor, so ${M("(x-1)(y-1)=1")}.</p>
<p>Two integers with product one must each have magnitude one and have the same sign. If both factors equal one, adding one back gives ${M("x=y=2")}. If both equal minus one, both inputs are zero. Negative intermediate factors are possible in the algebra even though the inputs are unsigned. Only (2, 2) and (0, 0) conceal the mistake. This is a calculation about this particular edit. A different edit could escape many more tests.</p>`,
		],
		[
			"What AnTT rejected",
			`A statement about every allowed input is a universal property. The pair (2, 21) is a counterexample to the altered program’s universal claim. Conversely, the two successful pairs give no explanation of why an arbitrary pair should work.
<p>The backend produces a proof candidate containing instruction descriptions and a proposed correspondence between values. The checker independently evaluates whether that evidence establishes the required statement. In the first edit below, only the file changes. In the second, the proposed evidence also describes addition. The distinction isolates two separate checks, identity of the text and correctness of the computation.</p> The answer below comes from the recorded run at a4e8fdb. No proof checker runs in this page.${box("Recorded AnTT outcomes", select(["Original", "Edit PTX", "Edit both"]) + '<output id="verdict"></output>', record(60) + " · " + link("tools/demo.py"))}`,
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
			`The formal rules of each language specify which executions are permitted from a given starting state. Refinement requires each covered behavior of the translated code to be allowed by the input program, provided the initial states correspond. If a specification permits several answers, choosing any one of them may be valid. For <code>double</code> there is only one permitted product.
<p>AnTT checks that the instruction terms reproduce the supplied file and that their behavior refines the decoded MIR. Acceptance covers all allowed inputs to this translation. The backend need not be trusted to choose the right instruction.</p> Proving the compiler correct would require an argument for every supported translation it can produce. ${claim("C12")} Even a valid proof relies on the model of the hardware. <p>In the ${link(walk, "walkthrough")}, 65 result-changing instruction mutations and 132 changed MIR bytes were refused. Routing the product through a different free register was accepted. A free register can hold the same intermediate value without disturbing the other operands. That positive control helps distinguish a check of behavior from a check for a familiar sequence of characters.</p><p>Rejection alone shows that a particular argument failed. A correct translation can also arrive with incomplete evidence. Conversely, a valid argument for a different function would answer the wrong question. The <a href="${route(6)}">trust model</a> explains how the requested kernel’s identity is checked.</p>`,
		],
	],
	[
		[
			"The image grid",
			`A pixel occupies a small region of the camera’s image plane. A sample selects a direction through that region. The renderer follows a ray from the camera and computes where it meets a surface. The material at that point and the light reaching it affect the contribution to the pixel. A path may continue through further reflections. A separate shadow test can determine whether an object blocks light from reaching a surface.
<p>The original renderer combines 289 samples per pixel. It accumulates the contributions and takes their mean before producing the three color bytes. Nearby samples can meet different surfaces, particularly along an edge. The resulting pixel then contains contributions from more than one object. The final color does not identify a unique path through the scene. ${claim("C24")}</p>
<p>All those samples belong to one pixel calculation. Separate pixels can proceed independently because their threads read the scene without changing it and each has its own destination. The host requests a grid of blocks. A block groups a fixed number of threads, each with a position counted from zero. Multiplying the block number by its size and adding that position gives a global thread index.</p>
<p>For the images below the host asks for 76,800 outputs. Thread ${M("i")} owns the pixel in column ${M("i \\bmod 320")} and row ${M("\\lfloor i/320\\rfloor")}. Each pixel combines 289 sampled paths. The magnifier reads the saved RGB bytes. Block and position follow the ${link("launcher/gpu_run.c", "benchmark launcher")} with 128 threads per block.</p>${image()}For example, block 281 and position 62 give index 36,030. Dividing by 320 gives 112 complete rows with remainder 190. These are the row and column shown in the inspector. The floor symbols in the row formula discard the fractional part of the quotient, while the remainder gives the column.<p>The images come from the CPU reference for <code>tree_4</code>, also used to check <code>tree_proved</code>. A pixel’s color cannot tell us which boxes a ray visited. The simulator did record how many instructions it took to compute selected pixels. Compare the loop and the tree at the same index on stairs.</p>${observations}The two counts at index 558 measure the work of interpreting the instructions for the same pixel. A lower count can indicate that a search avoided work. It does not predict elapsed GPU time, where instructions have different costs and many threads execute together.`,
		],
		[
			"Rays and bounding boxes",
			`A ray with origin ${M("o")} and direction ${M("d")} passes through points ${M("o+td")} as the parameter ${M("t")} increases from zero. For a visible surface the search needs the nearest admissible intersection ahead of the origin. Finding one intersection establishes an upper bound on the distance still worth searching. For a shadow ray, any obstruction on the relevant segment can settle the visibility test. ${link("kernels/f32_pixel/src/cast.rt","Intersection search")}
<p>A direct search can examine every object for each ray. A larger scene raises this cost even when almost all objects lie outside the ray’s path. A bounding volume hierarchy (${term("BVH")}) groups objects into boxes. If a ray misses a box, it misses everything inside it. A hit on the box only identifies candidates. In the diagram, changing the slope rotates the ray and changes which groups need individual intersection tests.</p>${box("Illustration · two groups of objects", '<svg id="rays" viewBox="0 0 560 228" aria-label="Ray and candidate boxes"></svg><label>Ray slope × 100 <input type="range" min="-55" max="55" value="-20"></label><output></output>', "Simplified 2D intersection calculation. These circles illustrate pruning, not a recorded path.")}In a larger tree the same reasoning applies recursively. A missed parent box removes every group beneath it. A possible hit requires following child links until the search reaches individual objects. The exhaustive nearest-hit search considers all 27 objects in stairs or 6,251 in town. Traversing the tree costs extra work on a small scene. With tied distances, traversal order can also change which surface wins. ${link("experiments/bvh_speed/README.md", "Scene and timing protocol")}`,
		],
		[
			"What if the tree is wrong?",
			`The tree builder chooses the grouping and the sizes of the boxes. Its choices affect speed, but the proof must cover even a poorly constructed proposal. For example, a tree could omit an object or point back to a node that has already been examined.<p>An enclosing box is useful only if it really contains all the objects the search will skip. A box that is too small could hide the nearest hit. The renderer therefore treats a newly built tree as a proposal. It checks that the object links are present, that links lead back through earlier nodes and that parent boxes enclose the child boxes. A rejected proposal sends the ray through the ordinary loop.</p>
<p>During traversal the proof keeps track of where a possible hit could still be hiding. It must be in a pending node, on the stack, or among the unexamined entries of the current node. Once that set is empty, no closer candidate remains. A full 64-entry stack or a visit count of ${M("2^{20}")} triggers a restart with the exhaustive loop.</p>
<p>This explains why a correctness theorem can coexist with a disappointing benchmark. A renderer that always rejected its trees could still return an allowed picture. The fact that these two scenes actually use their trees comes from tests. ${link("kernels/bvh_pixel/README.md", "Implementation notes")} · ${link("kernels/bvh_pixel/proofs/Sealed.antt", "Enclosure proof")} · ${link("kernels/bvh_pixel/proofs/Walk.antt", "Traversal proof")}</p>`,
		],
		[
			"Three implementations",
			`The original renderer uses 64-bit floating-point arithmetic (<code>f64</code>). A floating-point format stores a limited number of significant digits and an exponent that sets their scale. When an exact value falls between representable numbers, rounding changes the value used in later operations. A small difference in an intersection calculation can even change which branch of the search runs.
<p>The <code>f32</code> renderer uses fewer bits for each single-precision value and reorganizes the work. It accumulates light in a loop and uses precomputed data including a table of sines and cosines. The tree variant changes the intersection search as well. The <a href="${route(2)}">refinement argument</a> applies to the particular program being translated. Replacing the numerical algorithm therefore requires its own contract proof. ${link("kernels/f32_pixel/README.md","Numerical specification")}</p>
<p>For the original kernel the checked functions include the sampling loop, recursive light calculation, geometry, arithmetic helpers and their calls. Proving an isolated intersection routine would leave open whether its caller supplied the right ray or used the answer correctly. Coverage of all 88 instances connects those calls through a pixel. The entry additionally connects the result to a storage location, and the launch theorem accounts for other threads. ${claim("C34")} · ${claim("P14")}</p>` +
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
				`<p>The original renderer uses a slack parameter of one part in a billion. Both f32 contracts allow 3/100,000 slack (${claim("C35")}, ${claim("C37")}). This parameter belongs to the mathematical specification. It does not specify a permitted count of differing image bytes. The hardware comparisons check each renderer against its own CPU reference.</p><p>The smaller counts reflect optimization, including replacing calls with copies of their bodies. A function proof covers calls. The whole file also needs an entry point, declarations and exact text. A launch adds conditions on memory layout and the obligation that different threads write different pixels. ${here(6)}</p>`,
		],
		[
			"Cost of traversal",
			`The chart compares two search strategies within the project. Each pair uses the same scene, resolution and number of sampled paths. The median is the middle measured time after ordering observations by duration. The bars rescale for each resolution, so the printed times are needed to compare different pairs. The tree can save many object tests but also requires box tests and bookkeeping for branches left to visit.` +
			chart +
				"On town at 320 × 240, the tree took 0.48845 seconds versus 16.29582 for the loop. On stairs the loop wins at 64 × 48 and the two are nearly tied at 320 × 240. Each image matched its CPU reference. The comparison tree_4 lacks a contract proof. In a separate benchmark at 1280 × 720, tree_proved took 3.5–3.9 times the CUDA baseline time. That comparison used CUDA events to isolate kernel time. It measures complete implementations, so it cannot separate the effects of code generation, data layout and algorithm choices or assign the difference to verification. " +
				claim("C39") +
				" · " +
				here(7),
		],
	],
	[
		[
			"From bytes to buffers",
			`A ${term("Reduction")} combines a collection of values into one result. A sequential sum starts an accumulator at zero, visits each element in turn and adds its value to the accumulator. Each addition waits for the previous one. Dividing the array into disjoint ranges gives several independent accumulators that can run at the same time.
<p>For exact integer addition, grouping terms does not change the total. For example, the sum of 4, 7, 2 and 9 can be computed as ${M("(4+7)+(2+9)=11+11=22")}. This argument depends on being able to represent the intermediate values. Rounding in floating-point arithmetic can make two groupings disagree, and fixed-width integer arithmetic can lose high bits. The proof below establishes that the latter cannot occur here.</p>
<p>The first launch reads bytes. Each later launch reads unsigned 64-bit partial sums. Set a length and step through the buffers. The illustrated bytes repeat 0 through 255. The browser sums whole cycles at once, using exact integers. Each output buffer feeds the next launch. Select a launch to see its input length and output count, then a thread to see which terms contribute to one output. The final sum refers to the entire original array.</p>${box("How the buffers shrink", input("Input bytes", 65537) + select(["Empty", "256", "257", "65,537", "Maximum"], 3) + '<div id="steps"></div><label>Active thread <input value="0" inputmode="numeric"></label><output id="chunk"></output>', "Each pair of bars shows input above output. Length scales with log₂(count + 1). Select a launch to inspect its threads. Browser calculation from " + link("kernels/sums/src/main.rt", "the kernels") + " and " + link("docs/M13_DESIGN.md", "the launch design") + ".")}`,
		],
		[
			"One owner for each input",
			`Let ${M("n")} be the number of elements in the current input buffer. It counts bytes on the first pass and words thereafter. Each active thread handles at most 256 elements. Thread ${M("i")} begins at ${M("256i")} and stops before ${M("\\min(256i+256,n)")}. Every position belongs to the quotient obtained by dividing it by 256 and discarding the remainder. More explicitly, any position ${M("k")} can be written uniquely as ${M("256i+r")} with a remainder ${M("0 \\le r < 256")}. The quotient identifies the thread and the remainder gives the position within its chunk. This proves both coverage and uniqueness. Adjacent ranges meet without overlapping. The last may be short. The empty slice gets one empty chunk with sum zero.<p>In the loop below, <code>at</code> names the next unread position. One comparison prevents crossing the chunk boundary and the other prevents reading beyond the array. At the start of each iteration <code>sum</code> contains exactly the values already visited in this chunk, added together. Advancing the index after the addition preserves that relationship.</p>${code(
				read("kernels/sums/src/main.rt")
					.split("let length")[1]
					.split("    sum\n")[0]
					.replace(/^ = all.len\(\);/, "let length = all.len();"),
			)}`,
		],
		[
			"Following a short last chunk",
			`Choose 257 bytes. Thread 0 adds 0 through 255. Pairing the first byte with the last, the second with the next to last, and so on gives 128 pairs worth 255 each. Their sum is ${M("128 \\times 255=32640")}. Thread 1 sees just one more byte, zero. The second launch therefore reads two words and returns 32,640. Now choose 258 bytes by typing the length. The second chunk now contains 0 and 1. The first launch writes the two words 32,640 and 1, and thread 0 of the second launch adds those words to obtain 32,641. That single extra byte changes the final answer without changing the number of threads.
<p>The example also shows why counting contributions matters. Omitting a final zero would escape the first test. Partitioning by position protects every input, regardless of its value. In ${record(160)}, the deliberately broken kernels include one that returns zero for a short chunk. Rattle rejects it at the result obligation.</p>
<p>Let ${M("S")} be the sum of the original bytes. Initially the input buffer has total ${M("S")} by definition. If a buffer has this total, replacing each disjoint chunk by its sum includes every term exactly once. The next buffer therefore also has total ${M("S")}. Repeating the argument proves a property of every stage regardless of how many launches are needed. Such a preserved property is called an invariant. When the buffer has one entry, its total is the value of that entry. The lemma <code>keeps_total</code> carries this ${term("Invariant")} from launch to launch. ${record(163)} · ${link("kernels/sums/specs/Lib.antt", "Definitions of part and total")}</p>`,
		],
		[
			"Bounds and termination",
			`A byte has eight bits, so its largest unsigned value is 255. A full first chunk therefore contributes at most ${M("256 \\times 255=65280")}. Later chunks combine sums that can be much larger. The later kernel requires the total of its input to be below ${M("2^{64}")}. Because all terms are nonnegative, every partial sum fits if the total fits. A partition preserves that total. <p>The grid sets a tighter limit than arithmetic. A nonempty input needs ${M("\\lceil n/256\\rceil")} outputs. The ceiling rounds upward to give any leftover elements a thread. The launcher then rounds the thread count up to whole blocks, leaving extra threads that exit without writing. The launcher uses a 32-bit index and requires the total number of threads, including padding to whole blocks of 128, to stay below ${M("2^{32}")} threads. The largest allowed multiple of 128 is therefore ${M("2^{32}-128")}. Multiplying by 256 bytes per chunk gives ${M("2^{40}-2^{15}")} bytes.</p><p>At that maximum, the first buffer holds ${M("2^{32}-128")} words. Dividing by 256 gives half a word less than ${M("2^{24}")}, so rounding upward produces exactly ${M("2^{24}")} words. The next three divisions leave ${M("2^{16}")}, then 256, then one. A smaller starting length cannot require a larger buffer at any step.</p><p>Above one element, rounding the length divided by 256 upward strictly decreases it. AnTT proves that at most five launches suffice, including for the maximum of ${limit.toLocaleString("en-US")} bytes. Since each byte is below ${M("2^8")} and the length is below ${M("2^{40}")}, the total is below ${M("2^{48}")}. This supplies the 64-bit bound needed by every later launch. ${claim("P21")} Counting launches does not establish that the device finishes one.</p>`,
		],
		[
			"Why each result gets fresh storage",
			`The ${link("launcher/sum_launch.c", "sum launcher")} gives every launch a separate output buffer. With 65,537 input bytes the three outputs hold 257, 2 and 1 words. At eight bytes each, that is 2,080 bytes in all, before descriptors and alignment. Later stages account for only 24 bytes.
<p>Separate allocations simplify the argument about memory. A thread can read its input slice without another thread overwriting those inputs with new partial sums. Each input descriptor records a starting address and a length. A correct array of sums is useless to the next kernel if its descriptor still points to the original bytes, or if a write has damaged a later descriptor. The host can set up all the pointers and lengths in advance. It still has to guarantee that the next launch sees the finished writes of the preceding one. ${link("docs/M13_DESIGN.md#memory-for-the-arrays", "Storage analysis")}</p>`,
		],
		[
			"What the combined proof establishes",
			`<span id="what-remains-to-prove"></span>Rattle proves that each kernel returns its chunk’s sum (${claim("C40")}). The PTX proofs cover the files and their entries (${claim("C20")}, ${claim("C34")}). For a completed launch, ${claim("P20")} shows that all the chunk sums occupy their own slots and the rest of shared memory is unchanged. ${record(162)}
<p>The general rule ${claim("P19")} connects those launches. Under the ${link("launch/chain/Chain.antt", "chain model")}, launches finish in order, program memory stays intact and visible between them, and stacks stay separate. The proof establishes that each next kernel finds the array it needs. Since a round preserves the total and the last array contains one word, that word is the sum. ${claim("P21")} · ${record(163)}</p>
<p>In a manual run, <code>antt-core</code> checked <code>Final.sum</code> together with both kernel proofs, with no axioms. It rejected the proofs when swapped. The ${link("launch/sums/README.md#run-it", "combined check")} is separate from the regular suite. ${record(164)}</p>
<p>${claim("P22")} adds a condition on the C launcher. A zero status must mean the ${link("launch/sums/Promises.antt", "host promise")} held, including correct initial data, buffers and completed launches. The launcher checks length, file hashes, address range, alignment and stack limit, and waits after each launch. The fake driver can deliberately report an unusable allocation or an insufficient stack. The follow-up audit (pull request #65) tested five cases, including a stack one byte too small, a misaligned address and an allocation that begins within the allowed interval but extends beyond it. In each case the launcher refuses the operation and leaves the caller’s result untouched. Removing the corresponding guard lets the faulty case proceed. The C code and driver remain trusted. ${record(165)}</p>
<p>The simulator matched 15 CPU sums through 65,537 bytes (${record(160)}). On one RTX 4080 SUPER with driver 621.47, all 81 slices matched, including a five-launch case of ${M("2^{32}+1")} bytes. That run stopped well below the proof’s length bound. ${record(166)}</p>`,
		],
	],
	[
		[
			"A separable filter",
			`For a grayscale image, each input byte describes the brightness at one position. The blur computes a new brightness from the pixel and its neighbors. It takes five positions across each of five rows centered on the output position. Each value contributes in proportion to a weight, with nearby positions contributing more.
<p>A weighted average divides the weighted sum by the sum of the weights. This division, called normalization, keeps a region of uniform brightness unchanged. Each axis uses weights 1, 4, 6, 4, 1. Their sum is 16, so a row of five equal values contributes 16 times that value before normalization.</p> Compare the left input with a processing stage on the right. Move the divider, then choose a pixel to inspect all five rows. The example uses a grayscale crop of stairs, with RGB channels averaged to make the input.${box("Explore the two passes", select(["Rows", "Columns", "Final"], 2) + '<canvas id="blur" width="96" height="60" tabindex="0" aria-label="Select a pixel, or move with the arrow keys"></canvas><label>Original share <input type="range" value="45"></label><output></output>', "The display scales intermediate sums to grayscale. Each input is paired with its horizontal weight. The last column shows the exact row sum and the vertical weight applied to it. " + link("kernels/blur/src/main.rt", "Kernel source"))}`,
		],
		[
			"The intermediate array",
			`At an edge the nearest pixel repeats. For a position at the left edge, the first two samples fall outside the image. Both take the value in column zero, which also provides the center sample. In this way the coefficients still sum to 16.
<p>For a row containing 10, 20, 30, 40 and 50, the horizontal sum is ${M("10+80+180+160+50=480")}. Dividing by 16 would give 30. The first pass retains 480 instead. If all five contributing rows are identical, the vertical pass gives ${M("16 \\times 480=7680")}. Dividing by 256 then restores the average of 30.</p> Each row contributes at most ${M("16 \\cdot 255=4080")}. The first kernel stores these sums as u32 values. Applying the same weights down a column gives a numerator up to 65,280. Adding 128 and dividing by 256 with integer truncation rounds to the nearest byte, with ties up.`,
		],
		[
			"Where the 25 weights come from",
			`<p>Write ${M("p_{ij}")} for the intensity in row ${M("i")} and column ${M("j")} of the neighborhood, with both positions numbered zero through four. Let ${M("w_j")} be the corresponding horizontal coefficient. The first pass stores ${M("r_i=\\sum_{j=0}^4 w_j p_{ij}")} for each row.</p>
<p>The second pass forms ${M("\\sum_{i=0}^4 w_i r_i")}. Substituting the expression for each row and distributing the multiplication gives a coefficient ${M("w_i w_j")} for each input. The total weight is therefore ${M("16 \\times 16=256")}. Each horizontal weight is multiplied by the vertical weight of its row. For example, the center receives a factor of 6 in both directions, so it contributes 36 times as much as a corner. The following grid gives the numerator weights before division.</p>
${box("Outer product · total weight 256", '<div class="weights">' + weights.flatMap((y) => weights.map((x) => '<span style="--amount:' + Math.round(x * y * 1.5) + '%">' + x * y + "</span>")).join("") + "</div>", "A corner contributes 1/256. At the image edge several cells can refer to the same source pixel.")}
A direct implementation reads 25 contributions per output. With two passes, neighboring outputs reuse row sums. That reduces the filter to five horizontal and five vertical contributions per pixel across the image, at the cost of writing and reading an intermediate array. ${link("kernels/blur/specs/Lib.antt", "Filter definition")}`,
		],
		[
			"A one-unit difference",
			`In the proof’s two-by-two example only the bottom-right pixel is one. At that pixel the clamped weights on the right add to 11. The center, one step right and two steps right all refer to that last column, with weights 6, 4 and 1. The bottom row repeats in the same way. All other contributions are zero.
<p>Keeping the horizontal sum of 11 gives a vertical numerator of ${M("11 \\times 11=121")}. Half of 256 is 128, so the exact average rounds down to zero. Rounding the horizontal average of 11/16 first produces one. The vertical average then becomes 11/16 again, which rounds up to one. The controls below display integer division after adding half the divisor, the implementation’s way of rounding ties upward.</p>${box(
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
			`One unit can be visually imperceptible, but the specification fixes an exact output byte. The counterexample rules out replacing the specified algorithm with one that rounds twice. The bound on the size of that error answers a different question about how far the alternative can deviate.
<p>The proof uses two properties of the intermediate list. Every entry must be small enough for the next call, and each must be the correct weighted sum at its particular position. A list of zeros could satisfy the first condition while violating the second. AnTT establishes that row results satisfy the column bound and that the two list operations give the 5 × 5 weighted average. Rounding twice can change a result by at most one. Rattle proves both kernel contracts without overflow. AnTT accounts for each complete PTX file for one thread.</p><p>To apply ${claim("P19")}, it remains to prove what each launch writes, that the second sees the first array with its dimensions intact, and that the joined proof covers the final bytes. Simulation matched the reference on 32 pictures and selected pixels of four larger ones. No GPU run is recorded. ${link("docs/M12_DESIGN.md#what-is-left-to-prove", "Launch obligations")} · ${claim("C45")} · ${claim("C46")} · ${claim("C47")} · ${record(180)} · ${record(181)} · ${link("kernels/blur/proofs/Passes.antt")}</p>`,
		],
	],
	[
		[
			"Dependencies",
			`A component is trusted for a particular conclusion if a fault in that component could invalidate the conclusion even when the checks succeed. The list depends on the conclusion. For example, a defective GPU cannot change whether a deduction is valid. It can change whether a physical execution produces the predicted bytes.
<p>A formal definition gives a mathematical meaning to an operation such as reading a memory location or returning a color. A statement uses those definitions to express a relationship. In the pixel example the relationship connects the scene and index supplied at the start to the bytes found at a particular address at the end. Omitting the address could leave a misplaced result undetected even if the color calculation were fully proved.</p>
<p>A theorem states exactly what follows from its premises. A proof supplies the deductions. The checker verifies those deductions, but cannot tell whether the statement captures the intended picture or whether a GPU implements the formal rules. The parts we rely on form the ${term("Trusted computing base")}. A proof term represents the deductions as data. AnTT checks that the term has the type expressing the requested statement. A faulty proof generator can produce a term that fails this check. To infer the intended result from acceptance, the reader still needs confidence in the checker and in the statement it was asked to check.</p>
<p>Select a component in the inventory to compare what has been proved, what has been tested and what remains assumed. The first two groups concern the program and its interpretation. The last two concern the conditions needed to apply that interpretation to a run.</p>${diagram}
Rattle translates both the function and the clauses describing its contract. The linked pixel proofs concern the MIR that actually came out. Rechecking those terms reduces dependence on the compiler’s declaration of success. It cannot establish that the source was translated correctly or that the author intended the translated contract. ${link("docs/TRUST.md#from-source-to-picture","Source assumptions")}
<p>MIR semantics define the meaning of a call, the layout of its data and the operations available to it. The PTX model describes instruction steps on a state containing registers and memory. A refinement proof relates these two descriptions. If an instruction rule assigns the wrong value to a particular conversion, a valid deduction using that rule may predict a value that the device never produces. Comparisons with the simulator and hardware test that correspondence on specific cases. ${claim("C21")}</p>
<p>For optimized renderers another dependency enters before PTX generation. A rewrite that removes a sample changes the input to the backend. The PTX can faithfully implement that altered calculation. In ${record(126)} the reduction from 289 to 288 paths illustrates this problem. Comparing pixels against the CPU exercises a part of the chain that the PTX proof begins too late to check.</p>`,
		],
		[
			"A file can contain the right code and run something else",
			`There are three identity requirements. The proof must describe all the executable text, the entry must invoke the requested function, and the bytes supplied to the driver must be those covered by the proof. The project has encountered failures of the first two checks.
<p>An earlier theorem could find the expected function text even when it was inside a block comment. Another function outside the comment could be the one a GPU actually ran. The proof said something true about a piece of text, but that property was too weak.</p>
<p>The strengthened theorem accounts for the complete file in order. It checks the header, tables, prototypes, functions and entry. The gaps between pieces have a restricted grammar for empty lines and line comments. Those gaps cannot start a block comment or conceal a second entry. ${record(150)} · ${record(151)} · ${link("refinement/src/Text.antt", "Comment rules")}</p>
<p>Even a complete file can carry the wrong name. A proof for <code>half</code> once passed under the name <code>add</code>. Now ${link("tests/refinement/whose.py", "the identity check")} asks AnTT to connect the entry name and the called function’s MIR identifier to the requested kernel. We still trust the script to request the right identifier. ${record(190)}</p><p>A different question remains at load time. The f64 and sum launchers compare file hashes with expected values. Correct comparison and unchanged memory between that check and loading are assumptions about the running system. ${link("launcher/pixel_launch.c", "Host code")}</p>`,
		],
		[
			"The trust ladder",
			`The ${link("docs/ROADMAP.md", "roadmap")} places the original pixel kernel at <strong>Level 1</strong>. Several parts of Level 2 have proofs. Each row describes a proposed boundary for a claim. Moving the boundary toward the device requires another relationship to be justified. For instance, a proof about one thread’s PTX instructions can establish the value it stores in isolation. For a grid the proof must also exclude another thread overwriting that value before the host reads it.${table([["Level", "Proven", "Trusted"], ...matrix("docs/ROADMAP.md").slice(0, 4)])}
The ladder is a short classification. Even the row describing PTX refinement omits dependencies of a complete picture, including the model of interleaving and the C launcher. This is why the presence of a proof for every original renderer function does not by itself change the recorded level. ${link("docs/TRUST.md#the-ladders-level-2","Interpretation of Level 2")}`,
		],
		[
			"A conditional launch",
			`A thread uses a stack to keep temporary storage for calls that have begun and have yet to return. In a recursive calculation several instances of the same function may be active at once. Each needs a separate region, called a frame, to protect the caller’s values. Assembly can add storage beyond the amount declared in PTX.
<p>For the original renderer, ${claim("P14")} covers completed launches with a valid scene and driver setup. Threads may interleave in any modeled order. No thread touches another’s writes. Ruling out traps requires aligned, separate frames, room for every call and successful stack checks. In ${link("golden/pixel.ptx", "pixel.ptx")} each of the two <code>isspacep.local</code> checks is followed by a trap if it fails. The two checks occur in <code>dice::shifted</code> and <code>Iter::next</code>. If a call cannot obtain a frame, the model supplies no continuation for the proof to follow. Establishing that modeled steps are defined therefore cannot establish that a physical device always has sufficient space. ${claim("C30")} · ${claim("C33")}</p>
<p>The launch model assumes that the driver sets up the requested grid and that private stacks and shared data are laid out as specified. Applying the conclusion to hardware requires the actual memory system to give the modeled behavior for these independent accesses. It also requires a completed launch. A statement about the final array supplies no upper bound on the time to obtain it.</p>
<p>${claim("P15")} needs the launcher and driver to ensure <code>MayGiveZero</code> on success. Either there are no pixels, or the launch covered all pixels on the supplied scene and the host copied the output. This establishes the result promised to the caller in ${claim("P4")}. The C call’s safety is still trusted. A driver can also miscompile valid PTX, as in ${claim("T7")}.</p>
<p>An axiom is a proposition admitted without a proof in the logic. A report of zero axioms means that the derivation needs no such additions. A conditional theorem can have zero axioms because its hypotheses are part of the statement. Proving that a successful launch gives a sum <em>if</em> the launcher keeps its promise leaves the behavior of the C implementation to be justified separately.</p>
<p>The word “kernel” also denotes the checking core of a proof assistant. The ordinary AnTT checker and <code>antt-core</code> in its main mode use the same checking kernel. Running the latter repeats the check without relying on the elaborator that turned the written proof into a term. A second kernel implements separately justified rules. Both AnTT kernels accepted the eleven linked pixel statements. The second refused seven wrong joins. They share a reader and integer library. The authors’ soundness result for its rules is unpublished and applies to the axiom-free picture theorem, while the host theorem uses excluded middle. Excluded middle permits reasoning that a proposition holds or its negation holds. The final host statement uses that principle. For the reduction the recorded combined check used the main kernel. The second-kernel result for the renderer cannot be extended to that run. ${claim("R3")} · ${record(172)} · ${link("docs/TRUST.md", "Full inventory")}</p>`,
		],
	],
	[
		[
			"Evidence index",
			`In the original renderer the proof concerns which colors are permitted. The hardware experiment checks agreement with the CPU bytes for two sizes of one scene. The proof covers a family of inputs under a model, while the experiment includes a real driver and device for a small part of that family. ${claim("P6")} · ${claim("P14")}
<p>The reduction tests exercise a different boundary. A short input can complete in a single launch without ever reading a previous launch’s output. The five-launch case exercises repeated changes of buffer and length as well as the transition between kernels. A match there is evidence about the host implementation. The general argument that no length in range needs a sixth launch comes from the arithmetic proof. ${record(163)} · ${record(166)}</p>
<p>For the optimized renderers, counting individual transformations can obscure dependencies. A function that incorporates the body of a second function also needs a justification for the incorporated code. Consequently, even many successful checks can leave every surviving function outside the complete derivation. The index distinguishes transformation steps from functions whose dependencies are covered. ${record(149)}</p>
<p>The filters separate proof records, tests and timings. Each evidence number identifies a particular experiment and its conditions. Earlier failures explain why later checks were introduced.</p>` +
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
			`A positive test supplies a case expected to succeed. A negative test deliberately violates a condition and expects a refusal or detectable difference. Both are needed when evaluating a checker. A checker that always rejected its input would catch every deliberately broken example while accepting no useful programs.
<p>Mutation testing makes the change small enough to identify what is being exercised. For the sum kernels, the simulator first identified instruction edits that actually changed results. AnTT refused the proposed proofs for those variants. This selection matters because an edit can leave behavior unchanged, as the register substitution in <a href="${route(2)}">translation validation</a> illustrates. ${record(160)}</p>
<p>Differential testing compares two ways of computing an answer on the same data. The reference answer depends on the experiment. A simulator comparison asks whether an executable interpretation of PTX agrees with a CPU implementation. A model comparison asks whether a formal instruction rule and an independently executed program agree. A mutation experiment asks whether a checker can distinguish a carefully changed artifact.</p>
<p>Random instruction sequences extend the comparison beyond patterns that the backend normally emits. In the hardware experiment, instrumentation records a register result and then supplies the model’s value before continuing. Otherwise one wrong value could cause many later instructions to disagree even when they worked correctly. This design isolates individual operations at the cost of changing the execution being measured. It cannot establish the behavior of arbitrary concurrent programs. ${record(80)} · ${record(81)}</p>
<p>In the hardware suite, the usual comparison is byte for byte. The comparator accepts one floating-point NaN in place of another. Different NaN payloads can therefore pass. These tests say nothing about inputs that were never supplied. ${link("launcher/gpu_run.c", "Comparator")} · ${link("docs/CLAIMS.md#c9-the-gpu-runs", "Hardware record")}</p>`,
		],
		[
			"A real compiler discrepancy",
			`PTX expresses what should happen before the driver translates it to device instructions. The operation <code>x | 1</code> sets the lowest bit of an integer, so the result is odd. An odd integer squared is odd. Even if high bits of the product are discarded, the lowest bit must remain one. In ${claim("T7")}, the optimized driver returned zero for the low bit of <code>(x | 1) * (x | 1)</code> on one RTX 4080 SUPER. Disabling optimization restored one. Agreement for 314 random programs in ${record(81)} cannot rule out this separate failure. The backend’s tested form placed the product inside a function and gave the right answer. This does not guarantee that the same arrangement will protect a different program or a different driver. ${record(102)}`,
		],
		[
			"Loop versus tree",
			`The timing comparison fixes an image size and scene before varying the search algorithm. On stairs, only 27 objects are candidates. On town, eliminating a large subtree can remove thousands of candidates. The two scenes therefore test different balances between the cost of traversing a tree and the cost of direct intersection tests. The chart shows measured medians, without estimating how much time each operation consumed.` +
			chart +
				"The CUDA comparison uses a different launcher. On town at 320 × 240 the same tree_proved PTX took 488 ms with the original launcher and 147 ms with the benchmark launcher. They used different memory allocation methods. The cause was not isolated, so the CUDA ratios cannot be applied to these medians. " +
				record(124) +
				" · " +
				claim("C39") +
				" · " +
				link("docs/EVIDENCE.md", "All records") +
				`<p>The CUDA study measured time on the device using events around the kernel. The baseline allowed a predetermined image tolerance, while a separate CUDA implementation of the same algorithm produced identical bytes. The authors repeated the benchmark after the first run exceeded its uncertainty criterion on stairs at 320 × 240. That case remained inconclusive. Neither larger images nor repeated rounds on one device establish a speed ratio for other scenes or architectures. ${record(125)}</p>
<p>Reproduction checks address another source of uncertainty. Regenerating a reference image tests whether a comparison depends on unexplained saved data. Rebuilding a linked proof tests whether the recorded acceptance can be obtained again. The container failure at shutdown interrupted the latter procedure even though a subsequent manual check accepted the terms. The distinction matters to anyone assessing whether the full procedure runs unattended. ${record(170)} · ${record(171)}</p>`,
		],
	],
	[
		[
			"Implementation map",
			`The same compilation produces material for two different consumers. The driver needs a file containing instructions and an entry point. The proof checker needs a description of the input program, the proposed correspondence between operations and the exact text of the output. Execution can proceed without checking a proof, and the proof can be checked without a GPU.
<p>The compilation view follows the files. Rattle’s verdict identifies the linked program whose MIR satisfies the verification obligations. Starting from the requested kernel, the backend follows calls to determine which functions it needs. On the original path it uses the verdict’s MIR directly. For the optimized renderers it receives a rewritten program. The driver sees only the resulting PTX and the launch parameters supplied by the host.</p>
<p>The proof view follows the dependencies of a conclusion about the returned image. Read each step as a relationship that the next argument needs. Where two steps mention a program, both must refer to the same functions, types and data layout. A missing connection at an earlier step limits the conclusion even if every later check succeeds.</p>` +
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
			`A generic function can describe the same operation on several types. Before selecting instructions the backend determines the concrete type arguments at each reachable call. A call operating on a 64-bit integer may require different instructions and storage from one operating on a 32-bit integer. Each required specialization becomes a PTX function. This explains why coverage counts function instances. Calls whose targets cannot be resolved in this way, such as indirect calls through function pointers, fall outside this approach.
<p>Storage choices must preserve the interpretation of each value. Small scalars occupy 32-bit registers. Signed values must be sign-extended again after wrapping. Pointers and 64-bit integers use 64 bits. Small structures split into registers. Larger arrays and enums use fixed offsets in a thread-local frame.<p>For example, adding one to an unsigned eight-bit value of 255 with wrapping arithmetic must produce zero. A 32-bit addition alone would leave 256. The emitter’s <code>normalize</code> operation restores the required representation before a later comparison can observe the extra bit. ${link("rattle-ptx/src/emit.rs","Emitter")}</p>
<p>The application binary interface (${term("ABI")}) specifies where a caller puts its arguments and where it finds a return value. The convention here sends narrow arguments across calls at 32 bits or wider. Aggregates cross as parameter byte arrays. Generic pointers can address a frame or global memory. The model admits arbitrarily nested calls. A real launch needs enough stack space, separate aligned frames and successful address checks. ${link("docs/DESIGN.md", "Design §§4–5")} · ${link("refinement/src/Abi.antt")}</p>`,
		],
		[
			"From a block to an address",
			`A call takes an index as an ordinary argument. The host, however, asks the driver for a number of whole blocks. With 131 outputs and 128 threads per block, one block would leave three outputs missing, so the launch needs two blocks. Of the 256 threads, 125 have no result to compute.
<p>The function body knows nothing about the grid. A separate wrapper, <code>.entry</code>, reads three hardware identifiers. Multiply the block number by the block size and add the thread’s position within its block. The result selects the output slot. The marker below follows the selected index. Moving from 130 to 131 crosses the active range. Reducing the count to 128 removes the entire second block, so a thread there never starts.</p>
${box("double · entry arithmetic", '<label>Output count <input id="count" type="range" min="1" max="256" value="131"></label><label>Thread index <input id="lane" type="range" min="0" max="255" value="130"></label><output id="entry"></output>', "Illustration with 128 threads per block. Addresses are byte offsets relative to the output base. " + claim("C34"))}
${code(read(file).split("\n").slice(35, 43).join("\n"))}
In the ${link(file, "generated entry")}, <code>%r5</code> holds the index. If it reaches the count, the branch skips the call and store. Otherwise the last multiply-add above computes the address of an eight-byte result. Distinct active indices yield disjoint writes provided the calculation fits and the allocation is valid. The proof also needs the output region to be separate from the shared input.`,
		],
		[
			"Refinement and text",
			`The emitter chooses a sequence of instructions for each MIR operation. At a boundary between operations the proof needs to recover the MIR values from the PTX state. During the sequence a temporary can hold a result that has yet to reach its assigned destination, as in <a href="${route(1)}">the multiplication example</a>. A loop adds the obligation to recover that correspondence each time execution returns to its head.
<p>The proof generator records the instruction terms, local placements and tables. AnTT checks the certificate against the decoded MIR and printed PTX. In the formal processor an undefined operation has no permitted run, so the proof must exclude it. Function-level reasoning alone cannot exclude extra text elsewhere in the file. The ${link("refinement/README.md#the-whole-file", "whole-file theorem")} accounts for the surrounding program too.</p>
<p>At load time the original renderer’s launcher compares a digest of the PTX with an expected digest. A separate check connects the proof’s text to the committed reference. Together these checks address accidental substitution between checking and loading. The driver’s subsequent compilation remains outside the argument. The <a href="${route(7)}">hardware experiments</a> exercise that additional translation.</p>`,
		],
		[
			"How calls fit together",
			`A caller needs a guarantee about the result it receives from a nested call. Inlining every callee would repeat work and make recursive calls especially awkward. The checker instead establishes that the arguments and machine state meet the callee’s entry conditions. It then continues under the return relation for that callee.
<p>The composition theorem joins these local arguments. In the PTX model, returning restores the caller’s registers and parameters. This permits a proof of a recursive function without unrolling it to a fixed depth. On hardware a finite stack must still accommodate the actual call depth. ${link("docs/DESIGN.md#81-the-approach", "Function composition")} · ${link("refinement/README.md", "Refinement details")}</p>`,
		],
		[
			"Optimization and composition",
			`Inlining replaces a call with the body of its target. This can expose a known argument to an arithmetic expression, allowing the optimizer to evaluate it in advance and remove a branch. The optimized body may have fewer calls and a different set of locals. A proof about the original body cannot simply be applied to that new sequence of operations.
<p>Let the original program be ${M("A")}, the rewritten program ${M("B")} and the generated instructions ${M("P")}. If every relevant outcome of ${M("P")} is permitted by ${M("B")}, and every such outcome of ${M("B")} is permitted by ${M("A")}, then the original contract constrains the result of ${M("P")}. This reasoning requires the same notion of an outcome on both sides of the intermediate step. A theorem about the exit value of an entire program, for example, need not say anything about the return value of an individual call whose result is discarded.</p>
<p>The project uses a program that calls the kernel and checks a proposed answer. Its proof connects a successful check to the kernel contract. To apply the optimizer theorem in this setting, a derivation must account for the actual transformations from the original functions to the ones supplied to the backend. The subsequent PTX argument starts from those rewritten functions.</p>
<p>The distinction is visible in the scope of the optimizer theorems. ${claim("P16")} gives a conditional bridge. The small program <code>walk</code> has a derivation (${claim("P17")}). The bridge requires a program that produces bytes, makes no system calls and has a contract that can be satisfied in only one way. The derivation for <code>walk</code> covers that small program and its callees. It establishes no property of a renderer.</p><p> The renderer derivations cover ${derived[0]} original functions for the loop and ${derived[1]} for the tree. Neither includes the root (${claim("P18")}, ${record(149)}).</p><p>The entry computes block × block size + lane and skips indices outside the count. A thread proof connects a returned value to its output address. A launch proof must also show that arbitrary interleavings preserve those values. Connecting separate launches additionally requires a preserved memory state between grids. ${link("launch/README.md", "Launch derivation")} · ${here(4)}</p>`,
		],
	],
	[
		[
			"Sharing a partial sum",
			`In the <a href="${route(4)}">parallel reduction</a>, a new launch combines the results from several chunks. The previous proof exploits a restriction on access. During a launch, each thread can read the original array and write its own result, and no other thread consumes that result until the launch ends. This makes the order in which threads finish irrelevant to their answers.
<p>In a proposed cooperative version, threads of one block would exchange partial sums through ${term("Shared memory")}, storage accessible to the block. One thread could combine those partial sums before the block finishes. Combining results across blocks could still require further launches. Within the block, a reader would now depend on an action performed by a different thread.</p>
<p>The figure reduces the example to two threads with two inputs each. In independent mode T0 computes 2 + 3 and T1 computes 4 + 5. Each writes its own output. A later step can add 5 and 9 to obtain 14. In the cooperative modes the two slots start at zero and T0 reads both slots once to save the final answer.</p>${cooperation}
An interleaving is an ordering of the threads’ actions that respects the order within each thread. With T0 running first and no barrier, T0 stores 5 and reads the second slot while it still holds zero. T1 eventually stores 9, but that write cannot change the answer already saved by T0. The interleaved schedule places both stores before the read. The same unsynchronized code then saves 14.
<p>With the ${term("Barrier")} enabled, each thread stores its partial sum and signals arrival. The waiting state means T0 has finished its own store but cannot yet perform the read. T1’s arrival releases the participants. Both slots are then available to T0 under the example’s visibility rules. This is the ordering a proof would have to justify for every allowed execution.</p>
<p>The present map kernel takes a read-only context and an index and returns one value. A cooperative contract would have to describe a group’s work, including who writes each slot and when the group may read it. The roadmap leaves the decision to start this work until after the blur. The first question is how to express cooperation in Rattle and its MIR. ${link("docs/ROADMAP.md#m14-shared-memory-and-barriers", "Shared memory proposal")}</p>`,
		],
		[
			"Waiting and finishing",
			`<p>Functional correctness here means returning the sum of all four inputs. Freedom from a ${term("Data race")} requires showing that conflicting accesses are ordered or protected, even in a run that happens to give 14. The barrier provides that ${term("Synchronization")}. As in <a href="${route(2)}">the multiplication example</a>, one successful test can hide the bug.</p><p>A barrier can leave readers stuck if a required writer skips it. Freedom from ${term("Deadlock")} means that while work remains, some thread can proceed. That alone cannot tell us whether a particular ready thread will ever get a turn. For example, a scheduling rule that continually passes over a ready writer could leave a reader waiting even though the writer could proceed. A fairness assumption specifies which opportunities a scheduler must eventually grant. The proposed argument separates the existence of a possible next step from the guarantee that every participant eventually finishes.</p>
<p>A termination proof would bound the work between barriers and the number of barriers, then state exactly what ${term("Scheduling fairness")} it needs. Today’s ${link("launch/thread/Model.antt", "launch model")} reasons about independent threads.</p>`,
		],
		[
			"When two writers share a counter",
			`A histogram assigns each input to a category and stores a count for each category in a bin. Different inputs can belong to the same bin, so two threads can need to update the same address. An ordinary increment consists of a read, an addition to a private value and a write. Even if every individual read and write completes intact, the sequence can lose a contribution.
<p>For example, two threads can both read 7 from the same bin. Each adds one and writes 8. One contribution disappears. With a suitable ${term("Atomic operation")}, each increment reads and updates the bin as one action. The two increments take the count to 9.</p>
<p>A proof would need the right ${term("Memory scope")} to cover both writers and ${term("Memory ordering")} rules to justify what a reader sees after the launch. A guarantee limited to one block would leave updates from different blocks outside its scope. Ordering is a separate issue. Protecting the update to one counter does not automatically establish when the contents of all bins become visible to the program that consumes them.</p><p>PTX can allow observations beyond the simple interleavings above. The ${link("docs/ROADMAP.md#m15-atomics", "proposed histogram")} has fixed bins and bounded inputs to prevent overflow. The goal covers only the operations and scopes it needs. The backend currently refuses atomics (${claim("C11")}).</p>`,
		],
		[
			"Connecting the remaining proofs",
			`Even for independent threads, the end of one theorem must match the start of the next. The f32 contract concerns the original MIR. The PTX proof begins after optimization. Development branches extend the optimizer checks and automate the combined sum proof. Neither change is in the revision documented here. Completing the ${link("docs/ROADMAP.md#m10-the-optimized-kernel-from-the-verdict-to-the-launch", "derivation")} would still leave the layout of the scene, tree and tables, the launch and the host’s promise to load the checked file. For the ${link("docs/M12_DESIGN.md#what-is-left-to-prove", "blur")}, the missing link is showing how the first launch leaves exactly the array the second consumes. The ${link("docs/M13_DESIGN.md", "sum")} supplies a working example of that argument.
<p>At 1280 × 720 the tree took 2.7–2.9 times as long as the same algorithm in CUDA C++ on the two measured scenes (${claim("C39")}). Evaluating a faster layout would require checking that reads still recover the intended values and repeating the timing comparison under the same protocol. If cooperative proofs become practical, prefix sums and tiled image filters would be useful further experiments. The present measurements give no prediction of their speed.</p>`,
		],
	],
	[
		[
			"Simulate saved PTX",
			`The browser figures illustrate selected calculations. The first command below instead reads committed PTX, interprets its instructions and compares the results with reference bytes stored in the repository. This isolates the executable simulator from the work of rebuilding the compiler or checking proof terms. For the first local experiment use Python 3.13 with <code>math.fma</code>. No GPU, compiler or third-party modules are required. On Windows you can substitute <code>py -3.13</code> for <code>python3.13</code>. ${code("python3.13 tools/demo.py")}Expect four matching products, four differences after mutation and 64 matching filter pixels. The ${term("Simulator")} interprets PTX, so it cannot detect a later driver miscompilation. ${link("tools/ptxsim.py")}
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
			`The simulator used an existing translation. To investigate whether the backend produces that translation again, the next steps build the backend and regenerate the pixel program from the pinned upstream sources. Assembly, when available, also checks whether NVIDIA’s offline tools accept the result for the selected targets. Acceptance by the assembler alone establishes no relation to the original contract.<p>For fresh translations and proofs without a GPU, use Ubuntu 24.04 x86-64 with AVX2, 16 GB RAM and 30 GB free. Setup uses sudo for packages and downloads about 2 GB including an unofficial SHA-256-pinned compiler. The compiler and cached library proofs are pinned by hash. A digest lets the setup script recognize the selected file. It cannot establish how that file was produced. Independently building the compiler from upstream source and comparing the result would test the relationship between the distributed executable and its stated source. A matching build could still reproduce an error in that source.</p> ${record(63)} · ${link("docs/TRUST.md#what-builds-and-checks", "Build assumptions")} ${code("bash scripts/setup.sh\n. ~/rattle-gpu-env/env.sh\nscripts/build_rattle_ptx.sh\nscripts/make_kernel.sh")}The last two commands build the backend and regenerate the pixel kernel under <code>out/regen</code>. The second assembles it if ptxas is available. ${link("scripts/make_kernel.sh")}`,
		],
		[
			"Check the proofs",
			`With the environment sourced, the full suite regenerates translations, checks proof candidates against the model, runs rejection tests and compares simulated output with references. A successful suite reports <code>GREEN</code>. The second command uses artifacts created by the first to check the original multiplication and the two deliberate changes discussed in <a href="${route(2)}">Chapter 03</a>. Its expected result includes refusals. Allow about an hour on four cores and 21 GB for output. These steps reuse installed library proof results. The later link procedure addresses a different dependency. ${code("scripts/check.sh --full\npython3.13 tools/demo.py --proof")}The example requires <code>out/proved</code> from the suite. A green suite checks the recorded pixel launch acceptance against current files.<p>To rebuild the library proofs and recheck the pixel launch with both AnTT kernels, allow 25 GB of disk and 15 GB of memory. Use a fresh weekly work directory. ${link("scripts/weekly.sh", "Weekly checks")}</p> ${code("scripts/weekly.sh link")}The combined sum proof needs its own ${link("launch/sums/README.md#run-it", "four steps")} after the suite, with 15 GB of memory and 20 GB of disk (${record(164)}, ${record(165)}).<p>A separate reproduction run reduces the risk of relying on output left by a previous build. The script clones the committed revision, gives the steps a fresh home directory and records their results individually. Its default stages cover setup, full checks, CPU references and the pixel link. The combined sum check and hardware measurements require their own commands.</p><p>For a separate clone of the last commit with setup, full checks, CPU references and link, reserve 52 GB and use a fresh work directory. Use <code>--init</code> in Docker. In the recorded container run, Bazel shutdown stalled. The authors completed the link manually. Check <code>report.md</code> for failed or skipped steps. ${claim("R1")} · ${claim("R2")}</p> ${code('scripts/reproduce.sh "$HOME/rattle-reproduction"')}${link("scripts/reproduce.sh", "Resource estimates")} · ${record(171)}`,
		],
		[
			"Test a physical GPU",
			`<p>The hardware path loads saved PTX through the NVIDIA driver. Its comparison includes device compilation, launch setup and the transfer of results back to the host. Record the device and driver version along with the output, since the driver can translate the same PTX differently across systems.</p><p>Use Linux or WSL2 with a C compiler, a Turing or newer NVIDIA GPU and a driver supporting CUDA 12.5 or later. These commands use committed PTX without the CUDA toolkit. The ${link("experiments/bvh_speed/run.sh", "second script")} times two trees and a loop, including the experimental tree_4.</p>${code('scripts/gpu_test.sh\nNAMES="loop tree_4 tree_proved" experiments/bvh_speed/run.sh')}For the reduction, the default runs 80 cases. Add <code>--large</code> for the five-launch case, requiring 4.2 GB of GPU memory and 8.4 GB of host memory. ${code("scripts/gpu_sum.sh --large")}A pass establishes agreement for these cases on your system. ${record(166)} · ${link("README.md", "Repository instructions")}`,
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
