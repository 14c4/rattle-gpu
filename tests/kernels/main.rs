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

// ---- structs that are kept in registers (rattle-ptx/src/parts.rs), and ones that are just too large

/// Every kind of register, signed fields narrower than theirs, and padding.
#[derive(Clone, Copy)]
struct Mixed {
    small: i8,
    wide: u64,
    flag: bool,
    single: f32,
    double: f64,
    half: i16,
    byte: u8,
}

/// One scalar more than a local in registers may have.
#[derive(Clone, Copy)]
struct Nine {
    first: Mixed,
    x: u16,
    y: i32,
}

#[derive(Clone, Copy)]
struct Two {
    left: Inner,
    right: Inner,
}

#[derive(Clone, Copy)]
struct Inner {
    by: i8,
    sum: u128,
}

/// An enum with one variant, which nothing in its bytes says.
#[derive(Clone, Copy)]
enum Only {
    One(u32, i8),
}

#[inline(never)]
fn mixed(a: u64, b: u32) -> Mixed {
    Mixed {
        small: a as i8,
        wide: a.rotate_left(b),
        flag: a % 3 == 0,
        single: b as f32,
        double: a as f64,
        half: (a >> 5) as i16,
        byte: (a >> 3) as u8,
    }
}

#[inline(never)]
fn folded(m: Mixed, more: u64) -> u64 {
    let mut sum = more;
    let parts = [
        m.small as i64 as u64,
        m.wide,
        m.flag as u64,
        m.single.to_bits() as u64,
        m.double.to_bits(),
        m.half as i64 as u64,
        m.byte as u64,
    ];
    for part in parts.iter() {
        sum = sum.wrapping_mul(0x100_0000_01b3) ^ *part;
    }
    sum
}

#[inline(never)]
fn nine(first: Mixed, b: u32) -> Nine {
    Nine { first, x: b as u16, y: b as i32 }
}

#[inline(never)]
fn folded_nine(n: Nine) -> u64 {
    folded(n.first, n.x as u64) ^ n.y as i64 as u64
}

#[inline(never)]
fn exchanged(two: Two) -> Two {
    Two { left: two.right, right: two.left }
}

/// Structs that are arguments, results, fields, elements and choices, and are read and written through pointers.
pub fn small_structs(c: &Pairs, i: u32) -> [u64; 14] {
    let (a, b) = (a_of(c, i), b_of(c, i));
    let (one, other) = (mixed(a, b), mixed(a ^ 0xff5a, b ^ 9));
    let chosen = std::hint::select_unpredictable(b % 2 == 0, one, other);
    let mut array = [one, other, chosen];
    array[(i % 3) as usize].half = -2;
    let from_array = array[((i + 1) % 3) as usize];
    let pointer = &mut array[0] as *mut Mixed;
    unsafe { *pointer = Mixed { byte: 77, ..*pointer } };
    let large = nine(other, b);
    let picked = std::hint::select_unpredictable(b % 2 == 1, large, nine(one, b ^ 77));
    let wide = std::hint::select_unpredictable(b % 3 == 0, a as u128 * a as u128, 1 << 100);
    let only = std::hint::select_unpredictable(b % 5 == 0, Only::One(b, a as i8), Only::One(3, -4));
    let same = std::mem::discriminant(&only) == std::mem::discriminant(&Only::One(1, 1));
    let (x, y) = match only {
        Only::One(3, y) => (same as u32 + 10, y),
        Only::One(x, y) => (x, y),
    };
    let maybe = if b % 4 == 1 { None } else { Some(from_array) };
    [
        folded(one, 1),
        folded(chosen, 2),
        folded(from_array, 3),
        folded(array[0], 4),
        folded(array[(i % 3) as usize], 5),
        folded_nine(large),
        folded(large.first, 6),
        match maybe {
            None => 7,
            Some(m) => folded(m, 8),
        },
        folded(std::hint::black_box(other), 9),
        std::hint::black_box(large).y as i64 as u64,
        folded_nine(picked),
        wide as u64 ^ (wide >> 64) as u64,
        x as u64,
        y as i64 as u64,
    ]
}

