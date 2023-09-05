"""Align cameras by time bounds while preserving independent identities."""
from bisect import bisect_left
from itertools import combinations

from .interval import Span
from .rules import event


def align(views, max_gap):
    pairs = []
    for one, two in combinations(views, 2):
        left, right = views[one]["frames"], views[two]["frames"]
        times = [sum(f["time"])/2 for f in right]
        for f in left:
            center = sum(f["time"])/2
            i = bisect_left(times, center)
            nearby = range(max(i-1, 0), min(i+1, len(right)))
            j = min(nearby, key=lambda n: abs(times[n]-center))
            g = right[j]
            delta = Span(*g["time"]) - Span(*f["time"])
            if max(abs(delta.lo), abs(delta.hi)) <= max_gap:
                pairs.append(dict(refs=[f["id"], g["id"]], offset_s=delta.pair()))
    return pairs


def transitions(frames, max_gap):
    previous = None
    for frame in frames:
        if frame["color"] == "unknown":
            previous = None
            continue
        if previous and frame["color"] != previous["color"]:
            window = Span(*previous["time"]).hull(Span(*frame["time"]))
            if window.hi - window.lo <= max_gap:
                yield event("transition", window, [previous["id"], frame["id"]],
                            before=previous["color"], after=frame["color"])
        previous = frame
