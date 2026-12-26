"""Reject incompatible inputs before ingest. Pixel rectangles use x, y, width, height."""
import json
import math
import re

from .errors import JunctionError, require
from .signal import COLORS


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "json", "Duplicate JSON key")
    return obj


def parse(data):
    try:
        return json.loads(data, object_pairs_hook=unique, parse_constant=reject_constant)
    except (ValueError, RecursionError) as exc:
        raise JunctionError("json", "Expected finite JSON without duplicate keys") from exc


def reject_constant(_):
    raise JunctionError("json", "Non-finite number")


def fields(obj, keys, optional=()):
    require(isinstance(obj, dict) and set(keys) <= obj.keys() <= set(keys) | set(optional),
            "schema", "Expected fields " + ", ".join(keys))


def number(value, low, high):
    require(type(value) in (int, float) and low <= value <= high, "number", "Invalid numeric range")
    return value


def vector(value, length, low=-1e5, high=1e5):
    require(isinstance(value, list) and len(value) == length, "vector", "Invalid vector length")
    for val in value:
        number(val, low, high)


def rect(value, size):
    vector(value, 4, 0, 2000)
    x, y, w, h = value
    require(all(type(i) is int for i in value) and w and h and
            x+w <= size[0] and y+h <= size[1], "rectangle", "Region outside image")


def for_import(config, log=None, detector=None, privacy=None):
    """Set new recording defaults without changing the interpretation of old dossiers."""
    validate(config, log)
    cameras = []
    for cam in config["cameras"]:
        mode = detector or cam.get("mode", "traffic")
        protection = privacy or cam.get("privacy", "auto")
        cameras.append(dict(cam, mode=mode, privacy=protection))
    result = dict(config, cameras=cameras)
    validate(result, log)
    return result


def validate(config, log=None):
    fields(config, ["version", "cameras"])
    cameras = config["cameras"]
    require(type(config["version"]) is int and config["version"] == 1 and
            isinstance(cameras, list) and 1 <= len(cameras) <= 4, "version", "Expected v1 and 1 to 4 cameras")
    names = set()
    controls = set()
    for c in cameras:
        fields(c, ["name", "size", "intrinsics", "distortion", "control", "offset_s",
                   "clock_error_s", "pixel_error", "survey_m", "masks", "signal"],
               ["mode", "control_type", "frame_masks", "privacy"])
        name = c["name"]
        require(isinstance(name, str) and re.fullmatch("[A-Za-z][A-Za-z0-9_]{0,23}", name)
                and name not in names, "camera", "Invalid or duplicate camera name")
        names.add(name)
        mode = c.get("mode", "paint")
        require(mode in ("paint", "manual", "traffic"), "mode", "Expected paint, traffic or manual")
        require(c.get("privacy", "auto") in ("auto", "opaque", "manual"), "privacy", "Unknown privacy mode")
        require(mode != "traffic" or c.get("privacy") != "manual", "privacy", "Traffic requires automatic masks")
        control = c.get("control_type", "signal")
        require(control in ("signal", "stop"), "control", "Unknown control type")
        controls.add(control)
        require(len(controls) == 1, "control", "All views must describe the same approach")
        vector(c["size"], 2, 64, 1920)
        require(all(type(v) is int for v in c["size"]), "size", "Expected integer dimensions")
        vector(c["distortion"], 5, -.5, .5)
        k = c["intrinsics"]
        require(isinstance(k, list) and len(k) == 3, "intrinsics", "Expected 3x3 matrix")
        for row in k:
            vector(row, 3)
        require(k[2] == [0, 0, 1] and k[0][1] == k[1][0] == 0 and
                min(k[0][0], k[1][1]) >= 10, "intrinsics", "Invalid pinhole intrinsics")
        require(isinstance(c["control"], list) and 4 <= len(c["control"]) <= 64,
                "control", "Expected 4 to 64 ground markers")
        for point in c["control"]:
            vector(point, 4)
            require(0 <= point[0] < c["size"][0] and 0 <= point[1] < c["size"][1],
                    "control", "Marker outside image")
        number(c["offset_s"], -86400, 86400)
        number(c["clock_error_s"], 0, 10)
        number(c["pixel_error"], .1, 30)
        number(c["survey_m"], 0, 5)
        if c["signal"] is not None:
            rect(c["signal"], c["size"])
            require(c["signal"][3] >= 6, "signal", "Crop too short")
        require(isinstance(c["masks"], list) and len(c["masks"]) <= 128,
                "privacy", "Expected at most 128 privacy regions")
        for mask in c["masks"]:
            rect(mask, c["size"])
        per_frame = c.get("frame_masks", {})
        require(isinstance(per_frame, dict) and len(per_frame) <= 1200, "privacy", "Invalid frame masks")
        for index, masks in per_frame.items():
            require(re.fullmatch("0|[1-9][0-9]{0,3}", index) and isinstance(masks, list)
                    and len(masks) <= 128, "privacy", "Invalid frame mask index or count")
            for mask in masks:
                rect(mask, c["size"])
    if log is not None:
        require("stop" not in controls, "control", "A stop approach cannot use a phase log")
        fields(log, ["version", "synchronized", "error_s", "phases"])
        require(type(log["version"]) is int and log["version"] == 1 and
                type(log["synchronized"]) is bool, "log", "Expected v1 and synchronization status")
        number(log["error_s"], 0, 10)
        require(isinstance(log["phases"], list) and 1 <= len(log["phases"]) <= 1000,
                "log", "Expected 1 to 1000 phases")
        end = -math.inf
        for phase in log["phases"]:
            fields(phase, ["color", "start", "end"])
            start = number(phase["start"], -1e6, 1e6)
            require(end <= start < number(phase["end"], -1e6, 1e6)
                    and phase["color"] in COLORS, "log", "Overlapping or invalid phase")
            end = phase["end"]
    return names