/// Structs that change places in a loop, so that each one's registers are read before they are written.
pub fn struct_loops(c: &Pairs, i: u32) -> [u64; 6] {
    let (a, b) = (a_of(c, i), b_of(c, i));
    let mut two = Two {
        left: Inner { by: a as i8, sum: a as u128 * b as u128 },
        right: Inner { by: b as i8, sum: 5 },
    };
    let mut step = 0;
    while step < i % 7 {
        two = exchanged(two);
        let (l, r) = (two.left, two.right);
        two.left = Inner { by: r.by, sum: l.sum.wrapping_add(r.sum) };
        two.right = l;
        if step % 3 == 2 {
            two = Two { left: two.right, right: Inner { by: -3, sum: u128::MAX } };
        }
        step += 1;
    }
    [
        two.left.by as i64 as u64,
        two.left.sum as u64,
        (two.left.sum >> 64) as u64,
        two.right.by as i64 as u64,
        two.right.sum as u64,
        (two.right.sum >> 64) as u64,
    ]
}

#[inline(never)]
fn passed(any: std::mem::MaybeUninit<(u64, u32)>) -> std::mem::MaybeUninit<(u64, u32)> {
    let copy = any;
    copy
}

/// Structs whose bytes are taken as something else, or are at any address, or may be nothing yet.
pub fn struct_bytes(c: &Pairs, i: u32) -> [u64; 10] {
    let (a, b) = (a_of(c, i), b_of(c, i));
    let halves: (i32, u32) = unsafe { std::mem::transmute(a) };
    let joined: u64 = unsafe { std::mem::transmute((b, halves.1)) };
    let quarters: [i16; 4] = unsafe { std::mem::transmute(halves) };
    let wide: (u64, u64) = unsafe { std::mem::transmute(a as u128 * joined as u128) };
    let mut bytes = [0u8; 32];
    let read;
    unsafe {
        let from = &c.a as *const [u64; 64] as *const u8;
        read = (from.add(i as usize) as *const (u32, i16, u16)).read_unaligned();
        let to = &mut bytes as *mut [u8; 32] as *mut u8;
        (to.add((i % 15) as usize) as *mut (u64, i32, i32)).write_unaligned((a, -5, b as i32));
    }
    let mut sum = 0u64;
    for at in 0..32 {
        sum = sum.wrapping_mul(257).wrapping_add(bytes[at] as u64);
    }
    let mut later = std::mem::MaybeUninit::<(u64, f64)>::uninit();
    later.write((a, b as f64));
    let copy = later;
    let written = unsafe { copy.assume_init() };
    // Bytes that would be padding in the tuple are kept, since it may be anything.
    let any: std::mem::MaybeUninit<(u64, u32)> = unsafe { std::mem::transmute([a, joined]) };
    let other: std::mem::MaybeUninit<(u64, u32)> = unsafe { std::mem::transmute([!a, !joined]) };
    let kept: [u64; 2] = unsafe { std::mem::transmute(passed(any)) };
    let kept_too: [u64; 2] = unsafe { std::mem::transmute(passed(other)) };
    [
        halves.0 as i64 as u64,
        joined,
        quarters[(i % 4) as usize] as i64 as u64,
        wide.0 ^ wide.1.rotate_left(7),
        read.0 as u64 ^ (read.1 as i64 as u64).wrapping_mul(3) ^ (read.2 as u64) << 40,
        sum,
        written.0,
        written.1.to_bits(),
        kept[0],
        kept[1] ^ kept_too[1].rotate_left(9),
    ]
}

/// Floats at which an operation could go wrong. The proofs of refinement/ assume that a GPU's operations do what IEEE 754
/// says, up to which NaN they give, and that nothing else changes a float's bits.
pub struct Edges {
    x: [f64; 32],
}

fn edge(c: &Edges, i: u32) -> f64 {
    unsafe { *(&c.x as *const [f64; 32] as *const f64).add(i as usize % 32) }
}

/// Each operation of two floats by itself, on every pair, and the root of the first.
pub fn float_edges(c: &Edges, i: u32) -> [f64; 5] {
    let x = edge(c, i);
    let y = edge(c, i / 32);
    [x + y, x - y, x * y, x / y, x.sqrt()]
}

/// The fused operation, on every three of the first 16.
pub fn fused_edges(c: &Edges, i: u32) -> f64 {
    edge(c, i % 16).mul_add(edge(c, i / 16 % 16), edge(c, i / 256))
}

struct Couple {
    x: f64,
    y: f64,
}

fn swapped(couple: Couple) -> Couple {
    Couple { x: couple.y, y: couple.x }
}

fn itself(x: f64) -> f64 {
    x
}

/// What keeps a float's bits, or changes only its sign: a load, a call that takes and gives a float, one with a struct, the
/// way to bits and back, negation and `abs`. The results are bits, since for a float any NaN would do.
pub fn float_bits(c: &Edges, i: u32) -> [u64; 7] {
    let x = edge(c, i);
    let couple = swapped(Couple { x, y: edge(c, i + 1) });
    [
        x.to_bits(),
        itself(x).to_bits(),
        couple.x.to_bits(),
        couple.y.to_bits(),
        f64::from_bits(x.to_bits() ^ 1).to_bits(),
        (-x).to_bits(),
        x.abs().to_bits(),
    ]
}

