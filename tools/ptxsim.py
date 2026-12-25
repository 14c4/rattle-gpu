#!/usr/bin/env python3
"""A simulator for the subset of PTX that rattle-ptx writes, to test the backend without a GPU.

It runs one thread at a time, as the PTX ISA defines each instruction. Floats are IEEE-754 doubles
with round-to-nearest-even, which is what Python's float arithmetic, math.sqrt and math.fma give and
what PTX's `.rn` instructions specify; singles are doubles rounded once more, with care. It is a model: agreement with it shows that rattle-ptx
lowered MIR correctly, not that a GPU or ptxas behave as the model does.

Memory is one flat, byte-addressed space. Host memory (a dump of the scene) sits at its real
addresses, as HMM would show it to the GPU; statics, stacks and the output go elsewhere.

usage: ptxsim.py FILE.ptx ENTRY DUMP INDEX...
    e.g. ptxsim.py out/regen/pixel.ptx pixel golden/stairs_64x48.dump 0 2285
Prints one line for each pixel and exits 1 if any differs from the CPU's pixel in the dump.
"""
import math
import re
import struct
import sys
from fractions import Fraction

M32 = (1 << 32) - 1
M64 = (1 << 64) - 1


class Trap(Exception):
    pass


class Memory:
    def __init__(self):
        self.pages = {}

    def page(self, address):
        number = address >> 12
        found = self.pages.get(number)
        if found is None:
            found = bytearray(4096)
            self.pages[number] = found
        return found

    def read(self, address, size):
        out = bytearray()
        while size > 0:
            page = self.page(address)
            at = address & 4095
            take = min(size, 4096 - at)
            out += page[at:at + take]
            address += take
            size -= take
        return bytes(out)

    def write(self, address, data):
        index = 0
        while index < len(data):
            page = self.page(address)
            at = address & 4095
            take = min(len(data) - index, 4096 - at)
            page[at:at + take] = data[index:index + take]
            address += take
            index += take


def f64(bits):
    return struct.unpack('<d', struct.pack('<Q', bits & M64))[0]


def bits64(value):
    return struct.unpack('<Q', struct.pack('<d', value))[0]


def fma(a, b, c):
    try:
        return math.fma(a, b, c)
    except ValueError:  # infinity times zero, or infinity minus infinity
        return math.nan
    except OverflowError:
        return math.inf if Fraction(a) * Fraction(b) + Fraction(c) > 0 else -math.inf


def f32(bits):
    return struct.unpack('<f', struct.pack('<I', bits & M32))[0]


def bits32(value):
    """A double, rounded to the nearest single, ties to even."""
    try:
        return struct.unpack('<I', struct.pack('<f', value))[0]
    except OverflowError:
        return 0x7f800000 if value > 0 else 0xff800000


def odd(exact):
    """A double between the same two singles as a nonzero fraction, on the same side of their middle.

    Rounding the nearest double again could go wrong at a tie. So this rounds an inexact value toward
    zero and sets its last bit, which bits32 then rounds as it would the fraction itself.
    """
    try:
        near = float(exact)
    except OverflowError:
        return math.inf if exact > 0 else -math.inf
    if Fraction(near) == exact:
        return near
    if abs(Fraction(near)) > abs(exact):
        near = math.nextafter(near, 0.0)
    return f64(bits64(near) | 1)


def fma32(a, b, c):
    if not (math.isfinite(a) and math.isfinite(b) and math.isfinite(c)):
        return bits32(fma(a, b, c))
    exact = Fraction(a) * Fraction(b) + Fraction(c)
    return bits32(odd(exact)) if exact else bits32(a * b + c)  # for the zero's sign


def reg_width(name):
    if name.startswith('%rd') or name.startswith('%fd'):
        return 64
    if name.startswith('%rs'):
        return 16
    if name.startswith('%p'):
        return 1
    return 32


# What a generic address is beyond the same place's address in the `.global` space. PTX leaves it open, and on a GPU it may be 0. Here it isn't, so that code
# that mixes the two up goes wrong.
GLOBAL = 0x500000000000

SIZE = {'u8': 1, 's8': 1, 'u16': 2, 's16': 2, 'u32': 4, 's32': 4, 'b32': 4, 'f32': 4,
        'u64': 8, 's64': 8, 'b64': 8, 'f64': 8}


def signed(value, width):
    value &= (1 << width) - 1
    return value - (1 << width) if value >> (width - 1) else value


