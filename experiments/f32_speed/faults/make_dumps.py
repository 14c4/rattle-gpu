#!/usr/bin/env python3
"""Writes the numbers that the fault checks run on, and the right answers, which the definitions of the operations give.

usage: make_dumps.py FOLDER
"""
import struct
import sys

folder = sys.argv[1]
# NaNs of both signs, quiet and signaling, among numbers.
floats = [0x7fc00000, 0x00000000, 0xffc00000, 0x3f800000, 0x7f800001, 0xbf800000, 0xff800001, 0x7f800000,
          0x7fffffff, 0xff800000, 0xffffffff, 0x80000000, 0x7fc01234, 0x00000001, 0xffc0abcd, 0xc2f60000]
words = [0, 1, 2, 3, 7, 10, 0x7fffffff, 0x80000000, 0xfffffffe, 0xffffffff, 12345, 54321, 0x10000, 0xffff, 0xaaaaaaaa, 0x55555555]
magnitude = [2 if bits & 0x7fffffff > 0x7f800000 else 1 for bits in floats]
last_bit = [(n | 1) * (n | 1) % 2**32 % 2 for n in words]


def pack(numbers):
    return struct.pack("<16I", *numbers).hex()


for name, numbers, answers in [("nan_compare", floats, magnitude), ("odd_square", words, last_bit),
                               ("bare_nan_compare", floats, magnitude), ("bare_nan_compare_bits", floats, magnitude),
                               ("bare_odd_square", words, last_bit)]:
    with open(f"{folder}/{name}.dump", "w") as file:
        file.write(f"kernel {name} 16 u32\ncontext 10000 64\n{pack(numbers)}\nresults {pack(answers)}\n")