/// Integers at which an operation could go wrong: the ends of each width's range and those beside them, and some halfway
/// between two floats. The proofs of refinement/ assume that a GPU's operations are those of two's complement.
pub struct Numbers {
    x: [u64; 40],
}

fn number(c: &Numbers, i: u32) -> u64 {
    unsafe { *(&c.x as *const [u64; 40] as *const u64).add(i as usize % 40) }
}

/// Each operation of two integers by itself, on every pair of the first 32. The last of each nine is all six comparisons.
macro_rules! integer_edges {
    ($name:ident, $($T:ident)*) => {
        pub fn $name(c: &Numbers, i: u32) -> [u64; 36] {
            let (a, b) = (number(c, i % 32), number(c, i / 32));
            [$(
                (a as $T).wrapping_add(b as $T) as u64,
                (a as $T).wrapping_sub(b as $T) as u64,
                (a as $T).wrapping_mul(b as $T) as u64,
                if b as $T == 0 || (a as $T == $T::MIN && b as $T == $T::MAX.wrapping_add($T::MIN)) { 0 } else { (a as $T / b as $T) as u64 },
                if b as $T == 0 || (a as $T == $T::MIN && b as $T == $T::MAX.wrapping_add($T::MIN)) { 0 } else { (a as $T % b as $T) as u64 },
                (a as $T & b as $T) as u64,
                (a as $T | b as $T) as u64,
                (a as $T ^ b as $T) as u64,
                ((a as $T) < b as $T) as u64 | ((a as $T <= b as $T) as u64) << 1 | ((a as $T > b as $T) as u64) << 2
                    | ((a as $T >= b as $T) as u64) << 3 | ((a as $T == b as $T) as u64) << 4 | ((a as $T != b as $T) as u64) << 5,
            )*]
        }
    };
}
integer_edges!(unsigned_edges, u8 u16 u32 u64);
integer_edges!(signed_edges, i8 i16 i32 i64);

/// Integers of every size and sign to the nearest float.
pub fn rounded_edges(c: &Numbers, i: u32) -> [f64; 8] {
    let a = number(c, i);
    [a as u8 as f64, a as i8 as f64, a as u16 as f64, a as i16 as f64, a as u32 as f64, a as i32 as f64, a as f64, a as i64 as f64]
}

struct Narrow {
    a: u8,
    b: i8,
    c: u16,
    d: i16,
    e: bool,
}

#[inline(never)]
fn exchanged_narrow(n: Narrow) -> Narrow {
    Narrow { a: n.b as u8, b: n.a as i8, c: n.d as u16, d: n.c as i16, e: !n.e }
}

/// Integers of 8 and 16 bits from memory, and in a struct that a call takes and gives.
pub fn narrow_edges(c: &Numbers, i: u32) -> [i64; 9] {
    let from = unsafe { (&c.x as *const [u64; 40] as *const u64).add(i as usize % 40) };
    let (a, b) = unsafe { (*(from as *const u8), *(from as *const i8)) };
    let (c, d) = unsafe { (*(from as *const u16), *(from as *const i16)) };
    let n = exchanged_narrow(Narrow { a, b, c, d, e: a < 128 });
    [a as i64, b as i64, c as i64, d as i64, n.a as i64, n.b as i64, n.c as i64, n.d as i64, n.e as i64]
}

/// Floats at the ends of each integer type's range, and beside them.
pub struct Ends {
    x: [f64; 48],
}

/// `saturating_casts` there.
pub fn clamped_edges(c: &Ends, i: u32) -> [i64; 8] {
    let x = unsafe { *(&c.x as *const [f64; 48] as *const f64).add(i as usize % 48) };
    [x as u8 as i64, x as i8 as i64, x as u16 as i64, x as i16 as i64, x as u32 as i64, x as i32 as i64, x as u64 as i64, x as i64]
}

/// `float_comparisons` on every pair of `Edges`.
pub fn ordered_edges(c: &Edges, i: u32) -> [u8; 7] {
    let x = edge(c, i);
    let y = edge(c, i / 32);
    [(x == y) as u8, (x != y) as u8, (x < y) as u8, (x <= y) as u8, (x > y) as u8, (x >= y) as u8, x.is_nan() as u8]
}

