export const pages = [
	[
		"",
		"Introduction",
		"How rattle-gpu works",
		"rattle-gpu is an experimental compiler backend that translates Rattle programs into NVIDIA GPU instructions. Even a correct program can give a wrong answer after translation. For a ray tracer, a proof checker has verified the translation of all 88 functions that compute a pixel.",
	],
	[
		"compilation",
		"Compilation",
		"Inside the compiler",
		"Follow one multiplication from a promise in Rattle to the registers of an NVIDIA program.",
	],
	[
		"validation",
		"Translation validation",
		"Checking one translation",
		"A program that adds two numbers can pass a test for multiplication. Try two and two. Then change either input.",
	],
	[
		"ray-tracer",
		"The ray tracer",
		"One thread per pixel",
		"A pixel combines hundreds of sampled paths. Finding the first surface on each path can take thousands of intersection tests. Explore how the renderer rules out whole groups of objects.",
	],
	[
		"reductions",
		"Parallel reductions",
		"Summing a slice in parallel",
		"One thread can sum a short run of bytes. A second group can sum those results. Repeat until the entire slice has become one number.",
	],
	[
		"blur",
		"Two-pass blur",
		"Why the blur rounds once",
		"A blur replaces each pixel with a weighted average of its neighbors. Splitting the work into two passes saves arithmetic, provided the first pass keeps enough information.",
	],
	[
		"trust",
		"Trust model",
		"Where the proof ends",
		"A proof relates two precise descriptions of behavior. Applying it to a picture on a real screen requires a chain of further assumptions.",
	],
	[
		"results",
		"Experimental results",
		"Reading the experiments",
		"The original renderer has a checked translation and a conditional launch theorem. The sum extends that reasoning across launches. The faster renderers still have a gap at optimization.",
	],
	[
		"architecture",
		"Architecture",
		"From MIR to a launch",
		"The backend writes two artifacts. NVIDIA tools consume the instructions. AnTT checks a proposed proof about those instructions.",
	],
	[
		"future-work",
		"Future work",
		"When threads cooperate",
		"Today each thread reads its inputs and writes a result of its own. What would it take to prove a sum correct if one thread needed an answer that another was still computing?",
	],
	[
		"reproduce",
		"Reproduction",
		"Reproducing the results",
		"Start in the repository root. The first experiment needs only Python. Building the proof toolchain and running hardware tests are independent choices.",
	],
	[
		"glossary",
		"Glossary",
		"Glossary",
		"Read each term in the context of the program or experiment that uses it.",
	],
];
export const groups: Record<number, string> = {
	0: "Getting started",
	3: "Case studies",
	6: "Verification",
	8: "Reference",
};
const base = (import.meta.env?.BASE_URL ?? "/").replace(/\/$/, "");
export const sitePath = (path: string) => base + "/" + path;
export const route = (i: number) => sitePath(i ? pages[i][0] + "/" : "");
export const anchor = (s: string) =>
	s.toLowerCase().replace(/[^a-z0-9]+/g, "-");