class Function:
    def __init__(self, name):
        self.name = name
        self.result = None      # (name, size)
        self.params = []        # [(name, size)]
        self.code = []          # decoded instructions
        self.labels = {}
        self.frame = 0
        self.is_entry = False


def param_size(text):
    m = re.match(r'\.param (?:\.align \d+ )?\.(\w+) (\w+)(?:\[(\d+)\])?', text.strip())
    kind, name, count = m.group(1), m.group(2), m.group(3)
    return name, int(count) if count else SIZE[kind]


class Table(bytes):
    """A table's bytes, with 0 for those of pointers. `pointers` has these: (position, shift, name, offset)."""
    pointers = ()


def statics_in(text):
    """The tables of a .ptx file: each one's bytes, by its name."""
    statics = {}
    for m in re.finditer(r'\.global \.align \d+ \.(b8|u8) (\w+)\[(\d+)\](?: = \{([^}]*)\})?;', text):
        kind, name, count, given = m.groups()
        values, pointers = [], []
        for at, value in enumerate(given.split(',') if given else ['0'] * int(count)):
            # One byte of the generic address of a place in another table: the mask says which.
            byte = re.fullmatch(r'\s*0x(FF(?:00){0,7})\(generic\((\w+)\)\+(\d+)\)', value)
            if byte:
                assert kind == 'u8' and byte.group(2) in statics, f'{name} has a pointer that ptxas refuses'
                pointers.append((at, 4 * (len(byte.group(1)) - 2), byte.group(2), int(byte.group(3))))
            values.append(0 if byte else int(value))
        statics[name] = Table(values)
        statics[name].pointers = pointers
    return statics


def parse(path):
    with open(path) as file:
        return parse_text(file.read())


def parse_text(text):
    statics = statics_in(text)
    functions = {}
    lines = text.split('\n')
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        head = re.match(r'(?:\.visible )?\.(func|entry) (?:\((.*?)\) )?(\w+)\((.*)$', line)
        if head and not line.endswith(';'):
            f = Function(head.group(3))
            f.is_entry = head.group(1) == 'entry'
            if head.group(2):
                f.result = param_size(head.group(2))
            signature = head.group(4)
            while not signature.rstrip().endswith(')'):
                i += 1
                signature += ' ' + lines[i].strip()
            signature = signature.rstrip()[:-1]
            for part in signature.split(','):
                if part.strip():
                    f.params.append(param_size(part))
            i += 1
            assert lines[i].strip() == '{'
            i += 1
            while lines[i] != '}':
                body = lines[i].strip()
                i += 1
                if not body or body.startswith('//') or body.startswith('.reg'):
                    continue
                m = re.match(r'\.local \.align \d+ \.b8 __frame\[(\d+)\];', body)
                if m:
                    f.frame = int(m.group(1))
                    continue
                if body.endswith(':'):
                    f.labels[body[:-1]] = len(f.code)
                    continue
                f.code.append(body)
            functions[f.name] = f
        i += 1
    return functions, statics


# The end of a thread's stack, which has a window of its own of 16 TiB, with nothing else in it. LOCAL is what a generic address there is beyond the same
# place's address in the `.local` space. As with GLOBAL, it isn't 0, so that code that mixes the two up goes wrong.
STACK = 0x700000000000
LOCAL = STACK - (1 << 44)


