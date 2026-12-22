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

/// Every operation that stops at the ends of the range, for the types named.
macro_rules! saturating {
    ($name:ident, $first:ident, $second:ident, $third:ident, $fourth:ident) => {
        pub fn $name(c: &Pairs, i: u32) -> [i64; 12] {
            let (a, b) = (a_of(c, i), a_of(c, i ^ b_of(c, i) % 64));
            [
                (a as $first).saturating_add(b as $first) as i64,
                (a as $first).saturating_sub(b as $first) as i64,
                (a as $first).saturating_mul(b as $first) as i64,
                (a as $second).saturating_add(b as $second) as i64,
                (a as $second).saturating_sub(b as $second) as i64,
                (a as $second).saturating_mul(b as $second) as i64,
                (a as $third).saturating_add(b as $third) as i64,
                (a as $third).saturating_sub(b as $third) as i64,
                (a as $third).saturating_mul(b as $third) as i64,
                (a as $fourth).saturating_add(b as $fourth) as i64,
                (a as $fourth).saturating_sub(b as $fourth) as i64,
                (a as $fourth).saturating_mul(b as $fourth) as i64,
            ]
        }
    };
}
saturating!(saturating_unsigned, u8, u16, u32, u64);
saturating!(saturating_signed, i8, i16, i32, i64);

/// The same, but giving the wrapped result and whether it wrapped.
macro_rules! overflowing {
    ($name:ident, $($T:ident)*) => {
        pub fn $name(c: &Pairs, i: u32) -> [(u64, u64); 12] {
            let (a, b) = (a_of(c, i), a_of(c, i ^ b_of(c, i) % 64));
            [$(
                { let (x, over) = (a as $T).overflowing_add(b as $T); (x as u64, over as u64) },
                { let (x, over) = (a as $T).overflowing_sub(b as $T); (x as u64, over as u64) },
                { let (x, over) = (a as $T).overflowing_mul(b as $T); (x as u64, over as u64) },
            )*]
        }
    };
}
overflowing!(overflowing_unsigned, u8 u16 u32 u64);
overflowing!(overflowing_signed, i8 i16 i32 i64);

macro_rules! bits {
    ($name:ident, $($T:ident)*) => {
        pub fn $name(c: &Pairs, i: u32) -> [u64; 28] {
            let (a, n) = (a_of(c, i), b_of(c, i));
            [$(
                (a as $T).rotate_left(n) as u64,
                (a as $T).rotate_right(n) as u64,
                (a as $T).trailing_zeros() as u64,
                (a as $T).leading_zeros() as u64,
                (a as $T).count_ones() as u64,
                (a as $T).swap_bytes() as u64,
                (a as $T).reverse_bits() as u64,
            )*]
        }
    };
}
bits!(bits_unsigned, u8 u16 u32 u64);
bits!(bits_signed, i8 i16 i32 i64);

/// Bit counts of zero, and `abs` of the least integers.
pub fn edges(c: &Pairs, i: u32) -> [i64; 16] {
    let zero = a_of(c, i) & 0;
    let top = zero | 1 << 63 | 1 << 31 | 1 << 15 | 1 << 7;
    let low = (zero | 1 << 31) as i32;
    [
        (zero as u8).trailing_zeros() as i64,
        (zero as u16).trailing_zeros() as i64,
        (zero as u32).trailing_zeros() as i64,
        zero.trailing_zeros() as i64,
        (zero as u8).leading_zeros() as i64,
        (zero as u32).leading_zeros() as i64,
        zero.leading_zeros() as i64,
        (top as i8).wrapping_abs() as i64,
        (top as i8).saturating_abs() as i64,
        low.wrapping_abs() as i64,
        low.saturating_abs() as i64,
        (zero | 1 << 63) as i64 & low.unsigned_abs() as i64,
        ((zero | 1 << 63) as i64).wrapping_abs(),
        ((zero | 1 << 63) as i64).saturating_abs(),
        low.wrapping_neg() as i64,
        ((zero | 1 << 63) as i64).wrapping_neg(),
    ]
}

/// Division of negative numbers. The PTX ISA leaves the remainder's sign to the machine.
pub fn signed_division(c: &Pairs, i: u32) -> [i64; 8] {
    let (a, b) = (a_of(c, i), b_of(c, i) % 7 + 1);
    let b = if i % 2 == 0 { b as i64 } else { -(b as i64) };
    [
        ((a as i8) / 3) as i64,
        ((a as i8) % 3) as i64,
        ((a as i16) / (b as i16)) as i64,
        ((a as i16) % (b as i16)) as i64,
        ((a as i32) / (b as i32)) as i64,
        ((a as i32) % (b as i32)) as i64,
        (a as i64) / b,
        (a as i64) % b,
    ]
}

