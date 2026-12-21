// Small map kernels, each testing one part of rattle-ptx. `main` prints a dump of each one's context
// and of what this machine gives for every index; tests/kernels/run.py compares the PTX with it.
//
// To add one: write `pub fn NAME(context: &C, index: u32) -> T`, and a line in `main`. `C` holds no
// pointers, and `T` has no padding. The string names T's scalars in order, for comparing NaNs.

pub struct Pairs {
    a: [u64; 64],
    b: [u32; 64],
}

fn a_of(c: &Pairs, i: u32) -> u64 {
    unsafe { *(&c.a as *const [u64; 64] as *const u64).add(i as usize) }
}

fn b_of(c: &Pairs, i: u32) -> u32 {
    unsafe { *(&c.b as *const [u32; 64] as *const u32).add(i as usize) }
}

/// Left and right shifts of `a` by `b` at each width, signed results sign-extended. MIR takes the
/// amount modulo the width, and PTX clamps it.
pub fn wrapping_shifts(c: &Pairs, i: u32) -> [u64; 24] {
    let (v, amount) = (a_of(c, i), b_of(c, i));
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

/// Wrapping arithmetic on small integers, which has to come back to canonical form.
pub fn small_integers(c: &Pairs, i: u32) -> [i32; 14] {
    let (a, b) = (a_of(c, i), b_of(c, i));
    [
        (a as u8).wrapping_add(b as u8) as i32,
        (a as i8).wrapping_add(b as i8) as i32,
        (a as u16).wrapping_mul(b as u16) as i32,
        (a as i16).wrapping_mul(b as i16) as i32,
        (a as u8).wrapping_sub(b as u8) as i32,
        (a as i8).wrapping_sub(b as i8) as i32,
        !(a as u8) as i32,
        !(a as i16) as i32,
        (a as i8).wrapping_abs() as i32,
        (a as i32).wrapping_abs(),
        (a as i8).saturating_abs() as i32,
        (a as i32).saturating_abs(),
        (a as u8).leading_zeros() as i32,
        (a as i8).count_ones() as i32,
    ]
}

pub struct Floats {
    x: [f64; 16],
}

fn x_of(c: &Floats, i: u32) -> f64 {
    unsafe { *(&c.x as *const [f64; 16] as *const f64).add(i as usize) }
}

/// Casts that stop at the ends of the range, and take a NaN to 0.
pub fn saturating_casts(c: &Floats, i: u32) -> [i64; 8] {
    let x = x_of(c, i);
    [
        x as u8 as i64,
        x as i8 as i64,
        x as u16 as i64,
        x as i16 as i64,
        x as u32 as i64,
        x as i32 as i64,
        x as u64 as i64,
        x as i64,
    ]
}

/// Negation and `abs` change the sign bit alone, even a NaN's.
pub fn sign_bits(c: &Floats, i: u32) -> [u64; 2] {
    let x = x_of(c, i);
    [(-x).to_bits(), x.abs().to_bits()]
}

/// Arithmetic that makes NaNs. Which NaN is up to the processor.
pub fn float_arithmetic(c: &Floats, i: u32) -> [f64; 6] {
    let x = x_of(c, i);
    let y = x_of(c, i ^ 1);
    [x + y, x - y, x * y, x / y, x.sqrt(), x.mul_add(y, x)]
}

/// Every comparison, NaNs and signed zeros included.
pub fn float_comparisons(c: &Floats, i: u32) -> [u8; 7] {
    let x = x_of(c, i);
    let y = x_of(c, i ^ 1);
    [
        (x == y) as u8,
        (x != y) as u8,
        (x < y) as u8,
        (x <= y) as u8,
        (x > y) as u8,
        (x >= y) as u8,
        x.is_nan() as u8,
    ]
}

#[repr(i8)]
#[derive(Clone, Copy)]
pub enum Negative {
    Minus = -1,
    Low = -128,
    Plus = 7,
}

#[inline(never)]
fn choose(i: u32) -> (Negative, Option<Negative>) {
    match i % 4 {
        0 => (Negative::Minus, None),
        1 => (Negative::Low, Some(Negative::Low)),
        2 => (Negative::Plus, Some(Negative::Minus)),
        _ => (Negative::Minus, Some(Negative::Plus)),
    }
}

/// Tags below zero, and a niche beside them.
pub fn negative_tags(_c: &Pairs, i: u32) -> [i32; 2] {
    let (first, second) = choose(i);
    let a = match first {
        Negative::Minus => 1,
        Negative::Low => 2,
        Negative::Plus => 3,
    };
    let b = match second {
        None => 0,
        Some(Negative::Minus) => 1,
        Some(Negative::Low) => 2,
        Some(Negative::Plus) => 3,
    };
    [a, b]
}

/// Steps back from a pointer, whose byte counts are below zero.
pub fn negative_offsets(c: &Pairs, i: u32) -> u64 {
    unsafe {
        let end = (&c.a as *const [u64; 64] as *const u64).add(i as usize).add(8);
        (*end.sub(8)).wrapping_add(*end.sub(1))
    }
}

/// More than 2 GiB of padding, so that `x` has an offset past PTX's signed 32 bits.
struct Far {
    _padding: [u64; 0x1200_0000],
    x: u64,
}

/// A field at a long constant offset, from a pointer as far below the context.
pub fn long_offsets(c: &Pairs, i: u32) -> u64 {
    let start = (&c.a as *const [u64; 64] as *const u64).wrapping_add(i as usize);
    let far = start.wrapping_sub(0x1200_0000) as *const Far;
    unsafe { (*far).x }
}

fn hex<T>(value: &T) {
    let bytes = unsafe { std::slice::from_raw_parts(value as *const T as *const u8, std::mem::size_of::<T>()) };
    for byte in bytes {
        print!("{:02x}", *byte);
    }
}

fn dump<C, T>(name: &str, scalars: &str, count: u32, context: &C, kernel: fn(&C, u32) -> T) {
    println!("kernel {} {} {}", name, count, scalars);
    println!("context 10000 {}", std::mem::size_of::<C>());
    hex(context);
    print!("\nresults ");
    for i in 0..count {
        hex(&kernel(context, i));
    }
    println!("");
}

fn main() {
    let values: [u64; 4] = [0x8123_4567_89ab_cdef, 0x7edc_ba98_7654_3280, 5, 0x8000_0000_8000_8080];
    let amounts: [u32; 16] = [0, 1, 7, 8, 9, 15, 16, 31, 32, 33, 63, 64, 65, 127, 128, 4294967295];
    let mut pairs = Pairs { a: [0; 64], b: [0; 64] };
    for i in 0..64 {
        pairs.a[i] = values[i / 16];
        pairs.b[i] = amounts[i % 16];
    }
    let floats = Floats {
        x: [
            f64::NAN,
            f64::from_bits(0xfff4_0000_0000_0123),
            f64::INFINITY,
            f64::NEG_INFINITY,
            0.0,
            -0.0,
            255.9,
            -129.5,
            1.0e300,
            -1.0e300,
            4294967296.5,
            -2147483649.0,
            5.0e-324,
            0.1,
            127.5,
            18446744073709549568.0,
        ],
    };
    dump("wrapping_shifts", "u64*24", 64, &pairs, wrapping_shifts);
    dump("small_integers", "s32*14", 64, &pairs, small_integers);
    dump("saturating_casts", "s64*8", 16, &floats, saturating_casts);
    dump("sign_bits", "u64*2", 16, &floats, sign_bits);
    dump("float_arithmetic", "f64*6", 16, &floats, float_arithmetic);
    dump("float_comparisons", "u8*7", 16, &floats, float_comparisons);
    dump("negative_tags", "s32*2", 4, &pairs, negative_tags);
    dump("negative_offsets", "u64", 56, &pairs, negative_offsets);
    dump("long_offsets", "u64", 64, &pairs, long_offsets);
}