class Machine:
    def __init__(self, functions, statics):
        self.functions = functions
        self.memory = Memory()
        self.symbols = {}
        base = 0x600000000000
        self.statics = statics
        for name, data in statics.items():
            self.symbols[name] = base
            base += (len(data) + 15) // 16 * 16 + 16
        self.place_tables()
        self.frames = []  # those of the calls under way: where each is, and how large
        self.place_frame = self.below_the_last  # where the next one goes, by its size. ptxas may choose otherwise
        self.steps = 0
        self.limit = None  # how many steps it may take, if there is a limit
        self.jumped = None  # the label that the last instruction jumped to
        self.watch = None  # called before each instruction, with its position, the registers and the parameters

    def below_the_last(self, size):
        last = self.frames[-1][0] if self.frames else STACK
        return last - (size + 15) // 16 * 16 - 16 if size else last

    def place_tables(self):
        """Puts the tables' bytes into memory, as the driver does. A new memory needs them again."""
        for name, data in self.statics.items():
            data, pointers = bytearray(data), data.pointers
            for at, shift, other, offset in pointers:
                data[at] = self.symbols[other] + offset >> shift & 0xff
            self.memory.write(self.symbols[name], data)

    def value(self, regs, token, width):
        token = token.strip()
        if token.startswith('%'):
            if token not in regs:
                raise Trap(f'{token} is read before it is written')
            return regs[token]
        if token.startswith('0d'):
            return int(token[2:], 16)
        if token.startswith('0f'):
            return int(token[2:], 16)
        if token.startswith('0x'):
            return int(token, 16) & ((1 << width) - 1)
        if token in self.symbols:
            return self.symbols[token] - GLOBAL
        if token == '__frame':
            return regs['__frame'] - LOCAL
        return int(token) & ((1 << width) - 1)

    def address(self, regs, params, operand, is_global=False):
        inner = operand.strip()[1:-1]
        if '+' in inner:
            base, offset = inner.split('+')
            offset = int(offset)
            if not -1 << 31 <= offset < 1 << 31:
                raise Trap(f'an offset beyond 32 bits: {operand}')
        else:
            base, offset = inner, 0
        if base.startswith('%') and is_global:
            return ('mem', (regs[base] + GLOBAL + offset) & M64)
        if base.startswith('%'):
            return ('mem', (regs[base] + offset) & M64)
        return ('param', base, offset)

    def aligned(self, where, size, ins):
        """An address has to be aligned to the access's size; hardware faults otherwise."""
        if where[-1] % size:
            raise Trap(f'misaligned: {ins} at {where[-1]:#x}')

    def run(self, name, args):
        """Runs a function. args is a list of bytearrays, one for each parameter."""
        f = self.functions[name]
        regs = {'%tid.x': 0, '%ntid.x': 1, '%ctaid.x': 0}
        params = {}
        for (pname, size), data in zip(f.params, args):
            params[pname] = bytearray(data)
        if f.result:
            params[f.result[0]] = bytearray(f.result[1])
        depth = len(self.frames)
        place = self.place_frame(f.frame)
        self.frames.append((place, f.frame))
        if f.frame:
            regs['__frame'] = place
        carry = 0
        pc = 0
        code = f.code
        while True:
            self.steps += 1
            if self.limit is not None and self.steps > self.limit:
                raise Trap(f'too many steps in {name}')
            if self.watch:
                self.watch(pc, regs, params)
            self.jumped = None
            ins = code[pc]
            pc += 1
            if ins in ('{', '}'):
                continue
            if ins.startswith('@'):
                guard, ins = ins.split(' ', 1)
                negate = guard.startswith('@!')
                p = regs[guard[2:] if negate else guard[1:]]
                if bool(p) == negate:
                    continue
            if ins.startswith('.param'):
                pname, size = param_size(ins.rstrip(';'))
                params[pname] = bytearray(size)
                continue
            op, _, rest = ins.rstrip(';').partition(' ')
            ops = [o.strip() for o in rest.split(',')] if rest else []
            parts = op.split('.')
            base = parts[0]
            if base == 'bra':
                pc = f.labels[ops[0]]
                self.jumped = ops[0]
                continue
            if base == 'ret':
                del self.frames[depth:]
                return params.get(f.result[0]) if f.result else None
            if base == 'trap':
                raise Trap(f'trap in {name}')
            if base == 'call':
                m = re.match(r'(?:\((\w+)\), )?(\w+), \((.*)\)', rest)
                result, callee, arglist = m.group(1), m.group(2), m.group(3)
                if bool(result) != bool(self.functions[callee].result):  # ptxas refuses it
                    raise Trap(f'a call with another result than that of {callee}')
                argv = [params[a.strip()] for a in arglist.split(',') if a.strip()]
                out = self.run(callee, argv)
                if result:
                    params[result] = bytearray(out)
                continue
            if base in ('ld', 'st'):
                ty = parts[-1]
                size = SIZE[ty]
                if base == 'ld':
                    where = self.address(regs, params, ops[1], parts[1] == 'global')
                    self.aligned(where, size, ins)
                    if where[0] == 'mem':
                        data = self.memory.read(where[1], size)
                    else:
                        data = params[where[1]][where[2]:where[2] + size]
                    v = int.from_bytes(data, 'little')
                    if ty[0] == 's':
                        v = signed(v, size * 8)
                    regs[ops[0]] = v & ((1 << reg_width(ops[0])) - 1)
                else:
                    where = self.address(regs, params, ops[0], parts[1] == 'global')
                    self.aligned(where, size, ins)
                    v = self.value(regs, ops[1], 64) & ((1 << (size * 8)) - 1)
                    data = v.to_bytes(size, 'little')
                    if where[0] == 'mem':
                        self.memory.write(where[1], data)
                    else:
                        params[where[1]][where[2]:where[2] + size] = data
                continue
            d = ops[0] if ops else None
            w = reg_width(d) if d else 64
            ty = parts[-1]
            def V(k):
                return self.value(regs, ops[k], 64 if ty in ('u64', 's64', 'b64', 'f64') else 32)
            if op == 'isspacep.local':
                regs[d] = 1 if LOCAL <= self.value(regs, ops[1], 64) < STACK else 0
            elif base == 'mov':
                regs[d] = V(1) & ((1 << w) - 1)
            elif op == 'cvta.global.u64':
                regs[d] = V(1) + GLOBAL & M64
            elif op == 'cvta.to.global.u64':
                regs[d] = V(1) - GLOBAL & M64
            elif op == 'cvta.local.u64':
                regs[d] = V(1) + LOCAL & M64
            elif ty in ('f32', 'f64') and base in ('add', 'sub', 'mul', 'div', 'fma', 'sqrt'):
                if parts[1:-1] != ['rn']:
                    raise Trap('not IEEE rounding: ' + op)
                read, write = (f32, bits32) if ty == 'f32' else (f64, bits64)
                a = read(V(1))
                # A single's sum, product, quotient or root, rounded to a double and then to a single,
                # is the same as rounded once: a double has more than twice a single's digits.
                if base == 'sqrt':
                    r = math.sqrt(a) if a >= 0 else math.nan
                elif base == 'fma':
                    b, c = read(V(2)), read(V(3))
                    if ty == 'f32':
                        regs[d] = fma32(a, b, c)
                        continue
                    r = fma(a, b, c)
                else:
                    b = read(V(2))
                    if base == 'add':
                        r = a + b
                    elif base == 'sub':
                        r = a - b
                    elif base == 'mul':
                        r = a * b
                    elif b == 0.0:
                        r = math.nan if (a == 0.0 or a != a) else math.copysign(math.inf, a) * math.copysign(1.0, b)
                    else:
                        r = a / b
                regs[d] = write(r)
            elif base == 'setp':
                cmp_, t = parts[1], parts[2]
                if t in ('f32', 'f64'):
                    read = f32 if t == 'f32' else f64
                    a, b = read(V(1)), read(V(2))
                    nan = a != a or b != b
                    r = {'eq': a == b, 'ne': a != b and not nan, 'lt': a < b, 'le': a <= b,
                         'gt': a > b, 'ge': a >= b, 'neu': nan or a != b, 'nan': nan}[cmp_]
                else:
                    width = 64 if t[1:] == '64' else 32
                    a, b = V(1), V(2)
                    if t[0] == 's':
                        a, b = signed(a, width), signed(b, width)
                    r = {'eq': a == b, 'ne': a != b, 'lt': a < b, 'le': a <= b, 'gt': a > b, 'ge': a >= b}[cmp_]
                regs[d] = 1 if r else 0
            elif base == 'selp':
                regs[d] = V(1) if regs[ops[3]] else V(2)
            elif base == 'cvt':
                regs[d] = self.cvt(parts[1:], V(1), ops[1])
            else:
                width = 64 if ty in ('u64', 's64', 'b64') else 32
                mask = (1 << width) - 1
                a = V(1)
                sgn = ty[0] == 's'
                if base == 'add' and parts[1:2] == ['cc']:
                    r = a + V(2)
                    carry = r >> 64
                elif base == 'addc':
                    r = a + V(2) + carry
                    if parts[1:2] == ['cc']:
                        carry = r >> 64
                elif base == 'sub' and parts[1:2] == ['cc']:
                    r = a - V(2)
                    carry = 1 if r < 0 else 0
                elif base == 'subc':
                    r = a - V(2) - carry
                    if parts[1:2] == ['cc']:
                        carry = 1 if r < 0 else 0
                elif base == 'add':
                    r = a + V(2)
                elif base == 'sub':
                    r = a - V(2)
                elif base == 'mul':
                    x, y = (signed(a, width), signed(V(2), width)) if sgn else (a, V(2))
                    r = (x * y) >> width if parts[1] == 'hi' else x * y
                elif base == 'mad':
                    x, y = (signed(a, width), signed(V(2), width)) if sgn else (a, V(2))
                    r = x * y + V(3)
                elif base in ('div', 'rem'):
                    x, y = V(1), V(2)
                    if sgn:
                        x, y = signed(x, width), signed(y, width)
                    if y == 0:
                        raise Trap('integer division by zero')
                    q = abs(x) // abs(y) * (1 if (x >= 0) == (y >= 0) else -1)
                    if sgn and q == 1 << (width - 1):
                        raise Trap('integer division overflows')  # which the PTX ISA says nothing about
                    r = q if base == 'div' else x - q * y
                elif base == 'and':
                    r = a & V(2)
                elif base == 'or':
                    r = a | V(2)
                elif base == 'xor':
                    r = a ^ V(2)
                elif base == 'not':
                    r = ~a
                elif base == 'neg':
                    r = -a
                elif base == 'abs':
                    r = abs(signed(a, width))
                elif base == 'shl':
                    n = self.value(regs, ops[2], 32)
                    r = 0 if n >= width else a << n
                elif base == 'shr':
                    n = self.value(regs, ops[2], 32)
                    n = min(n, width)
                    r = (signed(a, width) >> n) if sgn else (a >> n if n < width else 0)
                elif base == 'min':
                    x, y = (signed(a, width), signed(V(2), width)) if sgn else (a, V(2))
                    r = min(x, y)
                elif base == 'max':
                    x, y = (signed(a, width), signed(V(2), width)) if sgn else (a, V(2))
                    r = max(x, y)
                elif base == 'popc':
                    r = bin(a & mask).count('1')
                elif base == 'brev':
                    r = int(f'{a & mask:0{width}b}'[::-1], 2)
                elif base == 'clz':
                    r = width - (a & mask).bit_length()
                else:
                    raise Trap('unknown instruction ' + op)
                regs[d] = r & ((1 << w) - 1)

    def cvt(self, parts, v, source):
        mode = None
        if parts[0] in ('rn', 'rzi', 'rni', 'rmi', 'rpi'):
            mode = parts[0]
            parts = parts[1:]
        sat = parts[0] == 'sat'
        if sat:
            parts = parts[1:]
        to, frm = parts
        if mode in ('rzi', 'rni', 'rmi', 'rpi') and frm == to and frm in ('f32', 'f64'):
            x = f32(v) if frm == 'f32' else f64(v)
            if not math.isfinite(x):
                return v
            whole = {'rzi': math.trunc, 'rni': round, 'rmi': math.floor, 'rpi': math.ceil}[mode](x)
            whole = math.copysign(float(whole), x)  # a zero keeps the sign, as in IEEE 754
            return bits32(whole) if frm == 'f32' else bits64(whole)
        if frm == 'f32' and to == 'f64':
            return bits64(f32(v))
        if frm == 'f64' and to == 'f32':
            return bits32(f64(v))
        if frm in ('f32', 'f64'):
            x = f32(v) if frm == 'f32' else f64(v)
            width = SIZE[to] * 8
            lo, hi = (-(1 << (width - 1)), (1 << (width - 1)) - 1) if to[0] == 's' else (0, (1 << width) - 1)
            if x != x:
                # The PTX ISA gives 0 only if the source isn't .f64 and the result isn't 64 bits.
                n = 0 if frm == 'f32' and width < 64 else 1 << (width - 1)
            elif x == math.inf:
                n = hi
            elif x == -math.inf:
                n = lo
            else:
                n = max(lo, min(hi, math.trunc(x)))
            return n & ((1 << max(width, 16)) - 1) if width < 32 else n & ((1 << width) - 1)
        if to == 'f64':
            width = SIZE[frm] * 8
            n = signed(v, width) if frm[0] == 's' else v & ((1 << width) - 1)
            return bits64(float(n))
        if to == 'f32':
            n = signed(v, SIZE[frm] * 8) if frm[0] == 's' else v & ((1 << (SIZE[frm] * 8)) - 1)
            return bits32(odd(Fraction(n))) if n else 0
        width_from = SIZE[frm] * 8
        n = signed(v, width_from) if frm[0] == 's' else v & ((1 << width_from) - 1)
        return n & ((1 << (SIZE[to] * 8)) - 1)