/// 128-bit integers: comparisons, products, sums that overflow, and negation.
pub fn wide_integers(c: &Pairs, i: u32) -> [u64; 16] {
    let (a, b) = (a_of(c, i), a_of(c, i ^ b_of(c, i) % 64));
    let x = (a as u128).wrapping_shl(64) | b as u128;
    let y = (a as u128).wrapping_shl(64) | b.wrapping_add(b_of(c, i) as u64) as u128;
    let (s, t) = (x as i128, (y ^ 1 << 127) as i128);
    let (sum, carried) = x.overflowing_add(y);
    let (difference, borrowed) = x.overflowing_sub(y);
    let (signed_sum, over) = s.overflowing_add(t);
    let (signed_difference, under) = s.overflowing_sub(t);
    let product = a as u128 * b as u128;
    let order = (x < y) as u64 | ((x <= y) as u64) << 1 | ((x == y) as u64) << 2 | ((x != y) as u64) << 3
        | ((s < t) as u64) << 4 | ((s >= t) as u64) << 5 | ((s > t) as u64) << 6;
    [
        order,
        sum as u64,
        (sum >> 64) as u64,
        carried as u64,
        difference as u64,
        (difference >> 64) as u64,
        borrowed as u64,
        signed_sum as u64,
        over as u64,
        (signed_difference >> 64) as u64,
        under as u64,
        product as u64,
        (product >> 64) as u64,
        !x as u64,
        s.wrapping_neg() as u64,
        (s.wrapping_neg() >> 64) as u64,
    ]
}

/// Ordinary checked code: loops, indexing, a swap and a match on an ordering.
pub fn checked_code(c: &Pairs, i: u32) -> [u64; 4] {
    let mut sorted = [0u64; 8];
    for at in 0..8 {
        sorted[at] = c.a[(i as usize * 7 + at * 13) % 64] ^ c.b[at] as u64;
    }
    let mut end = 8;
    while end > 1 {
        for at in 1..end {
            if sorted[at - 1] > sorted[at] {
                sorted.swap(at - 1, at);
            }
        }
        end -= 1;
    }
    let mut sum = 0u64;
    for x in sorted.iter() {
        sum = sum.wrapping_mul(31).wrapping_add(*x);
    }
    let order = match sorted[0].cmp(&(i as u64 + 0xefcd)) {
        std::cmp::Ordering::Less => 1,
        std::cmp::Ordering::Equal => 2,
        std::cmp::Ordering::Greater => 3,
    };
    [sorted[0], sorted[7], sum, order]
}

/// What is left: choosing without a branch, pointers' distance, products in two halves, exact
/// conversions to doubles, and types' sizes.
pub fn assorted(c: &Pairs, i: u32) -> ([u64; 9], [f64; 6]) {
    let (a, b) = (a_of(c, i), b_of(c, i));
    let (x, y) = ([a, 1, 2], [3, a, 4]);
    let chosen = std::hint::select_unpredictable(a % 3 == 0, x, y);
    let start = &c.b as *const [u32; 64] as *const u32;
    let end = start.wrapping_add(i as usize);
    let (low, high) = a.carrying_mul(a ^ b as u64, b as u64);
    (
        [
            chosen[0],
            chosen[1],
            std::hint::select_unpredictable(b > 31, a, 9),
            std::hint::select_unpredictable(b > 31, b as u8, 9) as u64,
            unsafe { start.offset_from(end) } as u64,
            low,
            high,
            std::mem::size_of::<Pairs>() as u64,
            std::mem::align_of::<(u8, u16)>() as u64,
        ],
        [a as f64, a as i64 as f64, a as u32 as f64, a as i32 as f64, a as i8 as f64, b as f64],
    )
}

trait Shape {
    const SIDES: u32;
    fn area(&self) -> u64;
    fn scaled(&self, by: u64) -> u64 {
        self.area().wrapping_mul(by).wrapping_add(Self::SIDES as u64)
    }
}

struct Square(u64);
struct Triangle(u64, u64);

impl Shape for Square {
    const SIDES: u32 = 4;
    fn area(&self) -> u64 {
        self.0.wrapping_mul(self.0)
    }
}

impl Shape for Triangle {
    const SIDES: u32 = 3;
    fn area(&self) -> u64 {
        self.0.wrapping_mul(self.1) / 2
    }
}

fn twice<S: Shape>(shape: &S) -> u64 {
    shape.scaled(2)
}

