// Kernels that write memory that every thread shares. rattle-ptx compiles them, since MIR doesn't say which
// pointers may be written, and the write has to trap. tests/kernels/run.py checks that each one traps for
// exactly the indices in the comment above it, of 8, and leaves its context as it was.

use std::cell::Cell;

// traps: 0 1 2 3 4 5 6 7
pub fn write_cell(c: &Cell<u32>, i: u32) -> u32 {
    c.set(c.get().wrapping_add(i));
    c.get()
}

#[inline(never)]
fn count(cells: &[Cell<u32>; 2], at: u32) {
    let cell = &cells[at as usize % 2];
    cell.set(cell.get() + 1);
}

// traps: 4 5 6 7
pub fn write_in_a_call(c: &[Cell<u32>; 2], i: u32) -> u32 {
    if i >= 4 {
        count(c, i);
    }
    let own = [Cell::new(i), Cell::new(7)];
    count(&own, i);
    own[0].get() + own[1].get()
}

// traps: 0 1 2 3 4 5 6 7
pub fn write_by_cast(c: &u32, i: u32) -> u32 {
    unsafe { *(c as *const u32 as *mut u32) = i };
    *c
}

// traps: 0 1 2 3 4 5 6 7
pub fn write_mut(c: &mut u32, i: u32) -> u32 {
    *c = c.wrapping_mul(i);
    *c
}

// traps: 0 1 2 3 4 5 6 7
pub fn write_unaligned(c: &[u8; 8], i: u32) -> u32 {
    unsafe { ((c as *const [u8; 8] as *mut u8).add(1) as *mut u32).write_unaligned(i) };
    c[1] as u32
}

struct Holder<'a> {
    mine: &'a mut u32,
    shared: &'a Cell<u32>,
}

// traps: 1 3 5 7
pub fn write_through_a_struct(c: &Cell<u32>, i: u32) -> u32 {
    let mut own = i;
    let holder = Holder { mine: &mut own, shared: c };
    if i % 2 == 0 {
        *holder.mine += 5;
    } else {
        holder.shared.set(i);
    }
    own
}

// traps: 0 1 2 3 4 5 6 7
pub fn write_copied(c: &[u8; 8], i: u32) -> u32 {
    let own = [i as u8; 8];
    unsafe { std::ptr::copy_nonoverlapping(&own as *const [u8; 8] as *const u8, c as *const [u8; 8] as *mut u8, 1 + i as usize) };
    c[0] as u32
}

// traps: 1 2 4 5 7
pub fn write_moved(c: &[u8; 8], i: u32) -> u32 {
    let start = c as *const [u8; 8] as *mut u8;
    unsafe { std::ptr::copy(start as *const u8, start.add(1), i as usize % 3) };
    c[1] as u32
}

// traps: 4 5 6 7
pub fn write_filled(c: &[u8; 8], i: u32) -> u32 {
    let mut own = [1u8; 8];
    let shared = c as *const [u8; 8] as *mut u8;
    // A fill of no bytes writes nothing, wherever it is.
    unsafe {
        std::ptr::write_bytes(shared, 7, 0);
        std::ptr::write_bytes(if i < 4 { &mut own as *mut [u8; 8] as *mut u8 } else { shared }, 3, 1 + i as usize % 4);
    }
    own[0] as u32 + own[7] as u32
}

fn main() {}
