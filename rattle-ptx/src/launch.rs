// What a launch of the kernel promises, for the contract of the import that launches it: an AnTT file for the `specs/` of
// the crate that has the import.
//
// The kernel's clause isn't in its MIR, and isn't copied here either. The file names it, as the kernel's crate has it once
// its `contracts` step has run. So if the kernel's contract changes, the axiom's changes with it.

/// `kernel` is a path, such as `plain_gpu::pixel_kernel`, and `owner` the crate for which this is.
pub fn launch(kernel: &str, owner: &str) -> Result<String, String> {
    let Some((home, path)) = kernel.split_once("::") else {
        return Err(format!("error: {} has no crate in front, so no contract can be named", kernel));
    };
    // In the generated names, `-` stands for `::`.
    let clause = format!("{}-ensures-as-written", path.replace("::", "-"));
    let mut out = String::new();
    out.push_str("-- Written by rattle-ptx --launch: what a launch of the kernel gives, for each index what the kernel's own contract ensures.\n");
    out.push_str("--\n");
    out.push_str("-- `Given` is written by hand. It has the kernel's context (`Context`), an answer as it stands in the array (`Answer`), the\n");
    out.push_str("-- result that this is (`answer_of`), and how many there are (`count_of`).\n\n");
    out.push_str("from RattleGenerated.Prelude use ThisTarget\n");
    out.push_str("mod Launch ⦃this_target : ThisTarget⦄ where\n");
    out.push_str("from Prim.Native.Nat use ℕ\n");
    out.push_str(format!("from Rattle.{}.specs.Given use Answer, Context, Holds, answer_of, count_of\n", owner).as_str());
    out.push_str(format!("use Rattle.{}.contracts {{0}} as kernel\n", home).as_str());
    out.push_str("from RattleDescriptions.Calls use ThisCall\n");
    out.push_str("from RattleOwnership.Model use nil\n");
    out.push_str("from RattleOwnership.Stage use everything\n");
    out.push_str("from RattleTriples.Measure use unbounded\n");
    out.push_str("from native.List use get_elem?, length\n");
    out.push_str("from std.List use List\n");
    out.push_str("from std.Option use some\n");
    out.push_str("from std.Path use ◌≡◌\n\n");
    out.push_str("-- A clause may name the call it is about. A kernel's thread has nothing that such a clause could speak of.\n");
    out.push_str("abbrev pub a_call : ThisCall\n");
    out.push_str("a_call = record { ends = λ _. nil; lock_limit = 0; alive = everything; depth = unbounded }\n\n");
    out.push_str(format!("-- Each answer is one that the contract of `{}` allows for its index.\n", kernel).as_str());
    out.push_str("unfoldable pub Launched : Context → List Answer → Type 0\n");
    out.push_str("Launched context out =\n");
    out.push_str("    (length out ≡ count_of context)\n");
    out.push_str("    × ((at : ℕ) (it : Answer) → get_elem? out at ≡ some it\n");
    out.push_str(format!("        → Holds (kernel.{} _ a_call (record {{ now = context }}) at (answer_of it)))\n", clause).as_str());
    Ok(out)
}
