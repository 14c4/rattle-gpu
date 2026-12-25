"""Cuts a verdict's file of MIR down to some functions and types, so that the optimizer sees nothing else.

A launch's proof asks about a kernel with one program for each answer, and `main` has the answer in it. What upstream promises of a run of its optimizer holds in each
program that has what the run read. So the run gets only what all of those programs have: the kernel, and what it leads to.
"""


FOR_WORD, FOR_STATE = 0xd6b14c937e25a8f7, 0x8f3ad52c69e41b7d


class File:
    """Upstream's `MirFile`: the limits, `main`'s id, and each crate's functions and declarations. Its hints of what to inline come last."""

    def __init__(self, path):
        with open(path, "rb") as file:
            self.data = file.read()
        self.at = 0
        self.limits, self.main = self.take(4), self.take(8)
        self.functions, self.declarations = {}, {}
        for _ in range(self.count()):
            for items in (self.functions, self.declarations):
                for _ in range(self.count()):
                    id = int.from_bytes(self.take(8), "little")
                    name = self.take(self.count()).decode()
                    items[name] = (id, self.take(int.from_bytes(self.take(4), "little")))
        self.hints = self.data[self.at:]

    def take(self, size):
        assert self.at + size <= len(self.data), "the file of MIR ends early"
        self.at += size
        return self.data[self.at - size:self.at]

    def count(self):
        first = self.take(1)[0]
        return first if first < 255 else int.from_bytes(self.take(4), "little")


def number(count):
    return bytes([count]) if count < 255 else b"\xff" + count.to_bytes(4, "little")


def mix(state, word):
    mixed = state ^ word * FOR_WORD % 2**64
    return (mixed << 29 | mixed >> 35) % 2**64 * FOR_STATE % 2**64


def checksum(data):
    """Upstream's, in `compiler/encoding/src/checksum.rt`."""
    lanes = [FOR_STATE] * 4
    whole = len(data) // 32 * 32
    for at in range(0, whole + 32, 32):
        block = data[at:at + 32] if at < whole else (data[whole:] + bytes(32))[:32]
        lanes = [mix(lane, int.from_bytes(block[8 * k:8 * k + 8], "little")) for k, lane in enumerate(lanes)]
    state = len(data)
    for lane in lanes:
        state = mix(state, lane)
    return state.to_bytes(8, "little")


def cut(file, functions, declarations):
    """The bytes of a file with one crate, which has only these, by their names."""
    out = file.limits + file.main + number(1)
    for items, names in ((file.functions, functions), (file.declarations, declarations)):
        out += number(len(names))
        for name in names:
            id, data = items[name]
            out += id.to_bytes(8, "little") + number(len(name)) + name.encode() + len(data).to_bytes(4, "little") + data
    out += file.hints[:-8]  # They only say what is good to inline. The rest was the checksum.
    return out + checksum(out)
