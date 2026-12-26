from itertools import combinations

from .interval import Span
from .rules import event


def lane_events(samples, rule):
    """Assess centerline occupancy separately from footprint overlap."""
    half = rule["lane_half_m"]
    for s in samples:
        if not s["reliable"]:
            continue
        center = Span(*s["left"]) + Span(*s["right"])
        center = Span(center.lo/2, center.hi/2)
        lanes = [i for i in (-1, 0, 1) if Span((2*i-1)*half, (2*i+1)*half).overlaps(center)]
        yield event("lane", Span(*s["time"]), [s["id"]], track=s["track"], lanes=lanes,
                    unusual=lanes == [0])


def contact_events(frames):
    """A footprint intersection is only a possible contact, even in two views."""
    for frame in frames:
        for a, b in combinations(frame["objects"], 2):
            if not a["inside"] or not b["inside"] or any(
                    obj.get("source") == "image_box" for obj in (a, b)):
                continue
            if any(a[end][1] < b[start][0] or b[end][1] < a[start][0]
                   for start, end in (("back", "front"), ("left", "right"))):
                continue
            yield event("possible_contact", Span(*frame["time"]), [frame["id"]],
                        tracks=[a["track"], b["track"]])
