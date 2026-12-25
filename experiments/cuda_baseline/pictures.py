"""How far one picture is from another, and whether that is near enough. No other package is needed."""
import math
from collections import Counter

CHANNELS = ["red", "green", "blue"]


def compare(got, want):
    """For each channel, and for all three: the share of bytes that differ, the mean absolute error, the root mean square, the largest, and the
    mean with its sign. In units of 1/255."""
    if len(got) != len(want):
        raise ValueError(f"{len(got)} bytes, not {len(want)}")
    said, whole = {}, Counter()
    for at, name in enumerate(CHANNELS):
        pairs = Counter()
        for (a, b), n in Counter(zip(got[at::3], want[at::3])).items():
            pairs[a - b] += n
        said[name] = numbers(pairs)
        whole += pairs
    return {"all": numbers(whole), **said}


def numbers(differences):
    count = sum(differences.values())
    return {"differ": sum(n for d, n in differences.items() if d) / count, "mae": sum(abs(d) * n for d, n in differences.items()) / count,
            "rmse": math.sqrt(sum(d * d * n for d, n in differences.items()) / count), "max": max(map(abs, differences)),
            "mean": sum(d * n for d, n in differences.items()) / count}


def faults(said, limits):
    """What is over its limit, in any channel or in all of them."""
    return [f"{channel} {name} {abs(numbers[name]):.6g} > {limit:g}" for channel, numbers in said.items() for name, limit in limits.items() if abs(numbers[name]) > limit]


def line(said):
    return "  ".join(f"{name} {said[name]:.6f}" if name != "max" else f"max {said['max']}" for name in ("differ", "mae", "rmse", "max", "mean"))
