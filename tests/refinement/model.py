#!/usr/bin/env python3
"""Runs refinement/src/Machine.antt, the proof's model of PTX, and tools/ptxsim.py on the same random PTX.

The proofs assume that a PTX instruction does what Machine.antt says. This makes random functions out of all the
instructions that Syntax.antt has, on random arguments and memory, runs each in the simulator, and writes down every
register and the memory touched after each instruction, and the result. Up to three functions call each other, with numbers and
structs as arguments and results. Some have a frame, and store numbers there and in other memory. The simulator puts each call's frame at random below its
caller's, above it, or further away, and now and then where the model has no room for it. Many operations get operands at an edge: the least and greatest of each integer type, NaNs, infinities, and floats just
inside and outside of a type's range. A function may branch, and jump forward and back. Where an operation of floats gives a NaN, a random one takes its place, and where a NaN is converted to an integer, a random number. AnTT then has to get the same by the rules of
Machine.antt, for the function whose text (Text.antt) is what the simulator read. Both have to stop at the same
place too: at a `trap`, a misaligned load or store, a call without room, or a check for an address that isn't on the stack.

A test with the model broken in one way at a time shows that a difference is found.

usage: model.py OUT_DIR [--seed N] [--count N] [--no-mutants] [--gpu DIR]        (three minutes on four cores)

With --gpu, it also writes the programs to DIR in a form that tests/gpu_model/run.sh runs on a GPU (see on_gpu.py). Each then runs as a thread that a
launch can have. AnTT checks these same runs.

It is agreement between two models that one project wrote. tests/gpu_model/run.sh compares a GPU with them.
Needs scripts/setup.sh's environment.
"""
import argparse
import concurrent.futures
import math
import os
import random
import re
import shutil
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [here, os.path.join(os.path.dirname(os.path.dirname(here)), "tools")]
import on_gpu
import ptxsim
from run import antt, edited, libraries, literal, project, root
from terms import INSTRUCTIONS, ITEMS, TYPES, Name, WHOLE, bits_of, function_text, joined, register, split, term_of