/// Traits with known types: methods, defaults, constants, closures and iterators.
pub fn traits(c: &Pairs, i: u32) -> [u64; 5] {
    let (a, b) = (a_of(c, i), b_of(c, i) as u64);
    let first = &c.b[..(i % 5) as usize + 3];
    [
        twice(&Square(a)),
        twice(&Triangle(a, b)),
        first.iter().map(|x| *x as u64 * 3).sum::<u64>(),
        first.iter().zip(c.a.iter()).filter(|(x, _)| **x % 2 == 1).fold(b, |sum, (_, y)| sum ^ *y),
        *first.iter().max().unwrap_or(&7) as u64,
    ]
}

/// Loads and stores at any address.
pub fn unaligned(c: &Pairs, i: u32) -> [u64; 3] {
    let mut bytes = [0u8; 24];
    unsafe {
        let from = &c.a as *const [u64; 64] as *const u8;
        let loaded = (from.add(i as usize) as *const u64).read_unaligned();
        let to = &mut bytes as *mut [u8; 24] as *mut u8;
        (to.add((i % 13) as usize) as *mut u64).write_unaligned(loaded);
    }
    let mut sum = 0u64;
    for at in 0..24 {
        sum = sum.wrapping_mul(257).wrapping_add(bytes[at] as u64);
    }
    let pair: [u32; 2] = unsafe { std::mem::transmute(a_of(c, i)) };
    [sum, pair[0] as u64, pair[1] as u64]
}

/// Rounding to whole numbers, and choosing between floats, zeros' signs and NaNs included.
macro_rules! wholes {
    ($name:ident, $C:ident, $T:ident, $count:literal) => {
        pub fn $name(c: &$C, i: u32) -> [$T; 9] {
            let x = c.x[i as usize % $count] ;
            let y = c.x[(i / $count) as usize % $count];
            let near = (x as i32 % 1000) as $T * 0.5;
            [x.floor(), x.ceil(), x.trunc(), x.round(), near.round(), near.round_ties_even(), x.min(y), x.max(y), x.copysign(y)]
        }
    };
}
wholes!(whole_doubles, Floats, f64, 16);
wholes!(whole_singles, Singles, f32, 32);

pub struct Singles {
    x: [f32; 32],
}

/// Single precision, rounded once: arithmetic.
pub fn single_arithmetic(c: &Singles, i: u32) -> [f32; 8] {
    let x = c.x[i as usize % 32];
    let y = c.x[(i / 32) as usize % 32];
    let z = c.x[(i as usize * 5 + 3) % 32];
    [x + y, x - y, x * y, x / y, x.sqrt(), x.mul_add(y, z), -x, x.abs()]
}

/// Single precision: conversions, from and to integers and doubles.
pub fn single_conversions(c: &Singles, i: u32) -> ([f32; 6], [i32; 4], [i64; 2], f64) {
    let x = c.x[i as usize % 32];
    let n = 0x0123_4567_89ab_cdefu64.rotate_left(i) >> (i % 40);
    (
        [n as f32, n as i64 as f32, n as u32 as f32, n as i32 as f32, n as u8 as f32, (n as f64 * 1.0e-30) as f32],
        [x as u8 as i32, x as i16 as i32, x as i32, x as u32 as i32],
        [x as i64, x as u64 as i64],
        x as f64,
    )
}