// Tables with elements of every size. The first has an odd size, so the next one isn't right behind it.
const BYTES: &[u8; 5] = &[0xff, 1, 0x80, 0x7f, 0xee];
const SHORTS: &[i16; 7] = &[-32768, 1, 2, -3, 4, 5, 32767];
const WORDS: &[u32; 9] = &[0xffff_ffff, 1, 2, 3, 4, 5, 6, 7, 0x8000_0001];
const LONGS: &[u64; 3] = &[0x0102_0304_0506_0708, 0xffff_ffff_ffff_ffff, 0xf1f2_f3f4_f5f6_f7f8];
const PAIRS: &[[f64; 2]; 4] = &[[0.1, -0.0], [f64::MAX, 5e-324], [f64::INFINITY, 1.0], [-2.5, 1e-310]];
const TRIPLES: &[[u16; 3]; 5] = &[[1, 2, 3], [4, 5, 6], [7, 8, 9], [10, 11, 12], [13, 14, 0xfffe]];

#[derive(Clone, Copy)]
struct Record {
    small: u8,
    near: f64,
    turned: i16,
    is_set: bool,
}

const RECORDS: &[Record; 3] = &[
    Record { small: 200, near: 0.1, turned: -300, is_set: true },
    Record { small: 0, near: -1.0, turned: 32767, is_set: false },
    Record { small: 255, near: 3.0, turned: -1, is_set: true },
];

#[inline(never)]
fn through(short: &i16) -> u64 {
    *short as u64
}

/// Every element of each table by an index, the first and the last ones among them, and those two by a constant.
pub fn table_edges(_: &Pairs, i: u32) -> [u64; 16] {
    let i = i as usize;
    let record = &RECORDS[i % 3];
    [
        BYTES[i % 5] as u64,
        SHORTS[i % 7] as u64,
        WORDS[i % 9] as u64,
        LONGS[i % 3],
        PAIRS[i % 4][0].to_bits(),
        PAIRS[i % 4][i / 4 % 2].to_bits(),
        TRIPLES[i % 5][i / 5 % 3] as u64,
        record.small as u64,
        record.near.to_bits(),
        through(&record.turned),
        record.is_set as u64,
        BYTES[0] as u64 + BYTES[4] as u64,
        WORDS[0] as u64 + WORDS[8] as u64,
        LONGS[0] ^ LONGS[2],
        PAIRS[0][0].to_bits() ^ PAIRS[3][1].to_bits(),
        TRIPLES[0][0] as u64 + TRIPLES[4][2] as u64,
    ]
}

/// How far an element is from the start of a slice that goes on to the largest address that Rust allows. Nothing is loaded there.
fn element<T>(from: *const T, n: usize) -> u64 {
    let count = isize::MAX as usize / std::mem::size_of::<T>();
    let all = unsafe { std::slice::from_raw_parts(from, count) };
    (&all[n % count] as *const T as usize).wrapping_sub(from as usize) as u64
}