class Dump:
    """A kernel's memory and the CPU's results. Two forms, which launcher/gpu_run reads too:

    a scene:  size WIDTH HEIGHT, regions, pixels HEX       the scene's pointers lead to the other regions
    a kernel: kernel NAME COUNT SCALARS, regions, results HEX, or `panics` if the launch has to fail,
              and size WIDTH HEIGHT too, if the results are an image

    A region is NAME ADDRESS(hex) LENGTH and a line of hex. The first one is the context. If there are
    others, `pointers COUNT OFFSET...` gives the bytes of the context at which it points to them. SCALARS
    names the scalars in one result, in order, as in "u8*3" or "f64,s32*2".
    """
    def __init__(self):
        self.scalars, self.count, self.regions, self.results = 'u8*3', 0, [], b''
        self.pointers = []


def read_dump(text):
    dump = Dump()
    lines = text.split('\n')
    i = 0
    while i < len(lines):
        fields = lines[i].split(' ')
        i += 1
        if fields == ['']:
            continue
        if fields[0] == 'size':
            dump.count = int(fields[1]) * int(fields[2])
        elif fields[0] == 'kernel':
            dump.count, dump.scalars = int(fields[2]), fields[3]
        elif fields[0] == 'pointers':
            dump.pointers = [int(field) for field in fields[2:]]
            assert len(dump.pointers) == int(fields[1])
        elif fields[0] == 'panics':
            dump.results = bytes(dump.count * element_size(dump.scalars))
        elif fields[0] in ('pixels', 'results'):
            dump.results = bytes.fromhex(fields[1])
        else:
            data = bytes.fromhex(lines[i])
            i += 1
            assert len(data) == int(fields[2])
            dump.regions.append((int(fields[1], 16), data))
    for at in dump.pointers:
        word = int.from_bytes(dump.regions[0][1][at:at + 8], 'little')
        assert any(address <= word < address + len(data) for address, data in dump.regions[1:])
    assert bool(dump.pointers) == (len(dump.regions) > 1)
    assert dump.regions and len(dump.results) == dump.count * element_size(dump.scalars)
    return dump