export const terms: [string, string, number][] = [
	[
		"ABI",
		"The calling convention. It fixes how arguments and return values travel between functions.",
		8,
	],
	[
		"AnTT",
		"A proof assistant. Its checking core verifies that the supplied deductions establish the requested statement.",
		2,
	],
	[
		"Axiom",
		"A statement accepted without a proof in the current development. An axiom count excludes external modeling assumptions.",
		6,
	],
	[
		"BVH",
		"Bounding volume hierarchy. A tree of enclosing boxes that can rule out many possible intersections at once.",
		3,
	],
	[
		"Contract",
		"What a caller must supply and what a function promises in return. A total function must also finish.",
		1,
	],
	[
		"CUDA",
		"NVIDIA’s programming platform. A host program uses a driver API to load code and start work.",
		7,
	],
	[
		"Derivation",
		"Evidence that allowed transformations lead from one program representation to another.",
		8,
	],
	[
		"Differential testing",
		"Running different implementations on the same inputs and comparing their answers.",
		7,
	],
	[
		"GPU",
		"Graphics processing unit. A processor designed to keep many computations in flight together.",
		0,
	],
	[
		"Kernel",
		"Here, a function applied across a grid of indices. In proof checking, the word also names the core that validates terms.",
		3,
	],
	[
		"Launch",
		"One request from the host to run a kernel across a grid of thread blocks.",
		4,
	],
	[
		"MIR",
		"Mid-level intermediate representation. Rattle describes a program using typed operations, local variables and control flow.",
		1,
	],
	[
		"Mutation",
		"A deliberate change to a program or proof used to test whether a check detects the difference.",
		2,
	],
	[
		"Optimizer",
		"A compiler stage that rewrites a program for efficiency while aiming to preserve its behavior.",
		8,
	],
	[
		"PTX",
		"Parallel Thread Execution. NVIDIA’s virtual instruction set, translated again to instructions for a physical GPU.",
		1,
	],
	[
		"ptxas",
		"NVIDIA’s offline assembler for PTX. A driver may use a different compiler at load time.",
		6,
	],
	[
		"Rattle",
		"A programming language and toolchain with contracts that can be proved about the program’s MIR.",
		1,
	],
	[
		"Reduction",
		"Combining many values into one, here by repeatedly summing disjoint chunks.",
		4,
	],
	[
		"Refinement",
		"Every covered behavior of the lower-level program is permitted by the higher-level description, under the theorem’s premises.",
		8,
	],
	[
		"Register",
		"A named temporary storage location. PTX registers are virtual and have explicit widths.",
		1,
	],
	[
		"Simulator",
		"A program that computes what instructions would do according to an executable model.",
		10,
	],
	[
		"Thread",
		"One execution of a kernel with its own index, temporary values and stack.",
		3,
	],
	[
		"Translation validation",
		"Checking a particular output against a particular input after compilation. Other translations need their own evidence.",
		2,
	],
	[
		"Block",
		"A group of threads launched together. A position inside a block is only part of a thread’s global index.",
		8,
	],
	[
		"Buffer",
		"A region of memory reserved for a sequence of values. One kernel can write a buffer that another reads.",
		4,
	],
	[
		"Context",
		"Input shared by all calls in a map launch. For double this is a factor. For a renderer it includes scene data.",
		1,
	],
	[
		"Entry point",
		"The PTX function marked .entry that the host can launch. It computes an index, calls the kernel and stores its result.",
		8,
	],
	[
		"Floating point",
		"A finite representation of real numbers. f32 uses 32 bits, f64 uses 64. Changing evaluation order can change the rounded result.",
		3,
	],
	[
		"Grid",
		"The collection of blocks in one launch. Extra threads in the last block may have no output to compute.",
		8,
	],
	[
		"Host",
		"The CPU-side code that prepares inputs, calls the driver and receives results.",
		6,
	],
	[
		"Invariant",
		"A fact preserved by each step. In a reduction, the total should stay the same as the number of entries shrinks.",
		4,
	],
	[
		"Map kernel",
		"A function of a shared context and one index. Each active thread owns its output slot.",
		3,
	],
	[
		"NaN",
		"A floating-point value meaning not a number. Multiple bit patterns represent NaNs, which the comparator treats as equivalent.",
		7,
	],
	[
		"Overflow",
		"A result outside the range of its representation. The contract and operation determine whether wrapping is allowed.",
		1,
	],
	[
		"Proof term",
		"An object that encodes a derivation. A proof checker verifies that its type matches the theorem being claimed.",
		2,
	],
	[
		"Semantics",
		"Rules assigning meaning to instructions. They specify which transitions between machine states are allowed.",
		8,
	],
	[
		"Stack frame",
		"The local memory of one call. Recursive calls need separate frames, even when executing the same instructions.",
		8,
	],
	[
		"Verdict",
		"Rattle’s result for a linked program with its checked obligations. Its MIR identifies the input to the backend.",
		10,
	],
];
terms.push(
	[
		"Formal proof",
		"A sequence of deductions from precise definitions and premises. Here a program checks them against the rules of a logic.",
		2,
	],
	[
		"Trusted computing base",
		"The parts that must be correct for a guarantee to hold. Which parts count depends on whether the claim concerns a theorem or a physical run.",
		6,
	],
	[
		"Optimization",
		"Rewriting a program to reduce costs such as instruction count. The rewrite must preserve the behavior the contract allows.",
		8,
	],
	[
		"Shared memory",
		"In the cooperative example, storage that threads in one block can read and write. The launch proofs also use “shared” more broadly for memory outside private stacks.",
		9,
	],
	[
		"Synchronization",
		"Coordinating threads so that certain operations happen before others, with the required writes visible to readers.",
		9,
	],
	[
		"Barrier",
		"A meeting point. Each participating thread waits until all required participants have arrived.",
		9,
	],
	[
		"Data race",
		"Conflicting accesses to the same location without the required ordering or atomic protection. At least one access writes.",
		9,
	],
	[
		"Deadlock",
		"An unfinished computation in which no thread can take a next step. A missing barrier participant can leave the others waiting forever.",
		9,
	],
	[
		"Atomic operation",
		"An indivisible action for the threads it covers. An atomic increment reads and updates a counter as one operation.",
		9,
	],
	[
		"Memory ordering",
		"Rules governing which effects of other memory operations a thread can observe and in what order.",
		9,
	],
	[
		"Memory scope",
		"The group of threads covered by a memory guarantee, such as one block or the whole device.",
		9,
	],
	[
		"Scheduling fairness",
		"An assumption about which ready threads eventually get a turn. One version requires every continuously ready thread to run eventually.",
		9,
	],
	[
		"Termination",
		"The computation eventually finishes. Bounding the number of launches alone cannot show that each launch ends.",
		9,
	],
	[
		"Trap",
		"An instruction that signals a failure. A store intended for a private stack can trap if the address check fails.",
		6,
	],
);
terms.sort(([a], [b]) => a.localeCompare(b, "en"));
export type Finding = {
	category: "Tests" | "Proofs" | "Timing";
	title: string;
	body: string;
	record: number;
};
export const findings: Finding[] = [
	{
		category: "Tests",
		title: "From 400 random programs to 314 on hardware",
		body: "The formal model and simulator agreed on 400 generated programs. ptxas refused 86 deliberately malformed cases. The other 314 ran twice on one RTX 4080 SUPER. All 17,384 value comparisons matched. The test restores the modeled register value after each measurement, isolating individual instructions in a single thread (C21).",
		record: 81,
	},
	{
		category: "Proofs",
		title: "One complete optimizer derivation",
		body: "AnTT checked all 12 transformation steps for walk and its callees. This is a small example where the steps connect the starting and ending MIR. The larger renderer experiments measure different properties.",
		record: 143,
	},
	{
		category: "Tests",
		title: "Individual optimization steps",
		body: "On one core the four large pixel_kernel checks took 1.1, 1.0, 1.0 and 1.2 seconds respectively for inline, propagate, sweep and finish. All 36 changed versions of the first three steps were refused. Each step was checked in isolation. The times measure checking alone.",
		record: 144,
	},
	{
		category: "Tests",
		title: "Two driver discrepancies",
		body: "Hand-written PTX exposed a wrong comparison involving NaN and a wrong low bit for an odd square on driver 621.47. Both cases passed with optimization disabled and in the forms produced by this backend. The failure depends on the instruction sequence.",
		record: 102,
	},

	{
		category: "Tests",
		title: "Agreement across interpreters",
		body: "On 54 small kernels the CPU, Rattle interpreter and PTX simulator agreed (C14). The separate GPU run at 3cd088d passed 107 tests on an RTX 4080 SUPER under WSL2. These are different suites.",
		record: 133,
	},
	{
		category: "Tests",
		title: "Language coverage",
		body: "Of 296 upstream programs, 80 passed in simulation, two more ran without checking an answer and 214 were refused. Unsupported features include heap allocation and indirect calls. A refusal is distinct from a wrong result (C11).",
		record: 132,
	},
	{
		category: "Tests",
		title: "When the GPU disagreed",
		body: "Before the fix, at 52b2002 all three ray tracer runs failed despite 44 other tests passing. At 320 × 240, 174,607 of 230,400 values differed. The assembler had put a loop counter in a register shared by threads that could take different paths. The subsequent machine-code check for uniform registers is specific to ptxas 12.9 and sm_89 (C23).",
		record: 27,
	},
	{
		category: "Tests",
		title: "Mutation testing",
		body: "Changing one instruction changed simulated results in 932 variants of sum_bytes and 918 of sum_words. None retained a proof. Equivalent changes can still be valid.",
		record: 160,
	},
	{
		category: "Proofs",
		title: "Whole-file coverage",
		body: "Both optimized renderers have checks covering the complete PTX text, including the entry and the functions it can call. This closes a gap left by checking individual functions in isolation. The input here is optimized MIR.",
		record: 120,
	},

	{
		category: "Proofs",
		title: "Reproduction in stages",
		body: "At 11e717f on Ubuntu 24.04.5 with four cores and 15.7 GB RAM, all 30 full checks passed in 50 minutes. The weekly link script failed at Bazel shutdown after the library build. Running the remaining commands separately reproduced accepted.txt, with excluded middle for Final.launch_pixels.",
		record: 171,
	},
	{
		category: "Timing",
		title: "CUDA comparison",
		body: "At 1280 × 720 on stairs and town the proved tree took 3.5–3.9× the baseline CUDA time and 2.7–2.9× its own algorithm in CUDA C++. Two runs of ten rounds, kernel only via CUDA events, RTX 4080 SUPER, driver 621.47 under WSL2. The unproved CUDA baseline allows image tolerances. The same algorithm in CUDA C++ matched byte for byte. Stairs at 320 × 240 was inconclusive. This measures neither proof cost nor OptiX.",
		record: 125,
	},
];
