// Kernels that rattle-ptx has to refuse, since it can't yet compile them correctly. tests/kernels/run.py
// checks that each one is refused, for the reason in the comment above it.

// refused: this 128-bit operation is outside v0
pub fn wide_division(c: &u128, i: u32) -> u64 {
    (*c / (i as u128 + 1)) as u64
}

// refused: method calls through a table are outside v0
pub fn dynamic_call(c: &u32, i: u32) -> u32 {
    let f: &dyn Fn(u32) -> u32 = &|x| x ^ 7;
    f(c.wrapping_add(i))
}

fn main() {}