def each_scalar(scalars):
    for part in scalars.split(','):
        scalar, _, count = part.partition('*')
        yield from [scalar] * int(count or 1)


def element_size(scalars):
    return sum(SIZE[s] for s in each_scalar(scalars))


def is_nan(scalar, data):
    if scalar not in ('f32', 'f64'):
        return False
    x = struct.unpack('<f' if scalar == 'f32' else '<d', data)[0]
    return x != x


def differences(scalars, want, got):
    """Where two lists of results differ, as (byte offset, scalar, want, got). NaNs are all equal."""
    assert len(want) == len(got)
    found = []
    at = 0
    while at < len(want):
        for s in each_scalar(scalars):
            w, g = want[at:at + SIZE[s]], got[at:at + SIZE[s]]
            if w != g and not (is_nan(s, w) and is_nan(s, g)):
                found.append((at, s, w, g))
            at += SIZE[s]
    return found


def load_dump(machine, path):
    dump = read_dump(open(path).read())
    for address, data in dump.regions:
        machine.memory.write(address, data)
    return dump


OUT = 0x500000000000


def run_entry(machine, dump, indices, entry=None):
    """Runs the entry once for each index, and gives the results' bytes one after another."""
    f = machine.functions[entry] if entry else next(f for f in machine.functions.values() if f.is_entry)
    size = element_size(dump.scalars)
    original = f.code
    got = b''
    for index in indices:
        args = [struct.pack('<Q', dump.regions[0][0]), struct.pack('<Q', OUT), struct.pack('<I', dump.count)]
        # The entry reads %ctaid.x * %ntid.x + %tid.x; run it as block `index` of one thread.
        f.code = [c.replace('%ctaid.x', str(index)) for c in original]
        try:
            machine.run(f.name, args)
        finally:
            f.code = original
        got += machine.memory.read(OUT + size * index, size)
    return got


def main():
    path, entry, dump_path = sys.argv[1], sys.argv[2], sys.argv[3]
    indices = [int(x) for x in sys.argv[4:]]
    machine = Machine(*parse(path))
    dump = load_dump(machine, dump_path)
    size = element_size(dump.scalars)
    differing = 0
    for index in indices:
        before = machine.steps
        got = run_entry(machine, dump, [index], entry)
        want = dump.results[size * index:size * (index + 1)]
        same = not differences(dump.scalars, want, got)
        differing += not same
        print(f'pixel {index}: gpu-model {got.hex()} cpu {want.hex()} {"same" if same else "DIFFERENT"} '
              f'({machine.steps - before} steps)', flush=True)
    if differing:
        sys.exit(1)


if __name__ == '__main__':
    main()
