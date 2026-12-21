// Kernels that panic for some indices. A panic compiles to `trap`, which ends the whole launch, so these
// have no dump for a GPU. tests/kernels/run.py checks that the simulated PTX traps for exactly the
// indices at which this program, given a kernel's name and an index, panics on the CPU, and that it
// gives the same result for the others. To add one, write it and name it in `main`.

pub fn overflow_add(c: &u32, i: u32) -> u32 {
    let x: u8 = 250;
    (x + i as u8) as u32 + *c
}

pub fn overflow_sub(c: &u32, i: u32) -> u32 {
    *c - i
}

pub fn overflow_mul(c: &u32, i: u32) -> u32 {
    (*c as i32 * (i as i32 * 200_000_000)) as u32
}

pub fn overflow_neg(c: &u32, i: u32) -> u32 {
    -((*c as i8) - 3 - (i as i8 * 21)) as u32
}

pub fn shift_too_far(c: &u32, i: u32) -> u32 {
    *c << (i * 7)
}

pub fn divide_by_zero(c: &u32, i: u32) -> u32 {
    *c / (i % 3) + *c % (i + 1)
}

pub fn index_out_of_bounds(c: &u32, i: u32) -> u32 {
    let numbers = [*c, 11, 12, 13, 14];
    numbers[i as usize]
}

pub fn slice_out_of_bounds(c: &u32, i: u32) -> u32 {
    let numbers = [*c, 11, 12, 13, 14];
    numbers[2..i as usize].len() as u32
}

pub fn unwrap_none(c: &u32, i: u32) -> u32 {
    c.checked_sub(i).unwrap()
}

pub fn expect_none(c: &u32, i: u32) -> u32 {
    c.checked_mul(i * 300_000_000).expect("it fits")
}

/// The message is formatted, which needs memory and a lock, unless it is left out.
pub fn message(c: &u32, i: u32) -> u32 {
    let mut sum = 0;
    for x in 0..i {
        sum += x * *c;
        if sum > 20 {
            panic!("the sum {} at {} is more than {}", sum, x, 20);
        }
    }
    sum
}

pub fn assertions(c: &u32, i: u32) -> u32 {
    assert!(i < 7, "{} is too many", i);
    assert_ne!(i, *c);
    assert_eq!(i / 8, 0);
    i
}

pub fn unreachable_arm(c: &u32, i: u32) -> u32 {
    match i {
        0 | 1 => *c,
        2..=5 => i,
        _ => unreachable!(),
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let i: u32 = args[2].parse().unwrap();
    let kernel: fn(&u32, u32) -> u32 = match args[1].as_str() {
        "overflow_add" => overflow_add,
        "overflow_sub" => overflow_sub,
        "overflow_mul" => overflow_mul,
        "overflow_neg" => overflow_neg,
        "shift_too_far" => shift_too_far,
        "divide_by_zero" => divide_by_zero,
        "index_out_of_bounds" => index_out_of_bounds,
        "slice_out_of_bounds" => slice_out_of_bounds,
        "unwrap_none" => unwrap_none,
        "expect_none" => expect_none,
        "message" => message,
        "assertions" => assertions,
        "unreachable_arm" => unreachable_arm,
        _ => std::process::exit(9),
    };
    println!("{}", kernel(&5, i));
}