# Ways to be wrong, each of which has to be found.
MUTANTS = [
    ("a 32-bit register keeps fewer bits", "set window.r to (value % 2 ^ 32)", "set window.r to (value % 2 ^ 31)"),
    ("a 64-bit register keeps more bits", "set window.rd to (value % 2 ^ 64)", "set window.rd to (value % 2 ^ 65)"),
    ("a load takes the wrong end first", "bytes address + 256 * number_at size bytes (address + 1)", "bytes (address + 1) + 256 * number_at size bytes address"),
    ("a load skips its offset", "(get b64 from window + offset) % 2 ^ 64", "(get b64 from window + 0 * offset) % 2 ^ 64"),
    ("a load takes half of the bytes", "bytes_in item = bits_in item / 8", "bytes_in item = bits_in item / 16"),
    ("a load may be misaligned", "IsSafe _ _ (ld item _ address offset) cpu =\n    address_in address offset cpu.registers.now % bytes_in item ≡ 0",
     "IsSafe _ _ (ld item _ address offset) cpu =\n    address_in address offset cpu.registers.now % 1 ≡ 0"),
    ("a signed load has zeros above", "extended (integer type) n = modulo (from_bits type n) (2 ^ bits (register_for (integer type)))", "extended (integer type) n = n"),
    ("a store in a struct keeps all of the register", "% 2 ^ bits_in item) to", "% 2 ^ 64) to"),
    ("a sum is off by one", "calculate_integer add a b = a +ℤ b", "calculate_integer add a b = a +ℤ b +ℤ RattleIntegers.Integer.pos 1"),
    ("a difference is turned around", "calculate_integer sub a b = a -ℤ b", "calculate_integer sub a b = b -ℤ a"),
    ("a product takes one factor twice", "calculate_integer mul_lo a b = a *ℤ b", "calculate_integer mul_lo a b = a *ℤ a"),
    ("a quotient rounds down", "calculate_integer div a b = a /ℤ b", "calculate_integer div a b = floor_div a (RattleIntegers.Integer.magnitude b)"),
    ("a remainder is the other way round", "calculate_integer rem a b = a %ℤ b", "calculate_integer rem a b = b %ℤ a"),
    ("a shift takes its amount modulo the width", "apply (shl w) a b = a * 2 ^ min b (bits w)", "apply (shl w) a b = a * 2 ^ (b % bits w)"),
    ("a signed shift fills with zeros", "Value.to_bits type (floor_div (from_bits type a) (2 ^ min b (Value.width type)))", "Value.to_bits type (floor_div (RattleIntegers.Integer.pos a) (2 ^ min b (Value.width type)))"),
    ("`and` is `or`", "combine bits_and = bit_and", "combine bits_and = bit_or"),
    ("`or` is `xor`", "combine bits_or = bit_or", "combine bits_or = bit_xor"),
    ("`xor` is `or`", "combine bits_xor = bit_xor", "combine bits_xor = bit_or"),
    ("a comparison takes no signs", "cond (holds_for o (from_bits type a) (from_bits type b)) 1 0", "cond (holds_for o (RattleIntegers.Integer.pos a) (RattleIntegers.Integer.pos b)) 1 0"),
    ("less is also equal", "holds_for is_lt a b = ltb_ℤ a b", "holds_for is_lt a b = leb_ℤ a b"),
    ("greater or equal is only greater", "holds_for is_ge a b = leb_ℤ b a", "holds_for is_ge a b = ltb_ℤ b a"),
    ("a NaN equals itself", "holds_for_floats neu_f64 a b = Compare.ne a b", "holds_for_floats neu_f64 a b = Compare.ne a b && not (is_nan a)"),
    ("a NaN is seen only on the left", "holds_for_floats nan_f64 a b = is_nan a || is_nan b", "holds_for_floats nan_f64 a b = is_nan a"),
    ("a float comparison is turned around", "holds_for_floats le_f64 a b = Compare.le a b", "holds_for_floats le_f64 a b = Compare.le b a"),
    ("a conversion takes no sign", "converted to from n = Value.to_bits to (from_bits from n)", "converted to from n = n"),
    ("an integer becomes a float without its sign", "to_bits binary64 (of_int binary64 (from_bits type n))", "to_bits binary64 (of_int binary64 (RattleIntegers.Integer.pos n))"),
    ("a float wraps and isn't clamped", "(modulo (clamp type (to_signed (Value.width type) x)) (2 ^ bits (saturated_to type)))", "(modulo (from_bits type (Value.to_bits type (to_signed 64 x))) (2 ^ bits (saturated_to type)))"),
    ("a NaN becomes 0", "cond (is_nan x) any\n", "cond (is_nan x) (0 * any)\n"),
    ("a comparison is upside down", "holds_for is_eq a b = eqb_ℤ a b", "holds_for is_eq a b = not (eqb_ℤ a b)"),
    ("a choice reads another predicate", "into b32 to (get pred test cpu.registers.now) cpu", "into b32 to (get pred (suc test) cpu.registers.now) cpu"),
    ("a choice of 0 is upside down", "cond (eqb (get pred test cpu.registers.now) 1) 0", "cond (eqb (get pred test cpu.registers.now) 0) 0"),
    ("a division by zero is defined", "IsDefined (arithmetic div type) a b =\n    (0 < b) ×", "IsDefined (arithmetic div type) a b =\n    (b ≡ b) ×"),
    ("a quotient may be too large", "IsDefined (arithmetic div type) a b =\n    (0 < b) × (fits type (from_bits type a /ℤ from_bits type b) ≡ true)", "IsDefined (arithmetic div type) a b = 0 < b"),
    ("a remainder by zero is defined", "(is_signed type ≡ false) × (0 < b)", "(is_signed type ≡ false) × (b ≡ b)"),
    ("a move adds one", "into w to (get w from cpu.registers.now) cpu", "into w to (get w from cpu.registers.now + 1) cpu"),
    ("a constant is off by one", "effect (mov_constant w to n) cpu = into w to (number_of n) cpu", "effect (mov_constant w to n) cpu = into w to (number_of n + 1) cpu"),
    ("a constant in decimal keeps 32 bits", "  effect (mov_constant w to n) cpu = into w to (number_of n) cpu",
     "  effect (mov_constant w to (RattlePtx.Syntax.decimal n)) cpu = into w to (n % 2 ^ 32) cpu\n  effect (mov_constant w to n) cpu = into w to (number_of n) cpu"),
    ("a struct aligned to 16 bytes has no numbers", "eqb (align % bytes_in item) 0\n", "eqb (align % bytes_in item) 0 && not (eqb align 16)\n"),
    ("a callee starts late", "  own = own;\n  pc = 0;", "  own = own;\n  pc = 1;"),
    ("a callee gets the next argument", "parameters = λ n. (caller.passing.arguments n).cells", "parameters = λ n. (caller.passing.arguments (suc n)).cells"),
    ("a callee has its caller's registers", "entered own unknown caller = record unknown {", "entered own unknown caller = record caller {"),
    ("a call goes to the function before", "λ n. some (suc n))", "λ n. some n)"),
    ("a caller goes on in its callee's registers", "returned_to (caller ∷ rest) result _ = record { now = given_back caller result; callers = rest }",
     "returned_to (caller ∷ rest) result it =\n    record { now = record (given_back caller result) { rd = it.now.rd }; callers = rest }"),
    ("a call may take an answer that there isn't", "× (answers ≡ is_some callee.result)", "× (answers ≡ answers)"),
    ("a call may have another kind of answer", "Takes (some kind) declared_as = declared_as ≡ some kind", "Takes (some kind) declared_as = Unit"),
    ("an answer is lost", "record caller { passing.answered.cells = result }", "record caller { passing.answered.cells = nothing }"),
    ("a float register keeps fewer bits", "set window.fd to (value % 2 ^ 64)", "set window.fd to (value % 2 ^ 63)"),
    ("a float sum is a difference", "calculate add_f64 = Ieee.add binary64", "calculate add_f64 = Ieee.sub binary64"),
    ("a float difference is a sum", "calculate sub_f64 = Ieee.sub binary64", "calculate sub_f64 = Ieee.add binary64"),
    ("a float product has a single's digits", "calculate mul_f64 = Ieee.mul binary64", "calculate mul_f64 = Ieee.mul RattleIeee.Float.binary32"),
    ("a float quotient is upside down", "calculate div_f64 = Ieee.div binary64", "calculate div_f64 = λ x y. Ieee.div binary64 y x"),
    ("a root has a single's digits", "Ieee.sqrt binary64 (of_bits", "Ieee.sqrt RattleIeee.Float.binary32 (of_bits"),
    ("a fused product is rounded before its sum", "(Ieee.mul_add binary64 (of_bits binary64 a) (of_bits binary64 b) (of_bits binary64 c))",
     "(Ieee.add binary64 (Ieee.mul binary64 (of_bits binary64 a) (of_bits binary64 b)) (of_bits binary64 c))"),
    ("a constant operand is off by one", "(get (width_of o) left cpu.registers.now) (number_of n)) cpu", "(get (width_of o) left cpu.registers.now) (number_of n + 1)) cpu"),
    ("a float's bits lose the sign", "effect (mov_b64_f64 to from) cpu = into b64 to (get f64 from cpu.registers.now) cpu",
     "effect (mov_b64_f64 to from) cpu = into b64 to (get f64 from cpu.registers.now % 2 ^ 63) cpu"),
    ("bits become another float", "effect (mov_f64_b64 to from) cpu = into f64 to (get b64 from cpu.registers.now) cpu",
     "effect (mov_f64_b64 to from) cpu = into f64 to (get b64 from cpu.registers.now + 1) cpu"),
    ("a NaN is always the same", "cond (is_nan x) (some_nan binary64 nan)", "cond (is_nan x) (some_nan binary64 (0 * nan))"),
    ("a result that is a number may be a NaN", "(some_nan binary64 nan) (to_bits binary64 x)", "(some_nan binary64 nan) (some_nan binary64 nan)"),
    ("a store drops what is beside it", "leb (offset + bytes_in item) at || leb (at + bytes_in other) offset", "leb (offset + bytes_in item) at"),
    ("a stored number is off by one", "cond (eqb at offset) (some (unsigned item, number))", "cond (eqb at offset) (some (unsigned item, number + 1))"),
    ("a call takes any number of arguments", "count ≡ length callee.parameters", "count ≡ count"),
    ("a table's name gives its generic address", "into b64 to (globals.address name) cpu", "into b64 to (globals.generic (globals.address name)) cpu"),
    ("an address isn't converted", "into b64 to (globals.generic (get b64 from cpu.registers.now)) cpu", "into b64 to (get b64 from cpu.registers.now) cpu"),
    ("`mad.lo` keeps half of the product", "(get b64 left cpu.registers.now * factor + get", "(get b64 left cpu.registers.now * factor % 2 ^ 32 + get"),
    ("`mad.lo` adds first", "(get b64 left cpu.registers.now * factor + get b64 addend cpu.registers.now)",
     "(get b64 left cpu.registers.now * (factor + get b64 addend cpu.registers.now))"),
    ("a carry is lost", "get b64 d after + sum / 2 ^ 64) after", "get b64 d after) after"),
    ("a carry is always there", "get b64 d after + sum / 2 ^ 64) after", "get b64 d after + 1) after"),
    ("a carry comes one too early", "get b64 d after + sum / 2 ^ 64) after", "get b64 d after + (sum + 1) / 2 ^ 64) after"),
    ("`addc` reads its first source too early", "(get b64 c after + get b64 d after", "(get b64 c cpu.registers.now + get b64 d after"),
    ("`addc` reads its second source too early", "(get b64 c after + get b64 d after", "(get b64 c after + get b64 d cpu.registers.now"),
    ("the low half of a sum goes to the high one's register", "put b64 low sum cpu.registers.now", "put b64 high sum cpu.registers.now"),
    ("`mul.hi` gives the low half", "apply mul_hi_u64 a b = a * b / 2 ^ 64", "apply mul_hi_u64 a b = a * b"),
    ("`mul.hi` takes its operands as signed", "apply mul_hi_u64 a b = a * b / 2 ^ 64",
     "apply mul_hi_u64 a b = modulo (floor_div (from_bits RattleLanguage.Syntax.i64 a *ℤ from_bits RattleLanguage.Syntax.i64 b) (2 ^ 64)) (2 ^ 64)"),
    ("`mad.lo` of registers takes one factor twice", "(get b64 left cpu.registers.now * get b64 right cpu.registers.now", "(get b64 left cpu.registers.now * get b64 left cpu.registers.now"),
    ("`mad.lo` of registers forgets its addend", "          + get b64 addend cpu.registers.now)\n        cpu", "          + 0 * get b64 addend cpu.registers.now)\n        cpu"),
    ("`mad.lo.u32` takes one factor twice", "(get b32 left cpu.registers.now * get b32 right cpu.registers.now", "(get b32 left cpu.registers.now * get b32 left cpu.registers.now"),
    ("`mad.lo.u32` forgets its addend", "+ get b32 addend cpu.registers.now)", "+ 0 * get b32 addend cpu.registers.now)"),
    ("`mad.lo.u32` gives the high half", "(get b32 left cpu.registers.now * get b32 right cpu.registers.now\n          + get b32 addend cpu.registers.now)",
     "((get b32 left cpu.registers.now * get b32 right cpu.registers.now\n          + get b32 addend cpu.registers.now) / 2 ^ 32)"),
    ("every thread has the number 0", "into b32 to globals.thread cpu", "into b32 to (0 * globals.thread) cpu"),
    ("a thread's block has the thread's number", "into b32 to globals.block cpu", "into b32 to globals.thread cpu"),
    ("a block has as many threads as there are before it", "into b32 to globals.block_size cpu", "into b32 to globals.block cpu"),
    ("a thread's number goes to the register before", "effect (read_thread to) cpu = into b32 to", "effect (read_thread to) cpu = into b32 (to - 1)"),
    ("a constant less a register is turned around", "(apply (arithmetic sub u32) n (get b32 right cpu.registers.now))", "(apply (arithmetic sub u32) (get b32 right cpu.registers.now) n)"),
    ("a choice of two registers is upside down", "(cond (eqb (get pred test cpu.registers.now) 1) (get b64 one cpu.registers.now)", "(cond (eqb (get pred test cpu.registers.now) 0) (get b64 one cpu.registers.now)"),
    ("a jump goes one too far", "jumped (some at) cpu = record cpu { registers.now.pc = at }", "jumped (some at) cpu = record cpu { registers.now.pc = suc at }"),
    ("a jump stays where it is", "effect (bra n) cpu = jumped (target_in file cpu.registers.now.own n) cpu", "effect (bra n) cpu = cpu"),
    ("a guard is upside down", "cond (eqb (get pred test cpu.registers.now) 1) cpu\n", "cond (eqb (get pred test cpu.registers.now) 0) cpu\n"),
    ("a jump goes to the first label of any number", "    cond (eqb m n) (some 0) (bind (find_label n rest)", "    cond (eqb m m) (some 0) (bind (find_label n rest)"),
    ("a jump may have two labels to go to", "IsSafe _ f (bra n) _ = times_label n f.body ≡ 1", "IsSafe _ f (bra n) _ = 0 < times_label n f.body"),
    ("a store to memory has its bytes reversed", "(number / 256 ^ (at - address) % 256) (bytes at)", "(number / 256 ^ (size - 1 - (at - address)) % 256) (bytes at)"),
    ("a store to memory has twice its size", "with_number (bytes_in item) (address_in", "with_number (2 * bytes_in item) (address_in"),
    ("a store to memory has half of its size", "with_number (bytes_in item) (address_in", "with_number (bytes_in item / 2) (address_in"),
    ("a store to memory skips its offset", "with_number (bytes_in item) (address_in address offset", "with_number (bytes_in item) (address_in address 0"),
    ("a store to memory takes the next register", "(get (register_for item) from cpu.registers.now) cpu.bytes;", "(get (register_for item) (suc from) cpu.registers.now) cpu.bytes;"),
    ("a store to memory may be misaligned", "IsSafe _ _ (st item _ address offset) cpu =\n    address_in address offset cpu.registers.now % bytes_in item ≡ 0",
     "IsSafe _ _ (st item _ address offset) cpu =\n    address_in address offset cpu.registers.now % 1 ≡ 0"),
    ("a store to memory counts as a load", "some (writes (range (address_in", "some (reads (range (address_in"),
    ("a frame's address is generic at once", "into b64 to cpu.registers.now.frame.start cpu", "into b64 to (globals.generic_local cpu.registers.now.frame.start) cpu"),
    ("a frame's address stays in its space", "into b64 to (globals.generic_local (get b64 from cpu.registers.now)) cpu", "into b64 to (get b64 from cpu.registers.now) cpu"),
    ("a callee's frame may overlap its caller's", "× HasRoom globals f after.now after.callers", "× HasRoom globals f after.now (native.List.drop 1 after.callers)"),
    ("a callee's frame may overlap an outer caller's", "in_range (frame_in globals caller) address || in_frames globals rest address", "in_range (frame_in globals caller) address"),
    ("a frame may end outside of the stack", "bottom globals now + f.frame ≤ end_of globals.stack", "bottom globals now ≤ end_of globals.stack"),
    ("a frame may start before the stack", "globals.stack.start ≤ bottom globals now", "0 ≤ bottom globals now"),
    ("a frame may be at any multiple of 8", "bottom globals now % 16 ≡ 0", "bottom globals now % 8 ≡ 0"),
    ("a frame may be smaller than the function says", "now.frame.size ≡ f.frame", "now.frame.size ≤ f.frame"),
    # The next call then finds its place taken by one that has returned.
    ("a frame isn't given back", "returned_to (caller ∷ rest) result _ = record { now = given_back caller result; callers = rest }",
     "returned_to (caller ∷ rest) result it =\n    record { now = given_back caller result; callers = cond (eqb (length rest) 0) rest (it.now ∷ rest) }"),
    ("a caller goes on with its callee's frame", "returned_to (caller ∷ rest) result _ = record { now = given_back caller result; callers = rest }",
     "returned_to (caller ∷ rest) result it =\n    record { now = record (given_back caller result) { frame = it.now.frame }; callers = rest }"),
    ("a choice of 1 is upside down", "cond (eqb (get pred test cpu.registers.now) 1) 1 (get b32", "cond (eqb (get pred test cpu.registers.now) 0) 1 (get b32"),
    ("a choice of 1 gives 2", "cond (eqb (get pred test cpu.registers.now) 1) 1 (get b32", "cond (eqb (get pred test cpu.registers.now) 1) 2 (get b32"),
    ("`setp.eq.b32` is upside down", "cond (eqb (get b32 left cpu.registers.now) (number_of n)) 1 0", "cond (eqb (get b32 left cpu.registers.now) (number_of n)) 0 1"),
    ("`setp.eq.b32` compares half of the bits", "cond (eqb (get b32 left cpu.registers.now) (number_of n)) 1 0", "cond (eqb (get b32 left cpu.registers.now % 2 ^ 16) (number_of n % 2 ^ 16)) 1 0"),
    ("`setp.eq.b32` is any number that isn't less", "cond (eqb (get b32 left cpu.registers.now) (number_of n)) 1 0", "cond (leb (number_of n) (get b32 left cpu.registers.now)) 1 0"),
    ("a guard that has to hold is upside down", "effect (bra_if test n) cpu =\n      cond (eqb (get pred test cpu.registers.now) 1)", "effect (bra_if test n) cpu =\n      cond (eqb (get pred test cpu.registers.now) 0)"),
    ("a guard that has to hold reads another predicate", "effect (bra_if test n) cpu =\n      cond (eqb (get pred test cpu.registers.now) 1)", "effect (bra_if test n) cpu =\n      cond (eqb (get pred (suc test) cpu.registers.now) 1)"),
    ("a jump with such a guard may have two labels to go to", "IsSafe _ f (bra_if _ n) _ = times_label n f.body ≡ 1", "IsSafe _ f (bra_if _ n) _ = 0 < times_label n f.body"),
    ("a check for the stack goes on where it fails", "globals.is_local (get b64 address after.now) ≡ true", "globals.is_local (get b64 address after.now) ≡ globals.is_local (get b64 address after.now)"),
    ("a check for the stack looks at the next register", "globals.is_local (get b64 address after.now) ≡ true", "globals.is_local (get b64 (suc address) after.now) ≡ true"),
    ("a check for the stack leaves 0 in its predicate", "effect (check_local test _) cpu = into pred test 1 cpu", "effect (check_local test _) cpu = into pred test 0 cpu"),
    ("a trap goes on", "IsSafe _ _ trap _ = ⊥", "IsSafe _ _ trap _ = Unit"),
]

