"""Bounded, camera-local tracking. Ambiguous associations break a track."""
from collections import defaultdict
from math import atan2, degrees, hypot

from .interval import Span
from .rules import event


def center(sample):
    return tuple(sum(sample[key]) / 2 for key in ("front", "left"))


def predict(history, time):
    x, y = center(history[-1])
    if len(history) < 2:
        return x, y
    last, previous = history[-1], history[-2]
    dt = last["time"][0] - previous["time"][0]
    px, py = center(previous)
    factor = (time-last["time"][0])/dt
    return x + factor*(x-px), y + factor*(y-py)


def associate(name, frames):
    """Build a gated bipartite graph. Only isolated edges carry identity."""
    tracks, events = {}, []
    counts = defaultdict(int)
    for frame in frames:
        time = frame["time"][0]
        candidates = defaultdict(list)
        matches = defaultdict(list)
        objects = frame["objects"]
        for key, history in tracks.items():
            last = history[-1]
            dt = time - last["time"][0]
            if dt > .9:
                continue
            x, y = predict(history, time)
            for i, obj in enumerate(objects):
                if last["paint"] != obj["paint"]:
                    continue
                dx, dy = center(obj)
                if hypot(dx-x, dy-y) <= .9 + 8*dt:
                    candidates[i].append(key)
                    matches[key].append(i)
        for i, obj in enumerate(objects):
            options = candidates[i]
            unique = len(options) == 1 and len(matches[options[0]]) == 1
            if unique:
                key = options[0]
                last = tracks[key][-1]
                if last["index"]+1 < frame["index"]:
                    obj["reliable"] = False
                    gap = frames[last["index"]:frame["index"]+1]
                    events.append(event("occlusion", Span(*last["time"]).hull(Span(*frame["time"])),
                                        [f["id"] for f in gap], track=key))
            else:
                color = obj["paint"]
                counts[color] += 1
                key = f"{name}/{color}.{counts[color]}"
                tracks[key] = []
                if options:
                    obj["reliable"] = False
                    refs = [tracks[k][-1]["id"] for k in options] + [frame["id"]]
                    events.append(event("identity_swap", Span(*frame["time"]), refs,
                                        track=key, alternatives=options))
            obj["track"] = key
            sample = dict(obj, id=frame["id"], index=frame["index"], time=frame["time"])
            tracks[key].append(sample)
    return tracks, events


def motion(a, b, max_gap):
    dt = Span(*b["time"]) - Span(*a["time"])
    if dt.lo <= 0 or dt.hi > max_gap or b["index"] != a["index"]+1:
        return None
    dx = Span(*b["front"]) - Span(*a["front"])
    dy = Span(*b["left"]) - Span(*a["left"])
    low = hypot(max(dx.lo, -dx.hi, 0), max(dy.lo, -dy.hi, 0))
    high = hypot(max(abs(dx.lo), abs(dx.hi)), max(abs(dy.lo), abs(dy.hi)))
    speed = Span(low/dt.hi, high/dt.lo)
    heading = None
    if low > 0:
        mean = degrees(atan2(dy.lo+dy.hi, dx.lo+dx.hi))
        angles = [degrees(atan2(y, x)) for x in (dx.lo, dx.hi) for y in (dy.lo, dy.hi)]
        offsets = [(angle-mean+180)%360-180 for angle in angles]
        heading = [round(mean+min(offsets), 9), round(mean+max(offsets), 9)]
    return speed, heading


def measurements(samples, rule):
    for a, b in zip(samples, samples[1:]):
        if not a["reliable"] or not b["reliable"]:
            continue
        result = motion(a, b, rule["max_gap_s"])
        if result is None:
            continue
        speed, heading = result
        window = Span(*a["time"]).hull(Span(*b["time"]))
        refs = [a["id"], b["id"]]
        yield event("speed", window, refs, track=a["track"], mps=speed.pair())
        if heading is not None:
            yield event("heading", window, refs, track=a["track"], degrees=heading)
