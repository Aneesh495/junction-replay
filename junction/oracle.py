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
    log = report["log"]
    rows = log["phases"] if log else []
    refs = set(frames) | {f"log:{i}" for i in range(len(rows))}
    for e in report["events"]:
        require(e["refs"] and set(e["refs"]) <= refs, "reference", "Orphan event")
        if "track" in e:
            require(e["track"] in tracks, "identity", "Unknown track")
        if e["kind"] != "entry":
            continue
        if e["red_entry"] == "supported":
            require(e["color"] == "red", "verdict", "Non-red finding")
            check_red(e, frames, tracks[e["track"]], log, report["rule"])
        if e["color"] == "unknown":
            require(e["red_entry"] in ("unresolved", "inapplicable"), "verdict", "Unknown phase")


def check_red(event, frames, objects, log, rule):
    lo, hi = event["time"]
    path = [r for r in event["refs"] if r in objects]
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