SUMS = [0]  # how many of `add_u128` have operands at an edge
USED = {}  # how often the random files have each instruction
# The lemmas about the test for whether there is a next step: a call's room, and an address on the stack.
ROOM = {"room_if", "only_if_room", "has_room_if", "only_if_has_room", "all_apart_if", "only_if_all_apart", "local_if", "only_if_local"}
FRAMES = [0, 0, 8, 16, 24, 40, 64]  # bytes
PLACES = {}  # how often a call's frame was put where
STACK_SIZE = ptxsim.STACK - ptxsim.LOCAL
UNWRITTEN = 1000  # what register 0 holds before it is written; register 1 holds one more
MEMORY = 256  # bytes
TABLES = ["s_first_0", "s_second_1", "s_third_2"]  # each has 24 zeros, since what is in a table isn't the model's


def number(rng, bits):
    """A number at an edge, near one, or anywhere."""
    top = 1 << bits
    near = rng.choice([0, 1 << 16, 1 << 31, 1 << 32, 1 << 63, top])
    return rng.choice([rng.randrange(top), rng.getrandbits(rng.randrange(1, bits + 1)), (near + rng.randrange(-3, 4)) % top])


FLOATS = [0, 1, 0xFFFFFFFFFFFFF, 0x10000000000000, 0x3CA0000000000000, 0x3FE0000000000000, 0x3FF0000000000000, 0x3FF0000000000001,
          0x4340000000000000, 0x7FEFFFFFFFFFFFFF, 0x7FF0000000000000, 0x7FF0000000000001, 0x7FF8000000000000, 0x7FFFFFFFFFFFFFFF]


def a_float(rng):
    """A float's bits: at an edge (zero, the subnormals' ends, half a unit in 1's last place, 1 and the next, the largest, infinity and
    NaNs), of either sign, an everyday number, or any."""
    return rng.choice([rng.choice(FLOATS), ptxsim.bits64(rng.uniform(0, 4)), ptxsim.bits64(float(rng.randrange(1, 100))), rng.getrandbits(63)]) | rng.getrandbits(1) << 63


def telling(rng, key):
    """Operands for an operation that random ones seldom hit: an infinity, a result among the subnormals, or a product that is lost if
    it is rounded before the sum."""
    if rng.random() < 0.2:
        others = [ptxsim.bits64(rng.uniform(1, 4)) for _ in range(INSTRUCTIONS[key][1].count("w") - 1)]
        return [0x7FF << 52, *others]
    x, y = rng.uniform(1, 4), rng.uniform(1, 4)
    small = [rng.randrange(1 << 51, 1 << 53) for _ in range(2)]  # just above and below the least normal number
    if key.startswith("fma_f64"):
        return rng.choice([[ptxsim.bits64(x), ptxsim.bits64(y), ptxsim.bits64(-(x * y))], [small[0], ptxsim.bits64(1 / x), 0],
                           [ptxsim.bits64(2.0), ptxsim.bits64(x), ptxsim.bits64(-2.0 * x)]])
    if "add_f64" in key:
        return [small[0], rng.choice([small[1], small[0]]) | 1 << 63]
    if key.startswith("sqrt_f64"):
        return [ptxsim.bits64(x)]
    if "div_f64" in key:
        return [small[0], ptxsim.bits64(x)]
    if "mul_f64" in key:
        return [small[0], ptxsim.bits64(1 / x)]
    return small


def value_of(bits):
    return ptxsim.f64(bits)


