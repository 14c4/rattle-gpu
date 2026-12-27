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
		"A single multiplication in Rattle becomes a sequence of loads, conversions and arithmetic instructions. The translation must preserve the values even as their representation changes.",
	],
	[
		"validation",
		"Translation validation",
		"Checking one translation",
		"A program that adds two numbers can pass a test for multiplication. The difference between agreement on a pair of inputs and agreement on every permitted pair determines what a test can establish.",
	],
	[
		"ray-tracer",
		"The ray tracer",
		"One thread per pixel",
		"A pixel combines hundreds of sampled paths. Finding the first surface on each path can take thousands of intersection tests. Grouping objects by location can eliminate many of those tests.",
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
		"The current launch proof relies on each thread owning its output. A cooperative sum introduces a dependency between the moment one thread writes a value and the moment another reads it.",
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
		"Application binary interface. Its calling convention specifies how independently compiled functions exchange data. Here the caller supplies parameter storage and the callee writes its result in the expected form.",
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
		"Bounding volume hierarchy. Each branch groups objects inside an enclosing box. A ray that misses the box can skip the entire branch, provided the box really encloses those objects.",
		3,
	],
	[
		"Contract",
		"An agreement expressed as conditions on a call and its result. For the word sum, the caller must supply an array whose total fits in 64 bits. The function then owes the caller the exact sum of its assigned chunk.",
		1,
	],
	[
		"CUDA",
		"NVIDIA’s platform for programming GPUs. The project calls its driver interface to load PTX and start kernels. It also compares rendering times with programs written in CUDA C++.",
		7,
	],
	[
		"Derivation",
		"A justification built from individual allowed steps. An optimizer derivation must connect the particular functions before and after rewriting, including any functions copied into their callers.",
		8,
	],
	[
		"Differential testing",
		"Running two implementations on the same data and comparing their outputs. A difference identifies a case to investigate. Agreement can still conceal a mistake shared by both implementations.",
		7,
	],
	[
		"GPU",
		"Graphics processing unit. A processor designed to run many related computations concurrently. A renderer can give each execution a different pixel while sharing the same scene.",
		0,
	],
	[
		"Kernel",
		"Here, a function applied across a grid of indices. In proof checking, the word also names the core that validates terms.",
		3,
	],
	[
		"Launch",
		"A request from the host to run one kernel with specified arguments and a grid of threads. A successful request and the completion of the work are separate events.",
		4,
	],
	[
		"MIR",
		"Mid-level intermediate representation. Rattle rewrites source expressions as operations on numbered local values, with explicit types and decisions about which operation runs next. The verified program and the backend input are compared at this level.",
		1,
	],
	[
		"Mutation",
		"A deliberate edit used to study a check. Replacing a multiplication with addition can change the result. Replacing a temporary register consistently with an unused one may leave the result unchanged.",
		2,
	],
	[
		"Optimizer",
		"A compiler stage that tries to reduce execution costs by rewriting a program. For example, it may substitute the body of a small function at its call site and then simplify expressions involving known arguments.",
		8,
	],
	[
		"PTX",
		"Parallel Thread Execution. NVIDIA’s virtual instruction set specifies operations such as loading a value and multiplying two registers. A driver or assembler translates these instructions to machine code for a particular GPU.",
		1,
	],
	[
		"ptxas",
		"NVIDIA’s offline assembler for PTX. A driver may use a different compiler at load time.",
		6,
	],
	[
		"Rattle",
		"The upstream language and tools used to write functions with mathematical contracts. Rattle checks properties of the resulting intermediate program. This repository supplies the backend that translates that program to PTX.",
		1,
	],
	[
		"Reduction",
		"Combining a collection into one answer. When grouping does not affect the result, independent threads can first reduce separate ranges, then a later stage can combine their partial answers.",
		4,
	],
	[
		"Refinement",
		"A relationship between descriptions of behavior. For corresponding inputs and under the stated assumptions, every covered result of the implementation must be permitted by the specification. The specification can allow several different answers.",
		8,
	],
	[
		"Register",
		"A named location for a value used by an instruction. PTX names virtual registers and specifies their widths. The downstream compiler decides where the values reside on the device.",
		1,
	],
	[
		"Simulator",
		"Software that follows rules for the effects of instructions on registers and memory. The project’s simulator interprets PTX directly, so a later error in NVIDIA’s translation to device code cannot appear in its output.",
		10,
	],
	[
		"Thread",
		"An individual execution with its own position in a block and its own temporary values. Different threads run the same kernel but may follow different branches depending on their inputs.",
		3,
	],
	[
		"Translation validation",
		"Checking a particular output against a particular input after compilation. Other translations need their own evidence.",
		2,
	],
	[
		"Block",
		"A group of threads within a launch. With blocks of 128, position 2 in block 1 has global index 130 because the preceding block accounts for indices 0 through 127.",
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
		"The PTX routine marked .entry that the host can launch. It computes a thread index and checks whether work exists for that index. Active threads call the kernel and store the result.",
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
		"A property that holds initially and that each step preserves. In the reduction the number of entries decreases while their total remains equal to the original sum. This identifies the last remaining entry.",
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
		"Rules that give a program meaning. An instruction rule can specify which register changes, what value it receives and how execution proceeds. These rules allow a proof to compare two programs written in different languages.",
		8,
	],
	[
		"Stack frame",
		"The local memory of one call. Recursive calls need separate frames, even when executing the same instructions.",
		8,
	],
	[
		"Verdict",
		"Rattle’s verification result for a particular linked program. Its intermediate representation identifies the functions covered by that result. A rewritten version needs a separate argument connecting it to the original.",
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
		"Coordination that ensures specified actions happen before others and the required writes become visible. In the cooperative sum both partial results must be available before the final read.",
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
		"Rules constraining which writes a reader may observe. A producer might write data and then signal that it is ready. A reader needs an ordering guarantee before it can rely on seeing the data when it sees the signal.",
		9,
	],
	[
		"Memory scope",
		"The group of participants covered by a memory operation’s guarantee. An update protected only within one block cannot by itself coordinate writers belonging to different blocks.",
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
terms.push(
	["Precondition", "A requirement that must hold before a call for the contract to apply. A pixel index within the image is one example.", 2],
	["Postcondition", "A property promised on return when the preconditions hold. It can relate the answer to the original inputs, such as the product of a factor and an index.", 2],
	["Counterexample", "One permitted case that contradicts a universal claim. A factor of 2 and index 21 distinguish addition from multiplication because the results are 23 and 42.", 2],
	["Interleaving", "An ordering of actions from several threads that preserves the sequence of each thread’s own actions in the teaching model. A write may occur before or after a different thread’s read.", 9],
	["Lowering", "Translating an operation into more explicit steps. A source expression that reads through a reference can become a parameter load followed by a memory read.", 1],
	["Control flow", "The order in which operations execute. A condition can select one of two paths, and a loop can return execution to a previous operation.", 1],
	["Proof checker", "A program that verifies the steps of a proposed mathematical argument. Acceptance depends on the precise statement supplied to the checker and the rules it implements.", 6],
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
