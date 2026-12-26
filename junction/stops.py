"""Fictional stop rule. A long baseline distinguishes a halt from pixel jitter."""
from .interval import Span
from .rules import event


def stop_check(samples, entry, rule):
    """Look for one uninterrupted dwell before the crossing.

    A definite halt needs a full second inside the stop zone with a bounded
    displacement envelope. Evidence of a missed halt needs full zone coverage.
    """
    relevant = [p for p in samples if p["time"][0] <= entry["time"][1]]
    zone_start = rule["stop_x"] - rule["stop_zone_m"]
    start = next((i for i, p in enumerate(relevant) if p["front"][1] >= zone_start), None)
    if start is None:
        return
    zone = relevant[max(0, start-1):]
    complete = start > 0 and all(p["reliable"] for p in zone)
    complete &= all(b["index"] == a["index"]+1 and
                    b["time"][1]-a["time"][0] <= rule["max_gap_s"] for a, b in zip(zone, zone[1:]))
    dwell = rule["dwell_s"]
    speed = rule["halt_mps"]
    definite = None
    plausible = False
    possible_slow = False
    for i, first in enumerate(zone):
        if first["front"][1] < zone_start or first["front"][0] > rule["stop_x"]:
            continue
        segment = []
        for last in zone[i:]:
            if last["front"][0] > rule["stop_x"] or not last["reliable"]:
                break
            if segment and (last["index"] != segment[-1]["index"]+1 or
                            last["time"][1]-segment[-1]["time"][0] > rule["max_gap_s"]):
                break
            segment.append(last)
            elapsed = Span(*last["time"]) - Span(*first["time"])
            if elapsed.hi < .5:
                continue
            lower = max(p["front"][0] for p in segment) - min(p["front"][1] for p in segment)
            upper = max(p["front"][1] for p in segment) - min(p["front"][0] for p in segment)
            if lower <= speed * elapsed.hi:
                possible_slow = True
                plausible |= elapsed.hi >= dwell - rule["max_gap_s"]
            if (elapsed.lo >= dwell and upper <= speed * elapsed.lo and
                    all(p["front"][0] >= zone_start and p["front"][1] <= rule["stop_x"]
                        for p in segment)):
                definite = segment
                break
        if definite:
            break
    status = "unresolved"
    if definite:
        status = "halt"
    elif complete and not plausible and entry["source"] != "track gap":
        status = "rolling_stop" if possible_slow else "missed_halt"
    trace = definite or zone
    yield event("stop_dwell", Span(*trace[0]["time"]).hull(Span(*trace[-1]["time"])),
                [p["id"] for p in trace], track=entry["track"], status=status,
                duration_s=(Span(*trace[-1]["time"])-Span(*trace[0]["time"])).pair(),
                zone_complete=complete)
