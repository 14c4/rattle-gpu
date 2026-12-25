// Kernels that rattle-ptx has to refuse, since it can't yet compile them correctly. tests/kernels/run.py
// checks that each one is refused, for the reason in the comment above it.

use std::cell::UnsafeCell;
use std::sync::atomic::{AtomicU32, Ordering};

// refused: this 128-bit operation is outside v0
pub fn wide_division(c: &u128, i: u32) -> u64 {
    (*c / (i as u128 + 1)) as u64
}

// refused: method calls through a table are outside v0
pub fn dynamic_call(c: &u32, i: u32) -> u32 {
    let f: &dyn Fn(u32) -> u32 = &|x| x ^ 7;
    f(c.wrapping_add(i))
}

// refused: this intrinsic is outside v0
pub fn atomic_store(c: &u32, i: u32) -> u32 {
    let x = AtomicU32::new(1);
    x.store(c.wrapping_add(i), Ordering::Relaxed);
    x.into_inner()
}

// refused: this intrinsic is outside v0
pub fn atomic_load(c: &u32, i: u32) -> u32 {
    AtomicU32::new(c.wrapping_add(i)).load(Ordering::Relaxed)
}

pub struct Shared(UnsafeCell<u32>);
unsafe impl Sync for Shared {}
static COUNTER: Shared = Shared(UnsafeCell::new(7));

// refused: a static that a thread can write is outside v0
pub fn shared_counter(_: &u32, _: u32) -> u32 {
    unsafe {
        let p = COUNTER.0.get();
        *p = *p + 1;
        *p
    }
}

static LENT: &Shared = &COUNTER;

// refused: a static that a thread can write is outside v0
pub fn lent_counter(_: &u32, _: u32) -> u32 {
    unsafe { *LENT.0.get() }
}

struct Ring {
    number: u32,
    next: &'static Ring,
}
static FIRST: Ring = Ring { number: 1, next: &SECOND };
static SECOND: Ring = Ring { number: 2, next: &FIRST };

// refused: a static that leads back to itself is outside v0
pub fn ring(_: &u32, i: u32) -> u32 {
    let mut at = &FIRST;
    for _ in 0..i {
        at = at.next;
    }
    at.number
}

// refused: the kernel isn't fn(&Context, u32) -> T
pub fn small_index(c: &u32, i: u8) -> u32 {
    c.wrapping_add(i as u32)
}

// refused: the kernel isn't fn(&Context, u32) -> T
pub fn signed_index(c: &u32, i: i32) -> u32 {
    c.wrapping_add(i as u32)
}

// refused: the kernel isn't fn(&Context, u32) -> T
pub fn context_by_value(c: u64, i: u32) -> u64 {
    c.wrapping_add(i as u64)
}

fn main() {}
