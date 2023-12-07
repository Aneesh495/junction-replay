from .interval import Span, crossing
from .signal import resolve

RULE = {
    "id": "Harbor Lab 2026-01-01/v1",
    "stop_x": 0.0, "stop_zone_m": 5.0, "halt_mps": .5, "dwell_s": 1.0,
    "max_gap_s": .24, "lane_half_m": 1.75,
    "precedence": ["synchronized log", "continuous camera run", "unresolved"],
}


def event(kind, window, refs, **fields):
    return dict(kind=kind, time=window.pair(), refs=list(dict.fromkeys(refs)), **fields)


def entries(samples, cameras, log, rule):
    """Bracket the leading edge. An uncertain strip can contain several samples."""
    previous = None
    for i, sample in enumerate(samples):
        distance = Span(*sample["front"]) - Span.around(rule["stop_x"], 0)
        if distance.hi < 0:
            previous = i
        if distance.lo <= 0 or previous is None:
            continue
        segment = samples[previous:i+1]
        previous = None
        first = segment[0]
        a, b = Span(*first["time"]), Span(*sample["time"])
        known = all(p["reliable"] for p in segment)
        known &= all(q["time"][1] - p["time"][0] <= rule["max_gap_s"]
                     and q["index"] == p["index"] + 1 for p, q in zip(segment, segment[1:]))
        window = a.hull(b)
        if known:
            start = Span(*first["front"]) - Span.around(rule["stop_x"], 0)
            window = crossing(start, distance, a, b)
        color, source, conflict, refs = resolve(window, cameras, log, rule["max_gap_s"])
        if not known:
            color, source = "unknown", "track gap"
            refs = [f["id"] for frames in cameras for f in frames if Span(*f["time"]).overlaps(window)]
        verdict = {"red": "supported", "unknown": "unresolved"}.get(color, "cleared")
        bracket = [p["id"] for p in segment]
        yield event("entry", window, bracket + refs, bracket=bracket,
                    track=sample["track"], color=color, source=source,
                    conflict=conflict, red_entry=verdict)
