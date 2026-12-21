// Wrapping shifts at every integer width. MIR takes the amount modulo the width; PTX clamps it.
// `shifts` is the kernel, and `main` prints what the CPU gives for the same inputs.

/// Each width's left and right shift of `value` by `amount`, signed results sign-extended.
pub fn shifts(value: &u64, amount: u32) -> [u64; 24] {
    let v = *value;
    let wide = (v as u128).wrapping_mul(0x1_0000_0000_0000_0001);
    let ul = wide.wrapping_shl(amount);
    let ur = wide.wrapping_shr(amount);
    let il = (wide as i128).wrapping_shl(amount);
    let ir = (wide as i128).wrapping_shr(amount);
    [
        (v as u8).wrapping_shl(amount) as u64,
        (v as u8).wrapping_shr(amount) as u64,
        (v as i8).wrapping_shl(amount) as i64 as u64,
        (v as i8).wrapping_shr(amount) as i64 as u64,
        (v as u16).wrapping_shl(amount) as u64,
        (v as u16).wrapping_shr(amount) as u64,
        (v as i16).wrapping_shl(amount) as i64 as u64,
        (v as i16).wrapping_shr(amount) as i64 as u64,
        (v as u32).wrapping_shl(amount) as u64,
        (v as u32).wrapping_shr(amount) as u64,
        (v as i32).wrapping_shl(amount) as i64 as u64,
        (v as i32).wrapping_shr(amount) as i64 as u64,
        v.wrapping_shl(amount),
        v.wrapping_shr(amount),
        (v as i64).wrapping_shl(amount) as u64,
        (v as i64).wrapping_shr(amount) as u64,
        ul as u64,
        ul.wrapping_shr(64) as u64,
        ur as u64,
        ur.wrapping_shr(64) as u64,
        il as u64,
        (il as u128).wrapping_shr(64) as u64,
        ir as u64,
        (ir as u128).wrapping_shr(64) as u64,
    ]
}

fn main() {
    let values: [u64; 3] = [0x8123_4567_89ab_cdef, 0x7edc_ba98_7654_3281, 5];
    let amounts: [u32; 16] = [0, 1, 7, 8, 9, 15, 16, 31, 32, 33, 63, 64, 65, 127, 128, 4294967295];
    for value in values {
        for amount in amounts {
            print!("{:016x} {:08x}", value, amount);
            for word in shifts(&value, amount) {
                print!(" {:016x}", word);
            }
            println!("");
        }
    }
}
