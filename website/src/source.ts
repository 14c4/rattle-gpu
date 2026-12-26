import { readFileSync, existsSync } from "node:fs";
import { renderToString } from "katex";
import { findings, terms, route, pages } from "./data";
const root = "../";
export const repo = "https://github.com/14c4/rattle-gpu";
const rev = "a6a1f599ffce79df9898146dd3e3210e9558f462";
const read = (f: string) => readFileSync(root + f, "utf8");
const esc = (s: string) =>
	s.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
function link(path: string, label = path) {
	const [file] = path.split("#");
	if (!existsSync(root + file)) throw Error(path);
	return (
		'<a href="' + repo + "/blob/" + rev + "/" + path + '">' + label + "</a>"
	);
}
const evidence = read("docs/EVIDENCE.md").split("\n");
function record(id: number) {
	const i = evidence.findIndex((l) => l.startsWith("## E" + id + "."));
	if (i < 0) throw Error("Missing E" + id);
	return link("docs/EVIDENCE.md#L" + (i + 1), "E" + id);
}
const claims = read("docs/CLAIMS.md").split("\n");
function claim(id: string) {
	const i = claims.findIndex(
		(l) => l.startsWith("| " + id + " ") || l.startsWith("### " + id + "."),
	);
	if (i < 0) throw Error(id);
	return link("docs/CLAIMS.md#L" + (i + 1), id);
}
const M = (s: string) => renderToString(s, { throwOnError: true });
const term = (name: string) =>
	'<button class="term" data-term="' +
	name +
	'">' +
	(["Thread", "Optimizer", "Simulator", "Reduction"].includes(name)
		? name.toLowerCase()
		: name) +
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
const mir = readFileSync("fixtures/double.mir.txt", "utf8")
	.trim()
	.split("\n")
	.slice(4);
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
		"Move over the image or use the arrow keys. Original 320 × 240 renders · " +
			record(119),
	);