/// Single precision: comparisons, and the bits of a negated number.
pub fn single_comparisons(c: &Singles, i: u32) -> [u32; 8] {
    let x = c.x[i as usize % 32];
    let y = c.x[(i / 32) as usize % 32];
    [
        (x == y) as u32,
        (x != y) as u32,
        (x < y) as u32,
        (x <= y) as u32,
        (x > y) as u32,
        x.is_nan() as u32,
        (-x).to_bits(),
        x.abs().to_bits(),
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

// ---- values with no size: they still have an address, and it isn't null

struct Marker;

trait Scale {
    fn scale(&self, x: u32) -> u32;
}

impl Scale for Marker {
    fn scale(&self, x: u32) -> u32 {
        x.wrapping_mul(3)
    }
}

#[inline(never)]
fn picked(marker: &Marker, i: u32) -> u32 {
    let found: Option<&Marker> = if i % 3 == 0 { None } else { Some(marker) };
    match found {
        Some(_) => 1,
        None => 0,
    }
}

#[inline(never)]
fn scaled<S: Scale>(by: &S, x: u32) -> u32 {
    by.scale(x)
}

/// None of these three needs any other memory in its own frame.
pub fn no_size_option(_: &Pairs, i: u32) -> u32 {
    let marker = Marker;
    picked(&marker, i)
}

pub fn no_size_trait(_: &Pairs, i: u32) -> u32 {
    let marker = Marker;
    scaled(&marker, i)
}

pub fn no_size_address(_: &Pairs, _: u32) -> u32 {
    let unit = ();
    let aligned: [u64; 0] = [];
    let (a, b) = (&unit as *const () as usize, &aligned as *const [u64; 0] as usize);
    (a != 0) as u32 + 2 * (b != 0) as u32 + 4 * (b % 8 == 0) as u32
}

pub struct Angles {
    x: [f64; 16],
}

/// Large angles take the library's 128-bit argument reduction, which the ray tracer's never reach.
pub fn sines(c: &Angles, i: u32) -> [f64; 2] {
    let (sine, cosine) = c.x[i as usize].sin_cos();
    [sine, cosine]
}

fn hex<T>(out: &mut Vec<u8>, value: &T) {
    let bytes = unsafe { std::slice::from_raw_parts(value as *const T as *const u8, std::mem::size_of::<T>()) };
    let digits = b"0123456789abcdef";
    for byte in bytes {
        out.push(digits[(*byte >> 4) as usize]);
        out.push(digits[(*byte & 15) as usize]);
    }
}

fn dump<C, T>(name: &str, scalars: &str, count: u32, context: &C, kernel: fn(&C, u32) -> T) {
    println!("kernel {} {} {}", name, count, scalars);
    println!("context 10000 {}", std::mem::size_of::<C>());
    let mut line = Vec::new();
    hex(&mut line, context);
    println!("{}", str::from_utf8(&line).unwrap());
    line.clear();
    for i in 0..count {
        hex(&mut line, &kernel(context, i));
    }
    println!("results {}", str::from_utf8(&line).unwrap());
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
    let mut singles = Singles { x: [0.0; 32] };
    let bits: [u32; 32] = [
        0x7fc00000, 0xffa00123, 0x7f800000, 0xff800000, 0x00000000, 0x80000000, 0x00000001, 0x807fffff,
        0x00800000, 0x7f7fffff, 0x3f800000, 0xbf800001, 0x3f7fffff, 0x33800000, 0x4b800001, 0xcb000001,
        0x3eaaaaab, 0x40490fdb, 0x437f8000, 0xc3008000, 0x4f000000, 0xcf000001, 0x5f000000, 0xdf000001,
        0x20000001, 0x1fffffff, 0x9f800003, 0x5e8ba2e9, 0x42f60000, 0xc7ffff80, 0x34000001, 0x3f000001,
    ];
    for i in 0..32 {
        singles.x[i] = f32::from_bits(bits[i]);
    }
    let angles = Angles {
        x: [
            1.0e300, 123456789.0, 1.0e22, 5.0e15, 3.0e9, 1.0e100, 7.5e200, 0.5, -1.0e300, -3.0e9, 6.25, -0.0,
            1.0e-310, f64::MAX, f64::INFINITY, f64::NAN,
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
    dump("saturating_unsigned", "s64*12", 64, &pairs, saturating_unsigned);
    dump("saturating_signed", "s64*12", 64, &pairs, saturating_signed);
    dump("overflowing_unsigned", "u64*24", 64, &pairs, overflowing_unsigned);
    dump("overflowing_signed", "u64*24", 64, &pairs, overflowing_signed);
    dump("bits_unsigned", "u64*28", 64, &pairs, bits_unsigned);
    dump("bits_signed", "u64*28", 64, &pairs, bits_signed);
    dump("edges", "s64*16", 1, &pairs, edges);
    dump("signed_division", "s64*8", 64, &pairs, signed_division);
    dump("wide_integers", "u64*16", 64, &pairs, wide_integers);
    dump("checked_code", "u64*4", 32, &pairs, checked_code);
    dump("assorted", "u64*9,f64*6", 64, &pairs, assorted);
    dump("traits", "u64*5", 64, &pairs, traits);
    dump("unaligned", "u64*3", 64, &pairs, unaligned);
    dump("single_arithmetic", "f32*8", 1024, &singles, single_arithmetic);
    dump("single_conversions", "f32*6,s32*4,s64*2,f64", 128, &singles, single_conversions);
    dump("whole_doubles", "f64*9", 256, &floats, whole_doubles);
    dump("whole_singles", "f32*9", 1024, &singles, whole_singles);
    dump("single_comparisons", "u32*8", 1024, &singles, single_comparisons);
    dump("sines", "f64*2", 16, &angles, sines);
    dump("no_size_option", "u32", 12, &pairs, no_size_option);
    dump("no_size_trait", "u32", 12, &pairs, no_size_trait);
    dump("no_size_address", "u32", 2, &pairs, no_size_address);
}