def ends(name):
    """The least and the greatest integer of a type."""
    bits = bits_of(name)
    return (-(1 << bits - 1), (1 << bits - 1) - 1) if name[0] == "i" else (0, (1 << bits) - 1)


def an_integer(rng, name):
    """An integer of this type, as its bits: an end of the range or beside one, near zero, or any."""
    low, high = ends(name)
    middle = (low + high + 1) // 2
    pick = rng.choice([low, high, low + 1, high - 1, 0, 1, 2, -1, middle, middle - 1, rng.randint(low, high), rng.randint(0, 100)])
    return pick & (1 << bits_of(name)) - 1


def near_range(rng, name, turn):
    """A float for a conversion to this type, by turns: a NaN, below the range, above it, at an end of it, or inside. Those outside are just past the
    end or far away."""
    low, high = ends(name)
    if turn % 5 == 0:
        return a_nan(rng)
    if turn % 5 < 3:
        end, away = [(low, -1), (high, 1)][turn % 5 - 1]
        past = float(end) if away * (float(end) - end) > 0 else math.nextafter(float(end), away * math.inf)
        return rng.choice([away_from_zero(math.inf, away), away_from_zero(1e300, away), ptxsim.bits64(past), ptxsim.bits64(end + away * 0.5),
                           ptxsim.bits64(float(end + away))])
    if turn % 5 == 3:
        end, inward = rng.choice([(low, 1), (high, -1)])
        return ptxsim.bits64(rng.choice([float(end), math.nextafter(float(end), 0.0), end + inward * 0.5]))
    return rng.choice([0, 1 << 63, 1, ptxsim.bits64(rng.choice([0.5, -0.5, 0.999, -0.999])), ptxsim.bits64(rng.uniform(low, high)),
                       ptxsim.bits64(rng.uniform(0, 100))])


def away_from_zero(size, sign):
    return ptxsim.bits64(math.copysign(size, sign))