const paths = ["Source", "MIR", "PTX", "Proof", "Launch"];
const pipeline = box(
	"Compilation and verification",
	select(paths) + '<output id="pipeline"></output>',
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
		"A faulty verdict could certify the wrong program. P13–15 independently recheck terms.",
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
		"refinement/src/Checker.antt",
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
const diagram = box(
	"Dependencies of the renderer",
	nodes
		.map(
			([name], i) =>
				([0, 4, 8, 10].includes(i)
					? "<small>" +
						(
							{
								0: "01 · Specification and input",
								4: "02 · Translation and checking",
								8: "03 · Execution conditions",
								10: "04 · NVIDIA toolchain and hardware",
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
			.map(([, i, f, why], j) => {
				const row = trust.find(([label]) => label.startsWith(i));
				if (!row) throw Error("Missing trust entry: " + i);
				const [subject, p, t, a] =
					row.length === 3 ? [row[0], "–", row[1], row[2]] : row;
				if (!a) throw Error("Review TRUST table " + i);
				return (
					"<section " +
					(j ? "hidden" : "") +
					"><b>" +
					subject +
					"</b><dl><dt>Proved</dt><dd>" +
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
	"Inventory for f64, with the optional f32 optimizer. A dash means no entry in " +
		link("docs/TRUST.md") +
		". See " +
		claim("P15") +
		" and " +
		record(81) +
		".",
);
const timing = evidence
	.slice(evidence.findIndex((l) => l.startsWith("## E119.")))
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
const here = (i: number) =>
	'<a href="' + route(i) + '">' + pages[i][1] + " →</a>";
const input = (label: string, v: number) =>
	"<label>" + label + ' <input inputmode="numeric" value="' + v + '"></label>';
export const articles: [string, string][][] = [
	[
		[
			"A program for each pixel",
			`A ray tracer builds a picture by following light paths through a scene. This one assigns a pixel to each ${term("Thread")}. Every thread runs the same function, called a <em>kernel</em>, with the same scene and a different index. Select a pixel to find its index and color.${image(true)}`,
		],
		[
			"What gets checked",
			`The author writes a function in ${term("Rattle")} and states a contract for its answer. Rattle checks that promise about a simpler representation called ${term("MIR")}. The experimental rattle-gpu backend translates MIR to ${term("PTX")}, the instruction language that NVIDIA tools accept.${pipeline}An incorrect compiler might replace multiplication with addition. For supported kernels, the backend also produces a mathematical proof linking the output to its input. A separate checker, ${term("AnTT")}, can reject that proof even when the program runs. Checking each translation this way is called <em>translation validation</em>. See ${claim("C12")} for the open question of general compiler correctness.`,
		],
		[
			"What a promise covers",
			`Suppose a function promises to multiply its input by two. If the input is 21, a test can compare its answer with 42. A proof has a larger job. It must explain why the answer is twice the input for every allowed value, including ones close to the largest number the computer can store.
<p>That still leaves a gap. The proof may describe the program before compilation, while the GPU runs a translation of it. This project checks the connection in two parts. First Rattle establishes a contract about the MIR. Then AnTT checks that the PTX behaves as that MIR permits, under a model of execution.</p>
<p>For the original ray tracer, the second check covers all 88 function instances that compute one pixel. Getting an entire picture back also depends on which threads ran and where they wrote their results. ${claim("P13")} · ${claim("P14")} · ${here(6)}</p>`,
		],
		[
			"Reading paths",
			table([
				["Follow a single operation", here(1)],
				["Explore a verified program", here(3)],
				["Inspect the implementation", here(8)],
				["Run the checks locally", here(9)],
			]),
		],
	],
	[
		[
			"One operation, four views",
			`The name <code>double</code> comes from the example with a factor of two. The function accepts any unsigned 32-bit factor. Its contract uses mathematical multiplication, so a wrapped answer would violate it. ${link("kernels/double/specs/Lib.antt", "Definition of scaled")}
 ${box("double · operation explorer", select(["Read", "Widen", "Multiply", "Return"], 2) + "<small>Rattle · source and contract</small><pre>" + tint(read(source).split("\n").slice(3, 7).join("\n")).replace("specs.scaled", '<span data-op="2">specs.scaled</span>').replace("result", '<span data-op="3">result</span>') + '\n    <span data-op="3"><span data-op="0">*context</span> <span data-op="1">as u64</span> <span data-op="2">*</span> <span data-op="0">index</span> <span data-op="1">as u64</span></span>\n}</pre><small>MIR · operations</small>' + program(mir, [0, 1, 1, 2, 3]) + '<output id="mapping"></output><small>PTX · function excerpt</small>' + program(ptx, [0, 0, 0, 1, 1, 2, 3, 3]) + "<small>AnTT · corresponding body terms</small>" + program(proof, [0, 0, 0, 1, 1, 2, 3, 3]), link(source, "Source") + " · " + link("tools/mirdump", "MIR dumper") + " · " + link(file, "PTX") + " · " + link(walk, "Proof and places"))}`,
		],
		[
			"Reading the four views",
			`Start at the multiplication. Rattle’s <code>&amp;u32</code> means the function receives a reference to a 32-bit unsigned number. The first star in the expression reads that number from memory. The second star combines it with the index. The two symbols look alike but describe different operations.
<p>Follow the example in ${link(source, "main")} with a factor of 2 and index 21. The values below explain this call by hand. The compiler chooses the register names.</p>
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
			`The first line below computes a product. Its replacement adds the same registers. Change the operands to see both answers. The browser uses exact integer arithmetic for the two unsigned 32-bit inputs.${box("Live arithmetic", input("Context", 2) + input("Index", 21) + '<div id="mutation"></div>', "Original and deliberately altered PTX · " + link(walk))}`,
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
<details><summary>Both changed · accepted</summary>${code(read(walk).split("\n").slice(110, 113).join("\n"))}The file and the proof now describe the same sum. But the MIR still demands a product. The proposed equality needs the checker to answer true. AnTT can even establish that the answer here is false.</details>
${link(walk, "Original diagnostics")} · ${record(60)}`,
		],
		[
			"Scope of the proof",
			`AnTT compares the printed term to the file, decodes the MIR, then checks refinement. The theorem quantifies over allowed inputs to this translation. The next file needs its own proof. Even a valid proof relies on the model of the hardware. In the ${link(walk, "walkthrough")}, 65 result-changing instruction mutations and 132 changed MIR bytes were refused. Routing the product through a different free register was accepted. The checker cares about what the program computes.`,
		],
	],
	[
		[
			"The image grid",
			`The host asks for 76,800 outputs. Thread ${M("i")} owns the pixel in column ${M("i \\bmod 320")} and row ${M("\\lfloor i/320\\rfloor")}. Each pixel combines 289 sampled paths. You are inspecting saved RGB bytes, so this view cannot recover any individual path.${image()}`,
		],
		[
			"Rays and bounding boxes",
			`A camera ray starts at the eye and travels through the image plane. The closest positive intersection determines the first surface. A bounding volume hierarchy (${term("BVH")}) groups objects into boxes. If a ray misses a box, it misses everything inside it.${box("Illustration · two groups of objects", '<svg id="rays" viewBox="0 0 560 228" aria-label="Ray and candidate boxes"></svg><label>Ray angle <input type="range" min="-55" max="55" value="-20"></label><output></output>', "Simplified 2D intersection calculation. These circles illustrate pruning, not a recorded path.")}The loop checks all 27 objects in stairs or 6,251 in town. Traversing the tree costs extra work on a small scene. With tied distances, traversal order can also change which surface wins. ${link("experiments/bvh_speed/README.md", "Scene and timing protocol")}`,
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
				["Original f64", "88 · " + claim("P15"), "Conditional launch"],
				["Optimized f32", "5 · " + claim("C36"), "Optimization and launch"],
				["f32 with BVH", "6 · " + claim("C38"), "Optimization and launch"],
			]) +
				`The f32 versions use single precision with a contract allowing 3/100,000 slack (${claim("C35")}, ${claim("C37")}). The smaller counts reflect optimization including inlining. A function proof covers calls. The whole file also needs an entry point, declarations and exact text. A launch adds shared memory conditions and the obligation that different threads write different pixels. ${here(6)}`,
		],
		[
			"Cost of traversal",
			chart +
				"On town at 320 × 240, the tree took 0.48845 seconds versus 16.29582 for the loop. On small stairs the loop wins. Each image matched its own CPU reference. " +
				here(7),
		],
	],
	[
		[
			"From bytes to buffers",
			`A ${term("Reduction")} combines many values into one. The first launch reads bytes. Each later launch reads unsigned 64-bit partial sums. Set a length and step through the buffers. The illustrated bytes repeat 0 through 255. The calculation uses a periodic sum, so even the largest input needs only a few numbers.${box("M13 · algorithm illustration", input("Input bytes", 65537) + select(["Empty", "256", "257", "65,537", "Maximum"], 3) + '<div id="steps"></div><label>Active thread <input value="0" inputmode="numeric"></label><output id="chunk"></output>', "Computed locally from " + link("kernels/sums/src/main.rt", "the kernels") + " and " + link("docs/M13_DESIGN.md", "the launch design") + ".")}`,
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
<p>For a general length, summing the disjoint parts in any grouping preserves the total. This is the invariant a proof of the entire sequence would need to carry from launch to launch. ${link("kernels/sums/specs/Lib.antt", "Definitions of part and total")}</p>`,
		],
		[
			"Bounds and termination",
			`One chunk of bytes contributes at most 65,280. The later kernel requires the total of its input to be below ${M("2^{64}")}. Because all terms are nonnegative, every partial sum fits if the total fits. A partition preserves that total. The grid sets a tighter limit than arithmetic. Whole blocks of 128 must stay below ${M("2^{32}")} threads. Multiplying the largest multiple by 256 gives ${M("2^{40}-2^{15}")} bytes.<p>Above one element, rounding the length divided by 256 upward strictly decreases it. At most five launches suffice in this design. Counting launches does not establish that the device finishes one.</p>`,
		],
		[
			"Why each result gets fresh storage",
			`The proposed host layout gives every launch a separate output buffer. With 65,537 input bytes the three outputs hold 257, 2 and 1 words. At eight bytes each, that is 2,080 bytes in all, before descriptors and alignment. Later stages account for only 24 bytes.
<p>Separate allocations simplify the argument about memory. A thread can read its input slice without another thread overwriting those inputs with new partial sums. The host can set up all the pointers and lengths in advance. It still has to guarantee that the next launch sees the finished writes of the preceding one. ${link("docs/M13_DESIGN.md#memory-for-the-arrays", "Storage analysis")}</p>`,
		],
		[
			"What remains to prove",
			`AnTT proves a general composition rule for completed launches (${claim("P19")}, ${record(161)}). If each launch leaves the memory the next one needs, the chain preserves the final result. The ${link("launch/chain/Chain.antt", "trusted model")} requires ordered launches, unchanged and visible program memory between them, and separate stack memory. It does not establish termination.<p>For this reduction, each kernel still needs a launch proof that supplies the next stage’s array and sum bound. The host must establish the chain conditions. ${claim("C40")} covers each kernel separately. The simulator matched CPU sums on 15 inputs up to 65,537 bytes. Neither kernel had a GPU run in ${record(160)}.</p> ${link("kernels/sums/proofs/Invariants.antt", "Loop invariants")} · ${link("docs/M13_DESIGN.md", "Outstanding premises")}`,
		],
	],
	[
		[
			"A separable filter",
			`Each axis uses weights 1, 4, 6, 4, 1. Compare the left input with a processing stage on the right. Move the divider, then choose a pixel to inspect all five rows. The example uses a grayscale crop of stairs, with RGB channels averaged to make the input.${box("M12 · live integer filter", select(["Rows", "Columns", "Final"], 2) + '<canvas id="blur" width="96" height="60" tabindex="0" aria-label="Select a pixel, or move with the arrow keys"></canvas><label>Original share <input type="range" value="45"></label><output></output>', "Rows and columns are shown normalized for display only. Values below the image are exact. " + link("kernels/blur/src/main.rt", "Kernel source"))}`,
		],
		[
			"The intermediate array",
			`At an edge the nearest pixel repeats. Each row contributes at most ${M("16 \\cdot 255=4080")}. The first kernel stores these sums as u32 values. Applying the same weights down a column gives a numerator up to 65,280. Adding 128 and dividing by 256 with integer truncation rounds to the nearest byte, with ties up.`,
		],
		[
			"Where the 25 weights come from",
			`Each horizontal weight is multiplied by the vertical weight of its row. For example, the center receives a factor of 6 in both directions, so it contributes 36 times as much as a corner. The following grid gives the numerator weights before division.
${box("Outer product · total weight 256", '<div class="weights">' + [1, 4, 6, 4, 1].flatMap((y) => [1, 4, 6, 4, 1].map((x) => '<span style="--amount:' + Math.round(x * y * 1.5) + '%">' + x * y + "</span>")).join("") + "</div>", "A corner contributes 1/256. At the image edge several cells can refer to the same source pixel.")}
A direct implementation reads 25 contributions per output. With two passes, neighboring outputs reuse row sums. That reduces the filter to five horizontal and five vertical contributions per pixel across the image, at the cost of writing and reading an intermediate array. ${link("kernels/blur/specs/Lib.antt", "Filter definition")}`,
		],
		[
			"A one-unit difference",
			`In the proof’s two-by-two example only the bottom-right pixel is one. At that pixel the clamped weights on the right add to 11. The same happens below. Rounding the horizontal 11/16 to one before the second pass changes the answer.${box("Rounding.it_differs", select(["Round once", "Round twice"]) + '<output id="round"></output>', link("kernels/blur/proofs/Rounding.antt#L66", "Counterexample"))}`,
		],
		[
			"What composes",
			`AnTT establishes that row results satisfy the column bound and that the two list operations give the 5 × 5 weighted average. Rounding twice can change a result by at most one. Each PTX file has a single-thread proof. Applying the general chain rule (${claim("P19")}) still requires proving that the row launch leaves exactly the array the column launch needs. ${claim("C45")} · ${claim("C46")} · ${claim("C47")} · ${record(180)} · ${record(181)} · ${link("kernels/blur/proofs/Passes.antt")}`,
		],
	],
	[
		[
			"Dependencies",
			`Read the groups in order. The ${term("Optimizer")} is a branch used by the f32 renderers. The proof checker consumes both a translation and a statement about it. The driver can compile PTX itself or load assembled code. Select a component to inspect how a failure could matter.${diagram}`,
		],
		[
			"A file can contain the right code and run something else",
			`An earlier theorem could find the expected function text even when it was inside a block comment. Another function outside the comment could be the one a GPU actually ran. The proof said something true about a piece of text, but that property was too weak.
<p>The strengthened theorem accounts for the complete file in order. It checks the header, tables, prototypes, functions and entry. The gaps between pieces have a restricted grammar for empty lines and line comments. Those gaps cannot start a block comment or conceal a second entry. ${record(150)} · ${record(151)} · ${link("refinement/src/Text.antt", "Comment rules")}</p>
<p>A different question remains at load time. The host compares a digest of the file to the expected value. Correct comparison and unchanged memory between that check and loading are assumptions about the running system. ${link("launcher/pixel_launch.c", "Host code")}</p>`,
		],
		[
			"The trust ladder",
			`The ${link("docs/ROADMAP.md", "roadmap")} places the original pixel kernel at <strong>Level 1</strong>. Several parts of Level 2 have proofs. The project still treats the PTX model and its correspondence to a GPU as a serious boundary.${table([["Level", "Proven", "Trusted"], ...matrix("docs/ROADMAP.md").slice(0, 4)])}`,
		],
		[
			"A conditional launch",
			`${claim("P14")} covers completed launches in the model. ${claim("P15")} requires that a successful host return implies <code>MayGiveZero</code>, including copying the results for a nonempty scene. The final theorem uses excluded middle. Even a proof reporting zero axioms depends on the logic, checker and chosen definitions. The driver discrepancy in ${claim("T7")} illustrates a failure beyond these definitions. ${link("docs/TRUST.md", "Full inventory")}`,
		],
	],
	[
		[
			"Evidence index",
			select(["All", "Tests", "Proofs", "Timing"]) +
				findings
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
				"The CUDA comparison uses a different launcher. These medians cannot be combined with the CUDA ratios. " +
				claim("C39") +
				" · " +
				link("docs/EVIDENCE.md", "All records"),
		],
	],
	[
		[
			"Implementation map",
			pipeline +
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
			`For optimized code there are two distinct relations to compose. First, the optimized MIR must follow from the verdict’s MIR. Then the PTX must refine that optimized input. ${claim("P16")} gives a conditional bridge. The small program <code>walk</code> has a derivation (${claim("P17")}). Renderer coverage remains partial (${claim("P18")}).<p>The entry computes block × block size + lane and skips indices outside the count. A thread proof connects a returned value to its output address. A launch proof must also show that arbitrary interleavings preserve those values. Connecting separate launches additionally requires a preserved memory state between grids. ${link("launch/README.md", "Launch derivation")} · ${here(4)}</p>`,
		],
	],
	[
		[
			"Simulate saved PTX",
			`Use Python 3.13 with math.fma. No GPU or third-party Python modules are required. Expect four matching products, four differences after mutation and 64 matching filter pixels. ${code("python3.13 tools/demo.py")}The ${term("Simulator")} interprets PTX. It cannot detect a later driver miscompilation. ${link("tools/ptxsim.py")}`,
		],
		[
			"Reading the demo output",
			`The first table pairs each simulated answer with a saved CPU answer. The demo uses the factor 4,294,967,294. Multiplying that by 21 gives 90,194,313,174, which would not fit in a 32-bit result. The second table should report four differences. Here those differences mean the test detected the intentional change.
<p>The final line samples 64 of 3,072 image pixels. This example uses the separate floating-point filter, distinct from the integer two-pass blur. If the line says skipped, check the Python version and its support for <code>math.fma</code>. ${link("tools/demo.py", "Demo code")}</p>
For a longer simulator run, include one pixel of the ray tracer. The demo estimates about a minute for that extra work.${code("python3.13 tools/demo.py --pixel")}`,
		],
		[
			"Install and compile",
			`Use Ubuntu 24.04 x86-64 with AVX2, 16 GB RAM and 30 GB free. Setup uses sudo for packages and downloads about 2 GB including an unofficial SHA-256-pinned compiler. For independent assurance bootstrap upstream from source. ${code("bash scripts/setup.sh\n. ~/rattle-gpu-env/env.sh\nscripts/build_rattle_ptx.sh\nscripts/make_kernel.sh")}The last two commands build the backend and regenerate the pixel kernel under <code>out/regen</code>. The second assembles it if ptxas is available. ${link("scripts/make_kernel.sh")}`,
		],
		[
			"Check the proofs",
			`With the environment sourced, choose the full suite for backend work. Allow about an hour on four cores and 21 GB for output. The demo then exercises the actual AnTT rejection cases. ${code("scripts/check.sh --full\npython3.13 tools/demo.py --proof")}The suite compares the recorded launch acceptance with current sources. To recheck the final proof separately, allow 25 GB of disk and 15 GB of memory. ${code("scripts/weekly.sh link")}For a separate clone of the last commit with setup, full checks, CPU references and link, reserve 52 GB and use a fresh work directory. Inspect report.md for skipped or failed steps. ${code('scripts/reproduce.sh "$HOME/rattle-reproduction"')}${link("scripts/reproduce.sh", "Resource estimates")} · ${record(171)}`,
		],
		[
			"Test a physical GPU",
			`Use Linux or WSL2 with a C compiler, a Turing or newer NVIDIA GPU and a driver supporting CUDA 12.5 or later. These commands use committed PTX without the CUDA toolkit. The second times two trees and a loop, including the experimental tree_4.${code('scripts/gpu_test.sh\nNAMES="loop tree_4 tree_proved" experiments/bvh_speed/run.sh')}A pass establishes agreement for these cases on your system. ${link("README.md", "Repository instructions")}`,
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
