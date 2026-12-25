//! UNPROVEN. Two kernels that NVIDIA's own compiler is reported to get wrong, though their PTX is right. The Rattle Foundation
//! found them with random kernels (github.com/rattle-foundation/rattle, `rattle/tests/ptx/README.md`), and they are written
//! here anew. On that project's RTX 5070 Ti with driver 621.47 they were right without the driver's optimizer.

pub struct Floats {
    x: [f32; 16],
}

pub struct Words {
    x: [u32; 16],
}

/// 1 if the magnitude is at least -1, and otherwise 2, which only a NaN gives.
pub fn nan_compare(c: &Floats, i: u32) -> u32 {
    if c.x[i as usize % 16].abs() >= -1.0 { 1 } else { 2 }
}

/// The last bit of an odd number's square, which is 1.
pub fn odd_square(c: &Words, i: u32) -> u32 {
    let odd = c.x[i as usize % 16] | 1;
    odd.wrapping_mul(odd) & 1
}
