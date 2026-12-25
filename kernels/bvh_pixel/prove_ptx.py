#!/usr/bin/env python3
"""Proves that gpu/tree_proved.ptx does what the optimized MIR of the kernel with a tree says: its functions and the `.entry` around them.

usage: prove_ptx.py [WORK_DIR]        (after check.py, whose folder WORK_DIR is; default: out/bvh_pixel)

All of it is kernels/f32_pixel/prove_ptx.py's, with this kernel. That says what is checked, how the code is broken, and what it rests on.
"""
import importlib.util
import os
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
given = importlib.util.spec_from_file_location("f32_prove_ptx", f"{root}/kernels/f32_pixel/prove_ptx.py")
loop = importlib.util.module_from_spec(given)
given.loader.exec_module(loop)
work = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else f"{root}/out/bvh_pixel")
sys.exit(0 if loop.prove(work, f"{here}/gpu/tree_proved.ptx", "tree_proved") else 1)
