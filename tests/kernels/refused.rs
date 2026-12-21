// Kernels that rattle-ptx has to refuse, since it can't yet compile them correctly. tests/kernels/run.py
// checks that each one is refused, for the reason in the comment above it.

// refused: an unaligned place is outside v0
pub fn unaligned_load(c: &[u8; 64], i: u32) -> u64 {
    unsafe { ((c as *const [u8; 64] as *const u8).add(i as usize) as *const u64).read_unaligned() }
}

// refused: an unaligned place is outside v0
pub fn unaligned_store(c: &u64, i: u32) -> u8 {
    let mut bytes = [0u8; 16];
    unsafe {
        let start = &mut bytes as *mut [u8; 16] as *mut u8;
        (start.add((i % 8) as usize) as *mut u64).write_unaligned(*c);
        *start.add(8)
    }
}

fn main() {}