/// An index times the size of what it counts, for several sizes and indices of up to 63 bits.
pub fn index_edges(c: &Numbers, i: u32) -> [u64; 6] {
    let n = number(c, i) as usize;
    let at = c as *const Numbers;
    [
        element(at as *const u8, n),
        element(at as *const u16, n),
        element(at as *const [u16; 3], n),
        element(at as *const u64, n),
        element(at as *const Record, n),
        element(at, n),
    ]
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

/// 0, 1, 2^32, the ends of the signed range and those beside them, and one with bits everywhere: halves at which a 128-bit operation could go wrong.
const HALVES: [u32; 8] = [0, 1, 19, 20, 21, 23, 24, 29];

fn halves(c: &Numbers, high: u32, low: u32) -> u128 {
    let (high, low) = (number(c, HALVES[high as usize % 8]), number(c, HALVES[low as usize % 8]));
    (high as u128).wrapping_shl(64) | low as u128
}

fn low_and_high(x: u128) -> [u64; 2] {
    [x as u64, x.wrapping_shr(64) as u64]
}

/// Sums and products of 128 bits, on every pair of 64 numbers. The proofs of refinement/ assume that `add.cc` and the `addc` after it add 128 bits.
pub fn wide_edges(c: &Numbers, i: u32) -> [u64; 4] {
    let (x, y) = (halves(c, i, i / 8), halves(c, i / 64, i / 512));
    let (sum, product) = (low_and_high(x.wrapping_add(y)), low_and_high(x.wrapping_mul(y)));
    [sum[0], sum[1], product[0], product[1]]
}

/// Shifts of 128 bits by every amount, with a sign and without, on 32 numbers.
pub fn wide_shift_edges(c: &Numbers, i: u32) -> [u64; 6] {
    let (x, by) = (halves(c, i, i / 8 % 4 * 2 + 1), i / 32);
    let (left, right) = (low_and_high(x.wrapping_shl(by)), low_and_high(x.wrapping_shr(by)));
    let signed = low_and_high((x as i128).wrapping_shr(by) as u128);
    [left[0], left[1], right[0], right[1], signed[0], signed[1]]
}

// ---- where the frames of nested calls are

/// Where the memory of each call that is under way starts and ends.
#[derive(Clone, Copy)]
struct Under {
    from: [u64; 6],
    to: [u64; 6],
    count: usize,
}

#[repr(C, align(16))]
struct Narrowest([u64; 2]);

#[repr(C, align(16))]
struct Wider([u64; 7]);

#[repr(C, align(16))]
struct Widest([u64; 20]);

/// Those and this one, and what is wrong with it: 1 for each that it overlaps, and 100 if it isn't at a multiple of 16.
fn noted<T>(under: &Under, own: &T) -> (Under, u64) {
    let from = own as *const T as usize as u64;
    let to = from + std::mem::size_of::<T>() as u64;
    let mut wrong = if from % 16 == 0 { 0 } else { 100 };
    for k in 0..under.count {
        if from < under.to[k] && under.from[k] < to {
            wrong += 1;
        }
    }
    let mut more = *under;
    more.from[under.count] = from;
    more.to[under.count] = to;
    more.count += 1;
    (more, wrong)
}

/// 10000 for each number that isn't as it was written.
fn differing(numbers: &[u64], x: u64) -> u64 {
    let mut wrong = 0;
    for k in 0..numbers.len() {
        if numbers[k] != x.wrapping_mul(2 * k as u64 + 3) {
            wrong += 10000;
        }
    }
    wrong
}

fn fill(numbers: &mut [u64], x: u64) {
    for k in 0..numbers.len() {
        numbers[k] = x.wrapping_mul(2 * k as u64 + 3);
    }
}

fn innermost(under: &Under, x: u64) -> (u64, u64) {
    let mut own = Wider([0; 7]);
    fill(&mut own.0, x);
    let (_, wrong) = noted(under, &own);
    (own.0[(x % 7) as usize], wrong + differing(&own.0, x))
}

fn inner(under: &Under, x: u64) -> (u64, u64) {
    let mut own = Narrowest([0; 2]);
    fill(&mut own.0, x);
    let (more, wrong) = noted(under, &own);
    let (one, a) = innermost(&more, x ^ 0x5555);
    let (other, b) = innermost(&more, one);
    (one ^ other.rotate_left(7), wrong + a + b + differing(&own.0, x))
}

fn middle(under: &Under, x: u64) -> (u64, u64) {
    let mut own = Widest([0; 20]);
    fill(&mut own.0, x);
    let (more, wrong) = noted(under, &own);
    let (one, a) = if x % 2 == 0 { inner(&more, x + 1) } else { innermost(&more, x) };
    let (other, b) = inner(&more, one);
    (one.wrapping_add(other), wrong + a + b + differing(&own.0, x))
}

/// Calls in calls, each with memory of its own, of other sizes. No frame may overlap that of a call that is still under way, and each has to be at a
/// multiple of 16. Whether one is above or below its caller's is up to the machine, and this doesn't look.
pub fn frames_apart(c: &Pairs, i: u32) -> [u64; 4] {
    let x = a_of(c, i % 64) ^ i as u64;
    let mut own = Wider([0; 7]);
    fill(&mut own.0, x);
    let (more, wrong) = noted(&Under { from: [0; 6], to: [0; 6], count: 0 }, &own);
    let (one, a) = middle(&more, x);
    let (other, b) = inner(&more, one);
    let (last, d) = middle(&more, other);
    [wrong + a + b + d + differing(&own.0, x), one, other, last]
}

/// One that calls itself. Then ptxas moves the stack's pointer at each call. Without that every frame has a fixed place in the kernel's.
fn again(under: &Under, x: u64, left: u32) -> (u64, u64) {
    let mut own = Wider([0; 7]);
    fill(&mut own.0, x);
    let (more, wrong) = noted(under, &own);
    let (one, a) = if left == 0 { innermost(&more, x) } else { again(&more, x ^ left as u64, left - 1) };
    (one ^ own.0[(x % 7) as usize], wrong + a + differing(&own.0, x))
}

/// The same with a function that calls itself.
pub fn frames_in_recursion(c: &Pairs, i: u32) -> [u64; 3] {
    let x = a_of(c, i % 64) ^ i as u64;
    let mut own = Narrowest([0; 2]);
    fill(&mut own.0, x);
    let (more, wrong) = noted(&Under { from: [0; 6], to: [0; 6], count: 0 }, &own);
    let (one, a) = again(&more, x, i % 4);
    let (other, b) = inner(&more, one);
    [wrong + a + b + differing(&own.0, x), one, other]
}

const COUNTS: [usize; 8] = [0, 1, 2, 7, 8, 9, 16, 31];

/// 40 bytes, all different.
fn bytes_of(c: &Pairs, i: u32) -> [u8; 40] {
    let first = a_of(c, i % 64) as u8;
    let mut bytes = [0u8; 40];
    for at in 0..40 {
        bytes[at] = (at as u8).wrapping_mul(7).wrapping_add(first);
    }
    bytes
}

fn words_of(bytes: &[u8; 40]) -> [u64; 5] {
    let mut words = [0; 5];
    for at in 0..40 {
        words[at / 8] = words[at / 8] << 8 | bytes[at] as u64;
    }
    words
}

/// A copy of 0 to 31 bytes within one array, to any of 9 places from any of 9. Most overlap, the target before the source or after it.
pub fn overlapping_copies(c: &Pairs, i: u32) -> [u64; 5] {
    let (to, from, count) = (i as usize % 9, i as usize / 9 % 9, COUNTS[i as usize / 81 % 8]);
    let mut bytes = bytes_of(c, i);
    let start = &mut bytes as *mut [u8; 40] as *mut u8;
    unsafe { std::ptr::copy(start.add(from), start.add(to), count) };
    words_of(&bytes)
}

/// Copies from the context and between two arrays, and a fill, at any alignment. The bytes beside them stay.
pub fn copies_and_fills(c: &Pairs, i: u32) -> [u64; 10] {
    let (to, from, count) = (i as usize % 9, i as usize / 9 % 9, COUNTS[i as usize / 81 % 8]);
    let mut copied = bytes_of(c, i);
    let mut filled = copied;
    let start = &mut copied as *mut [u8; 40] as *mut u8;
    let other = &mut filled as *mut [u8; 40] as *mut u8;
    unsafe {
        std::ptr::copy_nonoverlapping((c as *const Pairs as *const u8).add(8 * (i as usize % 60) + from), start.add(to), count);
        std::ptr::write_bytes(other.add(from), i as u8 ^ 0xa5, count);
        std::ptr::copy_nonoverlapping(start.add(from) as *const u8, other.add(to), count / 2);
    }
    let (a, b) = (words_of(&copied), words_of(&filled));
    [a[0], a[1], a[2], a[3], a[4], b[0], b[1], b[2], b[3], b[4]]
}

fn order_of(x: &str, y: &str) -> i32 {
    match x.cmp(y) {
        std::cmp::Ordering::Less => -1,
        std::cmp::Ordering::Equal => 0,
        std::cmp::Ordering::Greater => 1,
    }
}

/// Orders of text, whose first bytes that differ are at any place, on either side of 128 and with greater ones after them. Then of a part of it, and of none.
pub fn bulk_comparisons(c: &Pairs, i: u32) -> [i32; 5] {
    const BYTES: [u8; 8] = [0, 1, 0x7f, 0x80, 0x81, 0xfe, 0xff, 0x40];
    let (at, count) = (i as usize % 32, 1 + i as usize / 32 % 32);
    let mut x = bytes_of(c, i);
    let mut y = x;
    x[at] = BYTES[i as usize % 7];
    y[at] = BYTES[i as usize / 7 % 8];
    x[at + 1] = !y[at];
    y[at + 1] = !x[at];
    let (x, y) = unsafe { (std::str::from_utf8_unchecked(&x), std::str::from_utf8_unchecked(&y)) };
    unsafe {
        [
            order_of(x, y),
            order_of(x.get_unchecked(..count), y.get_unchecked(..count)),
            order_of(x.get_unchecked(..count), y),
            order_of(x.get_unchecked(..0), y.get_unchecked(..0)),
            (x.get_unchecked(..count) == y.get_unchecked(..count)) as i32,
        ]
    }
}

#[inline(never)]
fn collatz(mut x: u64) -> u32 {
    let mut steps = 0;
    while x > 1 {
        x = if x % 2 == 0 { x / 2 } else { 3 * x + 1 };
        steps += 1;
    }
    steps
}

/// Bulk operations in a loop with a call that takes each thread another time. So the threads come to the same copy apart, as in E27.
pub fn copies_in_a_loop(c: &Pairs, i: u32) -> [u64; 6] {
    let mut bytes = bytes_of(c, i);
    let mut wrong = 0;
    for round in 0..12 {
        let steps = collatz((i as u64 + 1).wrapping_mul(round + 1));
        let start = &mut bytes as *mut [u8; 40] as *mut u8;
        let before = bytes;
        unsafe {
            std::ptr::copy(start, start.add(1), 39);
            std::ptr::write_bytes(start, steps as u8, 1);
        }
        for at in 0..39 {
            wrong += (bytes[at + 1] != before[at]) as u64;
        }
    }
    let words = words_of(&bytes);
    [wrong, words[0], words[1], words[2], words[3], words[4]]
}

struct Station {
    name: &'static str,
    code: u16,
    next: Option<&'static Station>,
    platforms: &'static [u32],
}

static HARBOUR: Station = Station { name: "Harbour", code: 700, next: None, platforms: &[] };
static MARKET: Station = Station { name: "Market", code: 9, next: Some(&HARBOUR), platforms: &[4, 5, 6] };
static CASTLE: Station = Station { name: "Castle Hill", code: 65535, next: Some(&MARKET), platforms: &[1 << 31, 2] };
static LINES: [&Station; 4] = [&CASTLE, &HARBOUR, &MARKET, &CASTLE];

static GRID: [[u32; 3]; 4] = [[1, 2, 3], [10, 20, 30], [100, 200, 300], [1000, 2000, 3000]];
struct Corner {
    small: u8,
    inside: &'static u32,
    row: &'static [u32; 3],
}
/// Pointers to places in the middle of another static, with other fields and padding beside them.
static CORNERS: [Corner; 3] = [
    Corner { small: 7, inside: &GRID[0][2], row: &GRID[3] },
    Corner { small: 8, inside: &GRID[2][1], row: &GRID[0] },
    Corner { small: 255, inside: &GRID[3][0], row: &GRID[1] },
];

/// Statics that point to statics, through up to three others, and strings and slices in them.
pub fn linked_tables(c: &Pairs, i: u32) -> [u64; 8] {
    let mut at = LINES[i as usize % 4];
    let mut steps = 0;
    while let Some(next) = at.next {
        if steps == i / 4 % 4 {
            break;
        }
        at = next;
        steps += 1;
    }
    let mut letters = 0;
    for byte in at.name.as_bytes() {
        letters = letters * 31 + *byte as u64;
    }
    let mut platforms = 0;
    for platform in at.platforms {
        platforms = platforms * 1000 + *platform as u64;
    }
    let corner = &CORNERS[i as usize % 3];
    [
        letters,
        at.name.len() as u64,
        at.code as u64,
        platforms,
        steps as u64,
        *corner.inside as u64 ^ a_of(c, i),
        corner.row[i as usize / 3 % 3] as u64,
        corner.small as u64,
    ]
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
    // Those for `fused_edges` first.
    let at_edge: [u64; 32] = [
        0x7ff8000000000000, 0xfff4000000000123, 0x7ff0000000000000, 0xfff0000000000000, 0x0000000000000000, 0x8000000000000000,
        0x0000000000000001, 0x800fffffffffffff, 0x0010000000000000, 0x7fefffffffffffff, 0x3ff0000000000000, 0xbff0000000000000,
        0x3ff0000000000001, 0x3fb999999999999a, 0xbca0000000000000, 0x3fefffffffffffff, 0xfff8000000000001, 0x7ff0000000000001,
        0x7fffffffffffffff, 0x8010000000000001, 0xffefffffffffffff, 0x3ca0000000000000, 0x3ca0000000000001, 0x4008000000000000,
        0x3fd5555555555555, 0x4340000000000000, 0xc340000000000001, 0x000012688b70e62b, 0x3fe0000000000000, 0x7fe0000000000000,
        0x5fe6a09e667f3bcd, 0x1ff6a09e667f3bcd,
    ];
    let mut at_edges = Edges { x: [0.0; 32] };
    for i in 0..32 {
        at_edges.x[i] = f64::from_bits(at_edge[i]);
    }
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
    let numbers: [u64; 40] = [
        0x0000000000000000, 0x0000000000000001, 0x0000000000000002, 0x0000000000000003, 0x0000000000000005, 0x000000000000007f,
        0x0000000000000080, 0x0000000000000081, 0x00000000000000ff, 0x0000000000000100, 0x0000000000007fff, 0x0000000000008000,
        0x0000000000008001, 0x000000000000ffff, 0x0000000000010000, 0x000000007fffffff, 0x0000000080000000, 0x0000000080000001,
        0x00000000ffffffff, 0x0000000100000000, 0x7fffffffffffffff, 0x8000000000000000, 0x8000000000000001, 0xffffffffffffffff,
        0xfffffffffffffffe, 0xffffffffffffff80, 0xffffffffffff8000, 0xffffffff80000000, 0xfffffffffffffff9, 0x0123456789abcdef,
        0xfedcba9876543210, 0x00000000fffffff9, 0x0020000000000001, 0x0020000000000003, 0x7ffffffffffffdff, 0x7ffffffffffffe00,
        0xfffffffffffffbff, 0xfffffffffffffc00, 0xffdfffffffffffff, 0x8000000000000400,
    ];
    let ends: [u64; 48] = [
        0x406fe00000000000, 0x406ff00000000000, 0x4070000000000000, 0xbfe0000000000000, 0xbff0000000000000, 0xbfefffffffffffff,
        0x405fc00000000000, 0x405fe00000000000, 0x4060000000000000, 0xc060000000000000, 0xc060100000000000, 0xc060200000000000,
        0x40efffe000000000, 0x40effff000000000, 0x40f0000000000000, 0x40dfffc000000000, 0x40dfffe000000000, 0x40e0000000000000,
        0xc0e0000000000000, 0xc0e0001000000000, 0xc0e0002000000000, 0x41efffffffe00000, 0x41effffffff00000, 0x41f0000000000000,
        0x41dfffffffc00000, 0x41dfffffffe00000, 0x41e0000000000000, 0xc1e0000000000000, 0xc1e0000000100000, 0xc1e0000000200000,
        0x43efffffffffffff, 0x43f0000000000000, 0x43dfffffffffffff, 0x43e0000000000000, 0xc3e0000000000000, 0xc3e0000000000001,
        0x0000000000000000, 0x8000000000000000, 0x0000000000000001, 0x3fefffffffffffff, 0x7fefffffffffffff, 0xffefffffffffffff,
        0x7ff0000000000000, 0xfff0000000000000, 0x7ff8000000000000, 0xfff8000000000000, 0x7ff0000000000001, 0xfff4000000000123,
    ];
    let at_numbers = Numbers { x: numbers };
    let mut at_ends = Ends { x: [0.0; 48] };
    for i in 0..48 {
        at_ends.x[i] = f64::from_bits(ends[i]);
    }
    dump("wrapping_shifts", "u64*24", 64, &pairs, wrapping_shifts);
    dump("small_integers", "s32*14", 64, &pairs, small_integers);
    dump("saturating_casts", "s64*8", 16, &floats, saturating_casts);
    dump("sign_bits", "u64*2", 16, &floats, sign_bits);
    dump("float_arithmetic", "f64*6", 16, &floats, float_arithmetic);
    dump("float_edges", "f64*5", 1024, &at_edges, float_edges);
    dump("fused_edges", "f64", 4096, &at_edges, fused_edges);
    dump("float_bits", "u64*7", 32, &at_edges, float_bits);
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
    dump("small_structs", "u64*14", 64, &pairs, small_structs);
    dump("struct_loops", "u64*6", 64, &pairs, struct_loops);
    dump("struct_bytes", "u64*10", 64, &pairs, struct_bytes);
    dump("unsigned_edges", "u64*36", 1024, &at_numbers, unsigned_edges);
    dump("signed_edges", "u64*36", 1024, &at_numbers, signed_edges);
    dump("wide_edges", "u64*4", 4096, &at_numbers, wide_edges);
    dump("wide_shift_edges", "u64*6", 4096, &at_numbers, wide_shift_edges);
    dump("rounded_edges", "f64*8", 40, &at_numbers, rounded_edges);
    dump("narrow_edges", "s64*9", 40, &at_numbers, narrow_edges);
    dump("clamped_edges", "s64*8", 48, &at_ends, clamped_edges);
    dump("ordered_edges", "u8*7", 1024, &at_edges, ordered_edges);
    dump("table_edges", "u64*16", 40, &pairs, table_edges);
    dump("index_edges", "u64*6", 40, &at_numbers, index_edges);
    dump("frames_apart", "u64*4", 1024, &pairs, frames_apart);
    dump("frames_in_recursion", "u64*3", 1024, &pairs, frames_in_recursion);
    dump("overlapping_copies", "u64*5", 648, &pairs, overlapping_copies);
    dump("copies_and_fills", "u64*10", 648, &pairs, copies_and_fills);
    dump("bulk_comparisons", "s32*5", 2048, &pairs, bulk_comparisons);
    dump("copies_in_a_loop", "u64*6", 256, &pairs, copies_in_a_loop);
    dump("linked_tables", "u64*8", 64, &pairs, linked_tables);
}