def edges(rng, key):
    """Operands at an edge for this instruction, in the order of its term, or None for one that is a predicate."""
    name = key.split(" #")[0]
    found = re.findall(r"\b[ui](?:8|16|32|64)\b", name)
    if name.startswith("saturate_f64"):
        return [near_range(rng, found[0], USED.get(key, 0))]
    if name.startswith("integer_to_f64"):
        near = (1 << rng.choice([24, 31, 32, 53, 54, 62, 63])) + rng.randrange(-2, 3)
        return [rng.choice([an_integer(rng, found[0]), near & (1 << bits_of(found[0])) - 1])]
    if name.startswith("convert"):
        return [an_integer(rng, rng.choice(found)) & (1 << bits_of(found[1])) - 1]
    if "compare_f64" in name:
        # By turns a NaN on one side only, and then any two. The broken models run on the first 100 functions, and chance may leave those without one.
        turn = USED.get(key, 0) % 4
        if turn < 2:
            sides = [a_nan(rng), ptxsim.bits64(rng.uniform(-2, 2))]
            return sides if turn == 0 else sides[::-1]
        x = rng.choice([rng.choice(FLOATS), a_nan(rng), ptxsim.bits64(rng.uniform(0, 2))]) | rng.getrandbits(1) << 63
        return [x, rng.choice([x, x, x ^ 1 << 63, x ^ 1, a_float(rng), a_nan(rng)])]
    if "(sh" in name:
        width = int(re.search(r"\d+", name)[0])
        amount = rng.choice([0, 1, width // 2, width - 1, width, width + 1, 31, 32, 33, (1 << 32) - 1, rng.randrange(width)])
        return [an_integer(rng, f"{rng.choice('ui')}{width}"), amount]
    if name == "add_u128":
        # By turns: the low halves add up to one less than 2^64, to 2^64, and to anything. The high halves add up to 2^64 - 1 half of the time, so that
        # only the carry makes them wrap. These turns count only the sums made here, or others would take some of them.
        SUMS[0] += 1
        turn, top = SUMS[0], 1 << 64
        a, c = an_integer(rng, "u64"), an_integer(rng, "u64")
        b = [an_integer(rng, "u64"), top - 1 - a, (top - a) % top][turn % 3]
        return [a, b, c, top - 1 - c if turn % 2 == 0 else an_integer(rng, "u64")]
    if name == "mad_lo_u32":
        return [an_integer(rng, rng.choice(["u32", "i32"])) for _ in range(3)]
    if name == "selp_1":
        return [an_integer(rng, rng.choice(["u32", "i32"])), None]
    if name in ("binary mul_hi_u64", "mad_lo_u64_of", "selp_b64"):
        values = [an_integer(rng, rng.choice(["u64", "i64"])) for _ in range(3)]
        return values[:2] if "mul_hi" in name else [*values[:2], None] if name == "selp_b64" else values
    if "logical" in name or "selp" in name:
        own = f"{rng.choice('ui')}{int(re.search(r'b(32|64)', name)[1])}"
        return [an_integer(rng, own), None if "selp" in name else an_integer(rng, own)]
    if found:
        left, right = an_integer(rng, found[0]), an_integer(rng, found[0])
        if "compare" in name:
            right = rng.choice([left, right, right])
        elif " div " in name.replace("(arithmetic", " ") or " rem " in name.replace("(arithmetic", " "):
            # Each of these stops the function, so they are rare.
            bad = right == 0 or (found[0][0] == "i" and right == (1 << bits_of(found[0])) - 1 and left == 1 << bits_of(found[0]) - 1)
            if bad and rng.random() < 0.8:
                right = 3
        return [left, right]
    return telling(rng, key)


def telling(rng, key):
    """Operands for an operation of floats that random ones seldom hit: an infinity, a result among the subnormals, or a product that is lost
    if it is rounded before the sum."""
    count = INSTRUCTIONS[key][1].count("w")
    pick = rng.random()
    if pick < 0.05 and ("add_f64" in key or "sub_f64" in key):  # infinities that leave a NaN
        return [0x7FF << 52, (0x7FF if "sub_f64" in key else 0xFFF) << 52]
    if pick < 0.15:
        return [0x7FF << 52, *(ptxsim.bits64(rng.uniform(1, 4)) for _ in range(count - 1))]
    if pick < 0.2:
        return [rng.choice([0, 1 << 63]) for _ in range(count)]
    if pick < 0.5:
        return [a_float(rng) for _ in range(count)]
    x, y = rng.uniform(1, 4), rng.uniform(1, 4)
    small = [rng.randrange(1 << 51, 1 << 53) for _ in range(2)]  # just above and below the least normal number
    if key.startswith("fma_f64"):
        return rng.choice([[ptxsim.bits64(x), ptxsim.bits64(y), ptxsim.bits64(-(x * y))], [small[0], ptxsim.bits64(1 / x), 0],
                           [ptxsim.bits64(2.0), ptxsim.bits64(x), ptxsim.bits64(-2.0 * x)]])
    if "add_f64" in key:
        return [small[0], rng.choice([small[1], small[0]]) | 1 << 63]
    if key.startswith("sqrt_f64"):
        return [ptxsim.bits64(x)]
    if "div_f64" in key:
        return [small[0], ptxsim.bits64(x)]
    if "mul_f64" in key:
        return [small[0], ptxsim.bits64(1 / x)]
    return rng.choice([small, [x := a_float(rng), x]])


def kind_of(bits):
    size = bits % (1 << 63)
    return "NaN" if size > 0x7FF << 52 else "infinity" if size == 0x7FF << 52 else "zero" if not size else "subnormal" if size < 1 << 52 else "number"


def a_nan(rng):
    """Any NaN, a signaling one too."""
    return rng.getrandbits(1) << 63 | 0x7FF << 52 | (rng.choice([1, 1 << 51, rng.getrandbits(52)]) or 1)


# The operations of floats, whose result may be any NaN, and the conversion from a float, which gives any number for one.
FLOATING = ("binary_f64", "sqrt_f64", "fma_f64")
CALCULATIONS = FLOATING + ("saturate_f64",)
# What computes from registers, which is where an edge matters.
COMPUTING = [key for key in INSTRUCTIONS if key.split()[0] in FLOATING + ("saturate_f64", "binary", "convert", "integer_to_f64", "selp_0", "selp_1", "selp_b64", "add_u128", "mad_lo_u32", "mad_lo_u64_of")]
SIZES = {item: bits_of(item) // 8 for item in ITEMS}
ITEM_OF = {width: item for item, width in WHOLE.items()}
PREFIX = {"b": "%p", "s": "%rs", "r": "%r", "d": "%rd", "w": "%fd"}
# The numbers in a struct, by its alignment and size.
STRUCTS = {(8, 8): ["real"], (1, 3): ["u8", "i8", "u8"], (2, 6): ["i16", "u16", "i16"], (8, 16): ["u32", "i32", "u64"],
           (8, 24): ["i64", "real", "u8", "i8", "u16", "i32"], (8, 32): ["real", "real", "u64", "real"],
           # A `u128`, and a struct with two of them.
           (16, 16): ["u64", "u64"], (16, 48): ["u64", "u64", "u64", "u64", "u32"]}


def twin(rng, item):
    """The same item, or the one with the other sign, which has the same bytes."""
    return item if item == "real" or rng.random() < 0.5 else ("i" if item[0] == "u" else "u") + item[1:]


class Function:
    """A random function that may call those after it. It reads a register, or a part of a parameter, only once it is
    written: there the simulator stops, and the model says nothing."""

    def __init__(self, rng, name, callees):
        self.name = name
        self.kinds = ["word b64"] + [self.kind(rng) for _ in range(rng.randrange(1, 4))]
        self.result = self.kind(rng) if rng.random() < 0.8 else None  # and None if it gives nothing
        self.leaves = [self.parts(kind) for kind in self.kinds]
        self.count = {"b": rng.randrange(1, 3), "s": rng.randrange(1, 3), "r": rng.randrange(3, 6), "d": rng.randrange(4, 7), "w": rng.randrange(3, 6)}
        self.rng, self.terms = rng, []
        self.written, self.holds_address = {kind: set() for kind in self.count}, set()
        self.load("u64", "(parameter 0) whole", True)
        self.frame = rng.choice(FRAMES)
        if self.frame:
            self.frame_address()
        may = [key for key in INSTRUCTIONS if key.split()[0] in ("ld", "st", "local_to_generic", "mov", "mov_constant", "binary_constant", "selp_1_0", "mov_b64_f64", "mov_f64_b64", "address_of_global",
                                                                         "global_to_generic", "mad_lo_u64", "sub_from_u32", "read_thread", "read_block", "read_block_size") or key in COMPUTING]
        self.labels, self.depth = 0, 0
        self.some(rng.randrange(10, 26), may, callees)
        for width, spot in self.parts(self.result):
            self.store(width, f"retval {spot}")
        self.terms.append("ret")

    def some(self, count, may, callees):
        """So many random instructions, or groups of them."""
        rng = self.rng
        for _ in range(count):
            pick = rng.random()
            if pick < 0.005:
                self.terms.append("trap")
            elif pick < 0.2:
                index = rng.randrange(len(self.kinds))
                item, spot = rng.choice(self.leaves[index])
                self.load(item, f"(parameter {index}) {spot}", index == 0)
            elif pick < 0.32 and callees:
                self.call(rng.choice(callees))
            elif pick < 0.38 and self.depth < 2:
                self.branch(may, callees)
            elif pick < 0.40 and self.frame:
                self.frame_address()
            elif pick < 0.42:
                self.same_bits()
            elif pick < 0.43:
                self.stack_check()
            elif pick < 0.46:
                self.at_edge(rng.choice([key for key in COMPUTING if key.startswith(FLOATING)]))
            elif pick < 0.75:
                self.at_edge(self.rarest(COMPUTING))
            else:
                able = [key for key in may if all(self.written["d" if kind == "a" else kind] for kind in INSTRUCTIONS[key][1].split() if kind in "abrsdw")]
                self.add(self.rarest(able))

    def frame_address(self):
        """The generic address of the frame, as rattle-ptx gets it, or in two registers."""
        first = self.target("d")
        self.put(f"address_of_frame {first}")
        self.put(f"local_to_generic {self.target('d', True)} {first}")

    def same_bits(self):
        """`setp.eq.b32` with a constant: one that the register has, one that differs in one bit, or any."""
        rng = self.rng
        value = an_integer(rng, rng.choice(["u32", "i32"]))
        other = rng.choice([value, value ^ 1 << rng.randrange(32), value ^ 1 << rng.randrange(16, 32), an_integer(rng, "u32")])
        register = self.target("r")
        self.terms.append(f"mov_constant b32 {register} (digits {value})")
        self.put(f"setp_eq_b32 {self.target('b')} {register} (digits {other})")

    def stack_check(self):
        """`isspacep.local` and a `trap`, for an address on the stack or, now and then, one that isn't, at either end of the stack or elsewhere."""
        rng = self.rng
        inside = [ptxsim.LOCAL, ptxsim.STACK - 1, rng.randrange(ptxsim.LOCAL, ptxsim.STACK)]
        value = rng.choice(inside if rng.random() < 0.93 else [ptxsim.LOCAL - 1, ptxsim.STACK, ptxsim.GLOBAL, 0, rng.getrandbits(64) | 1 << 63])
        register = self.target("d")
        self.terms.append(f"mov_constant b64 {register} (digits {value})")
        self.put(f"check_local {self.target('b')} {register}")

    def branch(self, may, callees):
        """An `if` with both arms, one of them perhaps empty, or two jumps that go back and forth. Only what both ways have written may be read after that."""
        rng = self.rng
        first, second, last = (f"{self.labels + i}" for i in range(3))
        self.labels += 3
        self.depth += 1

        def arm(count):
            self.some(count, may, callees)

        def held():
            return {kind: set(some) for kind, some in self.written.items()}, set(self.holds_address)

        if rng.random() < 0.25:
            # Past some code, which then comes after what is behind it.
            self.put(f"bra {second}")
            before = held()
            self.put(f"label {first}")
            at = len(self.terms)
            self.put(f"bra {last}")
            self.put(f"label {second}")
            self.written, self.holds_address = before
            arm(rng.randrange(3))
            self.put(f"bra {first}")
            self.put(f"label {last}")
            # What comes between is written last, since it runs last.
            tail = self.terms[at:]
            del self.terms[at:]
            arm(rng.randrange(1, 3))
            self.terms += tail
        else:
            if not self.written["b"]:
                self.add("binary (compare is_eq u64) # # #")
            # Either outcome, and then what the last comparison gave.
            self.put(f"{rng.choice(['bra_if', 'bra_unless'])} {rng.choice(sorted(self.written['b']))} {first}")
            before = held()
            arm(rng.randrange(4))
            self.put(f"bra {last}")
            one = held()
            self.written, self.holds_address = before
            self.put(f"label {first}")
            arm(rng.randrange(4))
            other = held()
            # ptxas refuses a label that is there twice or not at all, and the model stops at the jump.
            wrong = rng.random()
            for _ in range(2 if wrong < 0.015 else 0 if wrong < 0.03 else 1):
                self.put(f"label {last}")
            self.written = {kind: one[0][kind] & other[0][kind] for kind in self.written}
            self.holds_address = one[1] & other[1]
        self.depth -= 1

    def rarest(self, keys):
        """One of the instructions that these random files have had the fewest of."""
        least = min(USED.get(key, 0) for key in keys)
        return self.rng.choice([key for key in keys if USED.get(key, 0) == least])

    def at_edge(self, key):
        """An instruction after constants that are its operands, in registers of their own."""
        # An instruction writes one register, or the two halves of a sum.
        targets = [kind for kind in INSTRUCTIONS[key][1].split() if kind.isupper()]
        kinds, sources = INSTRUCTIONS[key][1].split()[len(targets):], []
        for kind, value in zip(kinds, edges(self.rng, key)):
            free = [n for n in range(self.count[kind]) if (kind, n) not in sources]
            if value is None:  # a predicate
                if not self.written["b"]:
                    self.add("binary (compare is_eq u64) # # #")
                sources.append((kind, self.rng.choice(sorted(self.written["b"]))))
                continue
            to = self.rng.choice(free)
            sources.append((kind, to))
            self.written[kind].add(to)
            if kind == "d":
                self.holds_address.discard(to)
            if kind == "s":  # which has no constants
                through = self.target("r")
                self.terms += [f"mov_constant b32 {through} (digits {value})", f"convert u16 u32 {to} {through}"]
            else:
                form = "digits" if kind == "w" else self.rng.choice(["digits", "decimal"])
                self.terms.append(f"mov_constant {'b32' if kind == 'r' else 'b64' if kind == 'd' else 'f64'} {to} ({form} {value})")
        into = [self.target(kind.lower()) for kind in targets]
        # Two sums in five put the low half where `addc` then reads the first or the second source of the high one.
        if key == "add_u128" and SUMS[0] % 5 in (1, 3):
            into[0] = sources[2 if SUMS[0] % 5 == 1 else 3][1]
        self.put(joined(key, [*into, *(n for _, n in sources)]))

    def put(self, term):
        key = split(term)[0]
        USED[key] = USED.get(key, 0) + 1
        self.terms.append(term)

    @staticmethod
    def kind(rng):
        """A number, or a struct of some."""
        if rng.random() < 0.5:
            return f"word {rng.choice(list(WHOLE.values()))}"
        return "block {} {}".format(*rng.choice(list(STRUCTS)))

    def parts(self, kind):
        """The items in it, each with its place."""
        if kind is None:
            return []
        first, *rest = kind.split()
        if first == "word":
            return [(ITEM_OF[rest[0]], "whole")]
        found, at = [], 0
        for item in STRUCTS[int(rest[0]), int(rest[1])]:
            found.append((item, f"(field {at})"))
            at += SIZES[item]
        return found

    def target(self, kind, is_address=False):
        to = self.rng.randrange(self.count[kind])
        self.written[kind].add(to)
        if kind == "d":
            (self.holds_address.add if is_address else self.holds_address.discard)(to)
        return to

    def load(self, item, where, is_address=False):
        item = item if "whole" in where else twin(self.rng, item)
        self.put(f"ld_param {term_of(item)} {self.target(register(item)[0], is_address)} {where}")

    def store(self, item, where, is_address=False):
        kind = register(item)[0]
        item = item if "whole" in where else twin(self.rng, item)
        if not self.written[kind]:
            self.add(f"mov_constant {dict(r='b32', d='b64', w='f64')[kind]} # (digits #)")
        if is_address and not self.holds_address:
            self.load("u64", "(parameter 0) whole", True)
        held = self.holds_address if is_address else self.written[kind]
        self.put(f"st_param {term_of(item)} {self.rng.choice(sorted(held))} {where}")

    def call(self, callee):
        self.terms.append("begin_call")
        for i, kind in enumerate(callee.kinds):
            self.terms.append(f"declare_argument {i} ({kind})")
            parts = self.parts(kind)
            self.rng.shuffle(parts)
            for width, spot in parts:
                self.store(width, f"(argument {i}) {spot}", i == 0)
        if callee.result:
            self.terms.append(f"declare_answer ({callee.result})")
        count = len(callee.kinds)
        if self.rng.random() < 0.03:  # ptxas would refuse it, and the model stops
            count += 1
        # ptxas would refuse this too: an answer from a function that gives none, or none taken from one that does.
        answers = bool(callee.result) if self.rng.random() < 0.97 else not callee.result
        self.terms.append(f'call "{callee.name}" {count} {str(answers).lower()}')
        for width, spot in self.parts(callee.result):
            if self.rng.random() < 0.9:
                self.load(width, f"answer {spot}")
        self.terms.append("end_call")

    def add(self, key):
        rng, values, target = self.rng, [], None
        kinds = INSTRUCTIONS[key][1].split()
        for kind in kinds:
            if kind in "BSRDW":
                values.append(None)
            elif kind == "a":
                good = sorted(self.holds_address)
                values.append(rng.choice(good if good and rng.random() < 0.985 else sorted(self.written["d"])))
            elif kind == "o":
                size = 8 if "real" in key else bits_of(re.search(r"[ui]\d+", key)[0]) // 8
                values.append(size * rng.randrange(64 // size) if rng.random() < 0.975 else rng.choice([4, 11, rng.randrange(1 << 30)]))
            elif kind == "t":
                values.append(Name(rng.choice(TABLES)))
            elif kind == "c5":
                values.append(rng.choice([0, 1, 8, 16, 24, 31, 32, 63, 64, 100]))
            elif kind == "cw":
                values.append(a_float(rng))
            elif kind[0] == "c":
                values.append(number(rng, int(kind[1:])))
            else:
                values.append(rng.choice(sorted(self.written[kind])))
        keeps = key == "mov b64 # #" and values[1] in self.holds_address
        for at, kind in enumerate(kinds):
            if kind in "BSRDW":
                values[at] = self.target(kind.lower(), keeps)
        self.put(joined(key, values))

    def text(self):
        return function_text(self.name, self.result, self.kinds, *(self.count[kind] for kind in "bsrdw"), self.terms, self.frame)

    def antt(self):
        return f"""record {{
    name = "{self.name}";
    result = {f'some ({self.result})' if self.result else 'none'};
    parameters = [ {', '.join(self.kinds)} ];
    frame = {self.frame};
    p_count = {self.count['b']};
    rs_count = {self.count['s']};
    r_count = {self.count['r']};
    rd_count = {self.count['d']};
    fd_count = {self.count['w']};
    body = [ {', '.join(self.terms)} ];
  }}"""


class Sample:
    """A random file of one to three functions, with arguments and memory for the first."""

    def __init__(self, rng, name):
        self.name = name
        self.rng = rng
        self.functions = []
        for i in reversed(range(rng.randrange(1, 4))):
            self.functions.insert(0, Function(rng, f"{name}_{i}", self.functions))
        self.at = rng.randrange(1, 1 << 40) * 8
        self.memory = bytes(rng.choice([rng.randrange(256), 0, 0x7F, 0x80, 0xFF]) for _ in range(MEMORY))
        # Each argument as its numbers, with their widths and offsets. The first is an address in the memory, and one in
        # ten of those may be misaligned.
        self.arguments = []
        for i, parts in enumerate(self.functions[0].leaves):
            given = []
            for item, spot in parts:
                at = int(spot.split()[1].rstrip(")")) if "field" in spot else 0
                value = (a_float(rng) if item == "real" else rng.choice([number(rng, bits_of(item)), an_integer(rng, item)])) if i else self.at + rng.randrange(MEMORY // 8) * 8 + (rng.randrange(8) if rng.random() < 0.1 else 0)
                given.append((at, item, value))
            self.arguments.append(given)

    def text(self):
        return "".join(function.text() for function in self.functions)

    def watch_nan(self, key, regs):
        """After an operation of floats or a conversion from one: notes what kind it gave, and where the model is open, puts something else in the
        register."""
        to, name = self.last[1][0], key.split(" #")[0]
        if key.startswith("saturate_f64"):
            x, type_ = value_of(self.before[f"%fd{self.last[1][1]}"]), name.split()[1]
            low, high = ends(type_)
            kind = "NaN" if x != x else "too small" if x < low else "too large" if x > high else "inside"
            letter = INSTRUCTIONS[key][1][0].lower()
            to = f"{PREFIX[letter]}{to}"
            if kind == "NaN":
                regs[to] = self.rng.getrandbits(max(bits_of(type_), 16))
        else:
            to = f"%fd{to}"
            kind = kind_of(regs[to])
            if kind == "NaN":
                regs[to] = a_nan(self.rng)
        self.kinds.append((name, kind))
        self.nans.append(regs[to])

    def simulated(self, machine, launch=None):
        """What Samples.steps should give, by the simulator, and which instructions ran. Where an operation of floats gives a
        NaN, any other takes its place, as the model allows."""
        rows, ran, touched, stack = [], [], [], []
        self.nans, self.kinds = [], []
        # The thread's number, its block's and the block's size: `%tid.x`, `%ctaid.x` and `%ntid.x`, for the whole run.
        self.numbers = [self.rng.choice([0, 1, self.rng.randrange(128), self.rng.getrandbits(32)]) for _ in range(3)]
        if launch:  # those of a thread that a GPU can have
            self.numbers = launch
        self.trace = []  # the state before each instruction, for on_gpu.py
        self.frames, self.frame_sizes = [], []
        read, write, run = machine.memory.read, machine.memory.write, machine.run
        own = {function.name: (i, function) for i, function in enumerate(self.functions)}
        # The simulator's code has no labels, so its positions are others.
        # An `add_u128` is two instructions there, and one step in the model. So is a `check_local`.
        places = {function.name: [i for i, term in enumerate(function.terms) if not term.startswith("label ") for _ in range(2 if term.startswith(("add_u128 ", "check_local ")) else 1)]
                  for function in self.functions}

        def reading(address, size):
            touched.append([1, address, size])
            return read(address, size)

        def writing(address, data):
            write(address, data)
            # And what is there then, up to eight bytes further.
            touched.append([2, address, len(data), *read(address, len(data) + 8)])

        def running(name, arguments):
            stack.append(name)
            result = run(name, arguments)
            stack.pop()
            return result

        def watch(pc, regs, params):
            # Before an instruction, so after the last one. That is a call before a function's first.
            index, function = own[stack[-1]]
            regs["%tid.x"], regs["%ctaid.x"], regs["%ntid.x"] = self.numbers
            at, pc = pc, places[stack[-1]][pc]
            if at and places[stack[-1]][at - 1] == pc:
                return  # between the two halves of a sum, or of a check
            if ran:
                if ran[-1].split()[0] in CALCULATIONS:
                    self.watch_nan(ran[-1], regs)
                elif "compare" in ran[-1]:
                    operands = self.last[1][1:]
                    is_nan = "f64" in ran[-1] and any(kind_of(self.before[f"%fd{n}"]) == "NaN" for n in operands)
                    holds = regs[f"%p{self.last[1][0]}"]
                    self.kinds.append((ran[-1].split(" #")[0].split(" ", 1)[1], ("holds" if holds else "fails") + (" for a NaN" if is_nan else "")))
                elif ran[-1].startswith("setp_eq_b32"):
                    value, other = self.before[f"%r{self.last[1][1]}"], self.last[1][2]
                    self.kinds.append(("setp_eq_b32", "holds" if value == other else "fails above bit 16" if value % 2**16 == other % 2**16 else "fails"))
                elif ran[-1].startswith("check_local"):
                    self.kinds.append(("check_local", "on the stack"))
                elif ran[-1].startswith("add_u128"):
                    a, b, c, d = (self.before[f"%rd{n}"] for n in self.last[1][2:])
                    self.kinds.append(("add_u128", "a carry" if a + b >> 64 else "just no carry" if a + b == (1 << 64) - 1 else "no carry"))
                    low = self.last[1][0]
                    self.kinds += [("add_u128", f"over the {which} source of `addc`") for which, n in zip(("first", "second"), self.last[1][4:]) if n == low]
                row = [n for each in touched for n in each]
                touched.clear()
                # A jump goes to its label, and each label is a step in the model.
                start = pc
                if machine.jumped:
                    start = function.terms.index(f"label {machine.jumped[2:]}")
                else:
                    while start and function.terms[start - 1].startswith("label "):
                        start -= 1
                if ran[-1].startswith("bra"):
                    self.kinds.append((ran[-1].split(" ")[0], "goes on" if not machine.jumped else "back" if start < self.last_place else "forward"))
                values = []
                for prefix, kind in (("%r", "r"), ("%rd", "d"), ("%fd", "w"), ("%p", "b"), ("%rs", "s")):
                    values += [regs.get(f"{prefix}{i}", UNWRITTEN + i) for i in range(function.count[kind])]
                rows.append(row + [index, start] + values)
                for passed in range(start, pc):
                    assert function.terms[passed].startswith("label ")
                    ran.append("label #")
                    rows.append([index, passed + 1] + values)
            self.trace.append((index, pc, dict(regs), list(machine.frames)))
            self.last, self.before, self.last_place = split(function.terms[pc]), dict(regs), pc
            ran.append(self.last[0])
            called = re.fullmatch(r'call "(\w+)" (\d+) \w+', function.terms[pc])
            if called and int(called[2]) != len(own[called[1]][1].kinds):
                raise ptxsim.Trap("a call with the wrong number of arguments")
            jump = re.fullmatch(r"bra(?:_unless \d+)? (\d+)", function.terms[pc])
            if jump and function.terms.count(f"label {jump[1]}") != 1:
                raise ptxsim.Trap("a jump with no label or with two")

        given = [b"".join(value.to_bytes(SIZES[item], "little") for _, item, value in parts) for parts in self.arguments]
        machine.memory.write(self.at, self.memory)
        machine.memory.read, machine.memory.write, machine.watch, machine.run = reading, writing, watch, running
        machine.place_frame = lambda size: self.place(machine.frames, size)
        try:
            result = machine.run(self.functions[0].name, given)
            # The caller's window, as Samples.caller has it, and what it was given.
            rows.append([99, 77] + [int.from_bytes(result[at:at + SIZES[item]], "little") for at, item in self.asked()])
            stopped = False
        except ptxsim.Trap as trap:
            assert re.match("trap in|misaligned|integer division|a call with|a jump with", str(trap)), trap
            if ran and ran[-1].startswith("check_local"):
                self.kinds.append(("check_local", "elsewhere"))
            rows.append([])
            stopped = True
        machine.memory.read, machine.memory.write, machine.watch, machine.run = read, write, None, run
        return rows, ran, stopped

    def place(self, open_frames, size):
        """Where a call's frame goes. As ptxas may, this puts some below their caller's and some above, and some leave a gap. Now and then it takes a place
        that the model has no room for, and then both have to stop."""
        rng = self.rng
        room = (size + 15) // 16 * 16
        middle = ptxsim.LOCAL + STACK_SIZE // 2
        if not open_frames:
            found = "first", middle
        else:
            last, last_size = open_frames[-1]
            ways = [("just below", last - room), ("just above", last + (last_size + 15) // 16 * 16), ("below all", min(at for at, _ in open_frames) - room - 32),
                    ("above all", max(at + (own + 15) // 16 * 16 for at, own in open_frames) + 48), ("far away", ptxsim.LOCAL + 16 * rng.randrange(1, 1 << 20)),
                    ("first in the stack", ptxsim.LOCAL), ("last in the stack", ptxsim.STACK - room)]
            outer = [at for at, own in open_frames[:-1] if own]
            if size and outer and rng.random() < 0.15:
                ways = [("over an outer caller's", rng.choice(outer))]
            elif rng.random() < 0.05:
                ways = [("misaligned", last - room - 8), ("before the stack", ptxsim.LOCAL - 16)] + ([("past the stack", ptxsim.STACK - room + 16)] if size > 16 else [])
                if size and last_size:
                    ways += [("over its caller's", last + rng.choice([0, 16 * ((last_size - 1) // 16)]))] * 3
            found = rng.choice(ways)
        PLACES[found[0]] = PLACES.get(found[0], 0) + 1
        self.frames.append((found[1] - ptxsim.LOCAL) % (1 << 64))
        self.frame_sizes.append(size)
        start = found[1]
        fits = ptxsim.LOCAL <= start and start + size <= ptxsim.STACK and start % 16 == 0
        apart = not any(max(start, at) < min(start + size, at + own) for at, own in open_frames)
        if not (fits and apart):
            raise ptxsim.Trap("a call without room")
        return start

    def asked(self):
        first = self.functions[0]
        return [(int(spot.split()[1].rstrip(")")) if "field" in spot else 0, item) for item, spot in first.parts(first.result)]

    def antt(self, rows):
        lists = ",\n    ".join("[ " + ", ".join(map(str, row)) + " ]" if row else "[]" for row in rows)
        given = ", ".join("[ " + ", ".join(f"({at}, {term_of(item).strip('()')}, {value})" for at, item, value in parts) + " ]" for parts in self.arguments)
        asked = "[ " + ", ".join(str(at) for at, _ in self.asked()) + " ]" if self.asked() else "[]"
        nans = "[ " + ", ".join(map(str, self.nans)) + " ]" if self.nans else "[]"
        between = ",\n  ".join(function.antt() for function in self.functions)
        frames = [f"range {at} {size}" for at, size in zip(self.frames, self.frame_sizes)]
        later = "[ " + ", ".join(frames[1:]) + " ]" if frames[1:] else "[]"
        return f"""
{self.name} : File
{self.name} = [
  {between}
]

{self.name}_is_written : texts {self.name} ≡ {literal(self.text())}
unfolding {self.name}
{self.name}_is_written = refl

{self.name}_agrees : steps {len(rows) + 5} {asked} {nans} {later} (numbered {' '.join(map(str, self.numbers))} globals) {self.name}
      (start [ {given} ] ({frames[0]}) {self.at} [ {', '.join(map(str, self.memory))} ])
    ≡ [ {lists} ]
unfolding {self.name} globals
{self.name}_agrees = refl
"""


def constructors():
    """The instructions and operations that the model has."""
    with open(f"{root}/refinement/src/Syntax.antt") as file:
        text = file.read()
    blocks = [text.split(f"pub data {name}")[1].split("\n\n")[0] for name in ("Instruction", "Operation", "Item", "Arithmetic", "Logical", "Comparison", "FloatComparison", "FloatOperation", "Literal", "Kind", "Incoming", "Outgoing", "Spot")]
    return {name for block in blocks for line in block.splitlines()[1:] for name in line.split("--")[0].split(":")[0].split()}


def check(folder, mounts, cache, cases, edits=()):
    """Checks the cases against refinement/src, with `edits` made to its Abi.antt or Machine.antt."""
    model = f"{folder}/model"
    shutil.copytree(f"{root}/refinement/src", f"{model}/src")
    # The model alone, without the proofs.
    with open(f"{model}/src/Lib.antt", "w") as file:
        file.write("pub mod Syntax\npub mod Text\npub mod Abi\npub mod Machine\n")
    for name in os.listdir(f"{model}/src"):
        if name not in ("Lib.antt", "Syntax.antt", "Text.antt", "Abi.antt", "Machine.antt"):
            os.remove(f"{model}/src/{name}")
    for old, new in edits:
        texts = {name: open(f"{model}/src/{name}.antt").read() for name in ("Abi", "Machine")}
        (name,) = [name for name, text in texts.items() if old in text]
        with open(f"{model}/src/{name}.antt", "w") as file:
            file.write(edited(texts[name], old, new))
    project(model, "RattlePtx", mounts)
    os.makedirs(f"{folder}/src")
    shutil.copy(f"{here}/Samples.antt", f"{folder}/src")
    with open(f"{folder}/src/Lib.antt", "w") as file:
        file.write("pub mod Samples\npub mod Cases\n")
    with open(f"{folder}/src/Cases.antt", "w") as file:
        file.write(cases)
    project(folder, "RattlePtxSamples", {**mounts, "RattlePtx": model})
    if not edits:
        return antt(f"{folder}/src", cache)
    # Without the advice that AnTT looks for with each refusal, which takes most of the time. It leaves that out only for a file by itself.
    done = [subprocess.run(["antt", "check", "--no-advice", f"{folder}/src/{name}.antt"], capture_output=True, text=True, env=dict(os.environ, ANTT_CACHE_DIR=cache))
            for name in ("Samples", "Cases")]
    return max(each.returncode for each in done), "".join(each.stdout + each.stderr for each in done)


def main():
    options = argparse.ArgumentParser()
    options.add_argument("out")
    options.add_argument("--seed", type=int, default=17)
    options.add_argument("--count", type=int, default=400)
    options.add_argument("--no-mutants", action="store_true")
    options.add_argument("--gpu")
    options = options.parse_args()
    out = os.path.abspath(options.out)
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    mounts = libraries(f"{out}/libraries")

    rng = random.Random(options.seed)
    samples = [Sample(rng, f"s{i}") for i in range(options.count)]
    with open(f"{out}/samples.ptx", "w") as file:
        file.write("".join(f".global .align 8 .b8 {name}[24];\n" for name in TABLES) + "".join(sample.text() for sample in samples))
    parsed = ptxsim.parse(f"{out}/samples.ptx")
    bad, programs = 0, []
    ran, stops, texts = {"call": 0, **{name: 0 for name in INSTRUCTIONS}}, 0, []
    for sample in samples:
        machine = ptxsim.Machine(*parsed)
        rows, executed, stopped = sample.simulated(machine, on_gpu.launch_for(options.seed, sample.name) if options.gpu else None)
        if options.gpu and not on_gpu.refused(sample):
            programs.append(on_gpu.OnGpu(sample, rows, stopped, [machine.symbols[name] for name in TABLES]))
        stops += stopped
        for name in executed:
            ran["call" if name.startswith("call ") else name] += 1
        texts.append(sample.antt(rows))
    names = sorted({"call"} | {word for name in INSTRUCTIONS for word in re.findall(r"[a-z_]\w*", name) if word not in ("b16", "b32", "b64", "f64", *TYPES)})
    cases = f"""-- Written by tests/refinement/model.py, from what tools/ptxsim.py did.

from Prim.Native.String use String, ◌++◌
from RattlePtx.Machine use File, Globals
from RattleLanguage.Bytes use range
from RattleLanguage.Syntax use {', '.join(TYPES)}
from RattlePtx.Syntax use b32, b64, f64, {', '.join(names)}
from RattlePtx.Text use function
from RattlePtxSamples.Samples use numbered, placed, start, steps
from std.Bool use false, true
from std.List use [], ◌∷◌
from std.Option use none, some
from std.Path use refl, ◌≡◌

abbrev texts : File → String
texts [] = ""
texts (first ∷ rest) = function first ++ texts rest

-- Where the simulator puts the tables, in the `.global` space, and the stack.
globals : Globals
globals = placed {ptxsim.GLOBAL} {ptxsim.LOCAL} {STACK_SIZE} [ {', '.join(f'("{name}", {at - ptxsim.GLOBAL})' for name, at in ptxsim.Machine(*parsed).symbols.items())} ]
"""

    if options.gpu:
        for problem in on_gpu.problems(programs):
            print(f"  WRONG: {problem}")
            bad += 1
        on_gpu.write(options.gpu, programs)
    missing = constructors() ^ set(names)
    if missing:
        print(f"  WRONG: model.py and Syntax.antt differ in {', '.join(sorted(missing))}")
        bad += 1
    names_of = sorted(ran, key=ran.get)
    print(f"  {len(ran)} kinds of instructions run, {sum(ran.values())} in all. The rarest: " + ", ".join(f"{name}: {ran[name]}" for name in names_of[:4]))
    if ran[names_of[0]] < 3:
        print("  WRONG: some instruction ran fewer than 3 times")
        bad += 1
    kinds = {}
    for sample in samples:
        for operation, kind in sample.kinds:
            kinds.setdefault(operation, {}).setdefault(kind, 0)
            kinds[operation][kind] += 1
    # What each has to have given. A root is never subnormal, no float is `gt` a NaN, and only a comparison for NaNs holds for one.
    wanted = {"check_local": ["on the stack", "elsewhere"], "bra": ["forward", "back"], "bra_if": ["forward", "goes on"], "bra_unless": ["forward", "goes on"], "setp_eq_b32": ["holds", "fails", "fails above bit 16"], "add_u128": ["a carry", "just no carry", "no carry", "over the first source of `addc`", "over the second source of `addc`"]}
    for key in COMPUTING:
        name = key.split(" #")[0]
        if name.startswith(FLOATING):
            wanted[name] = ["NaN", "infinity", "zero", "number"] + ([] if name == "sqrt_f64" else ["subnormal"])
        elif name.startswith("saturate_f64"):
            wanted[name] = ["NaN", "too small", "too large", "inside"]
        elif "compare_f64" in name:
            of_nan = "holds for a NaN" if "neu" in name or "nan" in name else "fails for a NaN"
            wanted[name.split(" ", 1)[1]] = [of_nan, "fails"] + ([] if "nan" in name else ["holds"])
        elif "compare" in name:
            wanted[name.split(" ", 1)[1]] = ["holds", "fails"]
    print("  what they gave: " + "; ".join(f"{operation}: " + ", ".join(f"{count} {kind}" for kind, count in sorted(kinds.get(operation, {}).items()))
                                          for operation in wanted if "compare" not in operation))
    print("  where calls had their frames: " + ", ".join(f"{count} {place}" for place, count in sorted(PLACES.items())))
    bad_places = ("misaligned", "before the stack", "past the stack", "over its caller's", "over an outer caller's")
    rare = [place for place in ("just below", "just above", "below all", "above all", "far away", "first in the stack", "last in the stack", *bad_places) if not PLACES.get(place)]
    if rare:
        print(f"  WRONG: no frame was put {', '.join(rare)}")
        bad += 1
    few = [f"{operation} {kind}" for operation, some in wanted.items() for kind in some if kinds.get(operation, {}).get(kind, 0) < 1]
    if few:
        print(f"  WRONG: none of these: {', '.join(few)}")
        bad += 1
    if not 0.05 < stops / len(samples) < 0.65:
        print(f"  WRONG: {stops} of {len(samples)} functions stopped early")
        bad += 1

    # The broken models run on the first 100 programs, and on later ones for results that fewer than 3 of those have: some models differ only there.
    chosen = list(range(min(100, len(samples))))
    for operation, some in kinds.items():
        for kind in some:
            having = [index for index, sample in enumerate(samples) if (operation, kind) in sample.kinds]
            enough = sum(index in chosen for index in having)
            chosen += [index for index in having if index not in chosen][:max(0, 3 - enough)]
    jobs = [("the model", ())] + ([] if options.no_mutants else [(name, [(old, new)]) for name, old, new in MUTANTS])
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        # The first one alone, since it fills the cache, which is empty at first, with the libraries.
        running = []
        for name, edits in jobs:
            some = cases + "".join([texts[index] for index in chosen] if edits else texts)
            running.append(pool.submit(check, f"{out}/{re.sub('[^a-z0-9]+', '_', name)}", mounts, f"{out}/cache", some, edits))
            if not edits:
                running[0].result()
    for (name, edits), job in zip(jobs, running):
        code, report = job.result()
        failed = set(re.findall(r"antt:\d+:\d+: \w+: in `(\w+)`", report))
        if not edits:
            summary = re.search(r"library `RattlePtxSamples`: .*?(\d+) declaration\(s\) admitted, (\d+) not", report)
            ok = code == 0 and summary is not None and summary[2] == "0" and "axiom" not in report
            said = f"{len(samples)} random functions, {sum(ran.values())} instructions, {stops} functions stop early: the simulator agrees"
        else:
            # A comparison has to fail, or the lemmas that tie the tests `is_safe` and `goes_on` to the model's IsSafe and GoesOn. A model
            # that doesn't check at all would say nothing.
            differ = {name for name in failed if name.endswith("_agrees")}
            ok = code == 1 and failed and failed <= differ | {"safe_if", "only_if_safe", "takes_if", "only_if_takes", "defined_if", "only_if_defined"} | ROOM
            said = "found, " + (f"{len(differ)} of {len(chosen)} functions differ" if differ else f"its {'GoesOn' if failed & ROOM else 'IsSafe'} isn't the test that agrees")
        bad += not ok
        print(f"  {name}: " + (said if ok else f"WRONG\n{report[:4000]}"), flush=True)
    print("the model of PTX: " + (f"{bad} problems" if bad else "all as expected"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
