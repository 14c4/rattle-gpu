"""Reads the MIR that out/mirdump prints (*.mir.txt), and walks its call graph. For the scripts next to this one."""
import glob
import re


class Mir:
    """`functions` has each function's name and lines by its hash, and `names` the names of all declarations."""

    def __init__(self, folder):
        self.functions = {}
        self.names = {}
        for path in glob.glob(folder + "/*.mir.txt"):
            with open(path) as file:
                lines = file.read().split("\n")
            i = 0
            while i < len(lines):
                item = re.match(r"@id ItemId \{ hash: (\d+) \}", lines[i])
                if item:
                    name, body = lines[i + 1], []
                    i += 2
                    while i < len(lines) and lines[i].startswith("  "):
                        body.append(lines[i])
                        i += 1
                    self.functions[item[1]] = (name, body)
                    self.names[item[1]] = name
                    continue
                declaration = re.match(r"declaration (\S+) ItemId \{ hash: (\d+) \}", lines[i])
                if declaration:
                    self.names[declaration[2]] = declaration[1]
                i += 1

    def find(self, name):
        """The hash of the function with this name."""
        return next(h for h, (n, _) in self.functions.items() if n == name)

    def callees(self, function):
        """The hashes of what a function calls by name, one for each call, with a body here or not."""
        return re.findall(r"Function\(ItemId \{ hash: (\d+) \}", "\n".join(self.functions[function][1]))

    def reachable(self, root):
        """The functions that `root` leads to, itself first."""
        seen, order, stack = set(), [], [root]
        while stack:
            function = stack.pop()
            if function in seen:
                continue
            seen.add(function)
            order.append(function)
            stack += [c for c in self.callees(function) if c in self.functions]
        return order
