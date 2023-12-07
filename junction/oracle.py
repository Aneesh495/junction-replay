"""Independent evidence checks. No tracker, signal classifier or interval imports."""
from fractions import Fraction
from math import isclose

from .errors import require


def check(report, images):
    frames = {}
    tracks = {}
    for cam in report["config"]["cameras"]:
        name = cam["name"]
        sequence = report["views"][name]["frames"]
        require(0 < len(sequence) <= 1200, "frames", "Missing frames")
        previous = None
        for index, frame in enumerate(sequence):
            ref = f"{name}:{index}"
            require(frame["id"] == ref and frame["index"] == index, "frames", "Non-contiguous frames")
            base = Fraction(frame["base"])
            require(0 < base <= 1 and frame["base"] == sequence[0]["base"] and
                    type(frame["pts"]) is int, "pts", "Invalid time base")
            t = (frame["pts"]-sequence[0]["pts"])*base
            require(previous is None or previous < t <= 120, "pts", "Wrong time order")
            previous = t
            center = float(t)+cam["offset_s"]
            for bound, sign in zip(frame["time"], (-1, 1)):
                require(isclose(bound, center+sign*cam["clock_error_s"], abs_tol=1e-10),
                        "pts", "Changed frame time")
            frames[ref] = frame
            for obj in frame["objects"]:
                track = obj["track"]
                require(track.startswith(name+"/"), "identity", "Cross-camera identity merge")
                tracks.setdefault(track, {})[ref] = obj
    require(frames.keys() == images.keys(), "frames", "Frame inventory mismatch")
    for pair in report["pairs"]:
        a, b = (frames[ref] for ref in pair["refs"])
        require(a["id"].split(":")[0] != b["id"].split(":")[0], "alignment", "Same-camera pair")
        delta = [b["time"][0]-a["time"][1], b["time"][1]-a["time"][0]]
        require(delta == pair["offset_s"] and max(map(abs, delta)) <= report["rule"]["max_gap_s"],
                "alignment", "Invalid paired uncertainty")
    log = report["log"]
    rows = log["phases"] if log else []
    refs = set(frames) | {f"log:{i}" for i in range(len(rows))}
    for e in report["events"]:
        require(e["refs"] and set(e["refs"]) <= refs, "reference", "Orphan event")
        if "track" in e:
            require(e["track"] in tracks, "identity", "Unknown track")
        if e["kind"] == "speed":
            check_speed(e, frames, tracks[e["track"]])
        if e["kind"] != "entry":
            continue
        path = e["bracket"]
        require(len(path) >= 2 and path == e["refs"][:len(path)] and
                all(ref in tracks[e["track"]] for ref in path), "entry", "Invalid track references")
        if e["source"] != "track gap":
            check_bracket(e, frames, tracks[e["track"]], report["rule"])
        if e["red_entry"] == "supported":
            require(e["color"] == "red", "verdict", "Non-red finding")
            check_red(e, frames, tracks[e["track"]], log, report["rule"])
        if e["color"] == "unknown":
            require(e["red_entry"] in ("unresolved", "inapplicable"), "verdict", "Unknown phase")


def check_speed(event, frames, objects):
    a, b = event["refs"]
    shortest = frames[b]["time"][0] - frames[a]["time"][1]
    longest = frames[b]["time"][1] - frames[a]["time"][0]
    require(0 < shortest <= longest, "speed", "Invalid sample spacing")
    low, high = 0, 0
    for axis in ("front", "left"):
        x, y = objects[a][axis], objects[b][axis]
        gap = max(x[0]-y[1], y[0]-x[1], 0)
        far = max(abs(x[1]-y[0]), abs(y[1]-x[0]))
        low += gap*gap
        high += far*far
    a, b = event["mps"]
    require(isclose((a*longest)**2, low, abs_tol=1e-10) and
            isclose((b*shortest)**2, high, abs_tol=1e-10) and a >= 0 and b >= 0,
            "speed", "Incorrect displacement interval")


def check_bracket(event, frames, objects, rule):
    path = event["bracket"]
    first, last = path[0], path[-1]
    start, finish = frames[first]["time"], frames[last]["time"]
    distances = [rule["stop_x"] - x for x in objects[first]["front"]]
    remaining = [x - rule["stop_x"] for x in objects[last]["front"]]
    require(min(distances+remaining)>0, "entry", "Invalid entry bracket")
    # Enumerate endpoint combinations independently of the production formula.
    times = [(a*y+b*x)/(x+y) for a in start for b in finish
             for x in distances for y in remaining]
    require(isclose(min(times), event["time"][0], abs_tol=1e-10) and
            isclose(max(times), event["time"][1], abs_tol=1e-10), "entry", "Changed crossing bounds")


def check_red(event, frames, objects, log, rule):
    lo, hi = event["time"]
    path = event["bracket"]
    first, last = path[0], path[-1]
    require(objects[first]["front"][1] < rule["stop_x"] < objects[last]["front"][0],
            "entry", "Entry lacks a bracket")
    for a, b in zip(path, path[1:]):
        require(frames[b]["index"] == frames[a]["index"]+1 and objects[a]["reliable"]
                and objects[b]["reliable"], "entry", "Uncertain bracket")
    if event["source"] == "log":
        require(log and log["synchronized"] and any(
            row["color"] == "red" and row["start"]+log["error_s"] <= lo <= hi <= row["end"]-log["error_s"]
            and f"log:{i}" in event["refs"] for i, row in enumerate(log["phases"])),
            "verdict", "Log coverage missing")
        return
    require(event["source"] == "camera" and not (log and log["synchronized"]),
            "verdict", "Incorrect precedence")
    for first in frames.values():
        if first["color"] != "red" or first["time"][1] > lo:
            continue
        camera = first["id"].split(":")[0]
        prior = first
        while prior["id"] in event["refs"] and prior["color"] == "red":
            if prior["time"][0] >= hi:
                return
            following = frames.get(f"{camera}:{prior['index']+1}")
            if not following or following["time"][1] - prior["time"][0] > rule["max_gap_s"]:
                break
            prior = following
    require(False, "verdict", "No continuous red evidence")
